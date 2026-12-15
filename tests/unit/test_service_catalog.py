"""T012: 장면·경로 목록 (specs/003-windows-integration/data-model.md §CatalogScene, §CatalogPath)."""

import csv
import shutil
from dataclasses import replace

import pytest
import yaml

from motionlab_core.service.catalog import RequestError, load_catalog
from motionlab_core.service.config import load_service_config


@pytest.fixture(scope="module")
def config():
    return load_service_config()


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
    assert sum(scene.source == "benchmark" for scene in catalog.scenes) == 36
    assert len({scene.key for scene in catalog.scenes}) == 38
    assert len(catalog.paths) == 15
    assert [entry for entry in (*catalog.scenes, *catalog.paths) if entry.error] == []


def test_benchmark_values_match_the_source_files(config, catalog):
    cases = yaml.safe_load(config.benchmark.cases.read_text(encoding="utf-8"))["cases"]
    with config.benchmark.revalidation.open(encoding="utf-8", newline="") as stream:
        rows = {row["case_id"]: row for row in csv.DictReader(stream)}
    for case in cases:
        scene, row = catalog.scene(f"case/{case['case_id']}"), rows[case["case_id"]]
        assert scene.title == case["case_id"]
        assert scene.scene_id == row["core_scene_id"]
        assert scene.benchmark == dict(
            comparison=row["comparison"], reason_code=row["reason_code"] or None, reason=row["reason"] or None,
            uses=[use for use in row["uses"].split(";") if use], q_start=case["q_start"], q_goal=case["q_goal"],
        )


def test_paths_are_grouped_by_scene_id(config, catalog):
    files = [*config.path_dirs[0].glob("*.yaml"), *config.benchmark.paths.glob("*.yaml")]
    raw = {data["path_id"]: data for data in (yaml.safe_load(f.read_text(encoding="utf-8")) for f in files)}
    assert {path.path_id for path in catalog.paths} == set(raw)
    for path in catalog.paths:
        source = raw[path.path_id]
        assert (path.scene_id, path.purpose) == (source["scene_id"], source["purpose"])
        assert path.kind == source["provenance"]["kind"]
        assert path.source_case == source["provenance"].get("source_case")
        assert path.approved == ("approval" in source["provenance"])
        assert path.waypoint_count == len(source["waypoints"])
    for scene in catalog.scenes:
        assert set(scene.path_ids) == {key for key, data in raw.items() if data["scene_id"] == scene.scene_id}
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
    benchmark = replace(config.benchmark, cases=missing / "cases.yaml", paths=missing / "paths")
    catalog = load_catalog(replace(local, scene_dirs=(*local.scene_dirs, missing), benchmark=benchmark))
    assert {scene.key for scene in catalog.scenes if scene.error} == {"file/missing", "file/cases.yaml"}
    assert [path.path_id for path in catalog.paths if path.error] == ["file/paths"]
    assert catalog.scene("scene/default").error is None


def test_unusable_revalidation_marks_only_affected_cases(config, tmp_path):
    with config.benchmark.revalidation.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    rows[0]["core_scene_id"] = "other@sha256:000000000000"
    changed = tmp_path / "revalidation.csv"
    with changed.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0].keys())
        writer.writeheader()
        writer.writerows(row for index, row in enumerate(rows) if index != 1)
    catalog = load_catalog(replace(config, benchmark=replace(config.benchmark, revalidation=changed)))
    errors = {scene.key: scene.error["code"] for scene in catalog.scenes if scene.error}
    assert errors == {f"case/{rows[0]['case_id']}": "MODEL_SCENE_MISMATCH",
                      f"case/{rows[1]['case_id']}": "INVALID_SCENE"}


@pytest.mark.parametrize("lookup", ["scene", "path"])
def test_unknown_name_is_not_found(catalog, lookup):
    with pytest.raises(RequestError) as caught:
        getattr(catalog, lookup)("nothing")
    assert caught.value.code == "NOT_FOUND"
