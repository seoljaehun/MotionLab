"""경로 실행과 기록 (specs/002-benchmark-path-execution/contracts/replay-api.md)."""

from __future__ import annotations

import argparse
import gc
import hashlib
import sys
import traceback
import weakref
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .config import _number, _path, _positive_int, load_collision_policy, load_tolerances
from .contracts import (
    MENAGERIE_COMMIT,
    Acceptance,
    ExecutionStatus,
    KinematicReplayResult,
    PhysicsExecutionResult,
    PhysicsSettings,
    ReplayMode,
    StopReason,
    TimetableRule,
    Verdict,
)
from .errors import CoreError, ErrorCode
from .paths import load_path
from .recording import (
    _RSS_SAMPLE_EVERY,
    _describe_model,
    _log_quietly,
    ReplayRecorder,
    ResourceMeter,
    environment_info,
    utc_now,
)
from .replay import PathExecution
from .scene import load_scene
from .simulation import Simulation
from .yaml_io import check_keys, expect_type, load_yaml

__all__ = ["ReplayConfig", "ReplayRecording", "ReplayRunResult", "execute_replay", "load_replay_config", "main"]

_CONFIG_ERROR = ErrorCode.INVALID_CONFIG
_REQUIRED = ("path", "mode", "collision_policy", "tolerances", "output_dir")
_KEYS = (*_REQUIRED, "timetable", "settle_s", "final_reach_tolerance_rad", "record_every_steps", "samples", "timeseries", "seed")
_TIMETABLE_KEYS = ("rule", "max_joint_speed_rad_s", "min_segment_s")
_MODES = {mode.value.lower(): mode for mode in ReplayMode}


@dataclass(frozen=True)
class ReplayConfig:
    path: Path
    mode: ReplayMode
    collision_policy: Path
    tolerances: Path
    output_dir: Path
    timetable: TimetableRule | None
    physics: PhysicsSettings
    samples: bool
    timeseries: bool
    seed: int
    source: Path
    _source_bytes: bytes = field(repr=False)


@dataclass(frozen=True)
class ReplayRunResult:
    run_id: str
    run_dir: Path
    status: str
    error_code: str | None
    verdict: Verdict | None
    acceptance: Acceptance | None


def load_replay_config(path: str | Path) -> ReplayConfig:
    """실행 설정을 읽고 상대 경로를 설정 파일 위치 기준으로 해석한다."""
    source = Path(path).resolve()
    content = _read_input(source, _CONFIG_ERROR)
    data = load_yaml(source, error_code=_CONFIG_ERROR, content=content)
    raw = check_keys(data, allowed=_KEYS, required=_REQUIRED, error_code=_CONFIG_ERROR)
    mode = expect_type(raw["mode"], str, path="mode", error_code=_CONFIG_ERROR)
    if mode not in _MODES:
        raise CoreError(_CONFIG_ERROR, f"unknown mode {mode!r}; expected 'kinematic' or 'physics'", field="mode")

    timetable = None
    if "timetable" in raw:
        table = check_keys(raw["timetable"], allowed=_TIMETABLE_KEYS, required=_TIMETABLE_KEYS,
                           path="timetable", error_code=_CONFIG_ERROR)
        timetable = TimetableRule(
            _number(table, "max_joint_speed_rad_s", "timetable"),
            _number(table, "min_segment_s", "timetable"),
            rule=expect_type(table["rule"], str, path="timetable.rule", error_code=_CONFIG_ERROR),
        )

    path_file = _path(raw, "path", source.parent)
    tolerances = _path(raw, "tolerances", source.parent)
    approved = load_tolerances(tolerances)
    physics = PhysicsSettings(
        settle_s=(_number(raw, "settle_s", None, allow_zero=True) if "settle_s" in raw else approved.replay_settle_s),
        final_reach_tolerance_rad=(
            _number(raw, "final_reach_tolerance_rad", None)
            if "final_reach_tolerance_rad" in raw else approved.replay_final_reach_tolerance_rad
        ),
        record_every_steps=(
            _positive_int(raw, "record_every_steps", None)
            if "record_every_steps" in raw else PhysicsSettings.record_every_steps
        ),
    )
    config = ReplayConfig(
        path=path_file, mode=_MODES[mode], collision_policy=_path(raw, "collision_policy", source.parent),
        tolerances=tolerances, output_dir=_path(raw, "output_dir", source.parent), timetable=timetable, physics=physics,
        samples=expect_type(raw.get("samples", True), bool, path="samples", error_code=_CONFIG_ERROR),
        timeseries=expect_type(raw.get("timeseries", True), bool, path="timeseries", error_code=_CONFIG_ERROR),
        seed=expect_type(raw.get("seed", 0), int, path="seed", error_code=_CONFIG_ERROR),
        source=source, _source_bytes=content,
    )
    if timetable is None and load_path(path_file).times is None:
        raise CoreError(_CONFIG_ERROR, "required when the path has no times", field="timetable")
    return config


def execute_replay(config: ReplayConfig, *, on_tick: Callable[[int], None] | None = None) -> ReplayRunResult:
    """장면·경로·시작 상태를 검증한 뒤 동기로 실행하고 결과를 기록한다."""
    if not isinstance(config, ReplayConfig):
        raise CoreError(_CONFIG_ERROR, "expected a ReplayConfig from load_replay_config")
    path_bytes = _read_input(config.path, ErrorCode.INVALID_PATH)
    path = load_path(config.path, content=path_bytes)
    assert path.scene_path is not None  # load_path가 경로 파일 기준으로 푼다
    scene = load_scene(path.scene_path)
    policy_bytes = _read_input(config.collision_policy, _CONFIG_ERROR)
    policy = load_collision_policy(config.collision_policy, content=policy_bytes)
    meter = ResourceMeter()
    with Simulation(scene, collision_policy=policy) as sim:
        execution = sim.new_execution(path, config.mode, timetable_rule=config.timetable, physics=config.physics, on_tick=on_tick)
        recording = ReplayRecording(config, sim, execution, path_bytes=path_bytes, policy_bytes=policy_bytes, meter=meter)
        model_resources = (weakref.ref(sim._model), weakref.ref(sim._data), weakref.ref(sim._contact_data))
        try:
            recording._open()
            try:
                while execution.advance(_RSS_SAMPLE_EVERY) is ExecutionStatus.PAUSED:
                    meter.sample()
            except (Exception, KeyboardInterrupt) as exc:
                recording._fail(exc)
            stopped_by_numerics = execution.result().stop_reason is StopReason.NUMERICAL_ERROR
            recording._write_results(None if stopped_by_numerics else sim.joint_state().positions)
        except (Exception, KeyboardInterrupt) as exc:
            recording._fail(exc)
        finally:
            try:
                sim.close()
            finally:
                gc.collect()
                released = sim._thread is None and all(ref() is None for ref in model_resources)
                _log_quietly(recording.recorder, f"resources: simulation_released={released}")
                result = recording._close(released)
    if recording.interrupt is not None:
        raise recording.interrupt
    return result


class ReplayRecording:
    """실행 하나의 기록 절차. CLI와 서비스가 함께 쓴다(specs/003-windows-integration/research.md R11).

    ``path_bytes``와 ``policy_bytes``는 실행에 실제로 쓴 파일 내용이다. 파일이 그 뒤에 바뀌어도 기록은 실행과 맞는다.
    """

    def __init__(self, config: ReplayConfig, sim: Simulation, execution: PathExecution, *, path_bytes: bytes,
                 policy_bytes: bytes, meter: ResourceMeter | None = None) -> None:
        self.config = config
        self.execution = execution
        self.failure: BaseException | None = None  # 실행이나 기록을 끝내지 못한 마지막 이유
        self.interrupt: KeyboardInterrupt | None = None
        self._path_bytes = path_bytes
        self._meter = ResourceMeter() if meter is None else meter
        self._verdict: Verdict | None = None
        self._acceptance: Acceptance | None = None

        path, timetable = execution.path, execution.timetable
        provenance = path.provenance
        approval = provenance.approval
        self._row: dict[str, Any] = {
            **environment_info(),
            "config_sha256": hashlib.sha256(config._source_bytes).hexdigest(),
            "collision_policy_sha256": hashlib.sha256(policy_bytes).hexdigest(),
            "menagerie_commit": MENAGERIE_COMMIT,
            "mode": config.mode.value.lower(),
            "path_id": path.path_id,
            "path_sha256": hashlib.sha256(path_bytes).hexdigest(),
            "path_kind": provenance.kind.value,
            "path_basis": provenance.basis.value,
            "path_source_case": provenance.source_case,
            "path_approved_by": None if approval is None else approval.approved_by,
            "path_approved_on": None if approval is None else approval.approved_on,
            "benchmark_trace_ref": provenance.trace_ref,
        }
        _describe_model(sim, self._row)
        self._row.update(
            timetable_source=timetable.source.value, path_duration_s=timetable.duration_s,
            steps_requested=execution.progress()[1] if config.mode is ReplayMode.PHYSICS else 0,
            steps_completed=0, sim_time_end_s=sim.time(),
        )
        if (rule := timetable.rule) is not None:
            self._row.update(timetable_rule=rule.rule, max_joint_speed_rad_s=rule.max_joint_speed_rad_s,
                             min_segment_s=rule.min_segment_s)
        self.recorder = ReplayRecorder(config)
        self._row.update(run_id=self.recorder.run_id, started_at_utc=utc_now(), status="completed")

    @classmethod
    def begin(cls, config: ReplayConfig, sim: Simulation, execution: PathExecution, *, path_bytes: bytes,
              policy_bytes: bytes, meter: ResourceMeter | None = None) -> ReplayRecording:
        """기록 폴더와 입력 사본을 만든다. 실패는 ``RECORD_WRITE_FAILED``이고 열린 파일을 남기지 않는다."""
        recording = cls(config, sim, execution, path_bytes=path_bytes, policy_bytes=policy_bytes, meter=meter)
        try:
            recording._open()
        except BaseException:
            recording.recorder.close()
            raise
        return recording

    def finish(self, *, resources_released: bool) -> ReplayRunResult:
        """끝난 실행의 결과를 쓰고 마지막에 ``summary.csv``를 쓴다. 결과를 쓰지 못했으면 ``failure``에 이유가 남는다."""
        try:
            self._write_results(None)
        except (Exception, KeyboardInterrupt) as exc:
            self._fail(exc)
        return self._close(resources_released)

    def _open(self) -> None:
        config, recorder = self.config, self.recorder
        recorder.open_replay(config._source_bytes, self._path_bytes, self.execution.path, self.execution.timetable)
        recorder.log(f"run {recorder.run_id} started; config {config.source}; mode {self._row['mode']}; seed {config.seed}")
        if config.mode is ReplayMode.PHYSICS:
            recorder.log(f"physics settings: {config.physics}")

    def _write_results(self, positions: np.ndarray | None) -> None:
        """``positions``는 끝난 관절각이다. None이면 마지막으로 끝난 tick(없으면 시작 waypoint)의 값을 쓴다.

        서비스에서는 기록하는 동안 시뮬레이션이 이미 초기화됐을 수 있고, 수치 오류 뒤의 상태는 믿을 수 없다.
        """
        row, recorder = self._row, self.recorder
        result = self.execution.result()
        if result.status is ExecutionStatus.STOPPED and row["status"] == "completed":
            assert result.stop_reason is not None
            row.update(status="stopped", stop_reason=result.stop_reason.value,
                       error_code=result.error_code, error_message=result.stop_message)
        if isinstance(result, KinematicReplayResult):
            self._verdict = result.verdict
            _describe_kinematic(row, result)
        else:
            self._acceptance = result.acceptance
            _describe_physics(row, result)
        if positions is None:
            last = self.execution.observation()
            positions = self.execution.path.waypoints[0] if last is None else last.positions
        row.update({f"final_q{i}": value for i, value in enumerate(positions, start=1)})
        if isinstance(result, PhysicsExecutionResult):
            recorder.write_physics(result, timeseries=self.config.timeseries)
        elif self.config.samples:
            recorder.write_kinematic(result)
        recorder.log(f"run {row['status']}")

    def _fail(self, exc: BaseException) -> None:
        if self.interrupt is not None:
            _log_quietly(self.recorder, f"could not finish recording interrupted replay: {exc}")
            return
        interrupted = isinstance(exc, KeyboardInterrupt)
        self._row.pop("stop_reason", None)
        self._row.update(
            status="interrupted" if interrupted else "failed",
            error_code=exc.code.value if isinstance(exc, CoreError) else type(exc).__name__,
            error_message=str(exc) or ("interrupted" if interrupted else ""),
        )
        _log_quietly(self.recorder, "".join(traceback.format_exception(exc)).rstrip())
        self.failure = exc.with_traceback(None)  # traceback이 MuJoCo 모델을 붙잡지 않게 한다
        if isinstance(exc, KeyboardInterrupt):
            self.interrupt = exc

    def _close(self, resources_released: bool) -> ReplayRunResult:
        recorder, row = self.recorder, self._row
        files_closed = recorder.close()
        row.update(self._meter.finish(), ended_at_utc=utc_now(), resources_released=resources_released and files_closed)
        recorder.write_summary(row)
        return ReplayRunResult(recorder.run_id, recorder.run_dir, row["status"], row.get("error_code"), self._verdict,
                               self._acceptance)


def _read_input(path: Path, code: ErrorCode) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise CoreError(code, f"cannot read {path}: {exc}") from exc


def _describe_kinematic(row: dict[str, Any], result: KinematicReplayResult) -> None:
    first = result.first_invalid
    row.update(
        verdict=result.verdict.value, sample_count=len(result.samples), invalid_count=len(result.invalid_indices),
        first_invalid_index=None if first is None else first.index,
        first_invalid_path_time_s=None if first is None else first.path_time_s,
    )


def _describe_physics(row: dict[str, Any], result: PhysicsExecutionResult) -> None:
    row.update(
        steps_completed=result.steps_completed, sim_time_end_s=result.sim_time_end_s, acceptance=result.acceptance.value,
        acceptance_reasons=";".join(reason.value for reason in result.acceptance_reasons),
        final_error_max_rad=np.max(np.abs(result.final_error)), final_reach_tolerance_rad=result.final_reach_tolerance_rad,
        settle_s=result.settle_s, forbidden_contact_count=len(result.forbidden_contacts),
    )
    tracking = result.tracking_summary
    if tracking is not None:
        row.update(
            max_joint_error_rad=np.max(tracking.max_abs_joint_error),
            max_tcp_pos_err_m=tracking.max_tcp_position_error_m, max_tcp_rot_err_rad=tracking.max_tcp_rotation_error_rad,
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m motionlab_core.replay_run", description="Execute a MotionLab path and record the results.",
    )
    parser.add_argument("--config", required=True, help="replay YAML config")
    args = parser.parse_args(argv)

    try:
        result = execute_replay(load_replay_config(args.config))
    except CoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1 if exc.code is ErrorCode.RECORD_WRITE_FAILED else 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 1

    if result.status != "completed":
        detail = f" ({result.error_code})" if result.error_code else ""
        print(f"run {result.status}{detail}; records in {result.run_dir}", file=sys.stderr)
        return 1
    print(result.run_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
