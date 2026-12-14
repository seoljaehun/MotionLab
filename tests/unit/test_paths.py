"""T010: 경로 읽기·검증, 시간표, 참조 (specs/002-benchmark-path-execution/contracts/replay-api.md §경로와 시간표).

- 오류 code와 필드 경로는 data-model §JointPath·§오류의 표와 비교한다.
- 시간표와 참조는 research R6의 해석식으로 기대값을 계산해 완전 일치로 비교한다(Core 출력을 기대값으로 저장하지 않음, R14).
- 규칙 값은 configs/validation/tolerances.yaml `replay:`(research R13 확정)에서 읽는다.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import CoreError, ErrorCode
from motionlab_core.contracts import (
    EvidenceBasis,
    JointPath,
    PathPurpose,
    ProvenanceKind,
    TimetableRule,
    TimetableSource,
)
from motionlab_core.paths import build_timetable, load_path, reference_at, validate_path
from motionlab_core.scene import compose_scene, load_scene

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])


@pytest.fixture(scope="module")
def paths_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "paths"


@pytest.fixture(scope="module")
def default_scene(default_scene_path: Path):
    return compose_scene(load_scene(default_scene_path)).scene


@pytest.fixture(scope="module")
def rule(tolerances) -> TimetableRule:
    return TimetableRule(
        max_joint_speed_rad_s=tolerances.replay_max_joint_speed_rad_s, min_segment_s=tolerances.replay_min_segment_s
    )


def _error(fn, *args) -> CoreError:
    with pytest.raises(CoreError) as info:
        fn(*args)
    return info.value


# ---------------------------------------------------------------------------
# load_path
# ---------------------------------------------------------------------------


def test_load_valid_path_without_times(paths_dir, default_scene_path, default_scene):
    p = load_path(paths_dir / "valid_no_times.yaml")
    assert isinstance(p, JointPath)
    assert p.path_id == "fixture-pan-0p3"
    assert p.purpose is PathPurpose.TEST
    assert p.provenance.kind is ProvenanceKind.TEST_FIXTURE and p.provenance.basis is EvidenceBasis.ANALYTIC
    assert p.times is None
    expected = np.array([HOME, HOME + [0.3, 0, 0, 0, 0, 0]])
    np.testing.assert_array_equal(p.waypoints, expected)
    assert p.scene_path == default_scene_path.resolve()  # 경로 파일 기준 상대 경로
    assert p.scene_id == default_scene.scene_id and p.model_id == default_scene.model_id
    validate_path(p, default_scene)


def test_load_valid_path_with_times(paths_dir, default_scene):
    p = load_path(paths_dir / "valid_with_times.yaml")
    np.testing.assert_array_equal(p.times, [0.0, 0.5, 1.5])
    assert p.waypoints.shape == (3, 6)
    validate_path(p, default_scene)


@pytest.mark.parametrize(
    ("name", "code", "field"),
    [
        ("invalid_single_waypoint", ErrorCode.INVALID_PATH, "waypoints"),
        ("invalid_row_length", ErrorCode.DIMENSION_MISMATCH, "waypoints[1]"),
        ("invalid_nan", ErrorCode.NON_FINITE, "waypoints[1][2]"),
        ("invalid_times_first_nonzero", ErrorCode.INVALID_TIMING, "times[0]"),
        ("invalid_times_negative", ErrorCode.INVALID_TIMING, "times[1]"),
        ("invalid_times_not_increasing", ErrorCode.INVALID_TIMING, "times[2]"),
        ("invalid_times_length", ErrorCode.INVALID_TIMING, "times"),
        ("invalid_unknown_key", ErrorCode.INVALID_PATH, "speed"),
        ("invalid_duplicate_key", ErrorCode.INVALID_PATH, "path_id"),
        ("invalid_scene_id_mismatch", ErrorCode.MODEL_SCENE_MISMATCH, "scene_id"),
        ("invalid_approval_missing", ErrorCode.INVALID_PATH, "provenance.approval"),
        ("invalid_trace_ref_missing", ErrorCode.INVALID_PATH, "provenance.trace_ref"),
        ("invalid_trace_ref_case_mismatch", ErrorCode.INVALID_PATH, "provenance.trace_ref"),
    ],
)
def test_load_path_errors(paths_dir, name, code, field):
    err = _error(load_path, paths_dir / f"{name}.yaml")
    assert err.code is code, err
    assert err.field == field, err


def test_load_path_type_mismatch(tmp_path, paths_dir):
    text = (paths_dir / "valid_no_times.yaml").read_text(encoding="utf-8")
    bad = tmp_path / "p.yaml"
    bad.write_text(text.replace("purpose: test", "purpose: [test]"), encoding="utf-8")
    err = _error(load_path, bad)
    assert err.code is ErrorCode.INVALID_PATH and err.field == "purpose"


def test_load_path_missing_file(tmp_path):
    assert _error(load_path, tmp_path / "missing.yaml").code is ErrorCode.INVALID_PATH


# ---------------------------------------------------------------------------
# validate_path
# ---------------------------------------------------------------------------


def test_validate_path_joint_limits(paths_dir, default_scene):
    p = load_path(paths_dir / "invalid_out_of_limits.yaml")  # 형식은 맞다
    err = _error(validate_path, p, default_scene)
    assert err.code is ErrorCode.OUT_OF_RANGE and err.field == "waypoints[1][2]"


def test_validate_path_other_scene(paths_dir, configs_dir):
    other = compose_scene(load_scene(configs_dir / "scenes" / "three-obstacles.yaml")).scene
    err = _error(validate_path, load_path(paths_dir / "valid_no_times.yaml"), other)
    assert err.code is ErrorCode.MODEL_SCENE_MISMATCH


# ---------------------------------------------------------------------------
# build_timetable (research R6)
# ---------------------------------------------------------------------------


def _rule_times(waypoints: np.ndarray, v: float, min_seg: float) -> list[float]:
    """R6 해석식: Δt_i = max(max_j |Δq_ij| / v, min_segment_s), t_{i+1} = t_i + Δt_i."""
    times = [0.0]
    for a, b in zip(waypoints[:-1], waypoints[1:]):
        times.append(times[-1] + max(max(abs(float(y) - float(x)) for x, y in zip(a, b)) / v, min_seg))
    return times


def test_timetable_from_rule(paths_dir, rule):
    p = load_path(paths_dir / "valid_no_times.yaml")
    tt = build_timetable(p, rule)
    assert tt.source is TimetableSource.RULE and tt.rule == rule and tt.interpolation == "joint_linear"
    expected = _rule_times(p.waypoints, rule.max_joint_speed_rad_s, rule.min_segment_s)
    assert tt.times.tolist() == expected
    assert tt.duration_s == expected[-1]
    assert expected[-1] == pytest.approx(0.6)  # 0.3 rad / 0.5 rad/s


def test_timetable_rule_min_segment_for_hold(paths_dir, rule):
    """같은 waypoint가 이어진 정지 구간은 min_segment_s를 쓴다."""
    p = dataclasses.replace(load_path(paths_dir / "valid_with_times.yaml"), times=None)
    tt = build_timetable(p, rule)
    expected = _rule_times(p.waypoints, rule.max_joint_speed_rad_s, rule.min_segment_s)
    assert tt.times.tolist() == expected
    assert expected[1] == rule.min_segment_s


def test_timetable_from_path_times(paths_dir, rule):
    p = load_path(paths_dir / "valid_with_times.yaml")
    for r in (None, rule):  # times가 있으면 규칙을 쓰지 않는다
        tt = build_timetable(p, r)
        assert tt.source is TimetableSource.PATH and tt.rule is None
        assert tt.times.tolist() == [0.0, 0.5, 1.5]
        assert tt.duration_s == 1.5


def test_timetable_without_times_or_rule(paths_dir):
    err = _error(build_timetable, load_path(paths_dir / "valid_no_times.yaml"), None)
    assert err.code is ErrorCode.INVALID_CONFIG


# ---------------------------------------------------------------------------
# reference_at (research R6)
# ---------------------------------------------------------------------------


def test_reference_inside_boundary_and_after_end(paths_dir):
    p = load_path(paths_dir / "valid_with_times.yaml")
    tt = build_timetable(p, None)
    w = p.waypoints
    # 정지 구간 내부
    np.testing.assert_array_equal(reference_at(p, tt, 0.25), w[0] + 0.5 * (w[1] - w[0]))
    # waypoint 시간(경계)은 그 waypoint
    np.testing.assert_array_equal(reference_at(p, tt, 0.0), w[0])
    np.testing.assert_array_equal(reference_at(p, tt, 0.5), w[1])
    np.testing.assert_array_equal(reference_at(p, tt, 1.5), w[2])
    # 둘째 구간 내부: q = q_1 + ((t − t_1) / Δt_1)(q_2 − q_1)
    t = 1.0
    np.testing.assert_array_equal(reference_at(p, tt, t), w[1] + ((t - 0.5) / (1.5 - 0.5)) * (w[2] - w[1]))
    # t > duration이면 마지막 waypoint
    np.testing.assert_array_equal(reference_at(p, tt, 7.0), w[2])
    q = reference_at(p, tt, 1.0)
    assert q.dtype == np.float64 and q.shape == (6,) and not q.flags.writeable


def test_reference_with_rule_timetable(paths_dir, rule):
    p = load_path(paths_dir / "valid_no_times.yaml")
    tt = build_timetable(p, rule)
    w = p.waypoints
    t = 0.3
    np.testing.assert_array_equal(reference_at(p, tt, t), w[0] + (t / tt.times[1]) * (w[1] - w[0]))


@pytest.mark.parametrize("t", [-0.1, float("nan"), float("inf")])
def test_reference_rejects_bad_time(paths_dir, t):
    p = load_path(paths_dir / "valid_with_times.yaml")
    err = _error(reference_at, p, build_timetable(p, None), t)
    assert err.code is ErrorCode.INVALID_INPUT


def test_public_names_match_replay_api(repo_root):
    """T012: contracts/replay-api.md §경로와 시간표의 함수와 data-model 재생 타입이 motionlab_core에서 공개된다."""
    import re

    import motionlab_core

    api = (repo_root / "specs" / "002-benchmark-path-execution" / "contracts" / "replay-api.md").read_text(encoding="utf-8")
    section = api.split("## 경로와 시간표", 1)[1].split("\n## ", 1)[0]
    functions = set(re.findall(r"^(\w+)\(", section, flags=re.MULTILINE))
    assert functions == {"load_path", "validate_path", "build_timetable", "reference_at"}
    types = {
        "JointPath", "PathProvenance", "PathApproval", "TimetableRule", "Timetable", "ReplayMode", "ExecutionStatus",
        "StopReason", "PathPurpose", "ProvenanceKind", "EvidenceBasis", "KinematicSample", "KinematicReplayResult",
        "PhysicsSample", "ForbiddenContact", "PhysicsExecutionResult", "PhysicsSettings",
    }
    for name in functions | types:
        assert name in motionlab_core.__all__, name
        assert getattr(motionlab_core, name) is not None
