"""자세와 관계없이 거리가 일정한 형상쌍 두 개의 거리를 Core와 독립된 기준값으로 확인한다."""

import numpy as np
import pytest

from motionlab_core import CollisionChecker, load_scene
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
