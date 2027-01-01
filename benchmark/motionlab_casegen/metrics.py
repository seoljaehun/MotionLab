"""실측치 계산 (data-model §CaseValidation 계산 방법, spec FR-019). 단위는 기록 단위(mm, °, rad, m)다."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

__all__ = [
    "detour_m",
    "joint_deltas_deg",
    "joint_limit_margin_deg",
    "joint_path_length_rad",
    "max_joint_interval_rad",
    "orientation_change_deg",
    "position_diff_mm",
    "tcp_path_length_m",
]


def position_diff_mm(p0: Any, p1: Any) -> float:
    return float(np.linalg.norm(np.asarray(p1, dtype=float) - np.asarray(p0, dtype=float))) * 1000.0


def orientation_change_deg(q0: Any, q1: Any) -> float:
    """두 방향 quaternion ``(w, x, y, z)`` 사이 회전각 ``2·acos(|⟨q0, q1⟩|)``."""
    dot = abs(float(np.dot(np.asarray(q0, dtype=float), np.asarray(q1, dtype=float))))
    return math.degrees(2.0 * math.acos(min(1.0, dot)))


def joint_deltas_deg(a: Any, b: Any) -> list[float]:
    return [math.degrees(abs(float(y) - float(x))) for x, y in zip(a, b, strict=True)]


def joint_path_length_rad(waypoints: Any) -> float:
    w = np.asarray(waypoints, dtype=float)
    return float(np.sum(np.linalg.norm(np.diff(w, axis=0), axis=1)))


def max_joint_interval_rad(waypoints: Any) -> float:
    w = np.asarray(waypoints, dtype=float)
    return float(np.max(np.abs(np.diff(w, axis=0))))


def tcp_path_length_m(positions: Any) -> float:
    p = np.asarray(positions, dtype=float)
    return float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1)))


def detour_m(positions: Any) -> float:
    p = np.asarray(positions, dtype=float)
    return tcp_path_length_m(p) - float(np.linalg.norm(p[-1] - p[0]))


def joint_limit_margin_deg(samples: Any, ranges: Any) -> tuple[float, int]:
    """모든 표본의 ``min(q − lower, upper − q)`` 최솟값[°]과 그 관절 번호(1부터)."""
    q = np.asarray(samples, dtype=float)
    r = np.asarray(ranges, dtype=float)
    margins = np.minimum(q - r[:, 0], r[:, 1] - q)
    per_joint = margins.min(axis=0)
    joint = int(np.argmin(per_joint))
    return math.degrees(float(per_joint[joint])), joint + 1
