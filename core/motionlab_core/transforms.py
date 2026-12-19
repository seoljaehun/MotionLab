"""공통 수학: 단위 변환, Quaternion, RPY, SE(3), Pose 오차.

규약(docs/architecture.md §구성요소 간 약속):
- 내부는 SI·float64, 화면 표시는 mm·degree.
- Quaternion은 (w, x, y, z) 단위 Quaternion, 회전 행렬은 능동 회전·열벡터.
- RPY는 고정축 X→Y→Z: R = Rz(yaw) · Ry(pitch) · Rx(roll).
- 좌표 변환은 4×4 SE(3). Pose 방향 오차는 두 자세 사이의 최소 상대 회전각.

SciPy ``Rotation``의 ``(x, y, z, w)`` 순서와의 변환은 ``to_scipy_quat``·``from_scipy_quat`` 두 함수에서만 한다
(specs/001-core-foundation/research.md R9).

모든 배열 결과는 float64 읽기 전용 사본이다. 단위가 아닌 Quaternion을 받는 함수는 INVALID_INPUT을 올린다.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from motionlab_protocol.units import DEG_TO_RAD, MM_TO_M, M_TO_MM, RAD_TO_DEG

from .contracts import Pose
from .errors import CoreError, ErrorCode
from .validation import QUAT_NORM_TOL, check_quaternion, check_vector

__all__ = [
    "from_display_angle",
    "from_display_position",
    "from_scipy_quat",
    "matrix_to_quat",
    "pose_error",
    "pose_to_se3",
    "quat_conjugate",
    "quat_multiply",
    "quat_normalize",
    "quat_to_matrix",
    "quat_to_rpy",
    "rpy_to_quat",
    "se3_inverse",
    "se3_to_pose",
    "to_display_angle",
    "to_display_position",
    "to_scipy_quat",
]

# 회전 행렬 직교성 허용차. Quaternion 노름 허용차(data-model.md 공통 규칙)와 같은 수준으로 둔다.
_ROTATION_TOL = QUAT_NORM_TOL

# 직교성 검사의 비교 대상. 호출마다 만들지 않도록 읽기 전용으로 한 번 만든다.
_EYE3 = np.eye(3)
_EYE3.flags.writeable = False


def _ro(arr: np.ndarray) -> np.ndarray:
    arr = np.array(arr, dtype=np.float64, copy=True)
    arr.flags.writeable = False
    return arr


def _scalar_or_array(value: Any, factor: float) -> Any:
    if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool):
        return float(value) * factor
    return _ro(np.asarray(value, dtype=np.float64) * factor)


# ---------------------------------------------------------------------------
# 단위 변환
# ---------------------------------------------------------------------------


def to_display_position(m: Any) -> Any:
    """m → mm."""
    return _scalar_or_array(m, M_TO_MM)


def from_display_position(mm: Any) -> Any:
    """mm → m."""
    return _scalar_or_array(mm, MM_TO_M)


def to_display_angle(rad: Any) -> Any:
    """rad → degree."""
    return _scalar_or_array(rad, RAD_TO_DEG)


def from_display_angle(deg: Any) -> Any:
    """degree → rad."""
    return _scalar_or_array(deg, DEG_TO_RAD)


# ---------------------------------------------------------------------------
# Quaternion (w, x, y, z)
# ---------------------------------------------------------------------------


def quat_normalize(q: Any) -> np.ndarray:
    """노름 1로 정규화한다. 노름이 0이면 INVALID_INPUT."""
    v = check_vector(q, 4, name="quaternion")
    n = float(np.linalg.norm(v))
    if n == 0.0:
        raise CoreError(ErrorCode.INVALID_INPUT, "cannot normalize a zero quaternion", field="quaternion")
    return _ro(v / n)


def quat_multiply(a: Any, b: Any) -> np.ndarray:
    """Hamilton 곱 ``a ⊗ b``. 회전으로는 b를 먼저, a를 나중에 적용한다."""
    return _ro(_hamilton(check_vector(a, 4, name="a"), check_vector(b, 4, name="b")))


def _hamilton(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """검증된 float64 Quaternion의 Hamilton 곱."""
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def quat_conjugate(q: Any) -> np.ndarray:
    v = check_vector(q, 4, name="quaternion")
    return _ro(v * np.array([1.0, -1.0, -1.0, -1.0]))


def quat_to_matrix(q: Any) -> np.ndarray:
    """단위 Quaternion → 3×3 능동 회전 행렬."""
    w, x, y, z = check_quaternion(q)
    return _ro(
        np.array(
            [
                [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
            ]
        )
    )


def matrix_to_quat(R: Any) -> np.ndarray:
    """3×3 회전 행렬 → 단위 Quaternion. ``w ≥ 0``으로 정규화한다.

    직교 행렬이 아니거나 행렬식이 1이 아니면(허용차 ``_ROTATION_TOL``) INVALID_INPUT.
    """
    m = _check_rotation(R, "R")
    # Shepperd 방법: 가장 큰 대각 성분을 기준으로 골라 수치 안정성을 확보한다.
    t = np.trace(m)
    if t > 0.0:
        s = 2.0 * math.sqrt(1.0 + t)
        q = np.array([0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s])
    elif m[0, 0] >= m[1, 1] and m[0, 0] >= m[2, 2]:
        s = 2.0 * math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2])
        q = np.array([(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s])
    elif m[1, 1] >= m[2, 2]:
        s = 2.0 * math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2])
        q = np.array([(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s])
    else:
        s = 2.0 * math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1])
        q = np.array([(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s])
    q /= np.linalg.norm(q)
    if q[0] < 0.0:
        q = -q
    return _ro(q)


# ---------------------------------------------------------------------------
# RPY (고정축 X→Y→Z)
# ---------------------------------------------------------------------------


def rpy_to_quat(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """고정축 X→Y→Z RPY [rad] → Quaternion. ``R = Rz(yaw)·Ry(pitch)·Rx(roll)``."""
    r, p, y = check_vector([roll, pitch, yaw], 3, name="rpy")
    qx = np.array([math.cos(r / 2), math.sin(r / 2), 0.0, 0.0])
    qy = np.array([math.cos(p / 2), 0.0, math.sin(p / 2), 0.0])
    qz = np.array([math.cos(y / 2), 0.0, 0.0, math.sin(y / 2)])
    q = np.array(quat_multiply(qz, quat_multiply(qy, qx)))
    if q[0] < 0.0:
        q = -q
    return _ro(q)


def quat_to_rpy(q: Any) -> tuple[float, float, float]:
    """Quaternion → 고정축 X→Y→Z RPY [rad]. ``pitch ∈ [-π/2, π/2]``.

    ``pitch = ±π/2``(짐벌 잠금)에서는 roll과 yaw가 하나로 묶이므로 ``roll = 0``으로 두고 yaw에 모두 넣는다.
    """
    m = quat_to_matrix(q)
    # asin(-R20)은 ±π/2 근처에서 정밀도를 잃으므로 atan2로 구한다.
    cos_pitch = math.hypot(m[0, 0], m[1, 0])
    pitch = math.atan2(-m[2, 0], cos_pitch)
    if cos_pitch < 1e-12:  # 짐벌 잠금
        roll = 0.0
        yaw = math.atan2(-m[0, 1], m[1, 1])
    else:
        roll = math.atan2(m[2, 1], m[2, 2])
        yaw = math.atan2(m[1, 0], m[0, 0])
    return (roll, pitch, yaw)


# ---------------------------------------------------------------------------
# SE(3)
# ---------------------------------------------------------------------------


def pose_to_se3(pose: Pose) -> np.ndarray:
    """Pose → 4×4 동차 변환 행렬."""
    T = np.eye(4)
    T[:3, :3] = quat_to_matrix(pose.quaternion)
    T[:3, 3] = check_vector(pose.position, 3, name="position")
    return _ro(T)


def se3_to_pose(T: Any, frame: str = "world") -> Pose:
    """4×4 동차 변환 행렬 → Pose(Quaternion은 ``w ≥ 0``)."""
    m = _check_se3(T)
    return Pose(position=m[:3, 3], quaternion=matrix_to_quat(m[:3, :3]), frame=frame)


def se3_inverse(T: Any) -> np.ndarray:
    """``T⁻¹ = [Rᵀ, −Rᵀp; 0, 1]``."""
    m = _check_se3(T)
    R = m[:3, :3]
    inv = np.eye(4)
    inv[:3, :3] = R.T
    inv[:3, 3] = -R.T @ m[:3, 3]
    return _ro(inv)


def pose_error(a: Pose, b: Pose) -> tuple[float, float]:
    """``(위치 오차 [m], 방향 오차 [rad])``. 방향 오차는 최소 상대 회전각 ∈ [0, π]이며 q와 −q는 같다."""
    pa = check_vector(a.position, 3, name="a.position")
    pb = check_vector(b.position, 3, name="b.position")
    qa = check_quaternion(a.quaternion, name="a.quaternion")
    qb = check_quaternion(b.quaternion, name="b.quaternion")
    return _pose_error_values(pa, pb, qa, qb)


def _pose_error_values(pa: np.ndarray, pb: np.ndarray, qa: np.ndarray, qb: np.ndarray) -> tuple[float, float]:
    """검증된 위치와 Quaternion의 공통 오차 계산."""
    rel = _hamilton(qa * np.array([1.0, -1.0, -1.0, -1.0]), qb)
    angle = 2.0 * math.atan2(float(np.linalg.norm(rel[1:])), abs(float(rel[0])))
    return (float(np.linalg.norm(pa - pb)), angle)


def _pose_error_poses(a: Pose, b: Pose) -> tuple[float, float]:
    """Pose가 보장하는 배열 구조를 이용해 중복 검사와 복사를 줄인다."""
    if type(a) is not Pose or type(b) is not Pose:
        return pose_error(a, b)

    pa, pb = a.position, b.position
    qa, qb = a.quaternion, b.quaternion
    if not np.isfinite(pa).all():
        check_vector(pa, 3, name="a.position")
    if not np.isfinite(pb).all():
        check_vector(pb, 3, name="b.position")
    if not np.isfinite(qa).all() or abs(float(np.linalg.norm(qa)) - 1.0) > QUAT_NORM_TOL:
        check_quaternion(qa, name="a.quaternion")
    if not np.isfinite(qb).all() or abs(float(np.linalg.norm(qb)) - 1.0) > QUAT_NORM_TOL:
        check_quaternion(qb, name="b.quaternion")
    return _pose_error_values(pa, pb, qa, qb)


# ---------------------------------------------------------------------------
# SciPy 경계 — (x, y, z, w) 변환은 이 두 함수에서만 한다
# ---------------------------------------------------------------------------


def to_scipy_quat(q: Any) -> np.ndarray:
    """``(w, x, y, z)`` → SciPy ``(x, y, z, w)``."""
    v = check_vector(q, 4, name="quaternion")
    return _ro(np.array([v[1], v[2], v[3], v[0]]))


def from_scipy_quat(q: Any) -> np.ndarray:
    """SciPy ``(x, y, z, w)`` → ``(w, x, y, z)``."""
    v = check_vector(q, 4, name="quaternion")
    return _ro(np.array([v[3], v[0], v[1], v[2]]))


# ---------------------------------------------------------------------------
# 내부 검사
# ---------------------------------------------------------------------------


def _check_matrix(value: Any, shape: tuple[int, int], name: str) -> np.ndarray:
    try:
        m = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise CoreError(ErrorCode.INVALID_INPUT, f"expected a real matrix: {exc}", field=name) from exc
    if m.shape != shape:
        raise CoreError(ErrorCode.DIMENSION_MISMATCH, f"expected shape {shape}, got {m.shape}", field=name)
    if not np.isfinite(m).all():
        raise CoreError(ErrorCode.NON_FINITE, "matrix contains NaN or infinity", field=name)
    return m


def _check_rotation(value: Any, name: str) -> np.ndarray:
    m = _check_matrix(value, (3, 3), name)
    # np.allclose(MᵀM, I, rtol=0, atol=tol)와 같은 판정: I가 유한하고 rtol=0이므로 |MᵀM − I| ≤ tol(원소별, 경계 포함).
    # NaN(오버플로로 생긴 경우 포함)은 비교가 거짓이라 거절된다. 행렬식 검사와 순서(직교성 먼저)는 그대로다.
    if not (np.abs(m.T @ m - _EYE3) <= _ROTATION_TOL).all() or abs(np.linalg.det(m) - 1.0) > _ROTATION_TOL:
        raise CoreError(ErrorCode.INVALID_INPUT, "not a proper rotation matrix", field=name)
    return m


def _check_se3(value: Any) -> np.ndarray:
    m = _check_matrix(value, (4, 4), "T")
    if not np.array_equal(m[3], [0.0, 0.0, 0.0, 1.0]):
        raise CoreError(ErrorCode.INVALID_INPUT, "last row of SE(3) matrix must be [0, 0, 0, 1]", field="T")
    _check_rotation(m[:3, :3], "T[:3, :3]")
    return m
