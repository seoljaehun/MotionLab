"""T034: 실행 종료와 예외 뒤의 스레드 및 MuJoCo 자원 정리."""

import gc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, current_thread
import weakref

import pytest

from motionlab_core import (
    CoreError,
    ErrorCode,
    ExecutionStatus,
    ReplayMode,
    Simulation,
    SimulationStatus,
    StopReason,
    load_path,
    load_scene,
)

TIMEOUT = 5
PATH = Path(__file__).resolve().parents[1] / "fixtures" / "paths" / "physics_short_pan.yaml"


@pytest.mark.parametrize("mode", list(ReplayMode))
@pytest.mark.parametrize("action", ["close", "reset"])
def test_lifecycle_stops_background_execution_before_mutating_simulation(mode, action, monkeypatch):
    path = load_path(PATH)
    with Simulation(load_scene(path.scene_path)) as sim:
        in_tick = Event()
        release_tick = Event()
        stop_requested = Event()
        workers = []
        refs = [weakref.ref(sim._model), weakref.ref(sim._data), weakref.ref(sim._contact_data)]

        def on_tick(step):
            if step == 1:
                workers.append(current_thread())
                in_tick.set()
                assert release_tick.wait(TIMEOUT)

        execution = sim.new_execution(path, mode, on_tick=on_tick)
        wait_for = execution._condition.wait_for

        def observe_wait(predicate, timeout=None):
            if execution._stop_requested is not None:
                stop_requested.set()
            return wait_for(predicate, timeout)

        monkeypatch.setattr(execution._condition, "wait_for", observe_wait)
        with ThreadPoolExecutor(max_workers=1) as pool:
            execution.start()
            try:
                assert in_tick.wait(TIMEOUT)
                future = pool.submit(getattr(sim, action))
                assert stop_requested.wait(TIMEOUT)
                assert sim.status is SimulationStatus.PAUSED
                assert workers[0].is_alive()
            finally:
                release_tick.set()
            future.result(TIMEOUT)

        assert not workers[0].is_alive()
        assert execution.status is ExecutionStatus.STOPPED
        expected = StopReason.CLOSED if action == "close" else StopReason.RESET
        assert execution.result().stop_reason is expected
        assert execution.result().samples
        if action == "reset":
            assert sim.time() == 0.0
        else:
            assert sim.status is SimulationStatus.CLOSED
            gc.collect()
            assert all(ref() is None for ref in refs)


@pytest.mark.parametrize("mode", list(ReplayMode))
@pytest.mark.parametrize("error_type", [CoreError, RuntimeError, KeyboardInterrupt])
def test_tick_exception_finishes_worker_and_releases_simulation(mode, error_type):
    path = load_path(PATH)
    with Simulation(load_scene(path.scene_path)) as sim:
        workers = []
        code = ErrorCode.INVALID_INPUT if error_type is CoreError else None

        def fail(_tick):
            workers.append(current_thread())
            if code is not None:
                raise CoreError(code, "injected")
            raise error_type("injected")

        execution = sim.new_execution(path, mode, on_tick=fail)
        execution.start()
        assert execution.wait(TIMEOUT) is ExecutionStatus.STOPPED
        assert not workers[0].is_alive()
        result = execution.result()
        assert result.stop_reason is StopReason.ERROR
        assert "injected" in result.stop_message
        assert result.error_code is code
        assert sim.active_execution() is None
        with pytest.raises(error_type, match="injected"):
            sim.new_execution(path, mode, on_tick=fail).advance()
        assert sim.active_execution() is None
