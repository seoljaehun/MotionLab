"""T028: 장애물 장면 합성과 장면 전환 (spec US3, data-model §장면·§Scene, core-api ``switch_scene``).

- 장애물은 World에 붙은 정적 충돌 geom이다(이름·위치·자세·크기 = 정의 값).
- 불러온 장면은 충돌 형상 목록(이름, 소속 body, 범주 ``GeomCategory``)을 ``Scene.collision_geoms``로 갖는다.
- 겹침(로봇·장애물·베이스 원통)은 로드 오류가 아니다. 판정은 US4(T036)가 한다.
- ``switch_scene``은 PAUSED에서만 되고, 새 장면의 초기 상태로 reset한다(time = 0).
"""

from __future__ import annotations

from pathlib import Path

import mujoco
import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, SimulationStatus, load_scene
from motionlab_core.contracts import BASE_PROXY, GeomCategory, SceneDefinition
from motionlab_core.errors import ErrorCode
from motionlab_core.scene import compose_scene

HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
ROBOT_LINK_BODIES = {
    "shoulder_link",
    "upper_arm_link",
    "forearm_link",
    "wrist_1_link",
    "wrist_2_link",
    "wrist_3_link",
}
MJ_TYPE = {
    "box": mujoco.mjtGeom.mjGEOM_BOX,
    "cylinder": mujoco.mjtGeom.mjGEOM_CYLINDER,
    "sphere": mujoco.mjtGeom.mjGEOM_SPHERE,
}
GEOM_DISTANCE_MAX = 1.0  # m, mj_geomDistance 탐색 상한(겹침 전제 확인용)


@pytest.fixture(scope="module")
def scenes_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "scenes"


@pytest.fixture(scope="module")
def three_shapes(scenes_dir):
    return load_scene(scenes_dir / "valid_three_shapes.yaml")


@pytest.fixture(scope="module")
def composed(three_shapes):
    return compose_scene(three_shapes)


@pytest.fixture
def sim(default_scene_path):
    s = Simulation(load_scene(default_scene_path))
    yield s
    s.close()


def _is_collision(model: mujoco.MjModel, g: int) -> bool:
    return bool(model.geom_contype[g] or model.geom_conaffinity[g])


def _initial_data(composed) -> mujoco.MjData:
    model = composed.model
    data = mujoco.MjData(model)
    data.qpos[:] = composed.scene.initial_joint_positions
    mujoco.mj_forward(model, data)
    return data


def _min_distance(model, data, geom: int, others) -> float:
    fromto = np.zeros(6)
    return min(mujoco.mj_geomDistance(model, data, geom, o, GEOM_DISTANCE_MAX, fromto) for o in others)


def _geom_signature(model: mujoco.MjModel) -> list[tuple]:
    return [
        (
            model.geom(g).name,
            int(model.geom_type[g]),
            int(model.geom_bodyid[g]),
            tuple(model.geom_size[g]),
            tuple(model.geom_pos[g]),
            tuple(model.geom_quat[g]),
            int(model.geom_contype[g]),
            int(model.geom_conaffinity[g]),
        )
        for g in range(model.ngeom)
    ]


# --- 장애물 합성 -------------------------------------------------------------


def test_obstacles_are_static_world_collision_geoms(composed, three_shapes, tolerances):
    model = composed.model
    for ob in three_shapes.obstacles:
        geom = model.geom(ob.name)
        g = geom.id
        assert model.geom_bodyid[g] == 0, f"{ob.name} must belong to the world body"
        assert model.geom_type[g] == MJ_TYPE[ob.shape.value]
        assert _is_collision(model, g)
        n = ob.size.shape[0]
        np.testing.assert_array_equal(model.geom_size[g][:n], ob.size)
        np.testing.assert_allclose(model.geom_pos[g], ob.position, rtol=0, atol=tolerances.roundtrip_abs)
        np.testing.assert_allclose(model.geom_quat[g], ob.orientation, rtol=0, atol=tolerances.roundtrip_abs)


def test_obstacle_world_pose_matches_definition(composed, three_shapes, tolerances):
    """World body 아래이므로 계산된 World 자세도 정의 값과 같다."""
    model = composed.model
    data = _initial_data(composed)
    for ob in three_shapes.obstacles:
        g = model.geom(ob.name).id
        np.testing.assert_allclose(data.geom_xpos[g], ob.position, rtol=0, atol=tolerances.roundtrip_abs)
        expected = np.zeros(9)
        mujoco.mju_quat2Mat(expected, ob.orientation)
        np.testing.assert_allclose(data.geom_xmat[g], expected, rtol=0, atol=tolerances.roundtrip_abs)


def test_obstacles_do_not_add_bodies_or_joints(composed, default_scene_path):
    base = compose_scene(load_scene(default_scene_path)).model
    assert composed.model.nbody == base.nbody
    assert composed.model.njnt == base.njnt
    assert composed.model.nq == base.nq
    assert composed.model.ngeom == base.ngeom + 3


def test_initial_joint_positions_from_definition(composed, three_shapes):
    np.testing.assert_array_equal(composed.scene.initial_joint_positions, three_shapes.initial_joint_positions)


def test_same_definition_twice_gives_identical_geoms_and_scene_id(scenes_dir):
    path = scenes_dir / "valid_three_shapes.yaml"
    a = compose_scene(load_scene(path))
    b = compose_scene(load_scene(path))
    assert _geom_signature(a.model) == _geom_signature(b.model)
    assert a.scene.scene_id == b.scene.scene_id


# --- 충돌 형상 목록(범주) ------------------------------------------------------


def test_collision_geoms_cover_every_collision_geom_once(composed):
    model = composed.model
    listed = [cg.name for cg in composed.scene.collision_geoms]
    named = [model.geom(g).name for g in range(model.ngeom) if _is_collision(model, g)]
    assert len(listed) == len(named)
    assert sorted(n for n in listed if n) == sorted(n for n in named if n)


def test_collision_geom_categories(composed, three_shapes):
    by_name = {cg.name: cg for cg in composed.scene.collision_geoms if cg.name}
    assert by_name["floor"].category is GeomCategory.FLOOR
    assert by_name["floor"].body == "world"
    assert by_name[BASE_PROXY.name].category is GeomCategory.BASE_PROXY
    assert by_name[BASE_PROXY.name].body == "base"
    for ob in three_shapes.obstacles:
        assert by_name[ob.name].category is GeomCategory.OBSTACLE
        assert by_name[ob.name].body == "world"
    robot = [cg for cg in composed.scene.collision_geoms if cg.category is GeomCategory.ROBOT_LINK]
    assert robot
    assert {cg.body for cg in robot} <= ROBOT_LINK_BODIES
    counts = {c: sum(cg.category is c for cg in composed.scene.collision_geoms) for c in GeomCategory}
    assert counts[GeomCategory.FLOOR] == 1
    assert counts[GeomCategory.BASE_PROXY] == 1
    assert counts[GeomCategory.OBSTACLE] == 3


def test_default_scene_has_no_obstacle_category(default_scene_path):
    scene = compose_scene(load_scene(default_scene_path)).scene
    assert not [cg for cg in scene.collision_geoms if cg.category is GeomCategory.OBSTACLE]


# --- 겹침은 로드 오류가 아니다 -------------------------------------------------


def test_obstacle_overlapping_robot_at_initial_state_loads(scenes_dir):
    composed = compose_scene(load_scene(scenes_dir / "valid_obstacle_overlaps_robot.yaml"))
    model = composed.model
    data = _initial_data(composed)
    blocker = model.geom("blocker").id
    robot_ids = [
        g
        for g in range(model.ngeom)
        if _is_collision(model, g) and model.body(model.geom_bodyid[g]).name in ROBOT_LINK_BODIES
    ]
    assert robot_ids
    assert _min_distance(model, data, blocker, robot_ids) < 0.0  # 전제: 실제로 겹친다
    np.testing.assert_array_equal(composed.scene.initial_joint_positions, HOME)
    with Simulation(load_scene(scenes_dir / "valid_obstacle_overlaps_robot.yaml")) as s:
        assert s.status is SimulationStatus.PAUSED


def test_obstacles_overlapping_each_other_and_base_proxy_load(scenes_dir):
    composed = compose_scene(load_scene(scenes_dir / "valid_obstacles_overlap_each_other_and_base.yaml"))
    model = composed.model
    data = _initial_data(composed)
    assert _min_distance(model, data, model.geom("pair_a").id, [model.geom("pair_b").id]) < 0.0
    assert _min_distance(model, data, model.geom("near_base").id, [model.geom(BASE_PROXY.name).id]) < 0.0


# --- switch_scene -------------------------------------------------------------


def test_switch_scene_when_paused_resets_to_new_initial_state(sim, three_shapes):
    old_id = sim.scene.scene_id
    sim.step(50)
    assert sim.time() > 0.0
    sim.switch_scene(three_shapes)
    assert sim.status is SimulationStatus.PAUSED
    assert sim.scene.scene_id != old_id
    assert sim.scene.definition == three_shapes
    assert sim.time() == 0.0
    state = sim.joint_state()
    assert state.scene_id == sim.scene.scene_id
    np.testing.assert_array_equal(state.positions, three_shapes.initial_joint_positions)
    np.testing.assert_array_equal(state.velocities, np.zeros(6))
    assert [cg.name for cg in sim.scene.collision_geoms if cg.category is GeomCategory.OBSTACLE] == [
        "table",
        "post",
        "ball",
    ]


def test_switch_scene_matches_fresh_simulation(sim, three_shapes):
    sim.step(10)
    sim.switch_scene(three_shapes)
    with Simulation(three_shapes) as fresh:
        assert sim.scene.scene_id == fresh.scene.scene_id
        np.testing.assert_array_equal(sim.snapshot().physics_state, fresh.snapshot().physics_state)
        sim.step(20)
        fresh.step(20)
        np.testing.assert_array_equal(sim.snapshot().physics_state, fresh.snapshot().physics_state)
        a, b = sim.kinematics.tcp_pose(), fresh.kinematics.tcp_pose()
        np.testing.assert_array_equal(a.position, b.position)
        np.testing.assert_array_equal(a.quaternion, b.quaternion)


def test_switch_scene_back_to_default(sim, three_shapes, default_scene_path):
    default_id = sim.scene.scene_id
    sim.switch_scene(three_shapes)
    sim.switch_scene(load_scene(default_scene_path))
    assert sim.scene.scene_id == default_id
    np.testing.assert_array_equal(sim.joint_state().positions, HOME)
    assert not [cg for cg in sim.scene.collision_geoms if cg.category is GeomCategory.OBSTACLE]


def test_old_snapshot_rejected_after_switch(sim, three_shapes):
    snap = sim.snapshot()
    sim.switch_scene(three_shapes)
    with pytest.raises(CoreError) as ei:
        sim.restore(snap)
    assert ei.value.code is ErrorCode.MODEL_SCENE_MISMATCH


def test_switch_scene_while_running_is_invalid_state(sim, three_shapes):
    old_scene = sim.scene
    sim.run()
    try:
        with pytest.raises(CoreError) as ei:
            sim.switch_scene(three_shapes)
        assert ei.value.code is ErrorCode.INVALID_STATE
        assert sim.status is SimulationStatus.RUNNING
        assert sim.scene is old_scene
    finally:
        sim.pause()
    assert sim.scene is old_scene
    t = sim.time()
    sim.step(1)
    assert sim.time() > t  # 기존 상태에서 계속(reset되지 않음)
    assert sim.joint_state().scene_id == old_scene.scene_id


def test_switch_scene_with_invalid_definition_keeps_current_scene(sim):
    sim.step(5)
    before = sim.snapshot()
    old_scene = sim.scene
    bad = SceneDefinition(
        name="bad",
        base_proxy=BASE_PROXY.name,
        initial_joint_positions=[7.0, -1.5708, 1.5708, -1.5708, -1.5708, 0.0],
    )
    with pytest.raises(CoreError) as ei:
        sim.switch_scene(bad)
    assert ei.value.code is ErrorCode.INVALID_SCENE
    assert sim.scene is old_scene
    np.testing.assert_array_equal(sim.snapshot().physics_state, before.physics_state)
    assert sim.time() == before.sim_time


def test_switch_scene_rejects_non_definition(sim):
    with pytest.raises(CoreError) as ei:
        sim.switch_scene("three-shapes")  # type: ignore[arg-type]
    assert ei.value.code is ErrorCode.INVALID_INPUT
