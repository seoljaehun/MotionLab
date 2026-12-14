"""T015: Benchmark 변환 규칙 (research R2, data-model §ConvertedCase).

기대값은 원본 값(합성 원본 fixture)과 research R2의 규칙에서 얻는다.
"""

from __future__ import annotations

import json

import pytest
import yaml

from motionlab_benchmark.convert import ConversionExcluded, convert, convert_obstacle, normalize_name
from motionlab_core import load_scene
from motionlab_core.contracts import ObstacleShape
from tests._benchmark_fixture import DEV_CLEAR, DEV_NEAR, EDGE, NEAR, SyntheticSource

HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]


@pytest.fixture
def src(tmp_path) -> SyntheticSource:
    return SyntheticSource(tmp_path)


def _convert(src: SyntheticSource, out):
    result = convert(src.source_yaml, out, repo_root=src.root)
    return result, {c["case_id"]: c for c in result.cases_doc["cases"]}


# ---------------------------------------------------------------------------
# 이름 정규화와 장애물 1:1 변환
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("DEV-OBS-BOX-simple", "dev-obs-box-simple"),
        ("EDGE-HIT-SELF-recovery-1", "edge-hit-self-recovery-1"),
        ("A.B C/d_e", "a-b-c-d_e"),
    ],
)
def test_normalize_name(raw, expected):
    assert normalize_name(raw) == expected


def test_normalize_name_rejects_too_long():
    with pytest.raises(ValueError):
        normalize_name("x" * 65)


def test_obstacle_is_copied_one_to_one():
    raw = {"name": "pose_obstacle_1", "type": "cylinder", "pos": [0.1, -0.2, 0.3],
           "quat": [0.7071067811865476, 0.0, 0.7071067811865475, 0.0], "size": [0.04, 0.1]}  # fmt: skip
    assert convert_obstacle(raw) == {
        "name": "pose_obstacle_1",
        "shape": "cylinder",
        "position": [0.1, -0.2, 0.3],
        "orientation": [0.7071067811865476, 0.0, 0.7071067811865475, 0.0],
        "size": [0.04, 0.1],
    }


def test_unsupported_obstacle_type_raises_exclusion():
    raw = {"name": "o", "type": "sphere", "pos": [0, 0, 1], "quat": [1, 0, 0, 0], "size": [0.1]}
    with pytest.raises(ConversionExcluded) as info:
        convert_obstacle(raw)
    assert info.value.reason_code == "UNSUPPORTED_SHAPE"


# ---------------------------------------------------------------------------
# 데이터셋 변환
# ---------------------------------------------------------------------------


def test_converted_scene_has_original_obstacles_and_loads(src, tmp_path):
    out = tmp_path / "out"
    _, cases = _convert(src, out)
    case = cases[DEV_NEAR]
    assert case["scene_file"] == "scenes/dev-fix-near-simple.yaml"
    definition = load_scene(out / case["scene_file"])
    raw = json.loads(src.perf_file(DEV_NEAR).read_text())["scene"]["obstacles"][0]
    assert definition.name == "dev-fix-near-simple"
    (ob,) = definition.obstacles
    assert ob.name == raw["name"]
    assert ob.shape is ObstacleShape.BOX
    assert ob.position.tolist() == raw["pos"]
    assert ob.orientation.tolist() == raw["quat"]
    assert ob.size.tolist() == raw["size"]


def test_case_record_fields(src, tmp_path):
    _, cases = _convert(src, tmp_path / "out")
    case = cases[DEV_CLEAR]
    raw = json.loads(src.perf_file(DEV_CLEAR).read_text())
    assert case["kind"] == "performance"
    assert case["original_type"] == "FREE-SHORT"
    assert case["q_start"] == raw["q_start"]
    assert case["q_goal"] == raw["q_goal"]
    assert case["q_extra"] == []
    assert case["source"]["scene_hash"] == f"sh-{DEV_CLEAR}"
    assert case["source"]["model_id"] == "fixture-model"
    assert case["source"]["collision_policy_id"] == "fixture-policy"
    assert case["original_expectation"] == {"endpoints": "valid"}
    assert case["conversion_basis"]["base_proxy"] == "MATCH"
    assert case["conversion_basis"]["robot_geometry"] == "MATCH"
    assert case["excluded"] is None


def test_functional_case_expectation_and_extra_states(src, tmp_path):
    _, cases = _convert(src, tmp_path / "out")
    edge = cases[EDGE]
    assert edge["original_expectation"]["status"] == "rejected_collision"
    assert edge["original_expectation"]["collision"]["pairs"][0]["category"] == "OBS"
    near = cases[NEAR]
    assert [x["label"] for x in near["q_extra"]] == ["q_rad", "bracket[0]", "bracket[1]"]
    assert near["original_expectation"]["states"] == {"bracket[0]": "valid", "bracket[1]": "invalid"}
    assert near["original_expectation"]["threshold_m"] == 1e-05
    assert near["q_start"] is None


def test_functional_case_without_scene_gets_obstacle_free_scene(src, tmp_path):
    out = tmp_path / "out"
    _, cases = _convert(src, out)
    case = cases[NEAR]
    definition = load_scene(out / case["scene_file"])
    assert definition.obstacles == ()
    assert case["conversion_basis"]["base_proxy"] == "NOT_AVAILABLE"  # 원본에 장면(형상)이 없음
    assert case["conversion_basis"]["robot_geometry"] == "NOT_AVAILABLE"


def test_base_proxy_mismatch_excludes_case(src, tmp_path):
    src.edit_perf_scene(DEV_CLEAR, lambda scene: scene["geometry"]["base_proxy"]["size_m"].__setitem__(0, 0.08))
    _, cases = _convert(src, tmp_path / "out")
    assert cases[DEV_CLEAR]["excluded"]["reason_code"] == "BASE_PROXY_MISMATCH"
    assert cases[DEV_CLEAR]["scene_file"] is None
    assert cases[DEV_NEAR]["excluded"] is None


def test_robot_geometry_mismatch_excludes_case(src, tmp_path):
    src.edit_perf_scene(DEV_CLEAR, lambda scene: scene["geometry"]["forearm_link/1"]["size_m"].__setitem__(0, 0.05))
    _, cases = _convert(src, tmp_path / "out")
    assert cases[DEV_CLEAR]["excluded"]["reason_code"] == "MODEL_GEOMETRY_MISMATCH"


def test_unsupported_shape_excludes_case(src, tmp_path):
    src.edit_perf_scene(DEV_NEAR, lambda scene: scene["obstacles"][0].update(type="ellipsoid"))
    _, cases = _convert(src, tmp_path / "out")
    assert cases[DEV_NEAR]["excluded"]["reason_code"] == "UNSUPPORTED_SHAPE"
    assert cases[DEV_CLEAR]["excluded"] is None


def test_same_input_converts_to_same_output(src, tmp_path):
    out1, out2 = tmp_path / "a", tmp_path / "b"
    _convert(src, out1)
    _convert(src, out2)
    files1 = sorted(p.relative_to(out1) for p in out1.rglob("*") if p.is_file())
    files2 = sorted(p.relative_to(out2) for p in out2.rglob("*") if p.is_file())
    assert files1 == files2
    for rel in files1:
        assert (out1 / rel).read_bytes() == (out2 / rel).read_bytes()


def test_cases_yaml_records_source_dataset_and_integrity(src, tmp_path):
    out = tmp_path / "out"
    _convert(src, out)
    doc = yaml.safe_load((out / "cases.yaml").read_text(encoding="utf-8"))
    assert doc["source"]["dataset_id"] == "E1-fixture-synthetic"
    assert doc["source"]["projection_rule"] == "e01-public/1"
    assert len(doc["source"]["manifest_sha256"]) == 64
    assert doc["conversion_rule"] == "e01-convert/1"
    assert doc["source_integrity"]["unchanged"] is True
    assert all(f["sha256_before"] == f["sha256_after"] for f in doc["source_integrity"]["files"])
    assert len(doc["cases"]) == 4


def test_stale_scene_files_are_removed(src, tmp_path):
    out = tmp_path / "out"
    (out / "scenes").mkdir(parents=True)
    (out / "scenes" / "old-case.yaml").write_text("name: old\n")
    (out / "scenes" / ".gitkeep").write_text("")
    _convert(src, out)
    assert not (out / "scenes" / "old-case.yaml").exists()
    assert (out / "scenes" / ".gitkeep").exists()  # yaml이 아닌 파일은 건드리지 않음


def test_cli_exit_code_two_on_whole_failure(src, tmp_path, capsys):
    from motionlab_benchmark.convert import main

    src.set_manifest_sha("0" * 64)
    code = main(["--source", str(src.source_yaml), "--output-dir", str(tmp_path / "o"), "--repo-root", str(src.root)])
    assert code == 2
    assert "SHA-256" in capsys.readouterr().err
    assert not (tmp_path / "o").exists()


def test_cli_success(src, tmp_path):
    from motionlab_benchmark.convert import main

    out = tmp_path / "o"
    assert main(["--source", str(src.source_yaml), "--output-dir", str(out), "--repo-root", str(src.root)]) == 0
    assert (out / "cases.yaml").is_file()
    assert HOME == yaml.safe_load((out / "cases.yaml").read_text())["cases"][0]["q_start"]
