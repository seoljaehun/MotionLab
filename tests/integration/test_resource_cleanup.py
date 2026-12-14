"""T058: 소유 자원 정리 (spec SC-009, contracts/core-api.md ``close``, data-model §SimulationStatus).

SC-009 대상 자원과 확인 방법
- 연속 실행 스레드: ``motionlab-sim-run`` 이름의 살아 있는 스레드가 없다.
- 시뮬레이션 데이터: ``Simulation``이 소유한 MuJoCo ``MjModel``·``MjData``에 대한 약한 참조가 ``gc.collect()`` 뒤
  죽어 있다. ``Simulation`` 객체가 아직 살아 있어도 ``close()``가 참조를 놓아야 한다.
- 실행 기록 파일: 이 프로세스가 연 파일(``psutil.Process().open_files()``) 중 기록 폴더 아래 경로가 없다.

정상·실패(예외)·중단(``KeyboardInterrupt``) 세 경로를 모두 본다.

시험이 정하는 ``close()`` 뒤 동작(사용자 결정, progress.md 2026-12-14 Phase 9):
- ``status``는 ``CLOSED``다. ``close()``는 여러 번 불러도 된다.
- 그 밖의 메서드·진단 속성은 ``CoreError(INVALID_STATE)``를 올린다.
"""

from __future__ import annotations

import csv
import gc
import threading
import time as wallclock
import weakref
from pathlib import Path

import numpy as np
import psutil
import pytest

from motionlab_core import CoreError, Simulation, SimulationStatus, load_scene
from motionlab_core.config import load_run_config
from motionlab_core.contracts import ActuatorTargets, ExternalForce, JointState
from motionlab_core.errors import ErrorCode
from motionlab_core.recording import RunRecorder, execute_run

RUN_THREAD = "motionlab-sim-run"  # Simulation.run이 만드는 스레드 이름
RUN_WAIT_TIMEOUT_S = 5.0
STEPS = 20
# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])


class Injected(RuntimeError):
    pass


def _run_thread_alive() -> bool:
    return any(t.name == RUN_THREAD and t.is_alive() for t in threading.enumerate())


def _wait_until_advanced(sim: Simulation) -> None:
    deadline = wallclock.monotonic() + RUN_WAIT_TIMEOUT_S
    while sim.time() == 0.0:
        assert wallclock.monotonic() < deadline, "simulation did not advance while RUNNING"
        wallclock.sleep(0.001)


def _engine_refs(sim: Simulation) -> list[weakref.ref]:
    """Simulation이 소유한 MuJoCo 모델·데이터의 약한 참조."""
    return [weakref.ref(sim._model), weakref.ref(sim._data), weakref.ref(sim._contact_data)]  # noqa: SLF001


def _assert_released(sim: Simulation, refs: list[weakref.ref]) -> None:
    assert sim.status is SimulationStatus.CLOSED
    assert not _run_thread_alive()
    gc.collect()
    assert all(r() is None for r in refs), "MuJoCo model/data still referenced after close()"


def _open_files_under(folder: Path) -> list[str]:
    root = folder.resolve()
    return [f.path for f in psutil.Process().open_files() if Path(f.path).resolve().is_relative_to(root)]


@pytest.fixture
def scene_def(default_scene_path):
    return load_scene(default_scene_path)


# ---------------------------------------------------------------------------
# Simulation: 정상·실패·중단
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("running", [False, True], ids=["paused", "running"])
def test_close_releases_thread_and_engine_data(scene_def, running):
    sim = Simulation(scene_def)
    if running:
        sim.run()
        _wait_until_advanced(sim)
    refs = _engine_refs(sim)
    sim.close()
    _assert_released(sim, refs)


def test_context_exit_releases(scene_def):
    with Simulation(scene_def) as sim:
        sim.run()
        _wait_until_advanced(sim)
        refs = _engine_refs(sim)
    _assert_released(sim, refs)


@pytest.mark.parametrize("exc_type", [Injected, KeyboardInterrupt], ids=["failure", "interrupt"])
def test_context_exit_on_exception_releases(scene_def, exc_type):
    holder: dict[str, object] = {}
    with pytest.raises(exc_type):
        with Simulation(scene_def) as sim:
            holder["sim"] = sim
            sim.run()
            _wait_until_advanced(sim)
            holder["refs"] = _engine_refs(sim)
            raise exc_type("injected")
    _assert_released(holder["sim"], holder["refs"])  # type: ignore[arg-type]


def test_close_is_idempotent(scene_def):
    sim = Simulation(scene_def)
    sim.close()
    sim.close()
    with sim:
        pass
    assert sim.status is SimulationStatus.CLOSED


# ---------------------------------------------------------------------------
# Simulation: close() 뒤 호출
# ---------------------------------------------------------------------------

_AFTER_CLOSE = {
    "step": lambda s: s.step(1),
    "run": lambda s: s.run(),
    "pause": lambda s: s.pause(),
    "reset": lambda s: s.reset(),
    "time": lambda s: s.time(),
    "joint_state": lambda s: s.joint_state(),
    "set_joint_state": lambda s: s.set_joint_state(JointState(model_id="m", scene_id="s", positions=HOME)),
    "set_actuator_targets": lambda s: s.set_actuator_targets(ActuatorTargets(HOME)),
    "actuator_targets": lambda s: s.actuator_targets(),
    "apply_external_force": lambda s: s.apply_external_force(ExternalForce("wrist_3_link", np.zeros(6))),
    "clear_external_forces": lambda s: s.clear_external_forces(),
    "contacts": lambda s: s.contacts(),
    "snapshot": lambda s: s.snapshot(),
    "scene": lambda s: s.scene,
    "timestep": lambda s: s.timestep,
    "kinematics": lambda s: s.kinematics,
    "dynamics": lambda s: s.dynamics,
    "collision": lambda s: s.collision,
}


@pytest.fixture(scope="module")
def closed_sim(default_scene_path):
    sim = Simulation(load_scene(default_scene_path))
    sim.close()
    return sim


@pytest.mark.parametrize("call", list(_AFTER_CLOSE))
def test_calls_after_close_raise_invalid_state(closed_sim, call):
    with pytest.raises(CoreError) as exc:
        _AFTER_CLOSE[call](closed_sim)
    assert exc.value.code is ErrorCode.INVALID_STATE


def test_switch_scene_and_restore_after_close_raise_invalid_state(scene_def):
    with Simulation(scene_def) as live:
        snap = live.snapshot()
    sim = Simulation(scene_def)
    sim.close()
    for call in (lambda: sim.switch_scene(scene_def), lambda: sim.restore(snap)):
        with pytest.raises(CoreError) as exc:
            call()
        assert exc.value.code is ErrorCode.INVALID_STATE


# ---------------------------------------------------------------------------
# 실행 기록: 정상·실패·중단
# ---------------------------------------------------------------------------


@pytest.fixture
def run_config(tmp_path, repo_root):
    path = tmp_path / "run.yaml"
    path.write_text(
        f"scene: {repo_root / 'configs' / 'scenes' / 'default.yaml'}\n"
        f"collision_policy: {repo_root / 'configs' / 'collision' / 'default.yaml'}\n"
        f"output_dir: {tmp_path / 'records'}\n"
        f"steps: {STEPS}\n"
        "timeseries: true\n",
        encoding="utf-8",
    )
    return load_run_config(path)


def _only_run_dir(output_dir: Path) -> Path:
    dirs = [p for p in output_dir.iterdir() if p.is_dir()]
    assert len(dirs) == 1, dirs
    return dirs[0]


def _assert_run_released(run_dir: Path) -> None:
    assert _open_files_under(run_dir) == []
    assert not _run_thread_alive()
    with (run_dir / "summary.csv").open(newline="", encoding="utf-8") as f:
        (row,) = list(csv.DictReader(f))
    assert row["resources_released"] == "true"


def test_execute_run_completed_releases(run_config):
    result = execute_run(run_config)
    assert result.status == "completed"
    _assert_run_released(result.run_dir)


def test_execute_run_failure_releases(run_config):
    def fail(k: int) -> None:
        if k == STEPS // 2:
            raise Injected("injected failure")

    result = execute_run(run_config, on_step=fail)
    assert result.status == "failed"
    _assert_run_released(result.run_dir)


def test_execute_run_interrupt_releases(run_config):
    def interrupt(k: int) -> None:
        if k == STEPS // 2:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        execute_run(run_config, on_step=interrupt)
    _assert_run_released(_only_run_dir(run_config.output_dir))


@pytest.mark.parametrize("exc_type", [None, Injected, KeyboardInterrupt], ids=["normal", "failure", "interrupt"])
def test_recorder_close_leaves_no_open_handles(run_config, exc_type):
    recorder = RunRecorder(run_config)
    try:
        recorder.open()
        recorder.log("opened")
        assert _open_files_under(recorder.run_dir), "recorder should hold run.log and timeseries.csv while open"
        if exc_type is not None:
            raise exc_type("injected")
    except (Injected, KeyboardInterrupt):
        pass
    finally:
        assert recorder.close() is True
    assert _open_files_under(recorder.run_dir) == []


def test_execute_run_interrupt_inside_step_releases(run_config, monkeypatch):
    """Ctrl+C가 Simulation.step 안(mj_step)에서 나도 traceback이 Simulation을 붙잡지 않는다(code review)."""
    import motionlab_core.simulation as simulation_module

    real_step = simulation_module.mujoco.mj_step
    calls = {"n": 0}

    def interrupting_step(model, data):
        calls["n"] += 1
        if calls["n"] == STEPS // 2:
            raise KeyboardInterrupt
        real_step(model, data)

    monkeypatch.setattr(simulation_module.mujoco, "mj_step", interrupting_step)
    with pytest.raises(KeyboardInterrupt):
        execute_run(run_config)
    _assert_run_released(_only_run_dir(run_config.output_dir))
