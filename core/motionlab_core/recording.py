"""실행 기록 (contracts/run-config-and-records.md, research R12, spec FR-026–FR-029·SC-009).

``execute_run``은 설정 하나로 시뮬레이션을 진행하고 ``<output_dir>/<RunId>/``에 기록한다.

- 설정·장면·충돌 정책 오류는 기록 폴더를 만들기 전에 ``CoreError``로 올린다(CLI 종료 코드 2).
- 기록 폴더를 만들지 못하면 ``CoreError(RECORD_WRITE_FAILED)``를 올린다. 성공으로 보고하지 않는다.
- 폴더를 만든 뒤에는 어떤 종료 경로든 ``summary.csv``를 마지막에 쓴다. 일반 예외는 ``failed`` 결과로 돌려주고,
  ``KeyboardInterrupt``는 ``interrupted``로 기록한 뒤 다시 올린다.
- 성능 값(실행 시간·CPU·메모리)은 기록만 하며 합격 기준이 아니다(FR-028).
"""

from __future__ import annotations

import csv
import gc
import hashlib
import platform
import secrets
import subprocess
import sys
import time
import traceback
import weakref
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

import mujoco
import numpy as np
import psutil

from .config import REPO_ROOT, RunConfig, load_collision_policy
from .contracts import (
    JOINT_COUNT,
    MENAGERIE_COMMIT,
    ActuatorTargets,
    JointPath,
    KinematicReplayResult,
    KinematicSample,
    PairDistance,
    PhysicsExecutionResult,
    Timetable,
)
from .errors import CoreError, ErrorCode
from .scene import compose_scene, load_scene
from .simulation import Simulation

if TYPE_CHECKING:
    from .replay_run import ReplayConfig

__all__ = [
    "SUMMARY_COLUMNS",
    "TIMESERIES_COLUMNS",
    "ResourceMeter",
    "RunRecorder",
    "RunResult",
    "environment_info",
    "execute_run",
    "new_run_id",
    "utc_now",
    "write_summary",
]

_Q = range(1, JOINT_COUNT + 1)

# contracts/run-config-and-records.md §summary.csv 열 (표 순서)
SUMMARY_COLUMNS: tuple[str, ...] = (
    "run_id", "status", "error_code", "error_message", "started_at_utc", "ended_at_utc",
    "python_version", "platform", "mujoco_version", "numpy_version", "scipy_version", "pyyaml_version", "psutil_version",
    "git_commit", "git_dirty",
    "model_id", "menagerie_commit", "scene_id", "config_sha256", "collision_policy_sha256",
    "timestep_s", "gravity_z", "integrator", "solver",
    "steps_requested", "steps_completed", "sim_time_end_s",
    "wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib",
    *(f"final_q{i}" for i in _Q),
    "resources_released",
)  # fmt: skip

# contracts/run-config-and-records.md §timeseries.csv 열
TIMESERIES_COLUMNS: tuple[str, ...] = (
    "step", "sim_time_s", *(f"ref_q{i}" for i in _Q), *(f"q{i}" for i in _Q), *(f"qd{i}" for i in _Q),
)  # fmt: skip

# specs/002-benchmark-path-execution/contracts/replay-config-and-records.md
_REPLAY_SUMMARY_COLUMNS = (
    *SUMMARY_COLUMNS,
    "mode", "path_id", "path_sha256", "path_kind", "path_basis", "path_source_case", "path_approved_by", "path_approved_on",
    "benchmark_trace_ref", "timetable_source", "timetable_rule", "max_joint_speed_rad_s", "min_segment_s", "path_duration_s",
    "stop_reason", "verdict", "first_invalid_index", "first_invalid_path_time_s", "invalid_count", "sample_count",
    "acceptance", "acceptance_reasons", "final_error_max_rad", "final_reach_tolerance_rad", "settle_s",
    "forbidden_contact_count", "max_joint_error_rad", "max_tcp_pos_err_m", "max_tcp_rot_err_rad",
)  # fmt: skip
_TCP = ("tcp_x", "tcp_y", "tcp_z", "tcp_qw", "tcp_qx", "tcp_qy", "tcp_qz")
_TIMETABLE_COLUMNS = (
    "index", "time_s", *(f"q{i}" for i in _Q), "source", "rule", "max_joint_speed_rad_s", "min_segment_s",
)
_SAMPLES_COLUMNS = (
    "index", "segment", "s", "path_time_s", *(f"q{i}" for i in _Q), *_TCP, "verdict", "min_distance_m", "min_pair", "violations",
)
_REPLAY_TIMESERIES_COLUMNS = (
    *TIMESERIES_COLUMNS, *(f"err_q{i}" for i in _Q), *(f"ref_{name}" for name in _TCP), *_TCP, "tcp_pos_err_m", "tcp_rot_err_rad",
)
_CONTACTS_COLUMNS = (
    "step", "sim_time_s", "geom1", "geom2", "category", "distance_m", "pos_x", "pos_y", "pos_z", "force_x", "force_y", "force_z",
)

_PACKAGES = {
    "mujoco_version": "mujoco",
    "numpy_version": "numpy",
    "scipy_version": "scipy",
    "pyyaml_version": "PyYAML",
    "psutil_version": "psutil",
}
_RSS_SAMPLE_EVERY = 100  # step. 최대 RSS는 이 간격과 시작·끝에서 잰 값의 최대
_MIB = 1024.0 * 1024.0
_GIT_TIMEOUT_S = 10.0


@dataclass(frozen=True)
class RunResult:
    run_id: str
    run_dir: Path
    status: str  # completed · failed (interrupted는 KeyboardInterrupt로 다시 올린다)
    error_code: str | None


# ---------------------------------------------------------------------------
# 공용 도구 (pytest 세션 기록도 쓴다)
# ---------------------------------------------------------------------------


def new_run_id() -> str:
    """``YYYYMMDDTHHMMSSZ-<6자 hex>`` (research R12: UTC 시각 + 짧은 난수)."""
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def environment_info() -> dict[str, str]:
    """Python·플랫폼·패키지 버전과 git 상태."""
    info = {"python_version": platform.python_version(), "platform": platform.platform()}
    for column, dist in _PACKAGES.items():
        try:
            info[column] = metadata.version(dist)
        except metadata.PackageNotFoundError:
            info[column] = "unknown"
    info.update(_git_state())
    return info


def _git_state() -> dict[str, str]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_S,
            check=True,
        ).stdout

    try:
        commit = git("rev-parse", "HEAD").strip()
        dirty = "true" if git("status", "--porcelain").strip() else "false"
    except (OSError, subprocess.SubprocessError):
        return {"git_commit": "unknown", "git_dirty": "unknown"}
    return {"git_commit": commit, "git_dirty": dirty}


class ResourceMeter:
    """실행 시간(``perf_counter``), 프로세스 CPU 시간 증가분, RSS(최대·끝)를 잰다."""

    def __init__(self) -> None:
        self._proc = psutil.Process()
        self._t0 = time.perf_counter()
        self._cpu0 = self._proc.cpu_times()
        self._rss_peak = 0
        self.sample()

    def sample(self) -> int:
        rss = int(self._proc.memory_info().rss)
        self._rss_peak = max(self._rss_peak, rss)
        return rss

    def finish(self) -> dict[str, float]:
        rss_end = self.sample()
        cpu = self._proc.cpu_times()
        return {
            "wall_time_s": time.perf_counter() - self._t0,
            "cpu_user_s": max(0.0, cpu.user - self._cpu0.user),
            "cpu_system_s": max(0.0, cpu.system - self._cpu0.system),
            "rss_peak_mib": self._rss_peak / _MIB,
            "rss_end_mib": rss_end / _MIB,
        }


def write_summary(path: Path, row: Mapping[str, Any], columns: Iterable[str]) -> None:
    """요약 1행을 쓴다. 실패는 ``CoreError(RECORD_WRITE_FAILED)``."""
    cols = list(columns)
    try:
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=cols)
            writer.writeheader()
            writer.writerow({c: _cell(row.get(c)) for c in cols})
    except OSError as exc:
        raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot write {path}: {exc}") from exc


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (float, np.floating)):
        return repr(float(value))  # 왕복 가능한 최단 표기(재현 비교는 완전 일치)
    return str(value)


def _sha256(path: Path, code: ErrorCode) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise CoreError(code, f"cannot read {path}: {exc}") from exc


def _enum_name(value: Any, enum: Any, prefix: str) -> str:
    name = enum(int(value)).name
    return name.removeprefix(prefix).lower()


# ---------------------------------------------------------------------------
# 기록 폴더
# ---------------------------------------------------------------------------


class RunRecorder:
    """``<output_dir>/<RunId>/``의 기록 파일. ``close()`` 뒤에 ``write_summary``로 요약을 마지막에 쓴다."""

    def __init__(self, config: RunConfig | ReplayConfig) -> None:
        self.run_id = new_run_id()
        self.run_dir = config.output_dir / self.run_id
        try:
            self.run_dir.mkdir(parents=True, exist_ok=False)
        except OSError as exc:
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot create run folder {self.run_dir}: {exc}") from exc
        self._log: IO[str] | None = None
        self._ts_file: IO[str] | None = None
        self._ts: Any = None
        self._handles: list[IO[str]] = []
        self._config = config

    def open(self) -> None:
        """``run.log``·``config.yaml`` 사본·(선택) ``timeseries.csv``. 실패는 ``RECORD_WRITE_FAILED``."""
        try:
            self._open_common()
            if self._config.timeseries:
                self._ts_file = self._track(open(self.run_dir / "timeseries.csv", "w", newline="", encoding="utf-8"))  # noqa: SIM115
                self._ts = csv.writer(self._ts_file)
                self._ts.writerow(TIMESERIES_COLUMNS)
        except OSError as exc:
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot open run records: {exc}") from exc

    def _open_common(self, config_bytes: bytes | None = None) -> None:
        self._log = self._track(open(self.run_dir / "run.log", "w", encoding="utf-8", buffering=1))  # noqa: SIM115
        if config_bytes is None:
            assert self._config.source is not None
            config_bytes = self._config.source.read_bytes()
        (self.run_dir / "config.yaml").write_bytes(config_bytes)

    def _write_table(self, name: str, columns: Iterable[str], rows: Iterable[Iterable[Any]]) -> None:
        try:
            with (self.run_dir / name).open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(columns)
                writer.writerows(map(_cell, row) for row in rows)
        except OSError as exc:
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot write {name}: {exc}") from exc

    def _track(self, handle: IO[str]) -> IO[str]:
        self._handles.append(handle)
        return handle

    def log(self, message: str) -> None:
        if self._log is None or self._log.closed:
            return
        try:
            self._log.write(f"{utc_now()} {message}\n")
        except OSError as exc:
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot write run.log: {exc}") from exc

    def timeseries_row(self, step: int, sim_time: float, ref: np.ndarray, q: np.ndarray, qd: np.ndarray) -> None:
        if self._ts is None:
            return
        try:
            self._ts.writerow([step, _cell(sim_time), *map(_cell, ref), *map(_cell, q), *map(_cell, qd)])
        except OSError as exc:
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot write timeseries.csv: {exc}") from exc

    def close(self) -> bool:
        """기록 파일을 모두 닫고, 모두 닫혔는지 돌려준다. 여러 번 불러도 된다."""
        for handle in self._handles:
            try:
                handle.close()
            except OSError:
                pass
        self._ts = None
        return all(h.closed for h in self._handles)

    def write_summary(self, row: Mapping[str, Any]) -> None:
        write_summary(self.run_dir / "summary.csv", row, SUMMARY_COLUMNS)


class ReplayRecorder(RunRecorder):
    """경로 재생의 입력과 모드별 결과를 1단계 기록 폴더에 저장한다."""

    def open_replay(self, config_bytes: bytes, path_bytes: bytes, path: JointPath, timetable: Timetable) -> None:
        try:
            self._open_common(config_bytes)
            (self.run_dir / "path.yaml").write_bytes(path_bytes)
        except OSError as exc:
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot open replay records: {exc}") from exc
        rule = timetable.rule
        rule_values = (None, None, None) if rule is None else (rule.rule, rule.max_joint_speed_rad_s, rule.min_segment_s)
        self._write_table(
            "timetable.csv",
            _TIMETABLE_COLUMNS,
            ((index, time_s, *q, timetable.source.value, *rule_values)
             for index, (time_s, q) in enumerate(zip(timetable.times, path.waypoints, strict=True))),
        )

    def write_kinematic(self, result: KinematicReplayResult) -> None:
        self._write_table("samples.csv", _SAMPLES_COLUMNS, map(_kinematic_row, result.samples))

    def write_physics(self, result: PhysicsExecutionResult, *, timeseries: bool) -> None:
        self._write_table("contacts.csv", _CONTACTS_COLUMNS, (
            (
                item.step, item.sim_time_s, contact.geom1, contact.geom2, contact.category, contact.distance,
                *contact.position, *contact.force_world,
            )
            for item in result.forbidden_contacts
            for contact in (item.contact,)
        ))
        if timeseries:
            self._write_table("timeseries.csv", _REPLAY_TIMESERIES_COLUMNS, (
                (
                    sample.step, sample.sim_time_s, *sample.ref_positions, *sample.positions, *sample.velocities,
                    *sample.joint_error, *sample.ref_tcp.position, *sample.ref_tcp.quaternion,
                    *sample.tcp.position, *sample.tcp.quaternion, sample.tcp_position_error_m, sample.tcp_rotation_error_rad,
                )
                for sample in result.samples
            ))

    def write_summary(self, row: Mapping[str, Any]) -> None:
        write_summary(self.run_dir / "summary.csv", row, _REPLAY_SUMMARY_COLUMNS)


def _pair_label(pair: PairDistance) -> str:
    return f"{pair.geom1}|{pair.geom2}"


def _kinematic_row(sample: KinematicSample) -> tuple[Any, ...]:
    check = sample.check
    pair = check.min_distance
    return (
        sample.index, sample.segment, sample.s, sample.path_time_s, *sample.joint_positions,
        *sample.tcp_pose.position, *sample.tcp_pose.quaternion, check.verdict.value,
        None if pair is None else pair.distance,
        None if pair is None else _pair_label(pair),
        ";".join(f"{_pair_label(v)}|{v.category.value}|{_cell(v.distance)}" for v in check.violations),
    )


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------


def execute_run(config: RunConfig, *, on_step: Callable[[int], None] | None = None) -> RunResult:
    """설정대로 ``steps``번 진행하고 기록한다. ``on_step(k)``는 k번째 step 직후에 불린다(시험용 주입 지점).

    진행은 실행 스레드 없이 같은 스레드에서 ``step(1)``을 반복한다(결정성, tolerances ``determinism: exact``).
    """
    if not isinstance(config, RunConfig) or config.source is None:
        raise CoreError(ErrorCode.INVALID_INPUT, "expected a RunConfig from load_run_config")

    # 실행 전 확인: 폴더를 만들기 전에 거절한다
    scene_def = load_scene(config.scene)
    compose_scene(scene_def)  # 관절 한계·이름 충돌처럼 합성해야 드러나는 장면 오류도 폴더 생성 전에 INVALID_SCENE
    policy = load_collision_policy(config.collision_policy)
    row: dict[str, Any] = {
        "config_sha256": _sha256(config.source, ErrorCode.INVALID_CONFIG),
        "collision_policy_sha256": _sha256(config.collision_policy, ErrorCode.INVALID_CONFIG),
        "menagerie_commit": MENAGERIE_COMMIT,
        "steps_requested": config.steps,
        "steps_completed": 0,
    }

    # 환경 정보(git 호출 포함)와 측정 시작은 폴더를 만들기 전에 한다. 폴더가 생긴 뒤에는 모든 경로가 아래 finally를
    # 거쳐 summary.csv를 남겨야 하기 때문이다.
    row.update(environment_info())
    meter = ResourceMeter()
    recorder = RunRecorder(config)  # 실패하면 RECORD_WRITE_FAILED
    row["run_id"] = recorder.run_id
    row["started_at_utc"] = utc_now()

    status = "completed"
    interrupt: KeyboardInterrupt | None = None
    sim: Simulation | None = None
    try:
        recorder.open()
        recorder.log(f"run {recorder.run_id} started; config {config.source}")
        sim = running = Simulation(scene_def, collision_policy=policy)
        _describe_model(running, row)
        recorder.log(f"scene {row['scene_id']}, model {row['model_id']}, steps {config.steps}")

        ref = np.array(
            running.scene.initial_joint_positions if config.actuator_targets is None else config.actuator_targets,
            dtype=np.float64,
        )
        running.set_actuator_targets(ActuatorTargets(ref))
        _timeseries(recorder, running, 0, ref)
        for k in range(1, config.steps + 1):
            running.step(1)
            row["steps_completed"] = k
            if config.timeseries and k % config.timeseries_every == 0:
                _timeseries(recorder, running, k, ref)
            if k % _RSS_SAMPLE_EVERY == 0:
                meter.sample()
            if on_step is not None:
                on_step(k)
        recorder.log("run completed")
    except KeyboardInterrupt as exc:
        status = "interrupted"
        row["error_code"], row["error_message"] = "KeyboardInterrupt", str(exc) or "interrupted"
        _log_quietly(recorder, f"run interrupted at step {row['steps_completed']}")
        _log_quietly(recorder, "".join(traceback.format_exception(exc)).rstrip())
        # traceback은 중단된 frame(예: Simulation.step의 self)을 쥐므로 자원 해제 확인 전에 끊는다.
        # 다시 올릴 때의 위치 정보는 위 로그에 남겼다.
        interrupt = exc.with_traceback(None)
    except Exception as exc:  # noqa: BLE001 - 모든 실패를 기록한다
        status = "failed"
        row["error_code"] = exc.code.value if isinstance(exc, CoreError) else type(exc).__name__
        row["error_message"] = str(exc)
        _log_quietly(recorder, f"run failed at step {row['steps_completed']}: {row['error_code']}: {exc}")
        _log_quietly(recorder, "".join(traceback.format_exception(exc)).rstrip())
    finally:
        thread_stopped, data_released = True, True
        if sim is not None:
            row["sim_time_end_s"] = sim.time()
            for i, v in zip(_Q, sim.joint_state().positions, strict=True):
                row[f"final_q{i}"] = float(v)
            sim.close()
            thread_stopped = sim._thread is None  # noqa: SLF001 - 같은 패키지의 수명주기 확인(SC-009)
            ref_sim = weakref.ref(sim)
            sim = running = None  # 이 함수가 쥔 참조를 모두 놓는다
            gc.collect()  # Kinematics 등이 묶은 순환 참조까지 정리
            data_released = ref_sim() is None
        _log_quietly(recorder, f"resources: thread_stopped={thread_stopped}, data_released={data_released}")
        files_closed = recorder.close()
        row.update(meter.finish())
        row["status"] = status
        row["ended_at_utc"] = utc_now()
        row["resources_released"] = thread_stopped and data_released and files_closed
        recorder.write_summary(row)  # 다른 기록 파일을 닫은 뒤 마지막에 쓴다

    if interrupt is not None:
        raise interrupt
    return RunResult(recorder.run_id, recorder.run_dir, status, row.get("error_code"))


def _describe_model(sim: Simulation, row: dict[str, Any]) -> None:
    model = sim._model  # noqa: SLF001 - 실제 사용한 원본 물리 값을 기록한다
    row["model_id"] = sim.scene.model_id
    row["scene_id"] = sim.scene.scene_id
    row["timestep_s"] = float(model.opt.timestep)
    row["gravity_z"] = float(model.opt.gravity[2])
    row["integrator"] = _enum_name(model.opt.integrator, mujoco.mjtIntegrator, "mjINT_")
    row["solver"] = _enum_name(model.opt.solver, mujoco.mjtSolver, "mjSOL_")


def _timeseries(recorder: RunRecorder, sim: Simulation, step: int, ref: np.ndarray) -> None:
    state = sim.joint_state()
    recorder.timeseries_row(step, sim.time(), ref, state.positions, state.velocities)


def _log_quietly(recorder: RunRecorder, message: str) -> None:
    """실패 경로의 로그. 로그 쓰기 실패가 원래 실패를 가리지 않게 한다."""
    try:
        recorder.log(message)
    except CoreError:
        print(message, file=sys.stderr)
