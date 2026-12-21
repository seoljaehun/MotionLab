"""독립 추가 조밀 검증 (research R6, spec FR-014, 헌법 IX).

- 간격 ``h = max_joint_step_rad / 2``(현행 0.0025 rad). 구간마다 ``N = max(1, ceil(max_j |q_next − q_prev| / h))``,
  ``s_k = k / N``(``k = 0..N``), 양 끝점 포함. 보간·분할·집계는 Core 구간 검사 코드를 쓰지 않고 여기서 따로 한다.
- 표본마다 Core **단일 상태** 검사(공식 정책)와 최소 여유 거리(``CaseContext.clearance``)를 잰다.
- 위반 0, 미완료 0, 오류 0일 때만 통과다. 표본 기반 판정의 한계는 ``docs/requirements.md CON-003``을 따른다.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from motionlab_core.config import CollisionPolicyConfig
from motionlab_core.contracts import PairDistance, Verdict

from .context import CaseContext, ClearanceIncomplete

__all__ = ["DenseResult", "DenseSample", "dense_validate", "half_step", "path_samples", "segment_count", "segment_samples"]


def half_step(policy: CollisionPolicyConfig) -> float:
    return policy.max_joint_step_rad / 2.0


def segment_count(q0: Any, q1: Any, h: float) -> int:
    delta = float(np.max(np.abs(np.asarray(q1, dtype=np.float64) - np.asarray(q0, dtype=np.float64))))
    return max(1, math.ceil(delta / h))


def segment_samples(q0: Any, q1: Any, h: float) -> np.ndarray:
    a = np.asarray(q0, dtype=np.float64)
    b = np.asarray(q1, dtype=np.float64)
    n = segment_count(a, b, h)
    out = np.empty((n + 1, a.shape[0]))
    for k in range(n + 1):
        out[k] = a + (k / n) * (b - a)
    out[0], out[n] = a, b  # 양 끝점은 waypoint 값 그대로
    return out


@dataclass(frozen=True)
class DenseSample:
    index: int  # 경로 전체 표본 번호
    segment: int  # waypoint segment → segment + 1
    s: float  # 구간 안 비율
    q: np.ndarray


def path_samples(waypoints: Any, h: float) -> list[DenseSample]:
    """경로 전체 표본. 이웃 구간이 공유하는 waypoint는 한 번만 넣는다."""
    wps = np.asarray(waypoints, dtype=np.float64)
    out: list[DenseSample] = []
    for i in range(len(wps) - 1):
        samples = segment_samples(wps[i], wps[i + 1], h)
        n = len(samples) - 1
        for k in range(0 if i == 0 else 1, n + 1):
            out.append(DenseSample(len(out), i, k / n, samples[k]))
    return out


@dataclass
class DenseResult:
    h: float
    sample_count: int = 0
    violation_count: int = 0
    incomplete_count: int = 0
    error_count: int = 0
    first_violation: dict[str, Any] | None = None
    first_incomplete: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)
    criterion: PairDistance | None = None  # 고정 쌍을 뺀 최소 거리 쌍
    overall: PairDistance | None = None  # 판정 대상 쌍 전체의 최소 거리 쌍
    criterion_at: dict[str, Any] | None = None
    samples: list[DenseSample] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.sample_count > 0 and not (self.violation_count or self.incomplete_count or self.error_count)

    def record(self) -> dict[str, Any]:
        return {
            "h_rad": self.h,
            "sample_count": self.sample_count,
            "violations": self.violation_count,
            "incomplete": self.incomplete_count,
            "errors": self.error_count,
            "first_violation": self.first_violation,
            "first_incomplete": self.first_incomplete,
            "error_messages": self.errors[:5],
            "min_distance_m": None if self.criterion is None else self.criterion.distance,
            "min_distance_pair": None if self.criterion is None else [self.criterion.geom1, self.criterion.geom2],
            "min_distance_all_pairs_m": None if self.overall is None else self.overall.distance,
            "min_distance_all_pairs_pair": None if self.overall is None else [self.overall.geom1, self.overall.geom2],
            "passed": self.passed,
        }


def dense_validate(ctx: CaseContext, waypoints: Sequence[Any], *, h: float | None = None) -> DenseResult:
    step = half_step(ctx.policy) if h is None else float(h)
    result = DenseResult(h=step)
    result.samples = path_samples(waypoints, step)
    for sample in result.samples:
        result.sample_count += 1
        where = {"index": sample.index, "segment": sample.segment, "s": sample.s,
                 "joint_positions": [float(v) for v in sample.q]}
        try:
            state = ctx.check_state(sample.q)
        except Exception as exc:  # noqa: BLE001 - 어떤 실패도 통과가 아니다
            result.error_count += 1
            result.errors.append(f"sample {sample.index}: {type(exc).__name__}: {exc}")
            continue
        if state.verdict is Verdict.INCOMPLETE:
            result.incomplete_count += 1
            result.first_incomplete = result.first_incomplete or {**where, "reason": str(state.incomplete_reason)}
            continue
        if state.verdict is Verdict.INVALID:
            result.violation_count += 1
            if result.first_violation is None:
                result.first_violation = {
                    **where,
                    "categories": sorted({v.category.value for v in state.violations}),
                    "pairs": [[v.geom1, v.geom2, v.category.value, v.distance] for v in state.violations],
                }
        try:
            c = ctx.clearance(sample.q)
        except ClearanceIncomplete as exc:
            result.incomplete_count += 1
            result.first_incomplete = result.first_incomplete or {**where, "reason": str(exc)}
            continue
        except Exception as exc:  # noqa: BLE001
            result.error_count += 1
            result.errors.append(f"sample {sample.index} clearance: {type(exc).__name__}: {exc}")
            continue
        if result.criterion is None or c.criterion.distance < result.criterion.distance:
            result.criterion = c.criterion
            result.criterion_at = where
        if result.overall is None or c.overall.distance < result.overall.distance:
            result.overall = c.overall
    return result
