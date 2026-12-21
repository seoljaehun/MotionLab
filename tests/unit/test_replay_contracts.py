"""T008: 경로 실행(재생) 데이터 계약 (specs/002-benchmark-path-execution/data-model.md).

- 모든 재생 타입은 frozen이고 배열 필드는 읽기 전용 float64 사본이다(001 data-model 공통 규칙).
- enum 값은 data-model의 표기와 같다.
- JointPath·PathProvenance 형식 규칙(data-model §JointPath, §PathProvenance)과 오류 code.
- 등록표: 관절 [rad], 시간 [s], TCP는 Pose(World) 항목을 따른다.
기대값은 data-model 표에서 옮긴다(Core 출력을 기대값으로 쓰지 않음, research R14).
"""

from __future__ import annotations

import dataclasses
import datetime as dt

import numpy as np
import pytest

from motionlab_core.contracts import (
    FIELD_FRAMES_UNITS,
    Acceptance,
    AcceptanceReason,
    Contact,
    EvidenceBasis,
    ExecutionStatus,
    ForbiddenContact,
    IntervalCheckPolicy,
    JointPath,
    KinematicReplayResult,
    KinematicSample,
    ModelId,
    PathApproval,
    PathProvenance,
    PathPurpose,
    PhysicsExecutionResult,
    PhysicsSample,
    PhysicsSettings,
    Pose,
    ProvenanceKind,
    ReplayMode,
    SceneId,
    StateCheckPolicy,
    StateCheckResult,
    StopReason,
    Timetable,
    TimetableRule,
    TimetableSource,
    TrackingSummary,
    Verdict,
)
from motionlab_core.errors import CoreError, ErrorCode

MODEL_ID = ModelId("menagerie/universal_robots_ur5e@" + "0" * 40 + "+sha256:" + "a" * 12)
SCENE_ID = SceneId("default@sha256:" + "b" * 12)
HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]  # ur5e.xml keyframe home
DAY = dt.date(2026, 12, 14)


def _prov(**kw) -> PathProvenance:
    base = dict(kind="test_fixture", author="tests", created_on=DAY, basis="analytic")
    base.update(kw)
    return PathProvenance(**base)


def _approval(**kw) -> PathApproval:
    base = dict(approved_by="user", approved_on=DAY, scope="normal replay", revalidation_ref="runs/x", min_distance_m=0.045)
    base.update(kw)
    return PathApproval(**base)


def _path(**kw) -> JointPath:
    end = list(HOME)
    end[0] += 0.3
    base = dict(
        path_id="p1", model_id=MODEL_ID, scene_id=SCENE_ID, waypoints=[HOME, end], provenance=_prov(), purpose="test"
    )
    base.update(kw)
    return JointPath(**base)


def _error(fn, *args, **kw) -> CoreError:
    with pytest.raises(CoreError) as info:
        fn(*args, **kw)
    return info.value


# ---------------------------------------------------------------------------
# enum 값 (data-model §ReplayMode, §ExecutionStatus, §StopReason, §JointPath, §PathProvenance, §PhysicsExecutionResult)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("enum_type", "values"),
    [
        (ReplayMode, {"KINEMATIC", "PHYSICS"}),
        (ExecutionStatus, {"READY", "RUNNING", "PAUSED", "COMPLETED", "STOPPED"}),
        (StopReason, {"USER_STOP", "RESET", "CLOSED", "FORBIDDEN_CONTACT", "NUMERICAL_ERROR", "ERROR"}),
        (PathPurpose, {"normal", "expected_collision", "test"}),
        # benchmark_generated: 005 research R10(경로 형식 계약 확장, 하위 호환)
        (ProvenanceKind, {"benchmark_direct", "benchmark_generated", "hand_authored", "test_fixture", "user_provided"}),
        (EvidenceBasis, {"benchmark_expectation", "user_approval", "analytic"}),
        (TimetableSource, {"path", "rule"}),
        (Acceptance, {"PASS", "FAIL", "NOT_EVALUATED"}),
        (AcceptanceReason, {"NOT_COMPLETED", "FORBIDDEN_CONTACT", "FINAL_REACH_EXCEEDED"}),
    ],
    ids=lambda v: v.__name__ if isinstance(v, type) else "",
)
def test_enum_values(enum_type, values):
    assert {m.value for m in enum_type} == values


def test_new_error_codes():
    for name in ("INVALID_PATH", "INVALID_TIMING", "INVALID_START_STATE"):
        assert ErrorCode(name).value == name


# ---------------------------------------------------------------------------
# JointPath
# ---------------------------------------------------------------------------


def test_joint_path_arrays_are_readonly_float64_copies():
    rows = [list(HOME), list(HOME)]
    times = [0.0, 1.0]
    p = _path(waypoints=rows, times=times)
    assert p.waypoints.shape == (2, 6) and p.waypoints.dtype == np.float64
    assert p.times.shape == (2,) and p.times.dtype == np.float64
    assert not p.waypoints.flags.writeable and not p.times.flags.writeable
    rows[0][0] = 9.0
    times[1] = 5.0
    assert p.waypoints[0, 0] == HOME[0] and p.times[1] == 1.0
    with pytest.raises(ValueError):
        p.waypoints[0, 0] = 1.0


def test_joint_path_is_frozen():
    p = _path()
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.path_id = "other"  # type: ignore[misc]
    assert p.purpose is PathPurpose.TEST
    assert p.times is None


def test_joint_path_equality_compares_array_contents():
    assert _path() == _path()
    assert _path() != _path(path_id="p2")


@pytest.mark.parametrize(
    ("kw", "code", "field"),
    [
        ({"path_id": "Bad ID"}, ErrorCode.INVALID_PATH, "path_id"),
        ({"path_id": "a" * 65}, ErrorCode.INVALID_PATH, "path_id"),
        ({"waypoints": [HOME]}, ErrorCode.INVALID_PATH, "waypoints"),
        ({"waypoints": [HOME, HOME[:5]]}, ErrorCode.DIMENSION_MISMATCH, "waypoints[1]"),
        ({"waypoints": [HOME, [*HOME[:2], float("nan"), *HOME[3:]]]}, ErrorCode.NON_FINITE, "waypoints[1][2]"),
        ({"waypoints": [HOME, [*HOME[:5], "x"]]}, ErrorCode.INVALID_PATH, "waypoints[1][5]"),
        ({"times": [0.1, 1.0]}, ErrorCode.INVALID_TIMING, "times[0]"),
        ({"times": [0.0, -1.0]}, ErrorCode.INVALID_TIMING, "times[1]"),
        ({"times": [0.0, 0.0]}, ErrorCode.INVALID_TIMING, "times[1]"),
        ({"times": [0.0, float("inf")]}, ErrorCode.INVALID_TIMING, "times[1]"),
        ({"times": [0.0, 1.0, 2.0]}, ErrorCode.INVALID_TIMING, "times"),
        ({"purpose": "demo"}, ErrorCode.INVALID_PATH, "purpose"),
    ],
)
def test_joint_path_format_errors(kw, code, field):
    err = _error(_path, **kw)
    assert err.code is code
    assert err.field == field


# ---------------------------------------------------------------------------
# PathProvenance (data-model §PathProvenance)
# ---------------------------------------------------------------------------


def test_user_approval_basis_requires_approval():
    err = _error(_prov, kind="hand_authored", basis="user_approval")
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.approval"
    ok = _prov(kind="user_provided", basis="user_approval", approval=_approval())
    assert ok.approval.approved_on == DAY


@pytest.mark.parametrize("kind", ["benchmark_direct", "hand_authored"])
def test_benchmark_candidate_can_await_user_approval(kind):
    provenance = _prov(
        kind=kind, basis="user_approval", source_case="DEV-CASE", trace_ref="revalidation.csv#DEV-CASE"
    )
    assert _path(provenance=provenance, purpose="normal").provenance.awaiting_approval
    err = _error(_path, provenance=provenance, purpose="test")
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.approval"


def test_source_case_requires_matching_trace_ref():
    err = _error(_prov, kind="benchmark_direct", basis="benchmark_expectation", source_case="EDGE-HIT-OBS-simple")
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.trace_ref"
    err = _error(
        _prov,
        kind="benchmark_direct",
        basis="benchmark_expectation",
        source_case="EDGE-HIT-OBS-simple",
        trace_ref="benchmark/e01_v6/revalidation.csv#DEV-OBS-BOX-simple",
    )
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.trace_ref"
    ok = _prov(
        kind="benchmark_direct",
        basis="benchmark_expectation",
        source_case="EDGE-HIT-OBS-simple",
        trace_ref="benchmark/e01_v6/revalidation.csv#EDGE-HIT-OBS-simple",
    )
    assert ok.kind is ProvenanceKind.BENCHMARK_DIRECT and ok.basis is EvidenceBasis.BENCHMARK_EXPECTATION


@pytest.mark.parametrize(
    ("kw", "field"),
    [
        ({"kind": "invented"}, "provenance.kind"),
        ({"basis": "guess"}, "provenance.basis"),
        ({"author": ""}, "provenance.author"),
        ({"created_on": "14/12/2026"}, "provenance.created_on"),
        ({"created_on": dt.datetime(2026, 12, 14, 9, 0)}, "provenance.created_on"),
    ],
)
def test_provenance_field_errors(kw, field):
    err = _error(_prov, **kw)
    assert err.code is ErrorCode.INVALID_PATH and err.field == field


def test_provenance_accepts_iso_date_string():
    assert _prov(created_on="2026-12-14").created_on == DAY


def test_approval_min_distance_must_be_finite():
    err = _error(_approval, min_distance_m=float("nan"))
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.approval.min_distance_m"


# ---------------------------------------------------------------------------
# TimetableRule, Timetable, PhysicsSettings
# ---------------------------------------------------------------------------


def test_timetable_rule_values():
    r = TimetableRule(max_joint_speed_rad_s=0.5, min_segment_s=0.1)
    assert r.rule == "constant_joint_speed"
    for kw, field in [
        ({"rule": "trapezoid"}, "rule"),
        ({"max_joint_speed_rad_s": 0.0}, "max_joint_speed_rad_s"),
        ({"min_segment_s": -0.1}, "min_segment_s"),
        ({"min_segment_s": float("nan")}, "min_segment_s"),
    ]:
        args = dict(max_joint_speed_rad_s=0.5, min_segment_s=0.1)
        args.update(kw)
        err = _error(TimetableRule, **args)
        assert err.code is ErrorCode.INVALID_CONFIG and err.field == field


def test_timetable_fields():
    rule = TimetableRule(max_joint_speed_rad_s=0.5, min_segment_s=0.1)
    tt = Timetable(times=[0.0, 0.6], source="rule", rule=rule)
    assert tt.source is TimetableSource.RULE and tt.interpolation == "joint_linear"
    assert tt.duration_s == 0.6
    assert not tt.times.flags.writeable
    with pytest.raises(dataclasses.FrozenInstanceError):
        tt.duration_s = 1.0  # type: ignore[misc]
    assert _error(Timetable, times=[0.0, 0.6], source="path", rule=rule).field == "rule"
    assert _error(Timetable, times=[0.0, 0.6], source="rule").field == "rule"
    assert _error(Timetable, times=[0.0, 0.6], source="path", interpolation="spline").field == "interpolation"


def test_physics_settings():
    s = PhysicsSettings(settle_s=2.0, final_reach_tolerance_rad=0.03)
    assert s.record_every_steps == 10
    for kw, field in [
        ({"settle_s": -0.1}, "settle_s"),
        ({"final_reach_tolerance_rad": -0.03}, "final_reach_tolerance_rad"),
        ({"record_every_steps": 0}, "record_every_steps"),
        ({"record_every_steps": True}, "record_every_steps"),
    ]:
        args = dict(settle_s=2.0, final_reach_tolerance_rad=0.03)
        args.update(kw)
        err = _error(PhysicsSettings, **args)
        assert err.code is ErrorCode.INVALID_CONFIG and err.field == field


# ---------------------------------------------------------------------------
# 결과 타입
# ---------------------------------------------------------------------------

_POSE = Pose(position=[0.0, 0.0, 0.0], quaternion=[1.0, 0.0, 0.0, 0.0])
_POLICY = StateCheckPolicy(margin_m=0.002)
_TT = Timetable(times=[0.0, 1.0], source="path")


def _check() -> StateCheckResult:
    return StateCheckResult(verdict="VALID", joint_positions=HOME, violations=(), min_distance=None, policy=_POLICY)


def _kin(**kw) -> KinematicReplayResult:
    base = dict(
        path_id="p1",
        model_id=MODEL_ID,
        scene_id=SCENE_ID,
        timetable=_TT,
        status="COMPLETED",
        policy=_POLICY,
        verdict="VALID",
        segments=(),
        samples=[KinematicSample(index=0, segment=0, s=0.0, path_time_s=0.0, joint_positions=HOME, tcp_pose=_POSE, check=_check())],
        sample_policy=IntervalCheckPolicy(max_joint_step_rad=0.01, max_samples=10000, margin_m=0.002),
    )
    base.update(kw)
    return KinematicReplayResult(**base)


def test_kinematic_result_shapes_and_stop_rules():
    r = _kin()
    assert r.mode is ReplayMode.KINEMATIC and isinstance(r.samples, tuple)
    assert not r.samples[0].joint_positions.flags.writeable
    # STOPPED는 stop_reason이 있어야 하고 판정은 INCOMPLETE다(data-model §StopReason 대응표)
    assert _kin(status="STOPPED", stop_reason="USER_STOP", verdict="INCOMPLETE").stop_reason is StopReason.USER_STOP
    assert _error(_kin, status="STOPPED", stop_reason="USER_STOP", verdict="VALID").field == "verdict"
    assert _error(_kin, status="STOPPED", verdict="INCOMPLETE").field == "stop_reason"
    assert _error(_kin, stop_reason="USER_STOP").field == "stop_reason"
    assert _error(_kin, status="RUNNING").field == "status"
    assert _error(_kin, mode="PHYSICS").field == "mode"


def _sample() -> PhysicsSample:
    z = [0.0] * 6
    return PhysicsSample(
        step=1, sim_time_s=0.002, ref_positions=HOME, positions=HOME, velocities=z, joint_error=z,
        ref_tcp=_POSE, tcp=_POSE, tcp_position_error_m=0.0, tcp_rotation_error_rad=0.0,
    )


def _phys(**kw) -> PhysicsExecutionResult:
    base = dict(
        path_id="p1",
        model_id=MODEL_ID,
        scene_id=SCENE_ID,
        timetable=_TT,
        status="COMPLETED",
        policy=_POLICY,
        samples=[_sample()],
        steps_completed=1500,
        sim_time_end_s=3.0,
        settle_s=2.0,
        final_error=[0.01, 0.0, 0.0, 0.0, 0.0, 0.0],
        final_reach_tolerance_rad=0.03,
        acceptance="PASS",
    )
    base.update(kw)
    return PhysicsExecutionResult(**base)


def test_physics_result_shapes_and_acceptance_rules():
    r = _phys()
    assert r.mode is ReplayMode.PHYSICS and r.acceptance is Acceptance.PASS
    assert r.final_error.shape == (6,) and not r.final_error.flags.writeable
    assert not r.samples[0].joint_error.flags.writeable
    fail = _phys(acceptance="FAIL", acceptance_reasons=["FINAL_REACH_EXCEEDED"])
    assert fail.acceptance_reasons == (AcceptanceReason.FINAL_REACH_EXCEEDED,)
    assert _error(_phys, acceptance="FAIL").field == "acceptance_reasons"
    assert _error(_phys, acceptance_reasons=["NOT_COMPLETED"]).field == "acceptance_reasons"
    stopped = dict(status="STOPPED", stop_reason="USER_STOP")
    assert _error(_phys, **stopped).field == "acceptance"  # 중단은 PASS가 아니다
    assert _phys(**stopped, acceptance="NOT_EVALUATED").acceptance is Acceptance.NOT_EVALUATED
    contact = Contact(
        geom1="a", geom2="b", category="obstacle", position=[0, 0, 0], normal=[0, 0, 1], force_world=[0, 0, 1], distance=-0.001
    )
    fc = ForbiddenContact(sim_time_s=0.5, step=250, contact=contact)
    assert _error(_phys, forbidden_contacts=[fc, fc], acceptance="FAIL", acceptance_reasons=["FORBIDDEN_CONTACT"]).field == (
        "forbidden_contacts"
    )


def test_tracking_summary_arrays():
    t = TrackingSummary(max_abs_joint_error=[0.1] * 6, rms_joint_error=[0.05] * 6, max_tcp_position_error_m=0.01, max_tcp_rotation_error_rad=0.02)
    assert not t.rms_joint_error.flags.writeable
    assert _error(TrackingSummary, max_abs_joint_error=[0.1] * 5, rms_joint_error=[0.0] * 6,
                  max_tcp_position_error_m=0.0, max_tcp_rotation_error_rad=0.0).code is ErrorCode.DIMENSION_MISMATCH


# ---------------------------------------------------------------------------
# 등록표 (data-model §JointPath [rad], §Timetable [s], §PhysicsSample)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "value"),
    [
        (("JointPath", "waypoints"), ("joint", "rad")),
        (("JointPath", "times"), ("none", "s")),
        (("Timetable", "times"), ("none", "s")),
        (("Timetable", "duration_s"), ("none", "s")),
        (("TimetableRule", "max_joint_speed_rad_s"), ("joint", "rad/s")),
        (("KinematicSample", "joint_positions"), ("joint", "rad")),
        (("KinematicSample", "path_time_s"), ("none", "s")),
        (("PhysicsSample", "ref_positions"), ("joint", "rad")),
        (("PhysicsSample", "positions"), ("joint", "rad")),
        (("PhysicsSample", "velocities"), ("joint", "rad/s")),
        (("PhysicsSample", "sim_time_s"), ("none", "s")),
        (("PhysicsSample", "tcp_position_error_m"), ("world", "m")),
        (("PhysicsExecutionResult", "final_error"), ("joint", "rad")),
    ],
    ids=lambda v: ".".join(v) if isinstance(v[0], str) and v[0][0].isupper() else "",
)
def test_replay_units_registered(key, value):
    assert FIELD_FRAMES_UNITS[key] == value


def test_tcp_fields_are_world_poses():
    hints = {f.name: f.type for f in dataclasses.fields(KinematicSample)}
    assert hints["tcp_pose"] in ("Pose", Pose)
    hints = {f.name: f.type for f in dataclasses.fields(PhysicsSample)}
    assert hints["ref_tcp"] in ("Pose", Pose) and hints["tcp"] in ("Pose", Pose)
    assert _POSE.frame == "world"
    assert FIELD_FRAMES_UNITS[("Pose", "position")] == ("world", "m")
