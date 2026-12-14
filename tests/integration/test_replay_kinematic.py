"""T026: 기구학적 재생의 표본·판정·시간 불변 (spec FR-013–FR-015, research R8, data-model §KinematicReplayResult).

기대값은 해석식(표본 규칙, 보간식, 경로 시간식)과 fixture 장면의 해석적 배치(tests/fixtures/paths/README.md §기구학 fixture)에서
얻는다. Benchmark 자산을 쓰지 않는다(spec FR-031, SC-013).
"""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import (
    CoreError,
    ErrorCode,
    ExecutionStatus,
    IncompleteReason,
    IntervalCheckPolicy,
    JointState,
    PairCategory,
    ReplayMode,
    Simulation,
    StateCheckPolicy,
    TimetableRule,
    Verdict,
    load_path,
    load_scene,
)
from motionlab_core.config import load_collision_policy, load_tolerances

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "paths"
POLICY = load_collision_policy()
_TOL = load_tolerances()
RULE = TimetableRule(max_joint_speed_rad_s=_TOL.replay_max_joint_speed_rad_s, min_segment_s=_TOL.replay_min_segment_s)
PAN_PROBE_OFFSET = 1.8  # 구 중심의 pan 회전량 [rad] (README §기구학 fixture)


def _segment_n(q0: np.ndarray, q1: np.ndarray, step: float) -> int:
    """001 collision-policy/1 §관절 구간 판정: 길이 0이면 n = 0(표본 1개), 아니면 n = max(1, ceil(max|Δq| / step))."""
    delta = float(np.max(np.abs(q1 - q0)))
    return 0 if delta == 0.0 else max(1, math.ceil(delta / step))


def _replay(name: str, *, policy=None, on_tick=None):
    path = load_path(FIXTURES / name)
    sim = Simulation(load_scene(path.scene_path), collision_policy=policy)
    try:
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE, on_tick=on_tick)
        time_before = sim.time()
        status = execution.advance(10**9)
        return path, execution, status, time_before, sim.time()
    finally:
        sim.close()


@pytest.fixture(scope="module")
def free3():
    return _replay("kin_pan_free_3wp.yaml")


@pytest.fixture(scope="module")
def arc():
    return _replay("kin_pan_arc_probe.yaml")


# (1) 표본 수 ------------------------------------------------------------------


@pytest.mark.parametrize("name", ["kin_pan_free_3wp.yaml", "valid_with_times.yaml", "valid_no_times.yaml"])
def test_sample_counts_follow_interval_rule_with_shared_endpoints(name):
    path, execution, status, _, _ = _replay(name)
    result = execution.result()
    wp = path.waypoints
    ns = [_segment_n(wp[i], wp[i + 1], POLICY.max_joint_step_rad) for i in range(len(wp) - 1)]
    assert status is ExecutionStatus.COMPLETED
    assert [s.sample_count for s in result.segments] == [n + 1 for n in ns]
    assert [s.checked_count for s in result.segments] == [n + 1 for n in ns]
    assert len(result.samples) == sum(ns) + 1
    assert [s.index for s in result.samples] == list(range(len(result.samples)))
    assert execution.progress() == (len(result.samples), len(result.samples))


def test_shared_waypoint_sample_checked_once(free3):
    path, execution, *_ = free3
    samples = execution.result().samples
    hits = [s for s in samples if np.array_equal(s.joint_positions, path.waypoints[1])]
    assert len(hits) == 1
    assert (hits[0].segment, hits[0].s) == (0, 1.0)


# (2)·(3) 경로 시간, 관절 상태, TCP --------------------------------------------------


@pytest.mark.parametrize("name", ["kin_pan_free_3wp.yaml", "valid_with_times.yaml"])
def test_sample_time_joint_state_and_tcp(name):
    path = load_path(FIXTURES / name)
    sim = Simulation(load_scene(path.scene_path))
    try:
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
        execution.advance(10**9)
        result = execution.result()
        times = result.timetable.times
        wp = path.waypoints
        for sample in result.samples:
            i, s = sample.segment, sample.s
            n = _segment_n(wp[i], wp[i + 1], POLICY.max_joint_step_rad)
            if n:
                assert s == round(s * n) / n  # s_k = k / n
            else:
                assert s == 0.0
            assert sample.path_time_s == times[i] + s * (times[i + 1] - times[i])
            # 보간식 q_i + s·(q_{i+1} − q_i), s = 1이면 waypoint 그대로(reference_at과 같은 규칙)
            expected_q = wp[i + 1] if s == 1.0 else wp[i] + s * (wp[i + 1] - wp[i])
            np.testing.assert_array_equal(sample.joint_positions, expected_q)
            expected_tcp = sim.kinematics.tcp_pose(sample.joint_positions)
            np.testing.assert_array_equal(sample.tcp_pose.position, expected_tcp.position)
            np.testing.assert_array_equal(sample.tcp_pose.quaternion, expected_tcp.quaternion)
            np.testing.assert_array_equal(sample.check.joint_positions, sample.joint_positions)
    finally:
        sim.close()


def test_timed_path_uses_path_times():
    path, execution, *_ = _replay("valid_with_times.yaml")
    result = execution.result()
    np.testing.assert_array_equal(result.timetable.times, path.times)
    assert result.segments[0].sample_count == 1  # 정지 구간(길이 0): 표본 1개, 시작 표본과 같음


# (4) 유효 경로 ----------------------------------------------------------------------


def test_valid_path_reports_valid_with_policies(free3):
    path, execution, status, *_ = free3
    result = execution.result()
    assert status is ExecutionStatus.COMPLETED
    assert result.status is ExecutionStatus.COMPLETED
    assert result.mode is ReplayMode.KINEMATIC
    assert result.verdict is Verdict.VALID
    assert all(seg.verdict is Verdict.VALID for seg in result.segments)
    assert result.first_invalid is None and result.invalid_indices == ()
    assert result.policy == StateCheckPolicy(margin_m=POLICY.margin_m)
    assert result.sample_policy == IntervalCheckPolicy(
        max_joint_step_rad=POLICY.max_joint_step_rad, max_samples=POLICY.max_samples, margin_m=POLICY.margin_m
    )
    assert (result.path_id, result.model_id, result.scene_id) == (path.path_id, path.model_id, path.scene_id)
    assert result.stop_reason is None


# (5) 관통 경로 ----------------------------------------------------------------------


def test_penetrating_path_is_invalid_in_second_segment_and_checked_to_the_end(arc):
    path, execution, *_ = arc
    result = execution.result()
    samples = result.samples
    assert result.verdict is Verdict.INVALID
    assert [seg.verdict for seg in result.segments] == [Verdict.VALID, Verdict.INVALID]
    assert len(samples) == sum(seg.sample_count for seg in result.segments) - (len(result.segments) - 1)

    invalid = [s.index for s in samples if s.check.verdict is Verdict.INVALID]
    assert result.invalid_indices == tuple(invalid)
    assert len(invalid) > 1  # 첫 무효 뒤 표본도 검사함
    assert all(samples[i].segment == 1 for i in invalid)
    assert samples[-1].index > invalid[-1]  # 무효 표본 뒤(pan +1.8 너머) 표본도 끝까지 검사

    first = result.first_invalid
    assert first.index == invalid[0] and first.segment == 1
    assert (first.s, first.path_time_s) == (samples[first.index].s, samples[first.index].path_time_s)
    assert first.violations == samples[first.index].check.violations
    assert any(v.category is PairCategory.OBSTACLE for v in first.violations)

    # TCP가 구 중심에 오는 표본(pan +1.8 rad에 가장 가까운 표본)은 무효다
    pan0 = path.waypoints[0][0]
    nearest = min(samples, key=lambda s: abs(s.joint_positions[0] - pan0 - PAN_PROBE_OFFSET))
    assert nearest.check.verdict is Verdict.INVALID


# (6) 표본 한도 ----------------------------------------------------------------------


def test_segment_over_sample_limit_is_incomplete_and_not_valid():
    # valid_with_times: 구간 0은 길이 0(표본 1개), 구간 1은 shoulder_pan 0.2 rad(표본 41개 > 30)
    policy = dataclasses.replace(POLICY, max_samples=30)
    path, execution, status, *_ = _replay("valid_with_times.yaml", policy=policy)
    result = execution.result()
    assert status is ExecutionStatus.COMPLETED
    seg0, seg1 = result.segments
    assert (seg0.verdict, seg0.checked_count) == (Verdict.VALID, 1)
    n1 = _segment_n(path.waypoints[1], path.waypoints[2], POLICY.max_joint_step_rad)
    assert (seg1.verdict, seg1.incomplete_reason) == (Verdict.INCOMPLETE, IncompleteReason.SAMPLE_LIMIT_EXCEEDED)
    assert (seg1.sample_count, seg1.checked_count) == (n1 + 1, 0)
    assert result.verdict is Verdict.INCOMPLETE
    assert len(result.samples) == 1
    assert result.sample_policy.max_samples == 30


# (7) 시뮬레이션 시간 불변 -------------------------------------------------------------


@pytest.mark.parametrize("fixture_name", ["free3", "arc"])
def test_simulation_time_unchanged(fixture_name, request):
    *_, time_before, time_after = request.getfixturevalue(fixture_name)
    assert time_before == time_after == 0.0


# (8) 첫 waypoint가 무효 ----------------------------------------------------------------


def test_invalid_first_waypoint_is_reported_not_rejected():
    _, execution, status, *_ = _replay("kin_start_in_probe.yaml")
    result = execution.result()
    assert status is ExecutionStatus.COMPLETED
    assert result.verdict is Verdict.INVALID
    assert result.first_invalid.index == 0
    assert result.samples[0].check.verdict is Verdict.INVALID
    assert (result.samples[0].segment, result.samples[0].s) == (0, 0.0)


# 실행 진행과 new_execution 규칙 (T028·T029) ----------------------------------------------------


def test_on_tick_called_after_each_tick_and_advance_pauses():
    ticks: list[int] = []
    path = load_path(FIXTURES / "valid_no_times.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE, on_tick=ticks.append)
        assert execution.status is ExecutionStatus.READY
        assert sim.active_execution() is execution
        assert execution.advance(5) is ExecutionStatus.PAUSED
        assert execution.progress()[0] == 5
        with pytest.raises(CoreError) as exc:
            execution.result()
        assert exc.value.code is ErrorCode.INVALID_STATE
        assert execution.advance(10**9) is ExecutionStatus.COMPLETED
        total = execution.progress()[1]
        assert ticks == list(range(1, total + 1))
        with pytest.raises(CoreError) as exc:
            execution.advance(1)
        assert exc.value.code is ErrorCode.INVALID_STATE
        assert sim.active_execution() is None


def test_first_waypoint_applied_at_zero_velocity_and_last_sample_left_applied():
    path = load_path(FIXTURES / "valid_no_times.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
        execution.advance(1)
        state = sim.joint_state()
        np.testing.assert_array_equal(state.positions, path.waypoints[0])
        np.testing.assert_array_equal(state.velocities, np.zeros(6))
        np.testing.assert_array_equal(sim.actuator_targets().positions, path.waypoints[0])
        execution.advance(10**9)
        np.testing.assert_array_equal(sim.joint_state().positions, path.waypoints[-1])


def test_active_execution_blocks_state_changes():
    path = load_path(FIXTURES / "valid_no_times.yaml")
    scene = load_scene(path.scene_path)
    with Simulation(scene) as sim:
        snap = sim.snapshot()
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
        execution.advance(1)
        state = JointState(model_id=path.model_id, scene_id=path.scene_id, positions=path.waypoints[0])
        blocked = [
            lambda: sim.set_joint_state(state),
            lambda: sim.restore(snap),
            lambda: sim.switch_scene(scene),
            lambda: sim.step(1),
            lambda: sim.run(),
            lambda: sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE),
        ]
        for call in blocked:
            with pytest.raises(CoreError) as exc:
                call()
            assert exc.value.code is ErrorCode.INVALID_STATE
        sim.joint_state()  # 조회는 허용
        sim.collision.check_state(path.waypoints[0])
        execution.advance(10**9)
        sim.set_joint_state(state)  # 끝난 뒤에는 허용
        sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)


def test_new_execution_validates_before_running():
    path = load_path(FIXTURES / "valid_no_times.yaml")
    other = load_scene(FIXTURES / "scenes" / "kin-home-probe.yaml")
    with Simulation(other) as sim:
        with pytest.raises(CoreError) as exc:
            sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
        assert exc.value.code is ErrorCode.MODEL_SCENE_MISMATCH
        assert sim.active_execution() is None
    with Simulation(load_scene(path.scene_path)) as sim:
        with pytest.raises(CoreError) as exc:
            sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=None)
        assert exc.value.code is ErrorCode.INVALID_CONFIG
        sim.run()
        try:
            with pytest.raises(CoreError) as exc:
                sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
            assert exc.value.code is ErrorCode.INVALID_STATE
        finally:
            sim.pause()
