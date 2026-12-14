"""T043: 질량 행렬·bias·순·역동역학 (spec US5, data-model §계산 결과 `DynamicsTerms` 등, research R8·R13·R14).

기대값 출처
- 중력 토크: `tests/reference/ref_kinematics.py`의 `ref_gravity_torque`(원본 MJCF 질량·COM을 직접 읽은 NumPy 계산,
  MuJoCo 미사용). 허용차 `gravity_torque.nm` 1e-9 N·m.
- 역→순 왕복: 같은 상태에서 `inverse`가 준 관절 힘을 `forward`에 넣으면 처음 가속도가 나와야 한다.
  허용차 `inverse_forward.accel_rad_s2` 1e-8 rad/s².

뜻(이 시험이 정한다)
- `Dynamics`는 강체 운동 방정식 `M(q) q̈ + bias(q, q̇) = τ`만 다룬다. 구동기 힘·외력·접촉·관절 한계 제약은 넣지 않는다.
  `inverse(q, q̇, q̈) = M q̈ + bias`, `forward(q, q̇, τ) = M⁻¹ (τ − bias)`.
- `bias_force` = Coriolis·원심력 + 중력 항, `gravity_force` = 속도 0일 때의 bias(중력을 버티는 토크, 기준과 같은 부호).
- 인수가 `None`이면 그 값은 현재 시뮬레이션 상태를 쓴다(`Kinematics`와 같은 규칙). 진단 계산은 시뮬레이션 상태를 바꾸지 않는다.
"""

from __future__ import annotations

import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, load_scene
from motionlab_core.contracts import ActuatorTargets, DynamicsTerms, ExternalForce, JointState
from motionlab_core.errors import ErrorCode
from tests.reference.ref_kinematics import load_chain, ref_gravity_torque

CHAIN = load_chain()

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
ZERO = np.zeros(6)
# 고정 상태 5개: 관절 한계(elbow ±3.1415) 안에서 고정 시드로 뽑은 위치·속도·가속도
_RNG = np.random.default_rng(20261215)
FIXED_STATES = tuple(
    (q, qd, qdd)
    for q, qd, qdd in zip(
        _RNG.uniform(-3.0, 3.0, size=(5, 6)),
        _RNG.uniform(-2.0, 2.0, size=(5, 6)),
        _RNG.uniform(-5.0, 5.0, size=(5, 6)),
    )
)
GRAVITY_STATES = {"home": HOME, "zero": ZERO} | {f"fixed{i}": s[0] for i, s in enumerate(FIXED_STATES)}


@pytest.fixture
def sim(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as s:
        yield s


def _physics_snapshot(sim: Simulation) -> tuple:
    st = sim.joint_state()
    return (st.positions.copy(), st.velocities.copy(), sim.time(), sim.snapshot().physics_state.copy())


# --- 질량 행렬 ---------------------------------------------------------------


@pytest.mark.parametrize("q", [HOME, ZERO, *(s[0] for s in FIXED_STATES)], ids=lambda _: "")
def test_mass_matrix_symmetric_positive_definite(sim, q):
    terms = sim.dynamics.terms(q, ZERO)
    assert isinstance(terms, DynamicsTerms)
    M = terms.mass_matrix
    assert M.shape == (6, 6)
    np.testing.assert_array_equal(M, M.T)
    assert np.min(np.linalg.eigvalsh(M)) > 0.0


def test_mass_matrix_does_not_depend_on_velocity(sim):
    q, qd, _ = FIXED_STATES[0]
    np.testing.assert_array_equal(sim.dynamics.terms(q, qd).mass_matrix, sim.dynamics.terms(q, ZERO).mass_matrix)


# --- 중력 토크 (독립 기준) -----------------------------------------------------


@pytest.mark.parametrize("name", GRAVITY_STATES)
def test_bias_at_zero_velocity_matches_reference_gravity(sim, tolerances, name):
    q = GRAVITY_STATES[name]
    expected = ref_gravity_torque(q, CHAIN)
    terms = sim.dynamics.terms(q, ZERO)
    assert np.max(np.abs(terms.bias_force - expected)) <= tolerances.gravity_torque_nm
    assert np.max(np.abs(terms.gravity_force - expected)) <= tolerances.gravity_torque_nm


def test_gravity_force_ignores_velocity_and_bias_does_not(sim, tolerances):
    q, qd, _ = FIXED_STATES[1]
    moving = sim.dynamics.terms(q, qd)
    still = sim.dynamics.terms(q, ZERO)
    np.testing.assert_array_equal(moving.gravity_force, still.gravity_force)
    assert np.max(np.abs(still.bias_force - still.gravity_force)) <= tolerances.gravity_torque_nm
    assert np.max(np.abs(moving.bias_force - moving.gravity_force)) > tolerances.gravity_torque_nm  # Coriolis·원심력


def test_home_gravity_values_by_hand(sim, tolerances):
    """Home 자세: shoulder_pan 축은 연직이라 중력 토크 0, wrist_3는 COM이 축 위라 0."""
    g = sim.dynamics.terms(HOME, ZERO).gravity_force
    assert abs(g[0]) <= tolerances.gravity_torque_nm
    assert abs(g[5]) <= tolerances.gravity_torque_nm
    assert abs(g[1]) > 1.0  # 팔 무게를 버티는 어깨 토크


# --- 역 → 순 왕복 --------------------------------------------------------------


@pytest.mark.parametrize("index", range(len(FIXED_STATES)))
def test_inverse_then_forward_recovers_acceleration(sim, tolerances, index):
    q, qd, qdd = FIXED_STATES[index]
    tau = sim.dynamics.inverse(q, qd, qdd).joint_forces
    recovered = sim.dynamics.forward(q, qd, tau).joint_accelerations
    assert np.max(np.abs(recovered - qdd)) <= tolerances.inverse_forward_accel_rad_s2


@pytest.mark.parametrize("index", range(len(FIXED_STATES)))
def test_inverse_and_forward_follow_terms(sim, tolerances, index):
    """inverse = M q̈ + bias, forward = M⁻¹(τ − bias): 구동기·접촉·외력은 들어가지 않는다."""
    q, qd, qdd = FIXED_STATES[index]
    terms = sim.dynamics.terms(q, qd)
    M, bias = terms.mass_matrix, terms.bias_force
    tau = sim.dynamics.inverse(q, qd, qdd).joint_forces
    assert np.max(np.abs(np.linalg.solve(M, tau - bias) - qdd)) <= tolerances.inverse_forward_accel_rad_s2
    tau2 = np.array([3.0, -2.0, 1.0, 0.5, -0.5, 0.1])
    qdd2 = sim.dynamics.forward(q, qd, tau2).joint_accelerations
    assert np.max(np.abs(qdd2 - np.linalg.solve(M, tau2 - bias))) <= tolerances.inverse_forward_accel_rad_s2


def test_forward_with_gravity_torque_holds_still(sim, tolerances):
    """속도 0에서 중력 토크만큼 힘을 주면 가속도 0(정지 유지)."""
    q = FIXED_STATES[2][0]
    tau = sim.dynamics.terms(q, ZERO).gravity_force
    qdd = sim.dynamics.forward(q, ZERO, tau).joint_accelerations
    assert np.max(np.abs(qdd)) <= tolerances.inverse_forward_accel_rad_s2


def test_dynamics_ignore_simulation_inputs(sim):
    """현재 구동 입력·외력은 진단 계산에 들어가지 않는다."""
    q, qd, qdd = FIXED_STATES[3]
    before = (sim.dynamics.inverse(q, qd, qdd).joint_forces, sim.dynamics.forward(q, qd, ZERO).joint_accelerations)
    target = HOME.copy()
    target[0] += 0.3
    sim.set_actuator_targets(ActuatorTargets(positions=target))
    sim.apply_external_force(ExternalForce(body="wrist_3_link", wrench=[0, 0, -50, 0, 0, 0]))
    after = (sim.dynamics.inverse(q, qd, qdd).joint_forces, sim.dynamics.forward(q, qd, ZERO).joint_accelerations)
    np.testing.assert_array_equal(before[0], after[0])
    np.testing.assert_array_equal(before[1], after[1])


# --- 현재 상태와 상태 보존 -----------------------------------------------------


def test_terms_default_to_current_state(sim):
    q, qd, _ = FIXED_STATES[4]
    sim.set_joint_state(
        JointState(model_id=sim.scene.model_id, scene_id=sim.scene.scene_id, positions=q, velocities=qd)
    )
    np.testing.assert_array_equal(sim.dynamics.terms().mass_matrix, sim.dynamics.terms(q, qd).mass_matrix)
    np.testing.assert_array_equal(sim.dynamics.terms().bias_force, sim.dynamics.terms(q, qd).bias_force)
    # 위치만 주면 속도는 현재 값
    np.testing.assert_array_equal(sim.dynamics.terms(q).bias_force, sim.dynamics.terms(q, qd).bias_force)


def test_diagnostics_do_not_change_simulation_state(sim):
    sim.step(7)
    before = _physics_snapshot(sim)
    q, qd, qdd = FIXED_STATES[0]
    sim.dynamics.terms()
    sim.dynamics.terms(q, qd)
    sim.dynamics.inverse(q, qd, qdd)
    sim.dynamics.forward(q, qd, ZERO)
    after = _physics_snapshot(sim)
    for a, b in zip(before, after):
        np.testing.assert_array_equal(a, b)


def test_results_are_read_only(sim):
    q, qd, qdd = FIXED_STATES[0]
    terms = sim.dynamics.terms(q, qd)
    for arr in (
        terms.mass_matrix,
        terms.bias_force,
        terms.gravity_force,
        sim.dynamics.inverse(q, qd, qdd).joint_forces,
        sim.dynamics.forward(q, qd, ZERO).joint_accelerations,
    ):
        assert not arr.flags.writeable


# --- 잘못된 입력 ---------------------------------------------------------------

_Q, _QD, _QDD = FIXED_STATES[0]
_OUT_OF_LIMITS = np.array([0.0, 0.0, 3.2, 0.0, 0.0, 0.0])  # elbow 한계 ±3.1415 밖
_NAN = np.array([np.nan, 0.0, 0.0, 0.0, 0.0, 0.0])

INVALID_CALLS = {
    # 이름: (메서드, 인수, 기대 code)
    "terms_q_short": ("terms", (_Q[:5], _QD), ErrorCode.DIMENSION_MISMATCH),
    "terms_qd_long": ("terms", (_Q, np.zeros(7)), ErrorCode.DIMENSION_MISMATCH),
    "terms_q_nan": ("terms", (_NAN, _QD), ErrorCode.NON_FINITE),
    "terms_qd_inf": ("terms", (_Q, np.full(6, np.inf)), ErrorCode.NON_FINITE),
    "terms_q_out_of_limits": ("terms", (_OUT_OF_LIMITS, _QD), ErrorCode.OUT_OF_RANGE),
    "terms_q_text": ("terms", ("abc", _QD), ErrorCode.INVALID_INPUT),
    "inverse_qdd_short": ("inverse", (_Q, _QD, _QDD[:5]), ErrorCode.DIMENSION_MISMATCH),
    "inverse_qdd_nan": ("inverse", (_Q, _QD, _NAN), ErrorCode.NON_FINITE),
    "inverse_q_out_of_limits": ("inverse", (_OUT_OF_LIMITS, _QD, _QDD), ErrorCode.OUT_OF_RANGE),
    "inverse_qdd_missing": ("inverse", (_Q, _QD, None), ErrorCode.INVALID_INPUT),
    "forward_tau_long": ("forward", (_Q, _QD, np.zeros(7)), ErrorCode.DIMENSION_MISMATCH),
    "forward_tau_nan": ("forward", (_Q, _QD, _NAN), ErrorCode.NON_FINITE),
    "forward_qd_nan": ("forward", (_Q, _NAN, ZERO), ErrorCode.NON_FINITE),
    "forward_q_out_of_limits": ("forward", (_OUT_OF_LIMITS, _QD, ZERO), ErrorCode.OUT_OF_RANGE),
    "forward_tau_missing": ("forward", (_Q, _QD, None), ErrorCode.INVALID_INPUT),
}


@pytest.mark.parametrize("name", INVALID_CALLS)
def test_invalid_inputs_raise_distinct_errors(sim, name):
    method, args, code = INVALID_CALLS[name]
    with pytest.raises(CoreError) as exc:
        getattr(sim.dynamics, method)(*args)
    assert exc.value.code is code


def test_invalid_input_codes_are_distinct():
    assert len({code for _, _, code in INVALID_CALLS.values()}) == 4
