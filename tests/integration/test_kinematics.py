"""T024: 링크·TCP Pose와 Jacobian (spec US2, FR-012, SC-003, research R8·R9·R13·R14).

기대값 출처
- Pose: `tests/reference/ref_kinematics.py`(원본 MJCF 직접 파싱 NumPy FK). 관절각 0 자세는 손 계산 값.
- Jacobian: 같은 기준 FK의 중앙 유한차분(h = `jacobian.fd_step_rad`).
허용차는 `configs/validation/tolerances.yaml`(fk 1e-9 m·rad, jacobian 절대 1e-6, research R14)에서 읽는다.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, SimulationStatus, load_scene
from motionlab_core.contracts import JointState
from motionlab_core.errors import ErrorCode
from tests.reference.ref_kinematics import load_chain, quat_wxyz_to_matrix, ref_body_poses, ref_tcp_pose

CHAIN = load_chain()
BODIES = tuple(b.name for b in CHAIN.bodies)  # base, shoulder_link, …, wrist_3_link

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
ZERO = np.zeros(6)
# 관절 한계(ur5e.xml) 안의 고정 시드 임의 상태 5개. elbow 한계 ±3.1415보다 좁게 ±3.0에서 뽑는다.
RANDOM_STATES = tuple(np.random.default_rng(20261214).uniform(-3.0, 3.0, size=(5, 6)))
STATES = {"home": HOME, "zero": ZERO} | {f"random{i}": q for i, q in enumerate(RANDOM_STATES)}

# 관절각 0 자세의 TCP 손 계산 (ur5e.xml body pos/quat, attachment_site).
# base는 z축 180°(quat 0 0 0 -1) → R0 = diag(-1, -1, 1).
#   shoulder (0, 0, 0.163) → upper_arm +R0·(0, 0.138, 0) → Ry90 뒤 forearm (0, -0.131, 0.425) → (−0.425, 0.131, 0)
#   → wrist_1 (0, 0, 0.392) → (−0.392, 0, 0) → Ry180 누적 뒤 wrist_2 (0, 0.127, 0) → (0, −0.127, 0)
#   → wrist_3 (0, 0, 0.1) → (0, 0, −0.1) → site (0, 0.1, 0) → (0, −0.1, 0)
# 합: x = −0.425 − 0.392, y = −0.138 + 0.131 − 0.127 − 0.1, z = 0.163 − 0.1
# 자세: Rz180·Ry180 = Rx180, site quat (−1 1 0 0) = Rx(−90°) → Rx(90°)
ZERO_TCP_POSITION = np.array([-0.817, -0.234, 0.063])
ZERO_TCP_ROTATION = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])


@pytest.fixture
def sim(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as s:
        yield s


def rotation_angle(Ra: np.ndarray, Rb: np.ndarray) -> float:
    """두 회전 행렬 사이 각도 [rad]. 작은 각에서 정확하도록 반대칭 성분과 대각합으로 atan2를 쓴다."""
    E = Ra.T @ Rb
    s = 0.5 * np.linalg.norm([E[2, 1] - E[1, 2], E[0, 2] - E[2, 0], E[1, 0] - E[0, 1]])
    c = 0.5 * (np.trace(E) - 1.0)
    return math.atan2(s, c)


def pose_matrix(pose) -> np.ndarray:
    q = np.asarray(pose.quaternion)
    assert abs(np.linalg.norm(q) - 1.0) < 1e-12
    return quat_wxyz_to_matrix(q)


def assert_pose(pose, p_ref, R_ref, tol) -> None:
    assert pose.frame == "world"
    assert np.max(np.abs(pose.position - p_ref)) <= tol.fk_position_m
    assert rotation_angle(pose_matrix(pose), R_ref) <= tol.fk_orientation_rad


def ref_target_pose(q, target: str):
    return ref_tcp_pose(q, CHAIN) if target == "tcp" else ref_body_poses(q, CHAIN)[target]


def fd_jacobian(q: np.ndarray, target: str, h: float) -> np.ndarray:
    """기준 FK의 중앙 유한차분. 선속도 3행 = 위치 차분, 각속도 3행 = 회전 차분(World)."""
    J = np.empty((6, 6))
    for i in range(6):
        dq = np.zeros(6)
        dq[i] = h
        p_plus, R_plus = ref_target_pose(q + dq, target)
        p_minus, R_minus = ref_target_pose(q - dq, target)
        J[:3, i] = (p_plus - p_minus) / (2.0 * h)
        dR = R_plus @ R_minus.T  # World 기준 작은 회전, 각 2h·ω
        w = 0.5 * np.array([dR[2, 1] - dR[1, 2], dR[0, 2] - dR[2, 0], dR[1, 0] - dR[0, 1]])
        J[3:, i] = w / (2.0 * h)
    return J


# ---------------------------------------------------------------------------
# Pose 대 기준 FK
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("state", list(STATES))
def test_tcp_pose_matches_reference(sim, tolerances, state):
    q = STATES[state]
    p_ref, R_ref = ref_tcp_pose(q, CHAIN)
    assert_pose(sim.kinematics.tcp_pose(q), p_ref, R_ref, tolerances)


@pytest.mark.parametrize("state", list(STATES))
@pytest.mark.parametrize("body", BODIES)
def test_link_pose_matches_reference(sim, tolerances, state, body):
    q = STATES[state]
    p_ref, R_ref = ref_body_poses(q, CHAIN)[body]
    assert_pose(sim.kinematics.link_pose(body, q), p_ref, R_ref, tolerances)


def test_zero_configuration_tcp_matches_hand_computation(sim, tolerances):
    pose = sim.kinematics.tcp_pose(ZERO)
    assert np.max(np.abs(pose.position - ZERO_TCP_POSITION)) <= tolerances.fk_position_m
    assert rotation_angle(pose_matrix(pose), ZERO_TCP_ROTATION) <= tolerances.fk_orientation_rad


def test_pose_without_joint_positions_uses_current_state(sim, tolerances):
    q = RANDOM_STATES[0]
    sim.set_joint_state(JointState(model_id=sim.scene.model_id, scene_id=sim.scene.scene_id, positions=q))
    p_ref, R_ref = ref_tcp_pose(q, CHAIN)
    assert_pose(sim.kinematics.tcp_pose(), p_ref, R_ref, tolerances)
    p_ref, R_ref = ref_body_poses(q, CHAIN)["forearm_link"]
    assert_pose(sim.kinematics.link_pose("forearm_link"), p_ref, R_ref, tolerances)


def test_pose_arrays_are_read_only(sim):
    pose = sim.kinematics.tcp_pose(HOME)
    with pytest.raises(ValueError):
        pose.position[0] = 1.0


# ---------------------------------------------------------------------------
# Jacobian 대 중앙 유한차분
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("state", list(STATES))
@pytest.mark.parametrize("target", ["tcp", "wrist_3_link", "forearm_link"])
def test_jacobian_matches_central_difference(sim, tolerances, state, target):
    q = STATES[state]
    jac = sim.kinematics.jacobian(target, q)
    assert jac.target == target
    assert jac.matrix.shape == (6, 6)
    expected = fd_jacobian(q, target, tolerances.jacobian_fd_step_rad)
    assert np.max(np.abs(jac.matrix - expected)) <= tolerances.jacobian_abs


def test_jacobian_default_target_is_tcp(sim):
    np.testing.assert_array_equal(sim.kinematics.jacobian(joint_positions=HOME).matrix,
                                  sim.kinematics.jacobian("tcp", HOME).matrix)


def test_base_jacobian_is_zero(sim):
    """경계: world에 고정된 base는 관절과 무관하다."""
    np.testing.assert_array_equal(sim.kinematics.jacobian("base", HOME).matrix, np.zeros((6, 6)))


# ---------------------------------------------------------------------------
# 진단 계산은 시뮬레이션 상태를 바꾸지 않는다 (research R8)
# ---------------------------------------------------------------------------


def _all_diagnostics(sim, q) -> None:
    sim.kinematics.tcp_pose(q)
    sim.kinematics.link_pose("wrist_2_link", q)
    sim.kinematics.jacobian("tcp", q)
    sim.kinematics.jacobian("upper_arm_link", q)


@pytest.mark.parametrize("q", [None, RANDOM_STATES[1]], ids=["current", "given"])
def test_diagnostics_leave_time_and_state_unchanged(sim, q):
    sim.step(25)
    t_before = sim.time()
    js_before = sim.joint_state()
    snap_before = sim.snapshot()
    _all_diagnostics(sim, q)
    assert sim.time() == t_before
    js_after = sim.joint_state()
    np.testing.assert_array_equal(js_after.positions, js_before.positions)
    np.testing.assert_array_equal(js_after.velocities, js_before.velocities)
    np.testing.assert_array_equal(js_after.accelerations, js_before.accelerations)
    np.testing.assert_array_equal(sim.snapshot().physics_state, snap_before.physics_state)


def test_diagnostics_allowed_while_running(sim):
    sim.run()
    try:
        assert sim.status is SimulationStatus.RUNNING
        _all_diagnostics(sim, None)
        _all_diagnostics(sim, HOME)
    finally:
        sim.pause()


# ---------------------------------------------------------------------------
# 오류
# ---------------------------------------------------------------------------


def _calls(sim, q):
    return {
        "tcp_pose": lambda: sim.kinematics.tcp_pose(q),
        "link_pose": lambda: sim.kinematics.link_pose("forearm_link", q),
        "jacobian": lambda: sim.kinematics.jacobian("tcp", q),
    }


@pytest.mark.parametrize("call", ["tcp_pose", "link_pose", "jacobian"])
@pytest.mark.parametrize(
    ("q", "code"),
    [
        (np.zeros(5), ErrorCode.DIMENSION_MISMATCH),
        (np.zeros(7), ErrorCode.DIMENSION_MISMATCH),
        (np.array([0.0, np.nan, 0.0, 0.0, 0.0, 0.0]), ErrorCode.NON_FINITE),
        (np.array([0.0, 0.0, 3.2, 0.0, 0.0, 0.0]), ErrorCode.OUT_OF_RANGE),  # elbow 한계 ±3.1415
    ],
    ids=["short", "long", "nan", "out_of_range"],
)
def test_invalid_joint_positions_raise(sim, call, q, code):
    t_before = sim.time()
    with pytest.raises(CoreError) as exc:
        _calls(sim, q)[call]()
    assert exc.value.code is code
    assert sim.time() == t_before


@pytest.mark.parametrize(
    "call",
    [lambda k: k.link_pose("no_such_body", HOME), lambda k: k.jacobian("no_such_body", HOME)],
    ids=["link_pose", "jacobian"],
)
def test_unknown_body_raises_invalid_input(sim, call):
    with pytest.raises(CoreError) as exc:
        call(sim.kinematics)
    assert exc.value.code is ErrorCode.INVALID_INPUT

