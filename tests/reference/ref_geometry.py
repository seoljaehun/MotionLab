"""T033: 형상 사이 거리의 해석해 (헌법 III — 기대값은 검증 대상과 독립된 출처).

MuJoCo와 ``motionlab_core``를 호출하지 않는다. NumPy만 쓴다.

- 거리는 두 형상 표면 사이의 부호 있는 거리 [m]다. 떨어져 있으면 양수, 겹치면 음수(침투 깊이)다.
- 함께 돌려주는 최근접점 ``(p1, p2)``는 첫째·둘째 형상 표면 위의 점(World)이다. 겹칠 때도 같은 식으로 구한
  두 점이며, 이때 두 점 사이 거리는 침투 깊이와 같다.
- 형상 매개변수는 MuJoCo의 ``size`` 규칙을 따른다: 구 ``radius``, 캡슐 ``radius``·``half_length``(축 = 자세의 z축),
  상자 반길이 ``[hx, hy, hz]``, 평면은 한 점과 바깥쪽 법선.
- 자세 ``rot``은 형상 좌표 → World 회전행렬 ``(3, 3)``이다.
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "box_plane",
    "box_sphere",
    "capsule_plane",
    "capsule_sphere",
    "sphere_plane",
    "sphere_sphere",
]

Points = tuple[np.ndarray, np.ndarray]


def _vec(value) -> np.ndarray:
    return np.asarray(value, dtype=np.float64).reshape(3)


def _unit(value) -> np.ndarray:
    v = _vec(value)
    return v / np.linalg.norm(v)


def _direction(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """a → b 단위 방향. 두 점이 같으면 방향이 정해지지 않으므로 거절한다(시험 배치에서 피한다)."""
    diff = b - a
    norm = np.linalg.norm(diff)
    if norm == 0.0:
        raise ValueError("coincident centers: direction undefined")
    return diff / norm


def sphere_sphere(c1, r1: float, c2, r2: float) -> tuple[float, Points]:
    c1, c2 = _vec(c1), _vec(c2)
    n = _direction(c1, c2)
    dist = float(np.linalg.norm(c2 - c1)) - r1 - r2
    return dist, (c1 + r1 * n, c2 - r2 * n)


def sphere_plane(c, r: float, plane_point, plane_normal) -> tuple[float, Points]:
    """구와 평면(법선 쪽이 바깥). 최근접점: 구 표면 → 평면 위."""
    c, p0, n = _vec(c), _vec(plane_point), _unit(plane_normal)
    h = float(n @ (c - p0))  # 구 중심의 평면 위 높이
    return h - r, (c - r * n, c - h * n)


def capsule_plane(center, rot, radius: float, half_length: float, plane_point, plane_normal) -> tuple[float, Points]:
    """캡슐과 평면. 축 양 끝 중 평면에 가까운 쪽 반구가 최근접이다."""
    center, p0, n = _vec(center), _vec(plane_point), _unit(plane_normal)
    axis = np.asarray(rot, dtype=np.float64).reshape(3, 3)[:, 2]
    ends = (center + half_length * axis, center - half_length * axis)
    end = min(ends, key=lambda e: float(n @ (e - p0)))
    return sphere_plane(end, radius, p0, n)


def capsule_sphere(center, rot, radius: float, half_length: float, c, r: float) -> tuple[float, Points]:
    """캡슐(첫째)과 구(둘째). 축 선분 위 최근접점에서 두 구 문제로 바꾼다."""
    center, c = _vec(center), _vec(c)
    axis = np.asarray(rot, dtype=np.float64).reshape(3, 3)[:, 2]
    t = float(np.clip(axis @ (c - center), -half_length, half_length))
    return sphere_sphere(center + t * axis, radius, c, r)


def box_plane(center, rot, half_extents, plane_point, plane_normal) -> tuple[float, Points]:
    """상자와 평면. 평면 쪽으로 가장 깊은 꼭짓점이 최근접이다(동률이면 처음 꼭짓점)."""
    center, p0, n = _vec(center), _vec(plane_point), _unit(plane_normal)
    R = np.asarray(rot, dtype=np.float64).reshape(3, 3)
    h = _vec(half_extents)
    corners = [center + R @ (h * (2 * np.array(s) - 1)) for s in np.ndindex(2, 2, 2)]
    corner = min(corners, key=lambda p: float(n @ (p - p0)))
    dist = float(n @ (corner - p0))
    return dist, (corner, corner - dist * n)


def box_sphere(center, rot, half_extents, c, r: float) -> tuple[float, Points]:
    """상자(첫째)와 구(둘째).

    구 중심이 상자 밖이면 상자 위 최근접점(좌표별 clamp)까지 거리 − r. 안이면 가장 가까운 면까지 거리의 음수 − r이고,
    최근접점은 그 면 위 점이다.
    """
    center, c = _vec(center), _vec(c)
    R = np.asarray(rot, dtype=np.float64).reshape(3, 3)
    h = _vec(half_extents)
    local = R.T @ (c - center)
    clamped = np.clip(local, -h, h)
    if np.any(clamped != local):  # 밖
        p_box = center + R @ clamped
        n = _direction(p_box, c)
        dist = float(np.linalg.norm(c - p_box)) - r
        return dist, (p_box, c - r * n)
    # 안: 가장 가까운 면 쪽으로 밀어낸다
    gaps = h - np.abs(local)
    axis = int(np.argmin(gaps))
    sign = 1.0 if local[axis] >= 0.0 else -1.0
    face_local = local.copy()
    face_local[axis] = sign * h[axis]
    p_box = center + R @ face_local
    n = R[:, axis] * sign  # 바깥 법선
    return -float(gaps[axis]) - r, (p_box, c - r * n)
