"""T047: 승인된 정상 Benchmark 경로의 기구학 및 물리 실행(002 SC-004, SC-006).

입력은 공식 카탈로그의 승인된 참조 경로다(005 T057). 최소 여유 거리는 재생 표본에서 직접 재고, 승인된 검증 기록의 Core 구간 검사
값(같은 표본)과 정확히 같은지 본다. ``approval.min_distance_m``은 더 촘촘한 표본의 값이라 이보다 클 수 없다.
"""

import csv
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from motionlab_core import Acceptance, CollisionChecker, PathPurpose, Verdict, load_path, load_scene
from motionlab_core.benchmark_catalog import load_benchmark_catalog
from motionlab_core.config import load_collision_policy
from motionlab_core.replay_run import execute_replay, load_replay_config
from motionlab_core.scene import compose_scene

CATALOG = load_benchmark_catalog(Path(__file__).resolve().parents[2] / "benchmark" / "catalog.yaml")
# 자세와 무관하게 거리가 일정해 기준 거리에서 빼는 두 쌍(002 research R13, 2026-12-14 사용자 승인)
FIXED_PAIRS = {frozenset(("floor", "shoulder_link/0")), frozenset(("pose_base_proxy", "upper_arm_link/0"))}


def _approved_normal(paths):
    return [(file, path) for file, path in paths
            if path.purpose is PathPurpose.NORMAL and path.provenance.approval is not None]


REFERENCES = [entry.case_reference() for entry in CATALOG.entries]
APPROVED_PATHS = _approved_normal((ref.reference_file, load_path(ref.reference_file)) for ref in REFERENCES)
VALIDATION = {ref.reference_file: ref.validation_ref for ref in REFERENCES}


def _obstacle_layout(scene):
    obstacles = []
    for obstacle in scene.obstacles:
        orientation = tuple(float(value) for value in obstacle.orientation)
        # w = 0인 경우에도 q와 -q의 표현을 하나로 고정한다(research R5).
        if next(value for value in orientation if value != 0) < 0:
            orientation = tuple(-value for value in orientation)
        obstacles.append((obstacle.shape.value, tuple(obstacle.size), tuple(obstacle.position), orientation))
    return tuple(sorted(obstacles))


def _min_clearance(checker, samples):
    pairs = [(p.geom1, p.geom2) for p in checker.pairs.checked if frozenset((p.geom1, p.geom2)) not in FIXED_PAIRS]
    return min(checker.distance(a, b, q).distance for q in samples for a, b in pairs)


def _summary(run_dir):
    with (run_dir / "summary.csv").open(newline="", encoding="utf-8") as stream:
        (row,) = csv.DictReader(stream)
    return row


def test_approved_paths_cover_at_least_three_obstacle_layouts():
    layouts = {_obstacle_layout(load_scene(path.scene_path)) for _, path in APPROVED_PATHS}
    assert len(layouts) >= 3, f"승인 정상 경로의 장애물 배치 {len(layouts)}개. 최소 3개 필요"


def test_every_official_case_offers_an_approved_path():
    assert len(APPROVED_PATHS) == len(CATALOG.entries) >= 20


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
        measured = _min_clearance(checker, samples)
    recorded = yaml.safe_load(VALIDATION[file].read_text(encoding="utf-8"))["checks"]["core"]["min_distance_m"]
    assert measured == recorded
    assert path.provenance.approval.min_distance_m <= measured
    assert path.provenance.approval.min_distance_m >= tolerances.replay_min_clearance_m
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
