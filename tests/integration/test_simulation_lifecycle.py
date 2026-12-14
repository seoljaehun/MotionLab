"""T017: Simulation 수명주기와 상태 API (spec US1, data-model §시뮬레이션 상태, research R7).

시간 비교: MuJoCo는 step마다 `time += timestep`을 더하므로 `N × timestep`은 같은 방식으로 누적한 값과
정확히 비교한다(곱셈 값과는 마지막 자리에서 다를 수 있음). 재현은 tolerances.yaml `determinism: exact`.

구동 입력·외력 설정 API는 US5(T045·T047)에서 생긴다. reset이 이 둘을 초기화하는지는 그 전까지
내부 MjData(`Simulation._data`)를 직접 바꿔 확인한다.
"""

from __future__ import annotations

import threading
import time as wallclock

import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, SimulationStatus, load_scene
from motionlab_core.contracts import BASE_PROXY, JointState, SceneDefinition
from motionlab_core.errors import ErrorCode

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
CUSTOM_INITIAL = np.array([0.1, -1.2, 1.0, -1.4, -1.5708, 0.3])
RUN_WAIT_TIMEOUT_S = 5.0


@pytest.fixture
def sim(default_scene_path):
    s = Simulation(load_scene(default_scene_path))
    yield s
    s.close()


def _accumulated_time(timestep: float, n: int, start: float = 0.0) -> float:
    t = start
    for _ in range(n):
        t += timestep
    return t


def _wait_until_advanced(sim: Simulation) -> None:
    deadline = wallclock.monotonic() + RUN_WAIT_TIMEOUT_S
    while sim.time() == 0.0:
        assert wallclock.monotonic() < deadline, "simulation did not advance while RUNNING"
        wallclock.sleep(0.001)


def _assert_state_equal(a, b) -> None:
    np.testing.assert_array_equal(a.positions, b.positions)
    np.testing.assert_array_equal(a.velocities, b.velocities)
    assert a.sim_time == b.sim_time


# --- 초기 상태 ---------------------------------------------------------------


def test_initial_state_is_home_paused_at_time_zero(sim):
    assert sim.status is SimulationStatus.PAUSED
    assert sim.time() == 0.0
    js = sim.joint_state()
    np.testing.assert_array_equal(js.positions, HOME)
    np.testing.assert_array_equal(js.velocities, np.zeros(6))
    assert js.sim_time == 0.0
    assert js.model_id == sim.scene.model_id
    assert js.scene_id == sim.scene.scene_id


def test_initial_state_uses_scene_initial_joint_positions():
    definition = SceneDefinition(name="custom", base_proxy=BASE_PROXY.name, initial_joint_positions=CUSTOM_INITIAL)
    with Simulation(definition) as s:
        assert s.status is SimulationStatus.PAUSED
        assert s.time() == 0.0
        np.testing.assert_array_equal(s.joint_state().positions, CUSTOM_INITIAL)
        np.testing.assert_array_equal(s.scene.initial_joint_positions, CUSTOM_INITIAL)


def test_timestep_is_original_model_value(sim):
    assert sim.timestep == 0.002  # 출처: MuJoCo 기본값(ur5e.xml·scene.xml에 timestep 지정 없음)


# --- step ---------------------------------------------------------------------


@pytest.mark.parametrize("n", [1, 10, 500])
def test_step_n_advances_n_timesteps(sim, n):
    sim.step(n)
    assert sim.time() == _accumulated_time(sim.timestep, n)
    assert sim.joint_state().sim_time == sim.time()


def test_step_default_is_one(sim):
    sim.step()
    assert sim.time() == sim.timestep


@pytest.mark.parametrize("n", [0, -1])
def test_step_rejects_non_positive_n(sim, n):
    with pytest.raises(CoreError) as exc:
        sim.step(n)
    assert exc.value.code is ErrorCode.INVALID_INPUT
    assert sim.time() == 0.0


# --- run / pause ---------------------------------------------------------------


def test_run_then_pause_freezes_time_and_state(sim):
    sim.run()
    try:
        assert sim.status is SimulationStatus.RUNNING
        _wait_until_advanced(sim)
    finally:
        sim.pause()
    assert sim.status is SimulationStatus.PAUSED
    t1, js1 = sim.time(), sim.joint_state()
    wallclock.sleep(0.05)
    t2, js2 = sim.time(), sim.joint_state()
    assert t1 > 0.0
    assert t1 == t2
    _assert_state_equal(js1, js2)


def test_run_with_realtime_factor_advances(sim):
    sim.run(realtime_factor=1.0)
    try:
        _wait_until_advanced(sim)
    finally:
        sim.pause()
    assert sim.time() > 0.0


def test_pause_when_paused_is_noop(sim):
    sim.step(3)
    before = sim.joint_state()
    sim.pause()
    assert sim.status is SimulationStatus.PAUSED
    _assert_state_equal(before, sim.joint_state())


def test_paused_time_is_multiple_of_timestep_after_run(sim):
    """연속 실행도 step 단위로 진행하므로 멈춘 시간은 timestep 누적값 중 하나다."""
    sim.run()
    try:
        _wait_until_advanced(sim)
    finally:
        sim.pause()
    n = round(sim.time() / sim.timestep)
    assert sim.time() == _accumulated_time(sim.timestep, n)


# --- RUNNING 중 금지 동작 ------------------------------------------------------


def _forbidden_while_running(sim):
    snap = sim.snapshot()
    state = JointState(model_id=sim.scene.model_id, scene_id=sim.scene.scene_id, positions=HOME)
    return {
        "step": lambda: sim.step(1),
        "run": lambda: sim.run(),
        "reset": sim.reset,
        "set_joint_state": lambda: sim.set_joint_state(state),
        "restore": lambda: sim.restore(snap),
    }


@pytest.mark.parametrize("action", ["step", "run", "reset", "set_joint_state", "restore"])
def test_mutations_rejected_while_running(sim, action):
    calls = _forbidden_while_running(sim)
    sim.run()
    try:
        with pytest.raises(CoreError) as exc:
            calls[action]()
        assert exc.value.code is ErrorCode.INVALID_STATE
        assert sim.status is SimulationStatus.RUNNING
    finally:
        sim.pause()


def test_queries_allowed_while_running(sim):
    sim.run()
    try:
        _wait_until_advanced(sim)
        assert sim.time() > 0.0
        assert sim.joint_state().positions.shape == (6,)
        assert sim.snapshot().sim_time > 0.0
    finally:
        sim.pause()


# --- reset ---------------------------------------------------------------------


def test_reset_restores_initial_state(sim):
    sim.step(100)
    # 구동 입력·외력을 바꾼다(공개 API는 US5에서 추가, 그 전에는 내부 MjData로)
    sim._data.ctrl[:] = HOME + 0.3
    sim._data.xfrc_applied[3, :] = [1.0, 2.0, 3.0, 0.1, 0.2, 0.3]
    sim.step(100)

    sim.reset()

    assert sim.status is SimulationStatus.PAUSED
    assert sim.time() == 0.0
    js = sim.joint_state()
    np.testing.assert_array_equal(js.positions, HOME)
    np.testing.assert_array_equal(js.velocities, np.zeros(6))
    np.testing.assert_array_equal(sim._data.ctrl, HOME)
    np.testing.assert_array_equal(sim._data.xfrc_applied, np.zeros_like(sim._data.xfrc_applied))


def test_reset_matches_fresh_simulation_exactly(sim, default_scene_path):
    sim.step(200)
    sim._data.ctrl[:] = HOME + 0.3
    sim.step(50)
    sim.reset()
    with Simulation(load_scene(default_scene_path)) as fresh:
        np.testing.assert_array_equal(sim.snapshot().physics_state, fresh.snapshot().physics_state)
        sim.step(300)
        fresh.step(300)
        np.testing.assert_array_equal(sim.snapshot().physics_state, fresh.snapshot().physics_state)


def test_reset_uses_scene_initial_joint_positions():
    definition = SceneDefinition(name="custom", base_proxy=BASE_PROXY.name, initial_joint_positions=CUSTOM_INITIAL)
    with Simulation(definition) as s:
        s.step(100)
        s.reset()
        np.testing.assert_array_equal(s.joint_state().positions, CUSTOM_INITIAL)
        np.testing.assert_array_equal(s._data.ctrl, CUSTOM_INITIAL)


# --- snapshot / restore ----------------------------------------------------------


def test_snapshot_restore_reproduces_exact_state(sim):
    sim._data.ctrl[0] = HOME[0] + 0.2  # 움직임이 있도록 목표를 바꾼다
    sim.step(50)
    snap = sim.snapshot()
    assert snap.model_id == sim.scene.model_id
    assert snap.scene_id == sim.scene.scene_id
    assert snap.sim_time == sim.time()

    sim.step(250)
    first = (sim.snapshot().physics_state.copy(), sim.joint_state())

    sim.restore(snap)
    assert sim.time() == snap.sim_time
    sim.step(250)
    second = (sim.snapshot().physics_state.copy(), sim.joint_state())

    np.testing.assert_array_equal(first[0], second[0])
    _assert_state_equal(first[1], second[1])


def test_snapshot_is_independent_copy(sim):
    snap = sim.snapshot()
    sim.step(10)
    assert snap.sim_time == 0.0
    with pytest.raises(ValueError):
        snap.physics_state[0] = 1.0


def test_restore_snapshot_from_other_scene_rejected(sim):
    other_def = SceneDefinition(name="other", base_proxy=BASE_PROXY.name, initial_joint_positions=CUSTOM_INITIAL)
    with Simulation(other_def) as other:
        assert other.scene.scene_id != sim.scene.scene_id
        foreign = other.snapshot()
    before = sim.snapshot()
    with pytest.raises(CoreError) as exc:
        sim.restore(foreign)
    assert exc.value.code is ErrorCode.MODEL_SCENE_MISMATCH
    np.testing.assert_array_equal(sim.snapshot().physics_state, before.physics_state)


# --- set_joint_state ---------------------------------------------------------------


def test_set_joint_state_keeps_time(sim):
    sim.step(10)
    t = sim.time()
    target = JointState(
        model_id=sim.scene.model_id,
        scene_id=sim.scene.scene_id,
        positions=CUSTOM_INITIAL,
        velocities=np.full(6, 0.1),
    )
    sim.set_joint_state(target)
    assert sim.time() == t
    js = sim.joint_state()
    np.testing.assert_array_equal(js.positions, CUSTOM_INITIAL)
    np.testing.assert_array_equal(js.velocities, np.full(6, 0.1))


def test_set_joint_state_without_velocities_sets_zero(sim):
    sim.step(50)
    sim.set_joint_state(JointState(model_id=sim.scene.model_id, scene_id=sim.scene.scene_id, positions=CUSTOM_INITIAL))
    np.testing.assert_array_equal(sim.joint_state().velocities, np.zeros(6))


def test_set_joint_state_from_other_scene_rejected(sim):
    other_def = SceneDefinition(name="other", base_proxy=BASE_PROXY.name)
    with Simulation(other_def) as other:
        foreign_scene_id = other.scene.scene_id
    assert foreign_scene_id != sim.scene.scene_id
    with pytest.raises(CoreError) as exc:
        sim.set_joint_state(JointState(model_id=sim.scene.model_id, scene_id=foreign_scene_id, positions=HOME))
    assert exc.value.code is ErrorCode.MODEL_SCENE_MISMATCH


# --- close / 컨텍스트 매니저 -----------------------------------------------------------


def test_close_while_running_stops_thread(default_scene_path):
    before = set(threading.enumerate())
    s = Simulation(load_scene(default_scene_path))
    s.run()
    _wait_until_advanced(s)
    s.close()
    assert set(threading.enumerate()) <= before


def test_context_manager_closes_on_exit(default_scene_path):
    before = set(threading.enumerate())
    with Simulation(load_scene(default_scene_path)) as s:
        s.run()
        _wait_until_advanced(s)
    assert set(threading.enumerate()) <= before


def test_joint_state_is_copy(sim):
    js = sim.joint_state()
    sim.step(100)
    assert js.sim_time == 0.0
    np.testing.assert_array_equal(js.positions, HOME)
