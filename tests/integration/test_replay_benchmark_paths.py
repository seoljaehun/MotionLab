"""T047: 승인된 정상 Benchmark 경로의 기구학 및 물리 실행(SC-004, SC-006)."""

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from motionlab_benchmark.clearance import measure_clearance
from motionlab_core import Acceptance, CollisionChecker, PathPurpose, Verdict, load_path, load_scene
from motionlab_core.config import load_collision_policy
from motionlab_core.replay_run import execute_replay, load_replay_config
from motionlab_core.scene import compose_scene

BENCH = Path(__file__).resolve().parents[2] / "benchmark" / "e01_v6"


def _approved_normal(paths):
    return [(file, path) for file, path in paths
            if path.purpose is PathPurpose.NORMAL and path.provenance.approval is not None]


APPROVED_PATHS = _approved_normal((file, load_path(file)) for file in sorted((BENCH / "paths").glob("*.yaml")))


def _obstacle_layout(scene):
    obstacles = []
    for obstacle in scene.obstacles:
        orientation = tuple(float(value) for value in obstacle.orientation)
        # w = 0인 경우에도 q와 -q의 표현을 하나로 고정한다(research R5).
        if next(value for value in orientation if value != 0) < 0:
            orientation = tuple(-value for value in orientation)
        obstacles.append((obstacle.shape.value, tuple(obstacle.size), tuple(obstacle.position), orientation))
    return tuple(sorted(obstacles))


def _summary(run_dir):
    with (run_dir / "summary.csv").open(newline="", encoding="utf-8") as stream:
        (row,) = csv.DictReader(stream)
    return row


def test_approved_paths_cover_at_least_three_obstacle_layouts():
    layouts = {_obstacle_layout(load_scene(path.scene_path)) for _, path in APPROVED_PATHS}
    assert len(layouts) >= 3, f"승인 정상 경로의 장애물 배치 {len(layouts)}개. 최소 3개 필요"


def test_acceptance_selection_excludes_unapproved_and_non_normal_paths():
    assert APPROVED_PATHS, "승인 정상 경로가 없다"
    file, approved = APPROVED_PATHS[0]
    pending = replace(approved, provenance=replace(approved.provenance, approval=None))
    expected_collision = replace(approved, purpose=PathPurpose.EXPECTED_COLLISION)
    assert _approved_normal([(file, pending), (file, expected_collision), (file, approved)]) == [(file, approved)]


@pytest.mark.parametrize(("file", "path"), APPROVED_PATHS, ids=[path.path_id for _, path in APPROVED_PATHS])
def test_approved_benchmark_path_replays_in_both_modes(file, path, replay_config_file, tolerances):
    timetable = {
        "rule": "constant_joint_speed",
        "max_joint_speed_rad_s": tolerances.replay_max_joint_speed_rad_s,
        "min_segment_s": tolerances.replay_min_segment_s,
    }
    kinematic_config = load_replay_config(replay_config_file("kinematic", path=file, timetable=timetable))
    kinematic = execute_replay(kinematic_config)
    physics = execute_replay(load_replay_config(replay_config_file("physics", path=file, timetable=timetable)))
    kinematic_row, physics_row = _summary(kinematic.run_dir), _summary(physics.run_dir)
    for field in ("scene_id", "path_sha256", "collision_policy_sha256"):
        assert kinematic_row[field] == physics_row[field]
    assert (kinematic.run_dir / "timetable.csv").read_bytes() == (physics.run_dir / "timetable.csv").read_bytes()

    assert kinematic.verdict is Verdict.VALID, kinematic_row
    checker = CollisionChecker(compose_scene(load_scene(path.scene_path)),
                               policy=load_collision_policy(kinematic_config.collision_policy))
    with (kinematic.run_dir / "samples.csv").open(newline="", encoding="utf-8") as stream:
        samples = ([float(row[f"q{i}"]) for i in range(1, 7)] for row in csv.DictReader(stream))
        measured = measure_clearance(checker, samples).criterion.distance
    assert measured == path.provenance.approval.min_distance_m
    assert measured >= tolerances.replay_min_clearance_m

    details = (f"{physics.run_dir / 'summary.csv'} | status={physics_row['status']}, "
               f"stop={physics_row['stop_reason']}, reasons={physics_row['acceptance_reasons']}, "
               f"contacts={physics_row['forbidden_contact_count']}, error={physics_row['final_error_max_rad']}")
    if physics.acceptance is Acceptance.FAIL:
        assert physics_row["acceptance"] == "FAIL" and physics_row["acceptance_reasons"], details
    assert physics.acceptance is Acceptance.PASS, details
    assert physics_row["acceptance"] == "PASS" and physics_row["status"] == "completed", details
    assert int(physics_row["forbidden_contact_count"]) == 0, details
    assert float(physics_row["final_error_max_rad"]) <= tolerances.replay_final_reach_tolerance_rad, details
