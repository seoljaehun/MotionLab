"""T050: 실행 기록 (spec US6, FR-026–FR-029, SC-009, contracts/run-config-and-records.md, research R12).

시험이 정하는 실행 API(`motionlab_core.recording`)
- `execute_run(config, *, on_step=None) -> RunResult`: `RunResult.status`·`run_dir`·`run_id`·`error_code`.
  `on_step(k)`는 k번째 step(1부터) 직후에 불린다. 여기서 던진 예외로 실패·중단을 주입한다.
- 실패(`Exception`)는 기록한 뒤 `status = failed`인 결과를 돌려준다. `KeyboardInterrupt`는 기록한 뒤 다시 올린다.
- 기록 폴더를 만들지 못하면 `CoreError(RECORD_WRITE_FAILED)`를 올린다(성공으로 보고하지 않음).
- 시계열 행: step 0(초기 상태)과 `timeseries_every`의 배수 step. 목표(`ref_q`)는 실행 동안 유지하는 목표 관절각.

기대값 출처: 열 이름은 contracts/run-config-and-records.md §summary.csv 열·§timeseries.csv 열. 재현성은
configs/validation/tolerances.yaml `determinism: exact`.
"""

from __future__ import annotations

import csv
import threading
from pathlib import Path

import pytest

from motionlab_core.config import load_run_config
from motionlab_core.contracts import MENAGERIE_COMMIT
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.recording import SUMMARY_COLUMNS, TIMESERIES_COLUMNS, execute_run

# 출처: contracts/run-config-and-records.md §summary.csv 열 (순서도 이 표를 따른다)
EXPECTED_SUMMARY = [
    "run_id", "status", "error_code", "error_message", "started_at_utc", "ended_at_utc",
    "python_version", "platform", "mujoco_version", "numpy_version", "scipy_version", "pyyaml_version", "psutil_version",
    "git_commit", "git_dirty",
    "model_id", "menagerie_commit", "scene_id", "config_sha256", "collision_policy_sha256",
    "timestep_s", "gravity_z", "integrator", "solver",
    "steps_requested", "steps_completed", "sim_time_end_s",
    "wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib",
    *[f"final_q{i}" for i in range(1, 7)],
    "resources_released",
]  # fmt: skip
# 출처: contracts/run-config-and-records.md §timeseries.csv 열
EXPECTED_TIMESERIES = [
    "step", "sim_time_s",
    *[f"ref_q{i}" for i in range(1, 7)], *[f"q{i}" for i in range(1, 7)], *[f"qd{i}" for i in range(1, 7)],
]  # fmt: skip
# 출처: ur5e.xml keyframe home. 목표는 Home에서 shoulder_pan +0.2 rad (tolerances.yaml actuator_response와 같은 입력)
HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
TARGETS = [-1.3708, *HOME[1:]]
STEPS = 50
RUN_THREAD = "motionlab-sim-run"  # Simulation.run이 만드는 스레드 이름


class Injected(RuntimeError):
    pass


def _config(tmp_path: Path, repo_root: Path, **extra) -> Path:
    values = {
        "scene": repo_root / "configs" / "scenes" / "default.yaml",
        "collision_policy": repo_root / "configs" / "collision" / "default.yaml",
        "output_dir": tmp_path / "records",
        "steps": STEPS,
        "actuator_targets": TARGETS,
    }
    values.update(extra)
    values = {k: v for k, v in values.items() if v is not None}  # None이면 키를 생략(기본값 사용)
    path = tmp_path / f"run_{len(list(tmp_path.glob('run_*.yaml')))}.yaml"
    path.write_text("".join(f"{k}: {_yaml(v)}\n" for k, v in values.items()), encoding="utf-8")
    return path


def _yaml(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(repr(float(v)) for v in value) + "]"
    return str(value)


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def _summary(run_dir: Path) -> dict[str, str]:
    header, rows = _read_csv(run_dir / "summary.csv")
    assert header == EXPECTED_SUMMARY
    assert len(rows) == 1
    return rows[0]


def _only_run_dir(output_dir: Path) -> Path:
    dirs = [p for p in output_dir.iterdir() if p.is_dir()]
    assert len(dirs) == 1, dirs
    return dirs[0]


def _no_run_thread() -> bool:
    return not any(t.name == RUN_THREAD and t.is_alive() for t in threading.enumerate())


@pytest.fixture
def run_config(tmp_path, repo_root):
    return lambda **extra: load_run_config(_config(tmp_path, repo_root, **extra))


# ---------------------------------------------------------------------------
# 정상 실행
# ---------------------------------------------------------------------------


def test_column_constants_match_contract():
    assert list(SUMMARY_COLUMNS) == EXPECTED_SUMMARY
    assert list(TIMESERIES_COLUMNS) == EXPECTED_TIMESERIES


def test_completed_run_records(run_config, tmp_path):
    cfg = run_config()
    result = execute_run(cfg)
    assert result.status == "completed" and result.error_code is None
    assert result.run_dir.parent == cfg.output_dir and result.run_dir.name == result.run_id

    files = {p.name for p in result.run_dir.iterdir()}
    assert files == {"run.log", "config.yaml", "summary.csv"}  # 시계열 끔(기본값)
    assert (result.run_dir / "config.yaml").read_bytes() == cfg.source.read_bytes()
    assert (result.run_dir / "run.log").read_text(encoding="utf-8").strip()

    row = _summary(result.run_dir)
    assert row["run_id"] == result.run_id
    assert row["status"] == "completed"
    assert row["error_code"] == "" and row["error_message"] == ""
    assert row["menagerie_commit"] == MENAGERIE_COMMIT
    assert row["model_id"].startswith("menagerie/universal_robots_ur5e@")
    assert row["scene_id"] and len(row["config_sha256"]) == 64 and len(row["collision_policy_sha256"]) == 64
    assert row["git_dirty"] in {"true", "false", "unknown"}
    assert int(row["steps_requested"]) == STEPS and int(row["steps_completed"]) == STEPS
    # MuJoCo는 step마다 time += timestep을 더한다
    t = 0.0
    for _ in range(STEPS):
        t += float(row["timestep_s"])
    assert float(row["sim_time_end_s"]) == t
    assert float(row["gravity_z"]) == -9.81
    for col in ("wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib"):
        assert float(row[col]) >= 0.0, col
    assert float(row["rss_peak_mib"]) >= float(row["rss_end_mib"]) > 0.0
    assert row["started_at_utc"] <= row["ended_at_utc"]
    assert row["resources_released"] == "true"
    assert _no_run_thread()


def test_default_targets_hold_initial_state(run_config):
    """목표를 생략하면 장면 초기 관절 상태(기본 장면은 Home)를 유지한다."""
    explicit = _summary(execute_run(run_config(actuator_targets=HOME)).run_dir)
    implicit = _summary(execute_run(run_config(actuator_targets=None)).run_dir)
    cols = [f"final_q{i}" for i in range(1, 7)]
    assert [implicit[c] for c in cols] == [explicit[c] for c in cols]


def test_timeseries(run_config):
    every = 7
    result = execute_run(run_config(timeseries=True, timeseries_every=every))
    assert (result.run_dir / "timeseries.csv").is_file()
    header, rows = _read_csv(result.run_dir / "timeseries.csv")
    assert header == EXPECTED_TIMESERIES
    assert [int(r["step"]) for r in rows] == list(range(0, STEPS + 1, every))
    assert float(rows[0]["sim_time_s"]) == 0.0
    assert [float(rows[0][f"q{i}"]) for i in range(1, 7)] == HOME
    for r in rows:
        assert [float(r[f"ref_q{i}"]) for i in range(1, 7)] == TARGETS
    # 시계열은 시간 순서이고, 목표 쪽으로 shoulder_pan이 움직인다
    times = [float(r["sim_time_s"]) for r in rows]
    assert times == sorted(times)
    assert float(rows[-1]["q1"]) > HOME[0]


def test_timeseries_every_one_records_each_step(run_config):
    result = execute_run(run_config(timeseries=True))
    _, rows = _read_csv(result.run_dir / "timeseries.csv")
    assert [int(r["step"]) for r in rows] == list(range(STEPS + 1))
    summary = _summary(result.run_dir)
    assert [rows[-1][f"q{i}"] for i in range(1, 7)] == [summary[f"final_q{i}"] for i in range(1, 7)]


def test_timeseries_off_writes_no_file(run_config):
    result = execute_run(run_config(timeseries=False))
    assert not (result.run_dir / "timeseries.csv").exists()


def test_same_config_is_reproducible(run_config):
    cfg = run_config()
    first = _summary(execute_run(cfg).run_dir)
    second = _summary(execute_run(cfg).run_dir)
    assert first["run_id"] != second["run_id"]
    cols = [f"final_q{i}" for i in range(1, 7)] + ["sim_time_end_s"]
    assert [first[c] for c in cols] == [second[c] for c in cols]  # tolerances.yaml determinism: exact
    assert float(first["final_q1"]) != HOME[0]  # 실제로 움직였다


# ---------------------------------------------------------------------------
# 기록 실패
# ---------------------------------------------------------------------------


def test_unwritable_output_dir(run_config, tmp_path):
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("file, not a folder\n", encoding="utf-8")
    with pytest.raises(CoreError) as ei:
        execute_run(run_config(output_dir=blocker))
    assert ei.value.code is ErrorCode.RECORD_WRITE_FAILED
    assert blocker.is_file()
    assert _no_run_thread()


# ---------------------------------------------------------------------------
# 실패·중단: 요약을 남기고 자원을 정리한다 (SC-009)
# ---------------------------------------------------------------------------

FAIL_AT = 5


def _raise_at(exc: BaseException):
    def on_step(k: int) -> None:
        if k == FAIL_AT:
            raise exc

    return on_step


@pytest.mark.parametrize("timeseries", [False, True])
def test_injected_exception_is_recorded_as_failed(run_config, timeseries):
    cfg = run_config(timeseries=timeseries)
    result = execute_run(cfg, on_step=_raise_at(Injected("boom")))
    assert result.status == "failed"
    assert result.error_code == "Injected"
    row = _summary(result.run_dir)
    assert row["status"] == "failed"
    assert row["error_code"] == "Injected" and "boom" in row["error_message"]
    assert int(row["steps_completed"]) == FAIL_AT
    assert row["resources_released"] == "true"
    assert "boom" in (result.run_dir / "run.log").read_text(encoding="utf-8")
    assert (result.run_dir / "timeseries.csv").exists() is timeseries
    assert _no_run_thread()


def test_core_error_code_is_recorded(run_config):
    err = CoreError(ErrorCode.INVALID_STATE, "injected core error")
    result = execute_run(run_config(), on_step=_raise_at(err))
    row = _summary(result.run_dir)
    assert (result.status, row["error_code"]) == ("failed", "INVALID_STATE")


@pytest.mark.parametrize("timeseries", [False, True])
def test_keyboard_interrupt_is_recorded_as_interrupted(run_config, timeseries):
    cfg = run_config(timeseries=timeseries)
    with pytest.raises(KeyboardInterrupt):
        execute_run(cfg, on_step=_raise_at(KeyboardInterrupt()))
    row = _summary(_only_run_dir(cfg.output_dir))
    assert row["status"] == "interrupted"
    assert row["error_code"] == "KeyboardInterrupt"
    assert int(row["steps_completed"]) == FAIL_AT
    assert row["resources_released"] == "true"
    assert _no_run_thread()


def test_configured_collision_policy_is_used(run_config, tmp_path, repo_root, monkeypatch):
    """설정의 collision_policy가 실제 Simulation 판정에 쓰인다(summary의 해시와 같은 정책, code review)."""
    import motionlab_core.recording as recording

    custom = tmp_path / "policy.yaml"
    custom.write_text(
        (repo_root / "configs" / "collision" / "default.yaml").read_text(encoding="utf-8").replace(
            "margin_m: 0.002", "margin_m: 0.01"
        ),
        encoding="utf-8",
    )
    seen = []

    class Recording(recording.Simulation):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            seen.append(self.collision.policy.margin_m)

    monkeypatch.setattr(recording, "Simulation", Recording)
    result = execute_run(run_config(collision_policy=custom))
    assert result.status == "completed"
    assert seen == [0.01]
