"""T016: 원본 UR5e 모델 읽기와 ModelId (spec US1, data-model §식별자, research R2).

기대값은 원본 `ur5e.xml`의 값이다(출처를 각 상수에 표기). 모델 정보는 `motionlab_core.model`이 컴파일한
MjModel에서 읽은 값이어야 하므로, 같은 원본을 MuJoCo로 직접 컴파일한 값과도 대조한다.
"""

from __future__ import annotations

import hashlib
import re

import mujoco
import numpy as np
import pytest

from motionlab_core.contracts import JOINT_COUNT, JOINT_NAMES, MENAGERIE_COMMIT, ModelId
from motionlab_core.model import ORIGINAL_ROBOT_XML, ORIGINAL_SCENE_XML, compute_model_id, load_robot_model

# 출처: third_party/menagerie/universal_robots_ur5e/ur5e.xml
#  - joint 이름은 `<액추에이터 이름>_joint`, 순서 J1→J6 (data-model §관절 순서)
#  - 범위: class ur5e `range="-6.28319 6.28319"`, size3_limited(elbow) `range="-3.1415 3.1415"`
#  - ctrlrange: class ur5e `-6.2831 6.2831`, size3_limited(elbow) `-3.1415 3.1415`
#  - keyframe home: qpos = ctrl = `-1.5708 -1.5708 1.5708 -1.5708 -1.5708 0`
EXPECTED_JOINTS = tuple(f"{name}_joint" for name in JOINT_NAMES)
EXPECTED_JOINT_RANGES = np.array(
    [
        [-6.28319, 6.28319],
        [-6.28319, 6.28319],
        [-3.1415, 3.1415],
        [-6.28319, 6.28319],
        [-6.28319, 6.28319],
        [-6.28319, 6.28319],
    ]
)
EXPECTED_CTRL_RANGES = np.array(
    [
        [-6.2831, 6.2831],
        [-6.2831, 6.2831],
        [-3.1415, 3.1415],
        [-6.2831, 6.2831],
        [-6.2831, 6.2831],
        [-6.2831, 6.2831],
    ]
)
EXPECTED_HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
TCP_SITE = "attachment_site"


@pytest.fixture(scope="module")
def info():
    return load_robot_model()


@pytest.fixture(scope="module")
def direct_model() -> mujoco.MjModel:
    """비교 기준: 원본 scene.xml을 MuJoCo로 직접 컴파일한 모델."""
    return mujoco.MjModel.from_xml_path(str(ORIGINAL_SCENE_XML))


def test_original_paths_point_to_menagerie(menagerie_dir):
    robot_dir = menagerie_dir / "universal_robots_ur5e"
    assert ORIGINAL_SCENE_XML == robot_dir / "scene.xml"
    assert ORIGINAL_ROBOT_XML == robot_dir / "ur5e.xml"


def test_six_joints_in_order_with_ranges(info, direct_model):
    assert JOINT_COUNT == 6
    assert tuple(info.joint_names) == EXPECTED_JOINTS
    np.testing.assert_array_equal(info.joint_ranges, EXPECTED_JOINT_RANGES)
    # 모델에서 읽은 값인지 확인
    direct_names = tuple(direct_model.joint(i).name for i in range(direct_model.njnt))
    assert direct_names == EXPECTED_JOINTS
    np.testing.assert_array_equal(info.joint_ranges, direct_model.jnt_range)


def test_six_position_actuators_map_to_joints_with_ctrlrange(info, direct_model):
    assert tuple(info.actuator_names) == JOINT_NAMES
    assert tuple(info.actuator_joint_names) == EXPECTED_JOINTS
    np.testing.assert_array_equal(info.ctrl_ranges, EXPECTED_CTRL_RANGES)
    assert direct_model.nu == 6
    for i in range(direct_model.nu):
        # 위치 액추에이터: 관절 transmission, 고정 gain, affine bias(bias = −kp·q − kv·qd)
        assert direct_model.actuator_trntype[i] == mujoco.mjtTrn.mjTRN_JOINT
        assert direct_model.actuator_trnid[i, 0] == i
        assert direct_model.actuator_gaintype[i] == mujoco.mjtGain.mjGAIN_FIXED
        assert direct_model.actuator_biastype[i] == mujoco.mjtBias.mjBIAS_AFFINE
        assert direct_model.actuator_biasprm[i, 1] == -direct_model.actuator_gainprm[i, 0]
        assert direct_model.actuator_ctrllimited[i]


def test_home_keyframe(info, direct_model):
    np.testing.assert_array_equal(info.home_qpos, EXPECTED_HOME)
    np.testing.assert_array_equal(info.home_ctrl, EXPECTED_HOME)
    assert direct_model.nkey == 1
    assert direct_model.key(0).name == "home"


def test_tcp_site(info, direct_model):
    assert info.tcp_site == TCP_SITE
    site = direct_model.site(TCP_SITE)
    assert direct_model.body(site.bodyid[0]).name == "wrist_3_link"


def test_timestep_read_from_model(info, direct_model):
    assert info.timestep == direct_model.opt.timestep


def test_info_arrays_are_read_only(info):
    for arr in (info.joint_ranges, info.ctrl_ranges, info.home_qpos, info.home_ctrl):
        with pytest.raises(ValueError):
            arr[0] = 0.0


def test_model_id_format_and_content(info, menagerie_dir):
    model_id = compute_model_id()
    assert isinstance(model_id, ModelId)
    assert re.fullmatch(r"menagerie/universal_robots_ur5e@[0-9a-f]{40}\+sha256:[0-9a-f]{12}", str(model_id))
    digest = hashlib.sha256((menagerie_dir / "universal_robots_ur5e" / "ur5e.xml").read_bytes()).hexdigest()[:12]
    assert str(model_id) == f"menagerie/universal_robots_ur5e@{MENAGERIE_COMMIT}+sha256:{digest}"
    assert info.model_id == model_id


def test_model_id_is_stable():
    assert compute_model_id() == compute_model_id()
