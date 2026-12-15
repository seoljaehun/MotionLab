"""T038: 1배속 진행과 같은 tick의 관찰 값 (specs/003-windows-integration/contracts/service.md §Core API 추가, research R6)."""

import math
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import CoreError, ErrorCode, ExecutionStatus, PhysicsSettings, ReplayMode, Simulation, load_path, load_scene
from tests.integration.test_replay_control import assert_same_result

PATH = Path(__file__).resolve().parents[1] / "fixtures" / "paths" / "physics_short_pan.yaml"
DURATION_S = 0.403  # fixture times
PHYSICS = PhysicsSettings(settle_s=0.1, final_reach_tolerance_rad=0.1, record_every_steps=1)
TIMEOUT = 10


@pytest.fixture(params=list(ReplayMode))
def mode(request):
    return request.param


@pytest.fixture(scope="module")
def path():
    return load_path(PATH)


@pytest.fixture
def sim(path):
    with Simulation(load_scene(path.scene_path)) as sim:
        yield sim


def new(sim, path, mode, factor=None, **options):
    sim.reset()
    return sim.new_execution(path, mode, physics=PHYSICS, realtime_factor=factor, **options)


def run(execution):
    started = time.monotonic()
    execution.start()
    assert execution.wait(TIMEOUT) is ExecutionStatus.COMPLETED
    return time.monotonic() - started


def target_s(sim, mode):
    """Simulated time of the whole execution, from the fixture and the settings."""
    if mode is ReplayMode.KINEMATIC:
        return DURATION_S
    return math.ceil((DURATION_S + PHYSICS.settle_s) / sim.timestep) * sim.timestep


def test_result_does_not_depend_on_the_factor(sim, path, mode):
    reference = new(sim, path, mode)
    run(reference)
    for factor in (0.8, 1.0, 50, 1e9):
        execution = new(sim, path, mode, factor)
        run(execution)
        assert_same_result(execution.result(), reference.result())


@pytest.mark.parametrize("factor", [0.5, 1.0])
def test_duration_follows_the_factor(sim, path, mode, factor, tolerances):
    elapsed = run(new(sim, path, mode, factor))
    assert elapsed == pytest.approx(target_s(sim, mode) / factor, rel=tolerances.windows_realtime_ratio_tolerance)


@pytest.mark.parametrize("action", ["pause", "stop", "reset"])
def test_control_is_handled_while_waiting(sim, path, mode, action):
    execution = new(sim, path, mode, 0.001)  # one step takes 2 s
    execution.start()
    time.sleep(0.1)
    started = time.monotonic()
    (sim.reset if action == "reset" else getattr(execution, action))()
    assert time.monotonic() - started < 0.5
    assert execution.status is (ExecutionStatus.PAUSED if action == "pause" else ExecutionStatus.STOPPED)
    execution.stop()


def test_paused_time_is_not_caught_up(sim, path, mode, tolerances):
    execution = new(sim, path, mode, 1.0)
    started = time.monotonic()
    execution.start()
    time.sleep(0.15)
    execution.pause()
    ticks = execution.progress()[0]
    running = time.monotonic() - started
    time.sleep(0.5)
    assert execution.progress()[0] == ticks
    resumed = time.monotonic()
    execution.resume()
    assert execution.wait(TIMEOUT) is ExecutionStatus.COMPLETED
    running += time.monotonic() - resumed
    assert running == pytest.approx(target_s(sim, mode), rel=tolerances.windows_realtime_ratio_tolerance)


@pytest.mark.parametrize("factor", [0, -1.0, math.nan, math.inf, True, "1"])
def test_invalid_factor_is_rejected(sim, path, mode, factor):
    with pytest.raises(CoreError) as caught:
        new(sim, path, mode, factor)
    assert caught.value.code is ErrorCode.INVALID_INPUT and caught.value.field == "realtime_factor"
    assert sim.active_execution() is None


def test_observation_equals_the_recorded_sample(sim, path, mode):
    execution = new(sim, path, mode)
    assert execution.observation() is None
    total = execution.progress()[1]
    observed = []
    for _ in range(total):
        execution.advance()
        observed.append(execution.observation())
    samples = execution.result().samples
    assert len(samples) == total
    for tick, (value, sample) in enumerate(zip(observed, samples, strict=True), start=1):
        assert (value.tick, value.total_ticks) == (tick, total)
        if mode is ReplayMode.KINEMATIC:
            assert value.path_time_s == sample.path_time_s and value.sim_time_s == 0.0
            np.testing.assert_array_equal(value.positions, sample.joint_positions)
            np.testing.assert_array_equal(value.velocities, np.zeros(6))
            assert value.check == sample.check
            assert value.ref_positions is value.joint_error is value.ref_tcp is None
            assert value.tcp_position_error_m is value.tcp_rotation_error_rad is None
        else:
            assert value.path_time_s == min(tick * sim.timestep, DURATION_S)
            assert value.check is None
            for name in ("sim_time_s", "positions", "velocities", "ref_positions", "joint_error", "ref_tcp",
                         "tcp_position_error_m", "tcp_rotation_error_rad"):
                assert_same_result(getattr(value, name), getattr(sample, name))


def test_observation_is_one_tick_while_running(sim, path, mode):
    """Values read by another thread all belong to one recorded sample."""
    execution = new(sim, path, mode, 2.0)
    seen = []
    execution.start()
    while execution.status is ExecutionStatus.RUNNING:
        if (value := execution.observation()) is not None:
            seen.append(value)
        time.sleep(0.001)
    samples = execution.result().samples
    assert len({value.tick for value in seen}) > 3
    for value in seen:
        sample = samples[value.tick - 1]
        positions = sample.joint_positions if mode is ReplayMode.KINEMATIC else sample.positions
        np.testing.assert_array_equal(value.positions, positions)


def test_paced_execution_leaves_no_thread(sim, path, mode):
    before = threading.active_count()
    execution = new(sim, path, mode, 1.0)
    execution.start()
    execution.stop()
    assert threading.active_count() == before
