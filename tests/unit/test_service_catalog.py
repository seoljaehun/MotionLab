"""T012: 장면·경로 목록 (specs/003-windows-integration/data-model.md §CatalogScene, §CatalogPath).

Benchmark 사례는 005 공식 카탈로그 형식이다(specs/005-benchmark-case-generation contracts/catalog-protocol.md). E01 자산 대신
시험 카탈로그(``tests/fixtures/benchmark-gen/catalogs/``)로 같은 의도(목록 구성, 원본 값 일치, 경로 묶음, 오류 표시)를 확인한다.
"""

import shutil
from dataclasses import replace

import pytest
import yaml

from motionlab_core.service.catalog import RequestError, load_catalog
from motionlab_core.service.config import BenchmarkConfig, load_service_config

CASES = ["case/open-space/pan-left", "case/open-space/wrist-turn", "case/single-obstacle/arc-detour",
         "case/single-obstacle/arc-detour-high", "case/single-obstacle/arc-review"]


@pytest.fixture(scope="module")
def benchmark_dir(fixtures_dir):
    return fixtures_dir / "benchmark-gen" / "catalogs"


@pytest.fixture(scope="module")
def config(benchmark_dir):
    benchmark = BenchmarkConfig(benchmark_dir / "catalog.yaml", benchmark_dir / "review.yaml", show_review=True)
    return replace(load_service_config(), benchmark=benchmark)


@pytest.fixture(scope="module")
def catalog(config):
    return load_catalog(config)


@pytest.fixture
def local(config, tmp_path):
    """Writable copy of the prepared scenes and paths, without Benchmark assets."""
    shutil.copytree(config.scene_dirs[0], tmp_path / "scenes")
    shutil.copytree(config.path_dirs[0], tmp_path / "paths")
    return replace(config, scene_dirs=(tmp_path / "scenes",), path_dirs=(tmp_path / "paths",), benchmark=None)


def test_lists_prepared_and_benchmark_scenes(catalog):
    prepared = [scene for scene in catalog.scenes if scene.source == "scenes"]
    assert {scene.key for scene in prepared} == {"scene/default", "scene/three-obstacles"}
    assert [scene.key for scene in catalog.scenes if scene.source == "benchmark"] == CASES
    assert len({scene.key for scene in catalog.scenes}) == 7
    assert len(catalog.paths) == 1 + 2 * len(CASES)
    assert [entry for entry in (*catalog.scenes, *catalog.paths) if entry.error] == []


def test_packaged_config_lists_exactly_the_official_cases():
    """기본 설정은 공식 카탈로그의 승인 사례만 보인다(검토 목록은 숨김). 사례가 늘어도 파일과 같아야 한다."""
    config = load_service_config()
    catalog = load_catalog(config)
    official = yaml.safe_load(config.benchmark.catalog.read_text(encoding="utf-8"))["cases"]
    assert {case["approval_status"] for case in official} <= {"approved", "approved_kinematic_only"}
    benchmark = [scene for scene in catalog.scenes if scene.source == "benchmark"]
    assert [scene.key for scene in benchmark] == [f"case/{c['type_id']}/{c['case_id']}" for c in official]
    assert [scene.key for scene in benchmark if scene.error] == []
    assert len(catalog.scenes) == 2 + len(official) and len(catalog.paths) == 1 + 2 * len(official)
    listed = {t["type_id"]: t["case_keys"] for t in catalog.message()["benchmark"]["types"]}
    assert len(listed) == 10
    for type_id, keys in listed.items():
        assert keys == [f"case/{type_id}/{c['case_id']}" for c in official if c["type_id"] == type_id]


def test_empty_official_catalog(config, tmp_path):
    shutil.copy(load_service_config().benchmark.catalog.parent / "types.yaml", tmp_path / "types.yaml")
    (tmp_path / "catalog.yaml").write_text(
        "format: motionlab-benchmark-catalog/1\ntypes: types.yaml\ncases: []\n", encoding="utf-8")
    catalog = load_catalog(replace(config, benchmark=BenchmarkConfig(tmp_path / "catalog.yaml", None, False)))
    assert [scene.source for scene in catalog.scenes] == ["scenes", "scenes"] and len(catalog.paths) == 1
    assert [t["case_keys"] for t in catalog.message()["benchmark"]["types"]] == [[]] * 10


def test_benchmark_values_match_the_source_files(config, catalog, benchmark_dir):
    listed = [*yaml.safe_load((benchmark_dir / "catalog.yaml").read_text(encoding="utf-8"))["cases"],
              *yaml.safe_load((benchmark_dir / "review.yaml").read_text(encoding="utf-8"))["cases"]]
    for case in listed:
        scene = catalog.scene(f"case/{case['type_id']}/{case['case_id']}")
        assert scene.title == case["display_name"]
        assert scene.scene_id == case["scene"]["scene_id"]
        assert scene.benchmark == dict(
            type_id=case["type_id"], case_id=case["case_id"], display_name=case["display_name"],
            description=case["description"], motion_intent=case["motion_intent"],
            approval_status=case["approval_status"], representative=case["representative"],
            expected_direct=case["expected_direct"], physics_limited=False, start_q=case["start_q"],
            reference_goal_q=case["reference_goal_q"],
        )
        assert scene.case["goal_tcp_pose"] == case["goal_tcp_pose"]


def test_paths_are_grouped_by_scene_id(config, catalog, benchmark_dir):
    files = [*config.path_dirs[0].glob("*.yaml"), *(benchmark_dir / "cases").glob("*/*/*.yaml")]
    raw = {data["path_id"]: data for data in (yaml.safe_load(f.read_text(encoding="utf-8")) for f in files)
           if "path_id" in data}
    assert {path.path_id for path in catalog.paths} == set(raw)
    for path in catalog.paths:
        source = raw[path.path_id]
        assert (path.scene_id, path.purpose) == (source["scene_id"], source["purpose"])
        assert path.kind == source["provenance"]["kind"]
        assert path.source_case == source["provenance"].get("source_case")
        assert path.approved == ("approval" in source["provenance"])
        assert path.waypoint_count == len(source["waypoints"])
    for scene in catalog.scenes:
        if scene.source == "scenes":
            assert set(scene.path_ids) == {key for key, data in raw.items() if data["scene_id"] == scene.scene_id}
        else:  # 사례는 자기 경로만 가진다(같은 장면을 쓰는 다른 사례의 경로는 아님)
            prefix = "_".join(scene.key.split("/")[1:])
            assert scene.path_ids == (f"{prefix}_ref", f"{prefix}_direct")
    assert catalog.scene("scene/default").path_ids == ("example-pan",)
    assert catalog.scene("scene/three-obstacles").path_ids == ()


def test_works_without_benchmark(local):
    catalog = load_catalog(local)
    assert len(catalog.scenes) == 2 and len(catalog.paths) == 1


def test_unreadable_entries_do_not_hide_the_others(local):
    scenes, paths = local.scene_dirs[0], local.path_dirs[0]
    (scenes / "broken.yaml").write_text("name: [", encoding="utf-8")
    (scenes / "bad-shape.yaml").write_text(
        "name: bad-shape\nbase_proxy: pose_base_proxy\nobstacles: [{name: a}]\n", encoding="utf-8")
    (paths / "broken.yaml").write_text("- 1\n", encoding="utf-8")
    (paths / "short.yaml").write_text(
        (paths / "example-pan.yaml").read_text(encoding="utf-8").replace("path_id: example-pan", "path_id: short")
        .replace("default@sha256:39cde05b94d9", "default@sha256:000000000000"), encoding="utf-8")
    catalog = load_catalog(local)
    errors = {scene.key: scene.error["code"] for scene in catalog.scenes if scene.error}
    assert errors == {"file/broken.yaml": "INVALID_SCENE", "scene/bad-shape": "INVALID_SCENE"}
    path_errors = {path.path_id: path.error["code"] for path in catalog.paths if path.error}
    assert path_errors == {"file/broken.yaml": "INVALID_PATH", "short": "MODEL_SCENE_MISMATCH"}
    assert catalog.scene("scene/default").path_ids == ("example-pan",)
    with pytest.raises(RequestError) as caught:
        catalog.scene("scene/bad-shape")
    assert caught.value.code == "INVALID_SCENE" and caught.value.message


def test_duplicate_path_ids_are_all_unusable(local):
    path_dir = local.path_dirs[0]
    shutil.copy(path_dir / "example-pan.yaml", path_dir / "copy.yaml")
    catalog = load_catalog(local)
    assert [(path.path_id, path.error["code"]) for path in catalog.paths] == [("example-pan", "INVALID_PATH")] * 2
    assert catalog.scene("scene/default").path_ids == ()
    with pytest.raises(RequestError, match="INVALID_PATH"):
        catalog.path("example-pan")


def test_duplicate_scene_names_keep_keys_unique(local):
    scene_dir = local.scene_dirs[0]
    shutil.copy(scene_dir / "default.yaml", scene_dir / "copy.yaml")
    catalog = load_catalog(local)
    assert {scene.key for scene in catalog.scenes if scene.error} == {"scene/default#1", "scene/default#2"}
    assert len({scene.key for scene in catalog.scenes}) == 3


def test_missing_folder_and_benchmark_files_are_reported(config, local, tmp_path):
    missing = tmp_path / "missing"
    benchmark = replace(config.benchmark, catalog=missing / "catalog.yaml")
    catalog = load_catalog(replace(local, scene_dirs=(*local.scene_dirs, missing), benchmark=benchmark))
    assert {scene.key for scene in catalog.scenes if scene.error} == {"file/missing", "file/catalog.yaml"}
    assert [path.path_id for path in catalog.paths if path.error] == []
    assert catalog.scene("scene/default").error is None


def test_unusable_asset_marks_only_affected_cases(config, benchmark_dir):
    benchmark = replace(config.benchmark, catalog=benchmark_dir / "err-sha.yaml", show_review=False)
    catalog = load_catalog(replace(config, benchmark=benchmark))
    errors = {scene.key: scene.error["code"] for scene in catalog.scenes if scene.error}
    assert errors == {"case/open-space/pan-left": "MODEL_SCENE_MISMATCH"}
    assert catalog.scene("case/open-space/wrist-turn").path_ids == (
        "open-space_wrist-turn_ref", "open-space_wrist-turn_direct")
    with pytest.raises(RequestError) as caught:
        catalog.scene("case/open-space/pan-left")
    assert caught.value.code == "MODEL_SCENE_MISMATCH"
    with pytest.raises(RequestError) as caught:
        catalog.path("open-space_pan-left_ref")
    assert caught.value.code == "NOT_FOUND"


@pytest.mark.parametrize("lookup", ["scene", "path"])
def test_unknown_name_is_not_found(catalog, lookup):
    with pytest.raises(RequestError) as caught:
        getattr(catalog, lookup)("nothing")
    assert caught.value.code == "NOT_FOUND"
