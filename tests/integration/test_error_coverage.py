"""T057: 잘못된 입력 종류별 오류 구분 (spec SC-008, data-model §오류).

SC-008이 나열한 입력 위반 6종(차원 불일치, 비유한 값, 범위 위반, 모델·장면 불일치, 잘못된 장면 정의,
잘못된 설정)마다 대표 사례 하나가 `CoreError`를 올리고, 6종의 오류 코드가 서로 다름을 확인한다.
각 위반의 세부 경우는 기능별 시험(test_kinematics, test_simulation_lifecycle, test_scene_composition*,
test_run_config)이 다룬다. 여기서는 종류별로 빠짐이 없고 코드가 겹치지 않는지만 본다.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, load_scene
from motionlab_core.config import load_run_config
from motionlab_core.contracts import BASE_PROXY, JointState, SceneDefinition
from motionlab_core.errors import ErrorCode

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])

# SC-008 입력 위반 종류 → 기대 오류 코드 (data-model §오류)
EXPECTED_CODES = {
    "dimension_mismatch": ErrorCode.DIMENSION_MISMATCH,
    "non_finite": ErrorCode.NON_FINITE,
    "out_of_range": ErrorCode.OUT_OF_RANGE,
    "model_scene_mismatch": ErrorCode.MODEL_SCENE_MISMATCH,
    "invalid_scene": ErrorCode.INVALID_SCENE,
    "invalid_config": ErrorCode.INVALID_CONFIG,
}


@pytest.fixture(scope="module")
def sim(default_scene_path):
    s = Simulation(load_scene(default_scene_path))
    yield s
    s.close()


def _cases(sim: Simulation, fixtures_dir: Path) -> dict[str, Callable[[], object]]:
    """종류별 대표 사례. 각 호출은 CoreError를 올려야 한다."""

    def foreign_scene_state() -> None:
        other = SceneDefinition(name="other", base_proxy=BASE_PROXY.name)
        with Simulation(other) as o:
            foreign = o.scene.scene_id
        sim.set_joint_state(JointState(model_id=sim.scene.model_id, scene_id=foreign, positions=HOME))

    return {
        "dimension_mismatch": lambda: sim.kinematics.tcp_pose(np.zeros(5)),
        "non_finite": lambda: sim.kinematics.tcp_pose(np.array([0.0, np.nan, 0.0, 0.0, 0.0, 0.0])),
        "out_of_range": lambda: sim.kinematics.tcp_pose(np.array([0.0, 0.0, 3.2, 0.0, 0.0, 0.0])),  # elbow ±3.1415
        "model_scene_mismatch": foreign_scene_state,
        "invalid_scene": lambda: load_scene(fixtures_dir / "scenes" / "invalid_obstacle_unknown_shape.yaml"),
        "invalid_config": lambda: load_run_config(fixtures_dir / "runs" / "invalid_unknown_key.yaml"),
    }


def test_every_sc008_kind_has_a_case(sim, fixtures_dir):
    assert set(_cases(sim, fixtures_dir)) == set(EXPECTED_CODES)


@pytest.mark.parametrize("kind", list(EXPECTED_CODES))
def test_each_kind_raises_its_code(sim, fixtures_dir, kind):
    with pytest.raises(CoreError) as exc:
        _cases(sim, fixtures_dir)[kind]()
    assert exc.value.code is EXPECTED_CODES[kind]


def test_codes_are_distinct():
    codes = list(EXPECTED_CODES.values())
    assert len(set(codes)) == len(codes)
