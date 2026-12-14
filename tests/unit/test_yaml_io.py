"""T009: 엄격한 YAML 로더 시험 (contracts/scene-schema.md, contracts/run-config-and-records.md)."""

from pathlib import Path

import pytest

from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.yaml_io import check_keys, expect_type, join_path, load_yaml

REPO = Path(__file__).resolve().parents[2]
SCENE_KEYS = {"name", "base_proxy", "obstacles", "initial_joint_positions"}


def _write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "f.yaml"
    p.write_text(text, encoding="utf-8")
    return p


# --- 정상 -------------------------------------------------------------------


def test_loads_default_scene():
    data = load_yaml(REPO / "configs/scenes/default.yaml", error_code=ErrorCode.INVALID_SCENE)
    assert data == {"name": "default", "base_proxy": "pose_base_proxy"}
    check_keys(data, allowed=SCENE_KEYS, required={"name", "base_proxy"}, error_code=ErrorCode.INVALID_SCENE)


@pytest.mark.parametrize("name", ["configs/collision/default.yaml", "configs/validation/tolerances.yaml"])
def test_loads_repo_configs(name):
    assert isinstance(load_yaml(REPO / name, error_code=ErrorCode.INVALID_CONFIG), dict)


def test_same_key_in_different_mappings_is_allowed(tmp_path):
    data = load_yaml(_write(tmp_path, "a: {x: 1}\nb: {x: 2}\n"), error_code=ErrorCode.INVALID_CONFIG)
    assert data == {"a": {"x": 1}, "b": {"x": 2}}


# --- 중복 키 ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("name: a\nname: b\n", "name"),
        ("obstacles:\n  - name: a\n    name: b\n", "name"),
        ("a:\n  b:\n    c: 1\n    c: 2\n", "c"),
    ],
)
@pytest.mark.parametrize("code", [ErrorCode.INVALID_SCENE, ErrorCode.INVALID_CONFIG])
def test_duplicate_key_rejected(tmp_path, text, key, code):
    with pytest.raises(CoreError) as ei:
        load_yaml(_write(tmp_path, text), error_code=code)
    assert ei.value.code is code
    assert ei.value.field == key
    assert "duplicate key" in ei.value.message


# --- 알 수 없는 키·필수 키 ------------------------------------------------


def test_unknown_key_rejected():
    with pytest.raises(CoreError) as ei:
        check_keys({"name": "a", "colour": 1}, allowed=SCENE_KEYS, path=None, error_code=ErrorCode.INVALID_SCENE)
    assert ei.value.code is ErrorCode.INVALID_SCENE
    assert ei.value.field == "colour"


def test_unknown_key_reports_nested_path():
    with pytest.raises(CoreError) as ei:
        check_keys({"zzz": 1}, allowed={"name"}, path=join_path("obstacles", 2), error_code=ErrorCode.INVALID_SCENE)
    assert ei.value.field == "obstacles[2].zzz"


def test_missing_required_key_rejected():
    with pytest.raises(CoreError) as ei:
        check_keys({"name": "a"}, allowed=SCENE_KEYS, required=("name", "base_proxy"), error_code=ErrorCode.INVALID_SCENE)
    assert ei.value.code is ErrorCode.INVALID_SCENE
    assert ei.value.field == "base_proxy"


@pytest.mark.parametrize("value", [None, [1, 2], "text", 3])
def test_non_mapping_rejected(value):
    with pytest.raises(CoreError) as ei:
        check_keys(value, allowed=SCENE_KEYS, path="scene", error_code=ErrorCode.INVALID_CONFIG)
    assert ei.value.code is ErrorCode.INVALID_CONFIG
    assert ei.value.field == "scene"


def test_non_string_key_rejected():
    with pytest.raises(CoreError) as ei:
        check_keys({1: "a"}, allowed=SCENE_KEYS, error_code=ErrorCode.INVALID_SCENE)
    assert ei.value.code is ErrorCode.INVALID_SCENE


# --- 타입 불일치 ------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "types"),
    [
        ("0.002", float),  # 문자열 숫자
        (True, float),  # YAML true가 숫자로 통과하면 안 됨
        (False, int),
        (None, float),
        (1.5, int),
        ([1.0], float),
        (1, str),
        ({"a": 1}, list),
    ],
)
def test_wrong_type_rejected(value, types):
    with pytest.raises(CoreError) as ei:
        expect_type(value, types, path="margin_m", error_code=ErrorCode.INVALID_CONFIG)
    assert ei.value.code is ErrorCode.INVALID_CONFIG
    assert ei.value.field == "margin_m"


def test_wrong_type_from_file(tmp_path):
    data = load_yaml(_write(tmp_path, "name: 12\n"), error_code=ErrorCode.INVALID_SCENE)
    with pytest.raises(CoreError) as ei:
        expect_type(data["name"], str, path="name", error_code=ErrorCode.INVALID_SCENE)
    assert ei.value.code is ErrorCode.INVALID_SCENE


def test_int_accepted_as_float():
    v = expect_type(2, float, path="x", error_code=ErrorCode.INVALID_CONFIG)
    assert v == 2.0 and type(v) is float


def test_matching_types_pass_through():
    assert expect_type("a", str, path="x", error_code=ErrorCode.INVALID_CONFIG) == "a"
    assert expect_type(True, bool, path="x", error_code=ErrorCode.INVALID_CONFIG) is True
    assert expect_type(3, int, path="x", error_code=ErrorCode.INVALID_CONFIG) == 3


# --- 파일·구문 오류 ---------------------------------------------------------


def test_invalid_yaml_syntax(tmp_path):
    with pytest.raises(CoreError) as ei:
        load_yaml(_write(tmp_path, "a: [1,\n"), error_code=ErrorCode.INVALID_CONFIG)
    assert ei.value.code is ErrorCode.INVALID_CONFIG


def test_missing_file(tmp_path):
    with pytest.raises(CoreError) as ei:
        load_yaml(tmp_path / "none.yaml", error_code=ErrorCode.INVALID_SCENE)
    assert ei.value.code is ErrorCode.INVALID_SCENE


def test_unsafe_tag_rejected(tmp_path):
    with pytest.raises(CoreError) as ei:
        load_yaml(_write(tmp_path, "a: !!python/object/apply:os.system ['true']\n"), error_code=ErrorCode.INVALID_CONFIG)
    assert ei.value.code is ErrorCode.INVALID_CONFIG
