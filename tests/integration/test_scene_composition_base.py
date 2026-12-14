"""T018: 베이스 원통 합성 뒤 Home 물리에서 base–shoulder_link 접촉이 없다 (research R4).

베이스 원통은 Home에서 shoulder_link capsule과 겹친다(research §확인한 환경: −0.0961 m). 그래서 접촉 제외가
없으면 물리 접촉이 생긴다. 이 시험은 겹침이 실제로 있음(시험이 의미 있음)과, 그런데도 물리 접촉이 없음을 함께 확인한다.
"""

from __future__ import annotations

import mujoco
import numpy as np
import pytest

from motionlab_core.contracts import BASE_PROXY, SceneDefinition
from motionlab_core.scene import compose_scene

PHYSICS_STEPS = 500  # 1.0 s (timestep 0.002 s)


@pytest.fixture(scope="module")
def composed():
    return compose_scene(SceneDefinition(name="default", base_proxy=BASE_PROXY.name))


def _body_name(model: mujoco.MjModel, geom_id: int) -> str:
    return model.body(model.geom_bodyid[geom_id]).name


def _home_data(composed) -> mujoco.MjData:
    model = composed.model
    data = mujoco.MjData(model)
    data.qpos[:] = composed.scene.initial_joint_positions
    data.ctrl[:] = composed.scene.initial_joint_positions
    mujoco.mj_forward(model, data)
    return data


def _base_shoulder_contacts(model: mujoco.MjModel, data: mujoco.MjData) -> list[tuple[str, str]]:
    pairs = []
    for c in data.contact[: data.ncon]:
        bodies = {_body_name(model, c.geom1), _body_name(model, c.geom2)}
        if bodies == {"base", "shoulder_link"}:
            pairs.append((model.geom(c.geom1).name, model.geom(c.geom2).name))
    return pairs


def test_base_proxy_cylinder_added_to_base_body(composed):
    model = composed.model
    geom = model.geom(BASE_PROXY.name)
    assert model.body(geom.bodyid[0]).name == "base"
    assert geom.type[0] == mujoco.mjtGeom.mjGEOM_CYLINDER
    np.testing.assert_array_equal(geom.size[:2], [BASE_PROXY.radius, BASE_PROXY.half_height])
    np.testing.assert_array_equal(geom.pos, BASE_PROXY.local_center)
    np.testing.assert_array_equal(geom.quat, BASE_PROXY.local_quaternion)
    assert geom.contype[0] != 0 or geom.conaffinity[0] != 0  # 충돌 형상으로 동작


def test_initial_state_defaults_to_home(composed):
    np.testing.assert_array_equal(
        composed.scene.initial_joint_positions, [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
    )


def test_base_proxy_overlaps_shoulder_at_home(composed):
    """전제 확인: 겹침이 있으므로 접촉 제외가 없으면 접촉이 생긴다."""
    model = composed.model
    data = _home_data(composed)
    proxy = model.geom(BASE_PROXY.name).id
    shoulder = [g for g in range(model.ngeom) if _body_name(model, g) == "shoulder_link" and model.geom_contype[g]]
    assert shoulder, "shoulder_link has no collision geom"
    fromto = np.zeros(6)
    min_dist = min(mujoco.mj_geomDistance(model, data, proxy, g, 1.0, fromto) for g in shoulder)
    assert min_dist < 0.0


def test_no_base_shoulder_contact_at_home(composed):
    data = _home_data(composed)
    assert _base_shoulder_contacts(composed.model, data) == []


def test_no_base_shoulder_contact_while_holding_home(composed):
    model = composed.model
    data = _home_data(composed)
    for _ in range(PHYSICS_STEPS):
        mujoco.mj_step(model, data)
        assert _base_shoulder_contacts(model, data) == []


def test_original_robot_has_no_base_collision_geom():
    """원본 모델에는 base 충돌 형상이 없다(research R4: 원본 거동 보존의 근거)."""
    from motionlab_core.model import ORIGINAL_SCENE_XML

    original = mujoco.MjModel.from_xml_path(str(ORIGINAL_SCENE_XML))
    base_geoms = [g for g in range(original.ngeom) if _body_name(original, g) == "base"]
    assert all(original.geom_contype[g] == 0 and original.geom_conaffinity[g] == 0 for g in base_geoms)
