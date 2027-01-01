"""T020: 후보 파일, 끝점 검증·FK, 직접 연결 판정과 유형 의도 비교 (005 research R4, spec FR-006, FR-007, FR-013).

기대 판정·범주·첫 위반 위치는 ``tests/fixtures/benchmark-gen/README.md``에서 형상 치수로 정한 값이다.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest
import yaml

from motionlab_casegen.candidate import CandidateError, check_expectation_unchanged, load_candidate
from motionlab_casegen.context import CaseContext
from motionlab_casegen.direct import compare_intent, run_direct
from motionlab_casegen.endpoints import EndpointError, check_endpoints, pose_record
from motionlab_core.collision import CollisionChecker
from motionlab_core.config import load_collision_policy
from motionlab_core.contracts import Pose
from motionlab_core.transforms import pose_error

from tests._casegen_fixture import (
    CANDIDATES,
    FLOOR_SWEEP_GOAL,
    FLOOR_SWEEP_START,
    HOME,
    PAN,
    SCENES,
    SELF_SWEEP_GOAL,
    SELF_SWEEP_START,
)


@pytest.fixture(scope="module")
def empty():
    with CaseContext.from_file(SCENES / "empty.yaml") as ctx:
        yield ctx


@pytest.fixture(scope="module")
def box():
    with CaseContext.from_file(SCENES / "blocking-box.yaml") as ctx:
        yield ctx


# ---------------------------------------------------------------------------
# 후보 파일 (spec FR-006)
# ---------------------------------------------------------------------------


def _write_candidate(tmp_path, change):
    data = yaml.safe_load((CANDIDATES / "single-obstacle" / "arc-box" / "candidate.yaml").read_text(encoding="utf-8"))
    change(data)
    folder = tmp_path / "single-obstacle" / "arc-box"
    folder.mkdir(parents=True)
    (tmp_path / "scenes").mkdir(exist_ok=True)
    (tmp_path / "scenes" / "single-obstacle-arc-box.yaml").write_bytes((SCENES / "single-obstacle-arc-box.yaml").read_bytes())
    data["scene"] = "../../scenes/single-obstacle-arc-box.yaml"
    path = folder / "candidate.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def test_candidate_reads_expectation_and_type():
    cand = load_candidate(CANDIDATES / "single-obstacle" / "arc-box" / "candidate.yaml")
    assert (cand.type_id, cand.case_id, cand.expected_direct) == ("single-obstacle", "arc-box", "BLOCKED")
    assert cand.type.intended_violation == "obstacle"
    assert cand.expected_reason
    assert cand.scene_path.name == "single-obstacle-arc-box.yaml"
    assert cand.sha256.startswith("sha256:")


@pytest.mark.parametrize(
    ("change", "field"),
    [
        (lambda d: d.pop("expected_direct"), "expected_direct"),
        (lambda d: d["expected_direct"].pop("verdict"), "expected_direct"),
        (lambda d: d["expected_direct"].update(reason=""), "expected_direct.reason"),
        (lambda d: d["expected_direct"].update(verdict="INVALID"), "expected_direct.verdict"),
        # 대표 사례는 유형의 기대 판정을 따른다(data-model §BenchmarkType)
        (lambda d: d["expected_direct"].update(verdict="VALID"), "expected_direct.verdict"),
        (lambda d: d.update(type_id="no-such-type"), "type_id"),
        (lambda d: d.update(case_id="Bad_ID"), "case_id"),
        (lambda d: d.update(start_q=[0.0] * 5), "start_q"),
        (lambda d: d.update(extra=1), None),
    ],
)
def test_candidate_rejects_missing_or_inconsistent_fields(tmp_path, change, field):
    with pytest.raises(CandidateError) as exc:
        load_candidate(_write_candidate(tmp_path, change))
    assert exc.value.code == "INVALID_CONFIG"
    if field is not None:
        assert exc.value.field == field


def test_open_space_candidate_must_expect_valid(tmp_path):
    def change(d):
        d.update(type_id="open-space", representative=False)
        d["expected_direct"]["verdict"] = "BLOCKED"

    with pytest.raises(CandidateError) as exc:
        load_candidate(_write_candidate(tmp_path, change))
    assert exc.value.field == "expected_direct.verdict"


def test_expectation_changed_after_direct_run_is_rejected(tmp_path):
    cand = load_candidate(_write_candidate(tmp_path, lambda d: None))
    record = {"expected_direct": "BLOCKED", "candidate_sha256": cand.sha256}
    check_expectation_unchanged(cand, record)  # 같으면 통과
    changed = load_candidate(_write_candidate(tmp_path / "b", lambda d: d.update(representative=False)
                                              or d["expected_direct"].update(verdict="VALID")))
    with pytest.raises(CandidateError) as exc:
        check_expectation_unchanged(changed, record)
    assert exc.value.field == "expected_direct.verdict"
    with pytest.raises(CandidateError):
        check_expectation_unchanged(cand, {"candidate_sha256": cand.sha256})  # 기록에 기대 판정 없음


# ---------------------------------------------------------------------------
# 끝점 (spec FR-013)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "goal", "code", "field"),
    [
        (HOME.copy(), np.array([math.nan, *HOME[1:]]), "NON_FINITE", "reference_goal_q"),
        (np.array([7.0, *HOME[1:]]), HOME + 0.5 * PAN, "OUT_OF_RANGE", "start_q"),
        (HOME[:5], HOME, "DIMENSION_MISMATCH", "start_q"),
    ],
)
def test_endpoint_input_errors_keep_core_codes(empty, start, goal, code, field):
    with pytest.raises(EndpointError) as exc:
        check_endpoints(empty, start, goal)
    assert (exc.value.code, exc.value.field) == (code, field)


def test_colliding_endpoints_are_rejected(box):
    in_box = HOME + 0.6 * PAN  # TCP가 상자 중심
    with pytest.raises(EndpointError) as exc:
        check_endpoints(box, in_box, HOME)
    assert (exc.value.code, exc.value.field) == ("INVALID_START_STATE", "start_q")
    with pytest.raises(EndpointError) as exc:
        check_endpoints(box, HOME, in_box)
    assert (exc.value.code, exc.value.field) == ("INVALID_INPUT", "reference_goal_q")


def test_goal_pose_is_public_fk_within_tolerance(empty, tolerances):
    goal = HOME + 0.5 * PAN
    report = check_endpoints(empty, HOME, goal)
    fk = empty.tcp_pose(goal)
    record = pose_record(report.goal_tcp)
    restored = yaml.safe_load(yaml.safe_dump(record))  # 파일에 쓰고 읽은 값
    pos_err, rot_err = pose_error(fk, Pose(position=np.array(restored["position"]),
                                           quaternion=np.array(restored["quaternion"])))
    assert pos_err <= tolerances.fk_position_m
    assert rot_err <= tolerances.fk_orientation_rad
    assert report.fk_position_error_m <= tolerances.fk_position_m
    assert report.fk_orientation_error_rad <= tolerances.fk_orientation_rad
    # 정의값: pan 0.5 rad 강체 회전이므로 TCP 반경 0.510 m와 높이는 Home과 같다
    assert math.hypot(*record["position"][:2]) == pytest.approx(math.hypot(0.134, 0.492), abs=1e-3)
    assert record["position"][2] == pytest.approx(0.488, abs=1e-3)


# ---------------------------------------------------------------------------
# 직접 연결 판정 (spec FR-007)
# ---------------------------------------------------------------------------


def test_free_rotation_is_valid_and_adopted(empty):
    report = run_direct(empty, HOME, HOME + 0.5 * PAN, expected="VALID", intended=None)
    assert report.verdict == "VALID"
    assert report.first_invalid is None
    assert report.categories == ()
    assert (report.intent, report.action) == ("MATCH", "use_direct")
    assert report.sample_count == math.ceil(0.5 / empty.policy.max_joint_step_rad) + 1


def test_box_blocks_rotation_with_obstacle_only(box):
    report = run_direct(box, HOME, HOME + 1.2 * PAN, expected="BLOCKED", intended="obstacle")
    assert report.verdict == "BLOCKED"
    assert report.first_invalid["category"] == "obstacle"
    assert 0.25 <= report.first_invalid["t"] <= 0.45
    assert len(report.first_invalid["joint_positions"]) == 6
    assert report.categories == ("obstacle",)
    assert (report.intent, report.action) == ("MATCH", "search")


def test_floor_sweep_is_blocked_by_floor(empty):
    report = run_direct(empty, FLOOR_SWEEP_START, FLOOR_SWEEP_GOAL, expected="BLOCKED", intended="floor")
    assert report.verdict == "BLOCKED"
    assert 0.0 < report.first_invalid["t"] < 0.5
    assert report.categories == ("floor",)
    assert report.intent == "MATCH"


def test_self_sweep_is_blocked_by_self(empty):
    report = run_direct(empty, SELF_SWEEP_START, SELF_SWEEP_GOAL, expected="BLOCKED", intended="self")
    assert report.verdict == "BLOCKED"
    assert 0.0 < report.first_invalid["t"] < 0.5
    assert report.categories == ("self",)
    assert report.intent == "MATCH"


def test_missing_intended_category_is_intent_mismatch(empty):
    report = run_direct(empty, FLOOR_SWEEP_START, FLOOR_SWEEP_GOAL, expected="BLOCKED", intended="obstacle")
    assert (report.intent, report.action) == ("INTENT_MISMATCH", "report")
    assert "obstacle" in report.intent_reason


def test_mixed_categories_over_whole_interval_are_intent_mismatch():
    with CaseContext.from_file(SCENES / "mixed-probe.yaml") as ctx:
        report = run_direct(ctx, FLOOR_SWEEP_START, FLOOR_SWEEP_GOAL, expected="BLOCKED", intended="obstacle")
    # Core 구간 검사는 첫 위반(장애물)에서 멈추지만 의도 비교는 조밀 표본 전 구간의 범주 집합으로 한다
    assert report.first_invalid["category"] == "obstacle"
    assert report.categories == ("floor", "obstacle")
    assert report.category_first_t["obstacle"] < report.category_first_t["floor"]
    assert (report.intent, report.action) == ("INTENT_MISMATCH", "report")


def test_valid_direct_when_detour_intended_needs_redesign(empty):
    report = run_direct(empty, HOME, HOME + 0.5 * PAN, expected="BLOCKED", intended="obstacle")
    assert (report.intent, report.action) == ("INTENT_MISMATCH", "redesign")


def test_blocked_direct_when_valid_expected_is_reported(box):
    report = run_direct(box, HOME, HOME + 1.2 * PAN, expected="VALID", intended="obstacle")
    assert (report.intent, report.action) == ("INTENT_MISMATCH", "report")


def test_incomplete_interval_is_not_searched():
    policy = dataclasses.replace(load_collision_policy(), max_samples=10)
    with CaseContext.from_file(SCENES / "empty.yaml", policy=policy) as ctx:
        report = run_direct(ctx, HOME, HOME + 0.5 * PAN, expected="VALID", intended=None)
    assert report.verdict == "INCOMPLETE"
    assert report.incomplete_reason == "SAMPLE_LIMIT_EXCEEDED"
    assert (report.intent, report.action) == ("NOT_EVALUATED", "report")


def test_core_failure_is_error_not_valid(empty, monkeypatch):
    def boom(self, start, end):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(CollisionChecker, "check_interval", boom)
    report = run_direct(empty, HOME, HOME + 0.5 * PAN, expected="VALID", intended=None)
    assert report.verdict == "ERROR"
    assert "simulated failure" in report.error
    assert (report.intent, report.action) == ("NOT_EVALUATED", "report")


@pytest.mark.parametrize(
    ("verdict", "expected", "intended", "categories", "intent", "action"),
    [
        ("VALID", "VALID", None, (), "MATCH", "use_direct"),
        ("VALID", "BLOCKED", "obstacle", (), "INTENT_MISMATCH", "redesign"),
        ("BLOCKED", "BLOCKED", "self", ("self",), "MATCH", "search"),
        ("BLOCKED", "BLOCKED", "self", ("floor",), "INTENT_MISMATCH", "report"),
        ("BLOCKED", "BLOCKED", "floor", ("base", "floor"), "INTENT_MISMATCH", "report"),
        ("BLOCKED", "VALID", None, ("obstacle",), "INTENT_MISMATCH", "report"),
        ("INCOMPLETE", "VALID", None, (), "NOT_EVALUATED", "report"),
        ("ERROR", "BLOCKED", "obstacle", (), "NOT_EVALUATED", "report"),
    ],
)
def test_intent_table(verdict, expected, intended, categories, intent, action):
    got_intent, reason, got_action = compare_intent(verdict, expected, intended, categories)
    assert (got_intent, got_action) == (intent, action)
    assert reason
