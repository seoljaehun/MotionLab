"""T013·T019: 세션 상태와 기본 모델 (specs/003-windows-integration/data-model.md §StateSnapshot, research R4)."""

import hashlib
import threading
from dataclasses import replace

import mujoco
import numpy as np
import pytest

from motionlab_core.collision import CollisionChecker
from motionlab_core.contracts import JointState
from motionlab_core.scene import compose_scene, load_scene
from motionlab_core.service.base_model import build_base_model
from motionlab_core.service.catalog import RequestError, load_catalog
from motionlab_core.service.config import load_service_config
from motionlab_core.service.session import Session
from motionlab_protocol.messages import validate_message
from tests.reference.ref_kinematics import quat_wxyz_to_matrix, ref_tcp_pose

Q_FREE = np.array([0.3, -1.2, 1.1, -0.8, 0.5, 0.2])
Q_FLOOR = np.array([0.0, 0.6, 0.0, 0.0, 0.0, 0.0])


@pytest.fixture(scope="module")
def config():
    return load_service_config()


@pytest.fixture(scope="module")
def catalog(config):
    return load_catalog(config)


@pytest.fixture
def session(config, catalog):
    with Session(replace(config, initial_scene="scene/three-obstacles"), catalog) as session:
        yield session


def set_joints(session, positions):
    scene = session.simulation.scene
    session.simulation.set_joint_state(JointState(scene.model_id, scene.scene_id, positions))


def assert_tcp_matches_reference(snapshot, tolerances):
    position, rotation = ref_tcp_pose(np.array(snapshot["positions"]))
    tcp = snapshot["tcp"]
    assert np.linalg.norm(np.array(tcp["position"]) - position) <= tolerances.fk_position_m
    relative = quat_wxyz_to_matrix(np.array(tcp["quaternion"])).T @ rotation
    skew = np.array([relative[2, 1] - relative[1, 2], relative[0, 2] - relative[2, 0],
                     relative[1, 0] - relative[0, 1]])
    assert np.arctan2(np.linalg.norm(skew) / 2, (np.trace(relative) - 1) / 2) <= tolerances.fk_orientation_rad
    roll, pitch, yaw = tcp["rpy"]
    (cr, sr), (cp, sp), (cy, sy) = ((np.cos(a), np.sin(a)) for a in (roll, pitch, yaw))
    from_rpy = (np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]) @ np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
                @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]]))
    np.testing.assert_allclose(from_rpy, rotation, atol=1e-8)


@pytest.mark.parametrize("positions", [None, Q_FREE, Q_FLOOR], ids=["home", "free", "floor"])
def test_snapshot_matches_reference_tcp_and_state_check(session, configs_dir, tolerances, positions):
    if positions is not None:
        set_joints(session, positions)
    snapshot = session.snapshot()
    validate_message(snapshot)
    if positions is not None:
        assert snapshot["positions"] == positions.tolist()
    assert snapshot["velocities"] == [0.0] * 6 and snapshot["sim_time_s"] == 0.0
    assert snapshot["execution"] is None
    assert_tcp_matches_reference(snapshot, tolerances)

    composed = compose_scene(load_scene(configs_dir / "scenes" / "three-obstacles.yaml"))
    expected = CollisionChecker(composed).check_state(snapshot["positions"])
    check = snapshot["check"]
    assert check["verdict"] == expected.verdict.value
    assert [(p["geom1"], p["geom2"], p["category"], p["distance"]) for p in check["violations"]] == [
        (p.geom1, p.geom2, p.category.value, p.distance) for p in expected.violations]
    assert check["min_distance"]["distance"] == expected.min_distance.distance
    assert snapshot["scene_id"] == str(composed.scene.scene_id)
    assert snapshot["model_id"] == str(composed.scene.model_id)


def test_sequence_increases_from_one(session):
    assert [session.snapshot()["seq"] for _ in range(3)] == [1, 2, 3]


def test_values_come_from_one_joint_state_while_joints_change(session, tolerances):
    done = threading.Event()

    def move():
        while not done.is_set():
            set_joints(session, Q_FREE)
            set_joints(session, Q_FLOOR)

    mover = threading.Thread(target=move)
    mover.start()
    try:
        snapshots = [session.snapshot() for _ in range(60)]
    finally:
        done.set()
        mover.join()
    checker = CollisionChecker(compose_scene(session.simulation.scene.definition))
    for snapshot in snapshots:
        assert_tcp_matches_reference(snapshot, tolerances)
        expected = checker.check_state(snapshot["positions"])
        assert snapshot["check"]["verdict"] == expected.verdict.value
        assert snapshot["check"]["min_distance"]["distance"] == expected.min_distance.distance


def test_scene_message_carries_the_definition(session):
    message = session.scene_message()
    validate_message(message)
    assert (message["scene_key"], message["edited"]) == ("scene/three-obstacles", False)
    assert message["scene_id"] == session.snapshot()["scene_id"]
    table = message["definition"]["obstacles"][0]
    assert table == dict(name="table", shape="box", position=[0.5, 0.0, 0.2], orientation=[1.0, 0.0, 0.0, 0.0],
                         orientation_rpy=[0.0, 0.0, 0.0], size=[0.2, 0.3, 0.2])


def test_unknown_initial_scene_is_rejected(config, catalog):
    with pytest.raises(RequestError, match="NOT_FOUND"):
        Session(replace(config, initial_scene="scene/none"), catalog)


def test_close_releases_the_simulation(config, catalog):
    session = Session(config, catalog)
    session.close()
    session.close()
    assert session.simulation.status.value == "CLOSED"


def test_base_model_is_reproducible_and_has_no_obstacles():
    first, second = build_base_model(), build_base_model()
    assert first.sha256 == second.sha256 == hashlib.sha256(first.data).hexdigest()
    model = mujoco.MjModel.from_binary_path("base.mjb", {"base.mjb": first.data})
    world = [model.geom(i).name for i in range(model.ngeom) if model.geom_bodyid[i] == 0]
    assert world == ["floor"]
    assert model.geom("pose_base_proxy").type[0] == mujoco.mjtGeom.mjGEOM_CYLINDER
