"""승인 후보 거리의 예외 및 비교를 독립 기준으로 검증한다(research R13)."""

from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from motionlab_benchmark.clearance import measure_clearance
from motionlab_core import CollisionChecker, PairDistance, load_scene
from motionlab_core.scene import compose_scene


@pytest.mark.parametrize(
    ("labels", "expected", "atol"),
    [
        (("floor", "shoulder_link/0"), 0.003, 1e-9),  # 원본 MJCF 치수 계산
        (("pose_base_proxy", "upper_arm_link/0"), 0.003899, 0.5e-6),  # 001 R14, mm 소수 셋째 자리 반올림
    ],
)
def test_fixed_pair_distance_at_multiple_joint_states(default_scene_path, labels, expected, atol):
    composed = compose_scene(load_scene(default_scene_path))
    checker = CollisionChecker(composed)
    bounds = np.asarray(composed.info.joint_ranges)
    rng = np.random.default_rng(8046)
    for positions in rng.uniform(bounds[:, 0], bounds[:, 1], size=(64, 6)):
        assert checker.distance(*labels, positions).distance == pytest.approx(expected, abs=atol, rel=0)


@pytest.mark.parametrize(
    "closest_pair",
    [
        ("pose_base_proxy", "upper_arm_link/1"),
        ("floor", "forearm_link/0"),
        ("obstacle", "wrist_3_link/0"),
        ("upper_arm_link/0", "wrist_3_link/0"),
    ],
)
def test_clearance_uses_all_samples_and_skips_only_fixed_pairs(closest_pair):
    # 1 m 반지름 구 두 개가 x축 위에 있다. 각 중심 거리에서 지름 2 m를 빼면 표면 간격이다.
    pairs = [
        ("shoulder_link/0", "floor", "floor", (2.003, 2.003)),
        ("pose_base_proxy", "upper_arm_link/0", "base", (2.004, 2.004)),
        ("pose_base_proxy", "upper_arm_link/1", "base", (2.080, 2.035)),
        ("floor", "forearm_link/0", "floor", (2.040, 2.032)),
        ("obstacle", "wrist_3_link/0", "obstacle", (2.029, 2.031)),
        ("upper_arm_link/0", "wrist_3_link/0", "self", (2.038, 2.036)),
    ]
    lookup = {(a, b): (category, centers) for a, b, category, centers in pairs}
    checker = Mock(spec=CollisionChecker)
    checker.pairs.checked = [SimpleNamespace(geom1=a, geom2=b) for a, b, _, _ in pairs]

    def distance(a, b, positions):
        category, centers = lookup[a, b]
        sample = positions[0]
        center = 2.025 if (a, b) == closest_pair and sample == 1 else centers[sample]
        return PairDistance(a, b, category, center - 2, [[1, 0, 0], [center - 1, 0, 0]])

    checker.distance.side_effect = distance
    result = measure_clearance(checker, [[0] * 6, [1] * 6])
    assert result.criterion.distance == pytest.approx(0.025)
    assert (result.criterion.geom1, result.criterion.geom2) == closest_pair
    assert result.overall.distance == pytest.approx(0.003)
    assert (result.overall.geom1, result.overall.geom2) == ("shoulder_link/0", "floor")
