"""Benchmark 정상 후보의 표본별 최소 여유 거리(research R5·R13)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import math

from motionlab_core import CollisionChecker, PairDistance

# research R13, 001 research R14, 2026-12-14 사용자 승인.
# 두 고정 쌍도 전체 최소 거리와 Core 충돌 판정에는 포함된다.
FIXED_PAIRS = frozenset({
    frozenset(("floor", "shoulder_link/0")),
    frozenset(("pose_base_proxy", "upper_arm_link/0")),
})


@dataclass(frozen=True)
class PathClearance:
    criterion: PairDistance
    overall: PairDistance


def measure_clearance(checker: CollisionChecker, samples: Iterable[Sequence[float]]) -> PathClearance:
    """기구학 재생에서 검사한 관절 표본으로 기준·전체 최소 거리를 계산한다."""
    pairs = [
        (pair.geom1, pair.geom2, frozenset((pair.geom1, pair.geom2)) in FIXED_PAIRS)
        for pair in checker.pairs.checked
    ]
    criterion = overall = None
    for positions in samples:
        for geom1, geom2, fixed in pairs:
            measured = checker.distance(geom1, geom2, positions)
            if not math.isfinite(measured.distance) or not all(math.isfinite(x) for x in measured.points.flat):
                raise ValueError(f"non-finite clearance for {geom1} / {geom2}")
            if overall is None or measured.distance < overall.distance:
                overall = measured
            if not fixed and (criterion is None or measured.distance < criterion.distance):
                criterion = measured
    if criterion is None or overall is None:
        raise ValueError("clearance requires at least one sample and one checked pair outside FIXED_PAIRS")
    return PathClearance(criterion, overall)
