"""T030: 장면·장애물·관절 명령 (specs/003-windows-integration/contracts/protocol.md §명령, spec SC-005, SC-014)."""

import math
from dataclasses import replace

import numpy as np
import pytest
import yaml

from motionlab_core.collision import CollisionChecker
from motionlab_core.contracts import JointState
from motionlab_core.errors import CoreError
from motionlab_core.scene import compose_scene, load_scene
from motionlab_core.service.catalog import Catalog, CatalogScene, RequestError, load_catalog
from motionlab_core.service.config import BenchmarkConfig, load_service_config
from motionlab_core.service.session import Session

KEY = "scene/three-obstacles"
HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]  # configs/scenes/three-obstacles.yaml
Q = [0.3, -1.2, 1.1, -0.8, 0.5, 0.2]
TABLE = dict(name="table", position=[0.5, 0.0, 0.2], orientation_rpy=[0.0, 0.0, 0.0], size=[0.2, 0.3, 0.2])
BROKEN = CatalogScene("scene/broken", "broken", "scenes", error=dict(code="INVALID_SCENE", message="bad size"))


@pytest.fixture(scope="module")
def parts(fixtures_dir):
    # Benchmark 사례는 시험 카탈로그(005 T012: E01 사례 교체, 검증 의도는 같음)
    benchmark = BenchmarkConfig(fixtures_dir / "benchmark-gen" / "catalogs" / "catalog.yaml")
    config = replace(load_service_config(), benchmark=benchmark)
    catalog = load_catalog(config)
    return replace(config, initial_scene=KEY), Catalog((*catalog.scenes, BROKEN), catalog.paths)


@pytest.fixture
def session(parts):
    with Session(*parts) as session:
        yield session


def scene_id(session):
    return session.scene_message()["scene_id"]


def set_joints(session, positions=Q):
    return session.apply("set_joints", dict(scene_id=scene_id(session), positions=positions))


def edit(session, **changes):
    return session.apply("edit_obstacle", {**TABLE, "scene_id": scene_id(session), **changes})


def observed(session):
    state = session.snapshot()
    del state["seq"], state["captured_at"]
    return session.scene_message(), state


def advance_time(session):
    """Leave the session with a moving arm at a non-zero time."""
    session.simulation.step(5)
    state = session.simulation.joint_state()
    session.simulation.set_joint_state(replace(state, positions=np.array(Q), velocities=np.full(6, 0.1),
                                               accelerations=None))


def test_select_scene_starts_from_its_initial_state(session, parts):
    advance_time(session)
    assert session.apply("select_scene", dict(key="case/single-obstacle/arc-detour")) is True
    message, state = observed(session)
    entry = parts[1].scene("case/single-obstacle/arc-detour")
    assert (message["scene_key"], message["scene_id"], message["edited"]) == (entry.key, entry.scene_id, False)
    assert state["scene_id"] == entry.scene_id
    assert state["sim_time_s"] == 0.0 and state["velocities"] == [0.0] * 6
    assert session.apply("select_scene", dict(key=KEY)) is True
    assert observed(session)[1]["positions"] == HOME


def test_selecting_the_same_scene_undoes_edits(session):
    original = observed(session)
    set_joints(session)
    edit(session, position=[0.6, 0.1, 0.2])
    assert session.scene_message()["edited"] is True
    session.apply("select_scene", dict(key=KEY))
    assert observed(session) == original


@pytest.mark.parametrize("changes", [
    dict(position=[0.6, 0.1, 0.2]), dict(orientation_rpy=[0.0, 0.0, 1.0]), dict(size=[0.1, 0.3, 0.2]),
], ids=["position", "orientation", "size"])
def test_editing_back_to_the_listed_scene_is_not_edited(session, changes):
    original = scene_id(session)
    edit(session, **changes)
    assert session.scene_message()["edited"] is True
    edit(session)
    message = session.scene_message()
    assert (message["scene_id"], message["edited"]) == (original, False)


EDITS = {
    "position": (dict(position=[0.45, -0.1, 0.25]), dict(position=[0.45, -0.1, 0.25])),
    "orientation": (dict(orientation_rpy=[0.0, 0.0, math.pi / 2]),
                    dict(orientation=[math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5)])),
    "size": (dict(size=[0.1, 0.2, 0.3]), dict(size=[0.1, 0.2, 0.3])),
    "collision": (dict(position=[0.0, 0.0, 0.5]), dict(position=[0.0, 0.0, 0.5])),
}


@pytest.mark.parametrize("name", EDITS)
def test_edit_keeps_joints_and_matches_a_freshly_loaded_scene(session, configs_dir, tmp_path, name):
    changes, expected = EDITS[name]
    advance_time(session)
    before = scene_id(session)
    assert edit(session, **changes) is True

    message, state = observed(session)
    assert state["positions"] == Q
    assert state["velocities"] == [0.0] * 6 and state["sim_time_s"] == 0.0
    assert message["scene_key"] == KEY and message["edited"] is True
    assert message["scene_id"] == state["scene_id"] != before

    data = yaml.safe_load((configs_dir / "scenes" / "three-obstacles.yaml").read_text(encoding="utf-8"))
    data["obstacles"][0].update(expected)
    (tmp_path / "edited.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    fresh = CollisionChecker(compose_scene(load_scene(tmp_path / "edited.yaml"))).check_state(Q)
    check = state["check"]
    assert check["verdict"] == fresh.verdict.value
    assert (check["verdict"] == "INVALID") == (name == "collision")
    assert [(p["geom1"], p["geom2"]) for p in check["violations"]] == [(p.geom1, p.geom2) for p in fresh.violations]
    assert check["min_distance"]["distance"] == pytest.approx(fresh.min_distance.distance, abs=1e-12)

    table, *others = message["definition"]["obstacles"]
    np.testing.assert_allclose(table["position"], data["obstacles"][0]["position"], atol=0)
    np.testing.assert_allclose(table["orientation"], data["obstacles"][0]["orientation"], atol=1e-15)
    assert table["size"] == data["obstacles"][0]["size"]
    assert [item["name"] for item in others] == ["post", "ball"]


def test_untouched_orientation_is_kept_exactly(session):
    edit(session, orientation_rpy=[0.4, 1.1, -2.3])
    table = session.scene_message()["definition"]["obstacles"][0]
    edit(session, orientation_rpy=table["orientation_rpy"], position=[0.6, 0.0, 0.2])
    assert session.scene_message()["definition"]["obstacles"][0]["orientation"] == table["orientation"]


def test_set_joints_keeps_time_and_scene(session):
    session.simulation.step(5)
    scene, before = observed(session)
    assert before["sim_time_s"] > 0
    assert set_joints(session) is False
    after_scene, after = observed(session)
    assert after_scene == scene
    assert after["positions"] == Q and after["velocities"] == [0.0] * 6
    assert after["sim_time_s"] == before["sim_time_s"]


REJECTED = {
    "unknown scene": ("select_scene", dict(key="scene/none"), "NOT_FOUND", "key"),
    "scene with an error": ("select_scene", dict(key="scene/broken"), "INVALID_SCENE", "key"),
    "joint limit": ("set_joints", dict(positions=[0, 0, 3.2, 0, 0, 0]), "OUT_OF_RANGE", "positions"),
    "stale joints": ("set_joints", dict(scene_id="old", positions=Q), "MODEL_SCENE_MISMATCH", "scene_id"),
    "zero size": ("edit_obstacle", dict(size=[0.2, 0.0, 0.2]), "INVALID_SCENE", "obstacles[0].size"),
    "negative size": ("edit_obstacle", dict(size=[0.2, -0.1, 0.2]), "INVALID_SCENE", "obstacles[0].size"),
    "size length": ("edit_obstacle", dict(size=[0.2]), "INVALID_SCENE", "obstacles[0].size"),
    "unknown obstacle": ("edit_obstacle", dict(name="none"), "NOT_FOUND", "name"),
    "floor": ("edit_obstacle", dict(name="floor"), "NOT_FOUND", "name"),
    "base proxy": ("edit_obstacle", dict(name="pose_base_proxy"), "NOT_FOUND", "name"),
    "stale edit": ("edit_obstacle", dict(scene_id="old"), "MODEL_SCENE_MISMATCH", "scene_id"),
}


@pytest.mark.parametrize("name", REJECTED)
def test_rejection_names_the_problem_and_changes_nothing(session, name):
    command, args, code, field = REJECTED[name]
    advance_time(session)
    before = observed(session)
    if command != "select_scene":
        args = {"scene_id": before[0]["scene_id"], **(TABLE if command == "edit_obstacle" else {}), **args}
    with pytest.raises((CoreError, RequestError)) as caught:
        session.apply(command, args)
    assert (str(caught.value.code), caught.value.field) == (code, field)
    assert caught.value.message
    assert observed(session) == before


def test_edit_is_refused_whole_when_the_joints_cannot_be_kept(session, monkeypatch):
    """Physics may leave a joint slightly past its limit; the scene must not change without the joints."""
    simulation = session.simulation
    state = simulation.joint_state()
    outside = JointState(state.model_id, state.scene_id, [0, 0, 3.1416, 0, 0, 0], sim_time=state.sim_time)
    before = scene_id(session)
    monkeypatch.setattr(simulation, "joint_state", lambda: outside)
    with pytest.raises(CoreError, match="OUT_OF_RANGE"):
        edit(session, position=[0.6, 0.0, 0.2])
    assert scene_id(session) == before


def test_unknown_command(session):
    with pytest.raises(RequestError, match="UNKNOWN_COMMAND"):
        session.apply("no_such_command", {})
