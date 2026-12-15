"""Windows 연동 T009: 서비스 설정 계약."""

from pathlib import Path

import pytest
import yaml

from motionlab_core.config import load_tolerances
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.service.config import load_service_config


SETTINGS = dict(
    port=47581,
    initial_scene="scene/default",
    scene_dirs=["scenes"],
    path_dirs=["paths"],
    collision_policy="collision.yaml",
    tolerances="tolerances.yaml",
    output_dir="records",
    timetable=dict(rule="constant_joint_speed", max_joint_speed_rad_s=1.0, min_segment_s=0.2),
    heartbeat_s=0.25,
    timeout_s=1.5,
    publish_hz=25,
)
BENCHMARK = dict(cases="benchmark/cases.yaml", revalidation="benchmark/revalidation.csv", paths="benchmark/paths")


def write_config(directory: Path, content: dict) -> Path:
    path = directory / "service.yaml"
    path.write_text(yaml.safe_dump(content), encoding="utf-8")
    return path


def test_resolves_paths_from_config_and_accepts_no_benchmark(tmp_path):
    absolute = tmp_path / "other-scenes"
    path = write_config(tmp_path, {**SETTINGS, "scene_dirs": ["scenes", str(absolute)]})
    config = load_service_config(path)
    assert config.port == SETTINGS["port"]
    assert config.initial_scene == SETTINGS["initial_scene"]
    assert config.scene_dirs == (tmp_path / "scenes", absolute)
    assert config.path_dirs == (tmp_path / "paths",)
    assert config.collision_policy == tmp_path / "collision.yaml"
    assert config.tolerances == tmp_path / "tolerances.yaml"
    assert config.output_dir == tmp_path / "records"
    assert config.benchmark is None
    assert config.timeout_s == 1.5
    assert config.timetable.max_joint_speed_rad_s == 1.0


def test_resolves_benchmark_paths_and_allows_minimum_timeout(tmp_path):
    path = write_config(tmp_path, {**SETTINGS, "benchmark": BENCHMARK, "timeout_s": 0.5})
    config = load_service_config(path)
    assert config.benchmark.cases == tmp_path / BENCHMARK["cases"]
    assert config.benchmark.revalidation == tmp_path / BENCHMARK["revalidation"]
    assert config.benchmark.paths == tmp_path / BENCHMARK["paths"]
    assert config.timeout_s == 2 * config.heartbeat_s


def test_packaged_service_config_matches_approved_values(configs_dir):
    """Compare the service defaults with 003 research R10 and 002 R13."""
    config = load_service_config(configs_dir / "service" / "default.yaml")
    assert (config.heartbeat_s, config.timeout_s, config.publish_hz) == (0.5, 2.0, 30)
    assert config.initial_scene == "scene/default"
    assert config.benchmark.cases.is_file()
    assert config.benchmark.revalidation.is_file()
    assert config.benchmark.paths.is_dir()
    tolerances = load_tolerances(config.tolerances)
    assert config.timetable.max_joint_speed_rad_s == tolerances.replay_max_joint_speed_rad_s
    assert config.timetable.min_segment_s == tolerances.replay_min_segment_s


@pytest.mark.parametrize("missing", SETTINGS)
def test_rejects_missing_required_keys(tmp_path, missing):
    path = write_config(tmp_path, {key: value for key, value in SETTINGS.items() if key != missing})
    with pytest.raises(CoreError) as raised:
        load_service_config(path)
    assert raised.value.code == ErrorCode.INVALID_CONFIG


@pytest.mark.parametrize(
    "invalid",
    [
        {"port": 1023}, {"port": 65536}, {"port": True}, {"port": 3000.0},
        {"initial_scene": False}, {"scene_dirs": "scenes"}, {"path_dirs": [1]},
        {"collision_policy": []}, {"tolerances": 1}, {"output_dir": None},
        {"heartbeat_s": 0}, {"timeout_s": 0.49}, {"publish_hz": float("inf")},
        {"publish_hz": True}, {"host": "127.0.0.1"},
        {"publish_hz": 10**400},
        {"benchmark": {"cases": "cases.yaml"}}, {"benchmark": {**BENCHMARK, "extra": "bad"}},
        {"timetable": {**SETTINGS["timetable"], "min_segment_s": -1.0}},
        {"timetable": {**SETTINGS["timetable"], "rule": "unknown"}},
    ],
)
def test_rejects_invalid_config(tmp_path, invalid):
    path = write_config(tmp_path, {**SETTINGS, **invalid})
    with pytest.raises(CoreError) as raised:
        load_service_config(path)
    assert raised.value.code == ErrorCode.INVALID_CONFIG


def test_rejects_duplicate_key(tmp_path):
    path = write_config(tmp_path, SETTINGS)
    with path.open("a", encoding="utf-8") as config:
        config.write("port: 5000\n")
    with pytest.raises(CoreError) as raised:
        load_service_config(path)
    assert raised.value.code == ErrorCode.INVALID_CONFIG
    assert raised.value.field == "port"
