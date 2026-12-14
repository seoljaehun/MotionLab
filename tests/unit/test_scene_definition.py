"""T027: 장면 정의 검증과 장면 ID (data-model §장면, contracts/scene-schema.md).

- 잘못된 정의는 모두 ``CoreError(INVALID_SCENE)``이고 ``field``가 문제 필드 경로를 가리킨다.
- 관절 한계는 모델이 있어야 알 수 있으므로 ``compose_scene`` 단계에서 거절한다(나머지는 ``load_scene``).
- 장면 ID는 정규화 JSON(키 정렬, 공백 없음, 실수는 Python repr)의 sha256 앞 12자다.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import CoreError, load_scene
from motionlab_core.contracts import BASE_PROXY, Obstacle, ObstacleShape, SceneDefinition, SceneId
from motionlab_core.errors import ErrorCode
from motionlab_core.model import compute_model_id
from motionlab_core.scene import compose_scene, compute_scene_id

SCENE_ID_RE = re.compile(r"[a-z0-9_-]{1,64}@sha256:[0-9a-f]{12}")

# (fixture 파일, 기대 field, 거절 단계)
INVALID_CASES = [
    ("invalid_missing_base_proxy.yaml", "base_proxy", "load"),
    ("invalid_duplicate_base_proxy.yaml", "base_proxy", "load"),
    ("invalid_base_proxy_value.yaml", "base_proxy", "load"),
    ("invalid_unknown_top_level_key.yaml", "colour", "load"),
    ("invalid_scene_name_pattern.yaml", "name", "load"),
    ("invalid_obstacle_shape_base_proxy.yaml", "obstacles[0].shape", "load"),
    ("invalid_obstacle_name_base_proxy.yaml", "obstacles[0].name", "load"),
    ("invalid_obstacle_size_zero.yaml", "obstacles[0].size", "load"),
    ("invalid_obstacle_size_negative.yaml", "obstacles[0].size", "load"),
    ("invalid_obstacle_size_count.yaml", "obstacles[0].size", "load"),
    ("invalid_obstacle_non_unit_quaternion.yaml", "obstacles[0].orientation", "load"),
    ("invalid_obstacle_duplicate_name.yaml", "obstacles[1].name", "load"),
    ("invalid_obstacle_name_pattern.yaml", "obstacles[0].name", "load"),
    ("invalid_obstacle_unknown_shape.yaml", "obstacles[0].shape", "load"),
    ("invalid_obstacle_unknown_key.yaml", "obstacles[0].color", "load"),
    ("invalid_obstacle_missing_size.yaml", "obstacles[0].size", "load"),
    ("invalid_obstacle_position_nan.yaml", "obstacles[0].position", "load"),
    ("invalid_initial_nan.yaml", "initial_joint_positions", "load"),
    ("invalid_initial_wrong_length.yaml", "initial_joint_positions", "load"),
    ("invalid_initial_out_of_limits.yaml", "initial_joint_positions", "compose"),
    ("invalid_obstacles_wrong_type.yaml", "obstacles", "load"),
    ("invalid_obstacle_name_floor.yaml", "obstacles[0].name", "compose"),  # 원본 geom 이름과 중복(code review)
]


@pytest.fixture(scope="module")
def scenes_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "scenes"


@pytest.fixture(scope="module")
def model_id():
    return compute_model_id()


def _sphere(name: str, position=(0.0, -0.5, 0.6), radius: float = 0.05) -> Obstacle:
    return Obstacle(name=name, shape="sphere", position=position, orientation=(1.0, 0.0, 0.0, 0.0), size=(radius,))


def _definition(*obstacles: Obstacle, name: str = "canon", initial=None) -> SceneDefinition:
    return SceneDefinition(
        name=name, base_proxy=BASE_PROXY.name, obstacles=obstacles, initial_joint_positions=initial
    )


# --- 잘못된 정의 -------------------------------------------------------------


def test_every_invalid_fixture_is_covered(scenes_dir):
    """fixture 폴더의 invalid_* 파일이 모두 표에 있다(fixture를 더하면 기대값도 적게 함)."""
    on_disk = {p.name for p in scenes_dir.glob("invalid_*.yaml")}
    assert on_disk == {case[0] for case in INVALID_CASES}


@pytest.mark.parametrize(("filename", "field", "stage"), INVALID_CASES, ids=[c[0] for c in INVALID_CASES])
def test_invalid_fixture_raises_invalid_scene_with_field(scenes_dir, filename, field, stage):
    path = scenes_dir / filename
    with pytest.raises(CoreError) as ei:
        definition = load_scene(path)
        assert stage == "compose", f"{filename} should be rejected by load_scene"
        compose_scene(definition)
    assert ei.value.code is ErrorCode.INVALID_SCENE
    assert ei.value.field == field


@pytest.mark.parametrize(
    ("obstacles", "field"),
    [
        ((_sphere("ball"), _sphere("ball", position=(0.0, 0.5, 0.6))), "obstacles[1].name"),
        ((_sphere(BASE_PROXY.name),), "obstacles[0].name"),
        ((_sphere("Ball"),), "obstacles[0].name"),
    ],
    ids=["duplicate_name", "base_proxy_name", "name_pattern"],
)
def test_definition_built_in_code_is_checked_on_compose(obstacles, field):
    """YAML을 거치지 않고 만든 정의도 같은 규칙으로 거절한다."""
    with pytest.raises(CoreError) as ei:
        compose_scene(_definition(*obstacles))
    assert ei.value.code is ErrorCode.INVALID_SCENE
    assert ei.value.field == field


@pytest.mark.parametrize("size", [(0.0,), (-0.05,)], ids=["zero", "negative"])
def test_non_positive_size_built_in_code_is_checked_on_compose(size):
    ob = Obstacle(name="ball", shape="sphere", position=(0.0, 0.0, 1.0), orientation=(1.0, 0.0, 0.0, 0.0), size=size)
    with pytest.raises(CoreError) as ei:
        compose_scene(_definition(ob))
    assert ei.value.code is ErrorCode.INVALID_SCENE
    assert ei.value.field == "obstacles[0].size"


# --- 올바른 정의 -------------------------------------------------------------


def test_three_shapes_fixture_values(scenes_dir):
    d = load_scene(scenes_dir / "valid_three_shapes.yaml")
    assert d.name == "three-shapes"
    assert d.base_proxy == BASE_PROXY.name
    np.testing.assert_array_equal(d.initial_joint_positions, [0.1, -1.2, 1.0, -1.4, -1.5708, 0.3])
    assert [ob.name for ob in d.obstacles] == ["table", "post", "ball"]
    assert [ob.shape for ob in d.obstacles] == [ObstacleShape.BOX, ObstacleShape.CYLINDER, ObstacleShape.SPHERE]
    table, post, ball = d.obstacles
    np.testing.assert_array_equal(table.position, [0.5, 0.0, 0.2])
    np.testing.assert_array_equal(table.size, [0.2, 0.3, 0.2])
    np.testing.assert_array_equal(post.orientation, [0.9238795325112867, 0.0, 0.3826834323650898, 0.0])
    np.testing.assert_array_equal(post.size, [0.04, 0.3])
    np.testing.assert_array_equal(ball.size, [0.05])


def test_obstacles_default_to_empty(default_scene_path):
    assert load_scene(default_scene_path).obstacles == ()


@pytest.mark.parametrize(
    "filename",
    ["valid_three_shapes.yaml", "valid_obstacle_overlaps_robot.yaml", "valid_obstacles_overlap_each_other_and_base.yaml"],
)
def test_valid_fixture_loads(scenes_dir, filename):
    assert load_scene(scenes_dir / filename).obstacles


# --- 장면 ID -----------------------------------------------------------------


def test_scene_id_matches_canonical_json(model_id):
    canonical = (
        '{"base_proxy":"pose_base_proxy","initial_joint_positions":null,'
        f'"model_id":"{model_id}","name":"canon",'
        '"obstacles":[{"name":"ball","orientation":[1.0,0.0,0.0,0.0],"position":[0.0,-0.5,0.6],'
        '"shape":"sphere","size":[0.05]}]}'
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]
    assert compute_scene_id(_definition(_sphere("ball")), model_id) == SceneId(f"canon@sha256:{digest}")


def test_scene_id_canonical_json_with_initial_positions(model_id):
    initial = [0.1, -1.2, 1.0, -1.4, -1.5708, 0.3]
    canonical = (
        '{"base_proxy":"pose_base_proxy","initial_joint_positions":[0.1,-1.2,1.0,-1.4,-1.5708,0.3],'
        f'"model_id":"{model_id}","name":"canon","obstacles":[]}}'
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]
    assert compute_scene_id(_definition(initial=initial), model_id) == SceneId(f"canon@sha256:{digest}")


def test_scene_id_format(scenes_dir, model_id):
    scene_id = compute_scene_id(load_scene(scenes_dir / "valid_three_shapes.yaml"), model_id)
    assert SCENE_ID_RE.fullmatch(str(scene_id))
    assert str(scene_id).startswith("three-shapes@sha256:")


def test_same_file_twice_gives_same_scene_id(scenes_dir, model_id):
    path = scenes_dir / "valid_three_shapes.yaml"
    assert compute_scene_id(load_scene(path), model_id) == compute_scene_id(load_scene(path), model_id)


def test_reordering_obstacles_changes_scene_id(scenes_dir, model_id):
    a = load_scene(scenes_dir / "valid_three_shapes.yaml")
    b = load_scene(scenes_dir / "valid_three_shapes_reordered.yaml")
    assert sorted(ob.name for ob in a.obstacles) == sorted(ob.name for ob in b.obstacles)
    assert compute_scene_id(a, model_id) != compute_scene_id(b, model_id)


def test_integer_and_float_yaml_values_give_same_scene_id(tmp_path, model_id):
    """YAML ``1``과 ``1.0``은 같은 값(float)으로 정규화된다."""
    body = "name: num\nbase_proxy: pose_base_proxy\nobstacles:\n  - name: ball\n    shape: sphere\n"
    as_int = tmp_path / "int.yaml"
    as_float = tmp_path / "float.yaml"
    as_int.write_text(body + "    position: [0, 0, 1]\n    orientation: [1, 0, 0, 0]\n    size: [1]\n", "utf-8")
    as_float.write_text(
        body + "    position: [0.0, 0.0, 1.0]\n    orientation: [1.0, 0.0, 0.0, 0.0]\n    size: [1.0]\n", "utf-8"
    )
    assert compute_scene_id(load_scene(as_int), model_id) == compute_scene_id(load_scene(as_float), model_id)


def test_changing_any_obstacle_value_changes_scene_id(model_id):
    base = compute_scene_id(_definition(_sphere("ball")), model_id)
    assert compute_scene_id(_definition(_sphere("ball", radius=0.06)), model_id) != base
    assert compute_scene_id(_definition(_sphere("ball", position=(0.0, -0.5, 0.61))), model_id) != base
    assert compute_scene_id(_definition(_sphere("ball2")), model_id) != base
