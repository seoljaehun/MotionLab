"""T011: 공통 수학 시험. 독립 기준값은 SciPy Rotation과 손 계산 사례(research R13).

허용차는 configs/validation/tolerances.yaml의 roundtrip.abs(research R14, 1e-12)에서만 읽는다.
"""

import math
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from motionlab_core.contracts import Pose
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.transforms import (
    from_display_angle,
    from_display_position,
    from_scipy_quat,
    matrix_to_quat,
    pose_error,
    pose_to_se3,
    quat_conjugate,
    quat_multiply,
    quat_normalize,
    quat_to_matrix,
    quat_to_rpy,
    rpy_to_quat,
    se3_inverse,
    se3_to_pose,
    to_display_angle,
    to_display_position,
    to_scipy_quat,
)
from motionlab_core.yaml_io import load_yaml

REPO = Path(__file__).resolve().parents[2]
TOL = load_yaml(REPO / "configs/validation/tolerances.yaml", error_code=ErrorCode.INVALID_CONFIG)["roundtrip"]["abs"]

H = math.sqrt(0.5)
RNG = np.random.default_rng(20261214)
RANDOM_ROTATIONS = Rotation.random(32, random_state=RNG)


def close(a, b):
    np.testing.assert_allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), rtol=0.0, atol=TOL)


def same_rotation_quat(a, b):
    a, b = np.asarray(a), np.asarray(b)
    close(a if np.dot(a, b) >= 0 else -a, b)


def wxyz(rot: Rotation) -> np.ndarray:
    # 시험 쪽 독립 변환(scalar_first): 본 코드의 to/from_scipy_quat를 쓰지 않는다.
    return rot.as_quat(scalar_first=True)


# --- 손 계산: 90° 회전 ------------------------------------------------------


@pytest.mark.parametrize(
    ("q", "R"),
    [
        ([H, H, 0, 0], [[1, 0, 0], [0, 0, -1], [0, 1, 0]]),  # X축 +90°
        ([H, 0, H, 0], [[0, 0, 1], [0, 1, 0], [-1, 0, 0]]),  # Y축 +90°
        ([H, 0, 0, H], [[0, -1, 0], [1, 0, 0], [0, 0, 1]]),  # Z축 +90°
        ([0, 0, 0, 1], [[-1, 0, 0], [0, -1, 0], [0, 0, 1]]),  # Z축 180°
    ],
)
def test_quat_to_matrix_hand_cases(q, R):
    close(quat_to_matrix(q), R)
    same_rotation_quat(matrix_to_quat(R), q)


def test_active_rotation_column_vector():
    # Z축 +90° 능동 회전은 x축 단위벡터를 y축으로 보낸다.
    close(quat_to_matrix([H, 0, 0, H]) @ [1.0, 0.0, 0.0], [0.0, 1.0, 0.0])


def test_rpy_hand_cases():
    close(rpy_to_quat(0.0, 0.0, math.pi / 2), [H, 0, 0, H])
    close(rpy_to_quat(math.pi / 2, 0.0, 0.0), [H, H, 0, 0])
    # 고정축 X→Y→Z: 먼저 X축 +90°, 다음 고정 Z축 +90° → R = Rz·Rx
    Rx = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], dtype=float)
    Rz = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], dtype=float)
    close(quat_to_matrix(rpy_to_quat(math.pi / 2, 0.0, math.pi / 2)), Rz @ Rx)


# --- SciPy 대조 -------------------------------------------------------------


@pytest.mark.parametrize("i", range(len(RANDOM_ROTATIONS)))
def test_matrix_conversions_match_scipy(i):
    rot = RANDOM_ROTATIONS[i]
    q = wxyz(rot)
    close(quat_to_matrix(q), rot.as_matrix())
    m2q = matrix_to_quat(rot.as_matrix())
    assert m2q[0] >= 0.0
    same_rotation_quat(m2q, q)


@pytest.mark.parametrize("i", range(len(RANDOM_ROTATIONS)))
def test_rpy_matches_scipy_extrinsic_xyz(i):
    rot = RANDOM_ROTATIONS[i]
    roll, pitch, yaw = quat_to_rpy(wxyz(rot))
    close([roll, pitch, yaw], rot.as_euler("xyz"))  # 소문자 = 고정축(extrinsic)
    same_rotation_quat(rpy_to_quat(roll, pitch, yaw), wxyz(rot))


def test_quat_multiply_matches_scipy_composition():
    for i in range(0, len(RANDOM_ROTATIONS), 2):
        a, b = RANDOM_ROTATIONS[i], RANDOM_ROTATIONS[i + 1]
        same_rotation_quat(quat_multiply(wxyz(a), wxyz(b)), wxyz(a * b))  # a*b: b 먼저, a 나중


def test_conjugate_is_inverse():
    for rot in RANDOM_ROTATIONS:
        same_rotation_quat(quat_conjugate(wxyz(rot)), wxyz(rot.inv()))
        close(quat_multiply(wxyz(rot), quat_conjugate(wxyz(rot))), [1, 0, 0, 0])


def test_scipy_boundary_functions():
    for rot in RANDOM_ROTATIONS:
        q = wxyz(rot)
        close(to_scipy_quat(q), rot.as_quat())  # SciPy 기본 (x, y, z, w)
        close(from_scipy_quat(rot.as_quat()), q)
        close(from_scipy_quat(to_scipy_quat(q)), q)


# --- RPY 짐벌 경계 pitch = ±π/2 ---------------------------------------------


@pytest.mark.parametrize("pitch", [math.pi / 2, -math.pi / 2])
@pytest.mark.parametrize(("roll", "yaw"), [(0.0, 0.0), (0.3, -0.7), (-1.2, 2.5)])
def test_rpy_gimbal_lock_round_trip(pitch, roll, yaw):
    q = rpy_to_quat(roll, pitch, yaw)
    r2, p2, y2 = quat_to_rpy(q)
    assert r2 == 0.0
    close(p2, pitch)
    # 각도 값은 유일하지 않으므로 회전 행렬로 비교한다.
    close(quat_to_matrix(rpy_to_quat(r2, p2, y2)), quat_to_matrix(q))
    close(quat_to_matrix(q), Rotation.from_euler("xyz", [roll, pitch, yaw]).as_matrix())


# --- Pose 오차 --------------------------------------------------------------


def test_pose_error_q_and_minus_q_is_zero():
    for rot in RANDOM_ROTATIONS:
        q = wxyz(rot)
        pe, re = pose_error(Pose([0.1, 0.2, 0.3], q), Pose([0.1, 0.2, 0.3], -q))
        assert pe == 0.0
        close(re, 0.0)


def test_pose_error_hand_case():
    a = Pose([0.0, 0.0, 0.0], [1, 0, 0, 0])
    b = Pose([0.3, 0.4, 0.0], [H, 0, 0, H])  # Z축 90°
    pe, re = pose_error(a, b)
    close(pe, 0.5)
    close(re, math.pi / 2)


def test_pose_error_is_minimal_angle():
    # 270° 회전 = 반대 방향 90° → 최소 상대 회전각 π/2
    c, s = math.cos(3 * math.pi / 4), math.sin(3 * math.pi / 4)
    _, re = pose_error(Pose([0, 0, 0], [1, 0, 0, 0]), Pose([0, 0, 0], [c, 0, 0, s]))
    close(re, math.pi / 2)


def test_pose_error_matches_scipy_magnitude():
    for i in range(0, len(RANDOM_ROTATIONS), 2):
        a, b = RANDOM_ROTATIONS[i], RANDOM_ROTATIONS[i + 1]
        _, re = pose_error(Pose([0, 0, 0], wxyz(a)), Pose([0, 0, 0], wxyz(b)))
        close(re, (a.inv() * b).magnitude())


# --- SE(3) ------------------------------------------------------------------


def test_se3_round_trip_and_inverse():
    for i, rot in enumerate(RANDOM_ROTATIONS):
        p = RNG.normal(size=3)
        pose = Pose(p, wxyz(rot))
        T = pose_to_se3(pose)
        close(T[:3, :3], rot.as_matrix())
        close(T[:3, 3], p)
        close(T[3], [0, 0, 0, 1])
        back = se3_to_pose(T)
        close(back.position, p)
        same_rotation_quat(back.quaternion, wxyz(rot))
        close(T @ se3_inverse(T), np.eye(4))
        # 점 변환 대조
        x = RNG.normal(size=3)
        close((T @ np.append(x, 1.0))[:3], rot.apply(x) + p)


# --- 단위 왕복 --------------------------------------------------------------


def test_unit_hand_cases():
    assert to_display_position(1.0) == 1000.0
    assert from_display_position(1.0) == 0.001
    close(to_display_angle(math.pi), 180.0)
    close(from_display_angle(90.0), math.pi / 2)


@pytest.mark.parametrize("value", [0.0, 1e-6, 0.123456789, -0.85, 2.0, 6.28319])
def test_unit_round_trips(value):
    close(from_display_position(to_display_position(value)), value)
    close(to_display_position(from_display_position(value * 1000)), value * 1000)
    close(from_display_angle(to_display_angle(value)), value)
    close(to_display_angle(from_display_angle(value * 57.0)), value * 57.0)


def test_unit_arrays_read_only():
    v = to_display_position([0.1, 0.2, 0.3])
    close(v, [100.0, 200.0, 300.0])
    assert v.dtype == np.float64 and not v.flags.writeable


# --- 오류 사례 --------------------------------------------------------------


def _err(fn, *args):
    with pytest.raises(CoreError) as ei:
        fn(*args)
    return ei.value.code


def test_non_unit_quaternion_rejected():
    assert _err(quat_to_matrix, [1.0, 1.0, 0.0, 0.0]) is ErrorCode.INVALID_INPUT
    assert _err(pose_error, Pose([0, 0, 0], [2, 0, 0, 0]), Pose([0, 0, 0], [1, 0, 0, 0])) is ErrorCode.INVALID_INPUT


def test_normalize():
    close(quat_normalize([2.0, 0.0, 0.0, 0.0]), [1, 0, 0, 0])
    assert _err(quat_normalize, [0.0, 0.0, 0.0, 0.0]) is ErrorCode.INVALID_INPUT


def test_invalid_rotation_matrices():
    assert _err(matrix_to_quat, np.diag([1.0, 1.0, -1.0])) is ErrorCode.INVALID_INPUT  # 반사
    assert _err(matrix_to_quat, 2 * np.eye(3)) is ErrorCode.INVALID_INPUT
    assert _err(matrix_to_quat, np.eye(4)) is ErrorCode.DIMENSION_MISMATCH
    bad = np.eye(3)
    bad[0, 0] = math.nan
    assert _err(matrix_to_quat, bad) is ErrorCode.NON_FINITE


def test_invalid_se3():
    T = np.eye(4)
    T[3, 0] = 1.0
    assert _err(se3_inverse, T) is ErrorCode.INVALID_INPUT
    assert _err(se3_to_pose, np.eye(3)) is ErrorCode.DIMENSION_MISMATCH
