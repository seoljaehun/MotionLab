"""사례 하나의 Core 판정 묶음: 공식 정책 상태·구간 검사, 최소 여유 거리, 공개 FK.

- 상태·구간 판정은 공식 정책(``configs/collision/default.yaml``)의 Core ``CollisionChecker``다(spec FR-008, FR-014).
- 최소 여유 거리(research R14-1)는 판정 대상 쌍 전체의 거리에서 고정 쌍 2개를 뺀 최솟값이다. Core 단일 상태 검사는 최소 쌍 하나만
  알려 주므로, 같은 장면의 두 번째 ``CollisionChecker``를 margin = 보고 상한으로 만들어 한 번의 기구학 계산으로 모든 쌍의 거리를
  받는다(``violations``에 거리 ≤ 상한인 쌍이 모두 들어간다). 이 측정기는 판정에 쓰지 않으며 공식 정책 파일은 바꾸지 않는다.
- 고정 쌍은 자세와 무관하게 거리가 일정한 두 쌍이다(``specs/002-benchmark-path-execution/research.md`` R13, 2026-12-14 사용자 승인).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from motionlab_core import CollisionChecker, Simulation, load_scene
from motionlab_core.config import CollisionPolicyConfig, load_collision_policy
from motionlab_core.contracts import IntervalCheckResult, PairDistance, Pose, SceneDefinition, StateCheckResult, Verdict
from motionlab_core.scene import Scene, compose_scene

__all__ = ["FIXED_PAIRS", "CaseContext", "Clearance", "ClearanceIncomplete", "is_fixed_pair"]

# 002 research R13: 두 고정 쌍은 Core 판정과 전체 최소 거리에는 들어가고 기준 거리에서만 빠진다.
FIXED_PAIRS = frozenset({
    frozenset(("floor", "shoulder_link/0")),
    frozenset(("pose_base_proxy", "upper_arm_link/0")),
})


def is_fixed_pair(pair: PairDistance) -> bool:
    return frozenset((pair.geom1, pair.geom2)) in FIXED_PAIRS


@dataclass(frozen=True)
class Clearance:
    """관절 상태 하나의 거리. ``criterion``은 고정 쌍을 뺀 최소, ``overall``은 판정 대상 쌍 전체의 최소다."""

    criterion: PairDistance
    overall: PairDistance


class ClearanceIncomplete(Exception):
    """비유한 거리 등으로 여유 거리를 잴 수 없다. 통과로 보지 않는다."""


class CaseContext:
    """장면 하나에 대한 판정·FK. 컨텍스트 매니저로 쓰면 끝날 때 시뮬레이션 자원을 닫는다."""

    def __init__(self, scene: SceneDefinition, *, policy: CollisionPolicyConfig | None = None) -> None:
        self.policy = load_collision_policy() if policy is None else policy
        self.scene_definition = scene
        self._sim = Simulation(scene, collision_policy=self.policy)
        composed = compose_scene(scene)
        ranges = np.array(composed.info.joint_ranges, dtype=np.float64)
        ranges.flags.writeable = False
        self.joint_ranges = ranges
        p = self.policy
        meter_policy = CollisionPolicyConfig(
            margin_m=p.distance_report_max_m,
            max_joint_step_rad=p.max_joint_step_rad,
            max_samples=p.max_samples,
            distance_report_max_m=p.distance_report_max_m,
            source="motionlab_casegen clearance meter (판정에 쓰지 않음)",
        )
        self._meter = CollisionChecker(composed, policy=meter_policy)

    @classmethod
    def from_file(cls, path: str | Path, **kwargs: Any) -> CaseContext:
        return cls(load_scene(path), **kwargs)

    def __enter__(self) -> CaseContext:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @property
    def scene(self) -> Scene:
        return self._sim.scene

    @property
    def checker(self) -> CollisionChecker:
        """공식 정책의 Core 판정기."""
        return self._sim.collision

    def check_state(self, q: Any) -> StateCheckResult:
        return self.checker.check_state(q)

    def check_interval(self, start: Any, end: Any) -> IntervalCheckResult:
        return self.checker.check_interval(start, end)

    def pair_distances(self, q: Any) -> tuple[PairDistance, ...]:
        """판정 대상 쌍 가운데 거리가 보고 상한 이하인 모든 쌍의 거리."""
        result = self._meter.check_state(q)
        if result.verdict is Verdict.INCOMPLETE:
            raise ClearanceIncomplete(f"distance is not finite for some pair ({result.incomplete_reason})")
        return tuple(result.violations)

    def clearance(self, q: Any) -> Clearance:
        result = self._meter.check_state(q)
        if result.verdict is Verdict.INCOMPLETE or result.min_distance is None:
            raise ClearanceIncomplete(f"distance is not finite for some pair ({result.incomplete_reason})")
        criterion = None
        for pair in result.violations:  # margin = 보고 상한이므로 모든 유한 쌍
            if is_fixed_pair(pair):
                continue
            if criterion is None or pair.distance < criterion.distance:
                criterion = pair
        if criterion is None:
            raise ClearanceIncomplete("no checked pair outside the two fixed pairs")
        return Clearance(criterion=criterion, overall=result.min_distance)

    def tcp_pose(self, q: Any) -> Pose:
        return self._sim.kinematics.tcp_pose(q)

    def close(self) -> None:
        self._sim.close()
