"""T033: 실행 제어 동작표와 두 모드의 결과 결정성."""

from dataclasses import fields, is_dataclass
from pathlib import Path
from threading import Event

import numpy as np
import pytest

from motionlab_core import (
    Acceptance,
    CoreError,
    ErrorCode,
    ExecutionStatus,
    ReplayMode,
    Simulation,
    StopReason,
    Verdict,
    load_path,
    load_scene,
)

TIMEOUT = 5
PATH = Path(__file__).resolve().parents[1] / "fixtures" / "paths" / "physics_short_pan.yaml"


@pytest.fixture(params=list(ReplayMode))
def mode(request):
    return request.param


@pytest.fixture(scope="module")
def path():
    return load_path(PATH)


def assert_same_result(actual, expected):
    assert type(actual) is type(expected)
    if isinstance(expected, np.ndarray):
        np.testing.assert_array_equal(actual, expected)
    elif is_dataclass(expected):
        for field in fields(expected):
            assert_same_result(getattr(actual, field.name), getattr(expected, field.name))
    elif isinstance(expected, tuple):
        assert len(actual) == len(expected)
        for actual_item, expected_item in zip(actual, expected, strict=True):
            assert_same_result(actual_item, expected_item)
    else:
        assert actual == expected


def invalid_state(*calls):
    for call in calls:
        with pytest.raises(CoreError) as caught:
            call()
        assert caught.value.code is ErrorCode.INVALID_STATE


def test_ready_and_paused_transitions(path, mode):
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, mode)
        assert execution.wait(0) is ExecutionStatus.READY
        invalid_state(execution.resume, execution.result)
        execution.pause()
        assert execution.wait(0) is ExecutionStatus.PAUSED
        execution.pause()
        assert execution.progress()[0] == 0
        invalid_state(execution.start, execution.result)
        execution.resume()
        assert execution.wait(TIMEOUT) is ExecutionStatus.COMPLETED
        invalid_state(execution.start, execution.advance, execution.pause, execution.resume)
        execution.stop()
        assert execution.status is ExecutionStatus.COMPLETED


def test_background_pause_and_sync_advance_match_uninterrupted_execution(path, mode):
    with Simulation(load_scene(path.scene_path)) as sim:
        baseline = sim.new_execution(path, mode)
        total = baseline.progress()[1]
        assert baseline.advance(total) is ExecutionStatus.COMPLETED
        expected = baseline.result()

        sim.reset()
        execution = sim.new_execution(path, mode)
        assert execution.advance(1) is ExecutionStatus.PAUSED
        assert execution.advance(total) is ExecutionStatus.COMPLETED
        assert_same_result(execution.result(), expected)

        sim.reset()
        in_tick = Event()
        continue_tick = Event()

        def on_tick(tick):
            if tick == 1:
                in_tick.set()
                assert continue_tick.wait(TIMEOUT)
                execution.pause()

        execution = sim.new_execution(path, mode, on_tick=on_tick)
        execution.start()
        try:
            assert in_tick.wait(TIMEOUT)
            assert execution.wait(0) is ExecutionStatus.RUNNING
            invalid_state(execution.start, execution.advance, execution.resume, execution.result)
            assert_active_guards(sim, execution, path, mode)
        finally:
            continue_tick.set()
        assert execution.wait(TIMEOUT) is ExecutionStatus.PAUSED
        assert execution.progress() == (1, total)
        before = sim.snapshot()
        assert execution.wait(0) is ExecutionStatus.PAUSED
        assert_same_result(sim.snapshot(), before)
        assert execution.advance(1) is ExecutionStatus.PAUSED
        execution.resume()
        assert execution.wait(TIMEOUT) is ExecutionStatus.COMPLETED
        assert_same_result(execution.result(), expected)
        assert sim.new_execution(path, other_mode(mode)).mode is other_mode(mode)


@pytest.mark.parametrize(
    ("initial", "action"),
    [
        (ExecutionStatus.READY, "stop"),
        (ExecutionStatus.PAUSED, "stop"),
        (ExecutionStatus.RUNNING, "stop"),
        (ExecutionStatus.READY, "reset"),
        (ExecutionStatus.PAUSED, "reset"),
    ],
)
def test_stop_and_reset_preserve_partial_result(path, mode, initial, action):
    with Simulation(load_scene(path.scene_path)) as sim:
        before = sim.snapshot()
        sim.step(3)
        before_execution = sim.joint_state()
        def stop_at_first_tick(_tick):
            execution.stop()

        on_tick = stop_at_first_tick if initial is ExecutionStatus.RUNNING else None
        execution = sim.new_execution(path, mode, on_tick=on_tick)
        try:
            if initial is ExecutionStatus.PAUSED:
                assert execution.advance(1) is ExecutionStatus.PAUSED
            elif initial is ExecutionStatus.RUNNING:
                execution.start()
                assert execution.wait(TIMEOUT) is ExecutionStatus.STOPPED
            if action == "reset":
                sim.reset()
                assert_same_result(sim.snapshot(), before)
                assert sim.time() == 0.0
            else:
                execution.stop()

            result = execution.result()
            assert result.status is ExecutionStatus.STOPPED
            assert result.stop_reason is (StopReason.USER_STOP if action == "stop" else StopReason.RESET)
            assert len(result.samples) == (0 if initial is ExecutionStatus.READY else 1)
            if mode is ReplayMode.KINEMATIC:
                assert result.verdict is Verdict.INCOMPLETE
            else:
                assert result.acceptance is Acceptance.FAIL
                if initial is ExecutionStatus.READY:
                    assert result.sim_time_end_s == before_execution.sim_time
                    np.testing.assert_array_equal(result.final_error, before_execution.positions - path.waypoints[-1])
            invalid_state(execution.start, execution.advance, execution.pause, execution.resume)
            execution.stop()
            assert execution.result() is result
            sim.reset()
            assert execution.result() is result
        finally:
            execution.stop()


def other_mode(mode):
    return ReplayMode.PHYSICS if mode is ReplayMode.KINEMATIC else ReplayMode.KINEMATIC


def assert_active_guards(sim, execution, path, mode):
    assert sim.active_execution() is execution
    state = sim.joint_state()
    snapshot = sim.snapshot()
    scene = load_scene(path.scene_path)
    invalid_state(
        lambda: sim.new_execution(path, other_mode(mode)),
        lambda: sim.set_joint_state(state),
        lambda: sim.restore(snapshot),
        sim.step,
        sim.run,
        lambda: sim.switch_scene(scene),
    )


def test_active_execution_guards_and_mode_switch(path, mode):
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, mode)
        assert_active_guards(sim, execution, path, mode)
        assert execution.advance(1) is ExecutionStatus.PAUSED
        assert_active_guards(sim, execution, path, mode)
        execution.stop()
        assert sim.active_execution() is None
        assert sim.new_execution(path, other_mode(mode)).mode is other_mode(mode)
