"""T023: 최소 여유 거리, 단순 정리, 시간표, 저장 후 재로딩, 실측치, 자동 판정, ``validation.yaml`` 절 (005 data-model
§CaseValidation, research R5·R7·R14, spec FR-010, FR-014, FR-015, FR-019).

실측치 기대값은 data-model §CaseValidation 계산 방법의 식에 손으로 넣어 구한 값이다.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from motionlab_casegen.context import FIXED_PAIRS, CaseContext
from motionlab_casegen.metrics import (
    detour_m,
    joint_deltas_deg,
    joint_limit_margin_deg,
    joint_path_length_rad,
    max_joint_interval_rad,
    orientation_change_deg,
    position_diff_mm,
    tcp_path_length_m,
)
from motionlab_casegen.records import (
    AUTO_CHECKS,
    VALIDATION_SECTIONS,
    auto_result,
    meets_clearance,
    write_path_file,
    write_validation,
)
from motionlab_casegen.shortcut import choose_reference, shortcut
from motionlab_casegen.timing import check_times, reference_times
from motionlab_core import load_path
from motionlab_core.contracts import JointPath, PathProvenance
from motionlab_core.model import compute_model_id
from motionlab_core.scene import compute_scene_id, load_scene
from tests._casegen_fixture import HOME, PAN, SCENES

# ---------------------------------------------------------------------------
# 최소 여유 거리 (research R14-1: 0.02 m, 예외 없음)
# ---------------------------------------------------------------------------


def test_clearance_threshold_includes_boundary(tolerances):
    threshold = tolerances.replay_min_clearance_m
    assert threshold == 0.02
    assert meets_clearance(0.02, threshold)
    assert meets_clearance(0.05, threshold)
    assert not meets_clearance(np.nextafter(0.02, 0.0), threshold)
    assert not meets_clearance(math.nan, threshold)


def test_clearance_excludes_only_the_two_fixed_pairs():
    with CaseContext.from_file(SCENES / "empty.yaml") as ctx:
        c = ctx.clearance(HOME)
        all_pairs = {frozenset((p.geom1, p.geom2)) for p in ctx.checker.pairs.checked}
        distances = {frozenset((p[0], p[1])): ctx.checker.distance(p[0], p[1], HOME).distance
                     for p in ((q.geom1, q.geom2) for q in ctx.checker.pairs.checked)}
    assert FIXED_PAIRS <= all_pairs
    # 바닥–shoulder_link는 원본 MJCF 치수로 어느 자세에서나 3 mm다(tests/unit/test_collision_fixed_pairs.py)
    assert {c.overall.geom1, c.overall.geom2} == {"floor", "shoulder_link/0"}
    assert c.overall.distance == pytest.approx(0.003, abs=1e-9)
    assert frozenset((c.criterion.geom1, c.criterion.geom2)) not in FIXED_PAIRS
    others = [d for pair, d in distances.items() if pair not in FIXED_PAIRS]
    assert c.criterion.distance == min(others)


def test_auto_result_has_no_exception_path_and_no_physics():
    passing = dict.fromkeys(AUTO_CHECKS, True)
    assert auto_result(passing) == ("PASS", [])
    assert auto_result({**passing, "clearance": False}) == ("FAIL", ["clearance"])
    assert auto_result({**passing, "dense": False, "reload": False}) == ("FAIL", ["dense", "reload"])
    assert "physics" not in AUTO_CHECKS
    with pytest.raises(ValueError):
        auto_result({**passing, "physics": False})  # 물리 결과는 auto_result에 들어가지 않는다
    with pytest.raises(ValueError):
        auto_result({k: v for k, v in passing.items() if k != "clearance"})  # 빠진 검사도 통과가 아니다


# ---------------------------------------------------------------------------
# 단순 정리 (research R5, spec FR-010)
# ---------------------------------------------------------------------------

WPS = np.array([[float(i), 0, 0, 0, 0, 0] for i in range(6)])


def test_shortcut_removes_waypoints_only_and_is_deterministic():
    blocked = {(0, 3), (0, 4), (0, 5), (2, 5)}

    def ok(a, b):
        return (int(a[0]), int(b[0])) not in blocked

    first = shortcut(WPS, ok)
    assert np.array_equal(first, shortcut(WPS, ok))
    # 0에서 가장 먼 연결 가능 점 2, 2에서 가장 먼 점 4, 그다음 5
    assert [int(w[0]) for w in first] == [0, 2, 4, 5]
    assert all(any(np.array_equal(w, v) for v in WPS) for w in first)  # 새 점 없음
    assert [int(w[0]) for w in shortcut(WPS, lambda a, b: True)] == [0, 5]
    assert np.array_equal(shortcut(WPS, lambda a, b: int(b[0]) - int(a[0]) == 1), WPS)


def test_failed_shortcut_keeps_the_raw_path():
    raw, simplified = WPS, WPS[[0, 5]]
    chosen, used, failure = choose_reference(raw, simplified, lambda w: (len(w) > 2, "dense violation"))
    assert np.array_equal(chosen, raw) and not used and failure == "dense violation"
    chosen, used, failure = choose_reference(raw, simplified, lambda w: (True, "ok"))
    assert np.array_equal(chosen, simplified) and used and failure is None


# ---------------------------------------------------------------------------
# 시간표 (research R7)
# ---------------------------------------------------------------------------


def _joint_path(wps):
    scene = load_scene(SCENES / "empty.yaml")
    return JointPath(
        path_id="t", model_id=compute_model_id(), scene_id=compute_scene_id(scene, compute_model_id()), waypoints=wps,
        provenance=PathProvenance(kind="test_fixture", author="t", created_on="2026-12-22", basis="analytic"),
        purpose="normal",
    )


def test_reference_times_follow_existing_rule(tolerances):
    wps = np.array([HOME, HOME + 0.3 * PAN, HOME + 0.3 * PAN + [0, 0.02, 0, 0, 0, 0], HOME])
    times, rule = reference_times(_joint_path(wps), tolerances)
    assert (rule.rule, rule.max_joint_speed_rad_s, rule.min_segment_s) == ("constant_joint_speed", 0.5, 0.1)
    # Δt = max(max|Δq| / 0.5, 0.1): 0.6, max(0.04, 0.1) = 0.1, 0.6
    assert times.tolist() == pytest.approx([0.0, 0.6, 0.7, 1.3], abs=1e-12)
    check_times(times)


@pytest.mark.parametrize("bad", [[0.0, 0.5, 0.5], [0.1, 0.5], [0.0, math.inf], [0.0, -1.0]])
def test_times_must_be_finite_and_strictly_increasing(bad):
    with pytest.raises(ValueError):
        check_times(np.array(bad))


# ---------------------------------------------------------------------------
# 저장 후 재로딩
# ---------------------------------------------------------------------------


def test_path_file_round_trip_is_bit_exact(tmp_path):
    scene_file = tmp_path / "scenes" / "s.yaml"
    scene_file.parent.mkdir()
    scene_file.write_bytes((SCENES / "empty.yaml").read_bytes())
    scene_id = compute_scene_id(load_scene(scene_file), compute_model_id())
    wps = np.array([HOME, HOME + (1 / 3) * PAN + [0, 1e-17, 0, 0, 0, 0], HOME + 0.1234567890123 * PAN])
    target = tmp_path / "cases" / "open-space" / "x" / "reference.yaml"
    write_path_file(
        target, path_id="open-space_x_ref", scene_ref="../../../scenes/s.yaml", scene_id=str(scene_id), purpose="normal",
        waypoints=wps, times=np.array([0.0, 0.7, 1.4]),
        provenance={"kind": "benchmark_generated", "source_case": "open-space/x",
                    "trace_ref": "benchmark/cases/open-space/x/validation.yaml", "author": "MotionLab",
                    "created_on": "2026-12-22", "basis": "user_approval"},
    )
    loaded = load_path(target)
    assert np.array_equal(loaded.waypoints, wps)
    assert loaded.times.tolist() == [0.0, 0.7, 1.4]
    assert loaded.provenance.awaiting_approval


# ---------------------------------------------------------------------------
# 실측치 (data-model §CaseValidation 계산 방법)
# ---------------------------------------------------------------------------


def test_metrics_match_hand_values():
    assert position_diff_mm([0, 0, 0], [0.003, 0.004, 0.0]) == pytest.approx(5.0)
    # z축 90° 회전: q = (cos 45°, 0, 0, sin 45°)
    assert orientation_change_deg([1, 0, 0, 0], [math.sqrt(0.5), 0, 0, math.sqrt(0.5)]) == pytest.approx(90.0)
    assert orientation_change_deg([1, 0, 0, 0], [-1, 0, 0, 0]) == pytest.approx(0.0)  # q와 −q는 같다
    assert joint_deltas_deg([0] * 6, [math.pi / 2, -math.pi, 0, 0, 0, 0.1]) == pytest.approx(
        [90.0, 180.0, 0, 0, 0, math.degrees(0.1)])
    wps = np.array([[0, 0, 0, 0, 0, 0], [0.3, 0.4, 0, 0, 0, 0], [0.3, 0.4, 0, 0, 0, 1.2]], dtype=float)
    assert joint_path_length_rad(wps) == pytest.approx(0.5 + 1.2)
    assert max_joint_interval_rad(wps) == pytest.approx(1.2)
    tcp = np.array([[0, 0, 0], [0.3, 0.4, 0], [0.3, 0.4, 1.2]])
    assert tcp_path_length_m(tcp) == pytest.approx(1.7)
    assert detour_m(tcp) == pytest.approx(1.7 - 1.3)  # 직선 거리 √(0.3² + 0.4² + 1.2²) = 1.3
    ranges = np.array([[-1.0, 1.0]] * 6)
    samples = np.array([[0.9, 0, 0, 0, 0, 0], [0, -0.95, 0, 0, 0, 0]])
    margin, joint = joint_limit_margin_deg(samples, ranges)
    assert margin == pytest.approx(math.degrees(0.05)) and joint == 2  # 관절 번호는 1부터


# ---------------------------------------------------------------------------
# validation.yaml 절 (data-model §CaseValidation)
# ---------------------------------------------------------------------------


def test_validation_sections_are_complete(tmp_path):
    assert VALIDATION_SECTIONS == (
        "identity", "endpoints", "direct", "search", "clearance", "path", "checks", "timing", "kinematic", "physics",
        "resources", "external_refs", "auto_result",
    )
    doc = {name: {} for name in VALIDATION_SECTIONS}
    doc["external_refs"] = []
    target = tmp_path / "validation.yaml"
    write_validation(target, doc)
    text = target.read_text(encoding="utf-8")
    positions = [text.index(f"\n{name}:") if not text.startswith(f"{name}:") else 0 for name in VALIDATION_SECTIONS]
    assert positions == sorted(positions)
    with pytest.raises(ValueError):
        write_validation(tmp_path / "v2.yaml", {k: v for k, v in doc.items() if k != "physics"})
