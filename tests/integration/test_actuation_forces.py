"""T041: 구동 입력과 외력 (spec US5, FR-009·FR-014·FR-015·FR-016, data-model §ActuatorTargets·§ExternalForce, research R14).

기대값 출처
- 목표 응답 기준: `configs/validation/tolerances.yaml` `actuator_response`(Home에서 shoulder_pan +0.2 rad, 1.0 s = 500 step 뒤
  관절 오차 < 처음 오차 × 0.5, 엄격 부등호, research R14).
- 입력 범위: 원본 `ur5e.xml`의 `ctrlrange`(elbow `size3_limited` ±3.1415, 나머지 ±6.2831). 범위 밖은 잘라내지 않고 거절(FR-016).
- 외력 전후 비교와 해제·reset 확인은 같은 입력의 외력 없는 실행과 정확히 비교한다(tolerances `determinism: exact`).

외력은 World 프레임 `[Fx, Fy, Fz, Tx, Ty, Tz]`를 body COM에 건다(research R6). 같은 body에 다시 적용하면 더해진다
(MuJoCo `xfrc_applied` 누적, 해제는 `clear_external_forces`가 모든 body를 한꺼번에 0으로).
"""

from __future__ import annotations

import time as wallclock

import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, SimulationStatus, load_scene
from motionlab_core.contracts import JOINT_NAMES, ActuatorTargets, ExternalForce
from motionlab_core.errors import ErrorCode

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
# 출처: ur5e.xml default class size3_limited(elbow) ctrlrange, size3·size1 ctrlrange
CTRL_LIMIT = np.array([6.2831, 6.2831, 3.1415, 6.2831, 6.2831, 6.2831])
ELBOW = 2
STEPS = 100
# wrist_3_link COM에 아래로 50 N, 그리고 x축 둘레 2 N·m. 관절 응답이 바뀔 만큼 크고 액추에이터 힘 한도 안이다.
WRENCH = np.array([0.0, 0.0, -50.0, 2.0, 0.0, 0.0])
RUN_WAIT_TIMEOUT_S = 5.0


@pytest.fixture
def sim(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as s:
        yield s


def _trajectory(sim: Simulation, n: int = STEPS) -> np.ndarray:
    """``n`` step 동안 step마다 관절 위치·속도(n × 12)."""
    rows = []
    for _ in range(n):
        sim.step()
        st = sim.joint_state()
        rows.append(np.concatenate([st.positions, st.velocities]))
    return np.array(rows)


def _baseline(default_scene_path) -> np.ndarray:
    with Simulation(load_scene(default_scene_path)) as s:
        return _trajectory(s)


# --- 목표(참조) 값 -------------------------------------------------------------


def test_initial_actuator_targets_equal_initial_joint_state(sim):
    """reset 규칙: 구동 입력 = 장면 초기 관절 상태(Home)."""
    np.testing.assert_array_equal(sim.actuator_targets().positions, sim.joint_state().positions)
    np.testing.assert_array_equal(sim.actuator_targets().positions, HOME)


def test_step_target_reduces_error_below_ratio(sim, tolerances):
    """research R14: Home에서 목표 계단 입력 후 1.0 s(500 step) 뒤 오차 < 처음 오차 × 0.5."""
    spec = tolerances.actuator_response
    j = JOINT_NAMES.index(spec.joint)
    target = HOME.copy()
    target[j] += spec.step_rad
    sim.set_actuator_targets(ActuatorTargets(positions=target))

    initial_error = abs(target[j] - sim.joint_state().positions[j])
    steps = round(spec.duration_s / sim.timestep)
    assert steps == 500
    sim.step(steps)
    final_error = abs(target[j] - sim.joint_state().positions[j])
    assert initial_error == pytest.approx(abs(spec.step_rad))
    assert final_error < spec.max_error_ratio * initial_error


def test_targets_and_actual_state_are_distinct(sim):
    """FR-014: 목표(참조)는 actuator_targets(), 실제는 joint_state(). 설정 직후에는 실제 값이 바뀌지 않는다."""
    target = HOME.copy()
    target[0] += 0.2
    before = sim.joint_state()
    sim.set_actuator_targets(ActuatorTargets(positions=target))

    np.testing.assert_array_equal(sim.actuator_targets().positions, target)
    np.testing.assert_array_equal(sim.joint_state().positions, before.positions)
    assert sim.time() == before.sim_time

    sim.step(10)
    actual = sim.joint_state().positions
    np.testing.assert_array_equal(sim.actuator_targets().positions, target)  # 진행해도 목표는 그대로
    assert actual[0] != target[0]  # 실제 값은 아직 목표에 닿지 않았다
    assert actual[0] > HOME[0]  # 그러나 목표 쪽으로 움직였다


def test_actuator_targets_result_is_read_only(sim):
    with pytest.raises(ValueError):
        sim.actuator_targets().positions[0] = 0.0


@pytest.mark.parametrize("joint", range(6))
@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_target_outside_ctrlrange_is_rejected_not_clipped(sim, joint, sign):
    """FR-016: ctrlrange 밖이면 OUT_OF_RANGE, 기존 목표는 그대로(잘라서 적용하지 않음)."""
    target = HOME.copy()
    target[joint] = sign * (CTRL_LIMIT[joint] + 1e-3)
    before = sim.actuator_targets().positions.copy()
    with pytest.raises(CoreError) as exc:
        sim.set_actuator_targets(ActuatorTargets(positions=target))
    assert exc.value.code is ErrorCode.OUT_OF_RANGE
    np.testing.assert_array_equal(sim.actuator_targets().positions, before)


def test_target_on_ctrlrange_boundary_is_accepted(sim):
    target = HOME.copy()
    target[ELBOW] = CTRL_LIMIT[ELBOW]
    sim.set_actuator_targets(ActuatorTargets(positions=target))
    np.testing.assert_array_equal(sim.actuator_targets().positions, target)


@pytest.mark.parametrize(
    ("value", "code"),
    [
        ("not targets", ErrorCode.INVALID_INPUT),
        (HOME, ErrorCode.INVALID_INPUT),  # ActuatorTargets가 아닌 배열
        (ActuatorTargets(positions=[np.nan, *HOME[1:]]), ErrorCode.NON_FINITE),
        (ActuatorTargets(positions=[np.inf, *HOME[1:]]), ErrorCode.NON_FINITE),
    ],
)
def test_invalid_actuator_targets_raise(sim, value, code):
    before = sim.actuator_targets().positions.copy()
    with pytest.raises(CoreError) as exc:
        sim.set_actuator_targets(value)
    assert exc.value.code is code
    np.testing.assert_array_equal(sim.actuator_targets().positions, before)


def test_actuator_targets_wrong_length_is_dimension_mismatch():
    with pytest.raises(CoreError) as exc:
        ActuatorTargets(positions=HOME[:5])
    assert exc.value.code is ErrorCode.DIMENSION_MISMATCH


def test_reset_restores_actuator_targets(sim):
    target = HOME.copy()
    target[0] += 0.2
    sim.set_actuator_targets(ActuatorTargets(positions=target))
    sim.step(5)
    sim.reset()
    np.testing.assert_array_equal(sim.actuator_targets().positions, HOME)


def test_targets_can_be_set_while_running(sim):
    """data-model §SimulationStatus: 구동 입력 설정은 RUNNING에서도 허용."""
    target = HOME.copy()
    target[0] += 0.1
    sim.run()
    try:
        assert sim.status is SimulationStatus.RUNNING
        sim.set_actuator_targets(ActuatorTargets(positions=target))
        np.testing.assert_array_equal(sim.actuator_targets().positions, target)
        deadline = wallclock.monotonic() + RUN_WAIT_TIMEOUT_S
        while sim.time() == 0.0:
            assert wallclock.monotonic() < deadline, "simulation did not advance while RUNNING"
            wallclock.sleep(0.001)
    finally:
        sim.pause()
    np.testing.assert_array_equal(sim.actuator_targets().positions, target)


# --- 외력 --------------------------------------------------------------------


def test_external_force_changes_response(sim, default_scene_path):
    """US5 시나리오 3: 외력을 적용한 채 진행하면 외력 없는 실행과 다르다."""
    baseline = _baseline(default_scene_path)
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH))
    forced = _trajectory(sim)
    assert not np.array_equal(forced, baseline)
    # 아래로 미는 힘이므로 처음 step부터 관절 속도가 달라진다
    assert np.max(np.abs(forced[0, 6:] - baseline[0, 6:])) > 0.0


def test_clear_external_forces_removes_force(sim, default_scene_path):
    """해제한 뒤 진행하면 외력이 없을 때와 정확히 같다(같은 시작 상태)."""
    baseline = _baseline(default_scene_path)
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH))
    sim.apply_external_force(ExternalForce(body="forearm_link", wrench=-WRENCH))
    sim.clear_external_forces()
    np.testing.assert_array_equal(_trajectory(sim), baseline)


def test_clear_after_forced_steps_stops_force_effect(sim, default_scene_path):
    """외력으로 진행한 뒤 해제하면, 그 시점 상태에서 외력 없이 진행한 것과 같다."""
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH))
    sim.step(20)
    snap = sim.snapshot()
    sim.clear_external_forces()
    after_clear = _trajectory(sim, 30)

    with Simulation(load_scene(default_scene_path)) as ref:
        ref.restore(snap)  # snapshot은 외력을 포함한다(data-model §SimulationSnapshot)
        ref.clear_external_forces()
        np.testing.assert_array_equal(_trajectory(ref, 30), after_clear)
        ref.restore(snap)
        assert not np.array_equal(_trajectory(ref, 30), after_clear)  # 해제하지 않으면 외력이 계속 작용


def test_reset_removes_external_force(sim, default_scene_path):
    """spec §경계: 외력을 적용한 채 reset하면 외력은 남지 않는다(FR-009)."""
    baseline = _baseline(default_scene_path)
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH))
    sim.step(5)
    sim.reset()
    np.testing.assert_array_equal(_trajectory(sim), baseline)


def test_repeated_apply_accumulates(sim, default_scene_path):
    """같은 body에 두 번 적용하면 합력이 작용한다: 절반씩 두 번 = 한 번에 전부."""
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH / 2))
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH / 2))
    twice = _trajectory(sim, 20)
    with Simulation(load_scene(default_scene_path)) as once:
        once.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH))
        np.testing.assert_allclose(_trajectory(once, 20), twice, rtol=0.0, atol=1e-12)


def test_external_force_can_be_set_while_running(sim):
    sim.run()
    try:
        sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=WRENCH))
        sim.clear_external_forces()
    finally:
        sim.pause()


@pytest.mark.parametrize(
    ("force", "code"),
    [
        ("not a force", ErrorCode.INVALID_INPUT),
        (ExternalForce(body="no_such_link", wrench=WRENCH), ErrorCode.INVALID_INPUT),
        (ExternalForce(body="world", wrench=WRENCH), ErrorCode.INVALID_INPUT),  # 로봇 링크가 아님
        (ExternalForce(body="wrist_3_link", wrench=[np.nan, 0, 0, 0, 0, 0]), ErrorCode.NON_FINITE),
    ],
)
def test_invalid_external_force_raises(sim, default_scene_path, force, code):
    with pytest.raises(CoreError) as exc:
        sim.apply_external_force(force)
    assert exc.value.code is code
    np.testing.assert_array_equal(_trajectory(sim), _baseline(default_scene_path))  # 아무것도 적용되지 않았다


def test_external_force_on_obstacle_body_is_rejected(fixtures_dir):
    """장애물은 World 직속 geom이라 body가 아니다. 장애물 이름은 로봇 링크가 아니므로 거절."""
    with Simulation(load_scene(fixtures_dir / "scenes" / "contact_block_in_reach.yaml")) as s:
        with pytest.raises(CoreError) as exc:
            s.apply_external_force(ExternalForce(body="block", wrench=WRENCH))
        assert exc.value.code is ErrorCode.INVALID_INPUT


def test_external_force_wrong_length_is_dimension_mismatch():
    with pytest.raises(CoreError) as exc:
        ExternalForce(body="wrist_3_link", wrench=WRENCH[:3])
    assert exc.value.code is ErrorCode.DIMENSION_MISMATCH
