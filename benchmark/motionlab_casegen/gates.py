"""탐색·정리가 함께 쓰는 상태·edge 판정 (research R5, R14-1). OMPL을 import하지 않는다.

- 상태: 공식 정책 Core 단일 상태 검사 ``VALID`` ∧ 최소 여유 거리(고정 쌍 제외) ≥ ``min_clearance_m``.
- edge: 공식 정책 Core 구간 검사 ``VALID`` ∧ 같은 edge를 ``max_joint_step_rad`` 간격으로 나눈 표본(양 끝 포함)의 최소 여유 거리 ≥
  ``min_clearance_m``. 판정할 수 없는 입력(한계 밖 등)과 미완료는 무효다.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from motionlab_core.contracts import Verdict

from .context import CaseContext, ClearanceIncomplete
from .dense import segment_samples

__all__ = ["edge_valid", "state_valid"]


def _clear(ctx: CaseContext, q: np.ndarray, min_clearance_m: float) -> bool:
    try:
        return ctx.clearance(q).criterion.distance >= min_clearance_m
    except ClearanceIncomplete:
        return False


def state_valid(ctx: CaseContext, q: Any, min_clearance_m: float) -> bool:
    q = np.asarray(q, dtype=np.float64)
    try:
        if ctx.check_state(q).verdict is not Verdict.VALID:
            return False
    except Exception:  # noqa: BLE001 - 판정할 수 없는 상태는 무효
        return False
    return _clear(ctx, q, min_clearance_m)


def edge_valid(ctx: CaseContext, a: Any, b: Any, min_clearance_m: float) -> bool:
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    try:
        if ctx.check_interval(a, b).verdict is not Verdict.VALID:
            return False
    except Exception:  # noqa: BLE001
        return False
    return all(_clear(ctx, q, min_clearance_m) for q in segment_samples(a, b, ctx.policy.max_joint_step_rad))
