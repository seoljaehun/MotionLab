"""T031 물리 재생 통합 시험. Benchmark 없이 해석적 fixture와 계약식으로 판정한다."""

from dataclasses import replace
import math
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import (
    Acceptance,
    AcceptanceReason,
    CoreError,
    ErrorCode,
    ExecutionStatus,
    PhysicsExecutionResult,
    PhysicsSettings,
    ReplayMode,
    Simulation,
    StopReason,
    TimetableRule,
    load_path,
    load_scene,
    reference_at,
)
from motionlab_core.contracts import PathProvenance
from motionlab_core.config import load_tolerances
from motionlab_core.transforms import pose_error

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "paths"
TOLERANCES = load_tolerances()
SETTINGS = PhysicsSettings(TOLERANCES.replay_settle_s, TOLERANCES.replay_final_reach_tolerance_rad)
RULE = TimetableRule(
    max_joint_speed_rad_s=TOLERANCES.replay_max_joint_speed_rad_s,
    min_segment_s=TOLERANCES.replay_min_segment_s,
)


def _actuator_settings(sim):
    model = sim._model
    return tuple(
        array.copy()
        for array in (model.actuator_gainprm, model.actuator_biasprm, model.actuator_ctrlrange, model.actuator_forcerange)
    )


@pytest.fixture(scope="module")
def short_pan():
    path = load_path(FIXTURES / "physics_short_pan.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        sim.step(3)
        start_time = sim.time()
        actuator_before = _actuator_settings(sim)
        observed = []

        def on_tick(step):
            target = sim.actuator_targets().positions
            state = sim.joint_state()
            observed.append((step, target, state, sim.kinematics.tcp_pose(target), sim.kinematics.tcp_pose()))

        execution = sim.new_execution(path, ReplayMode.PHYSICS, physics=SETTINGS, on_tick=on_tick)
        total = math.ceil((path.times[-1] + SETTINGS.settle_s) / sim.timestep)
        assert execution.progress() == (0, total)
        assert execution.advance(1) is ExecutionStatus.PAUSED
        assert execution.progress() == (1, total)
        assert execution.advance(total) is ExecutionStatus.COMPLETED
        assert execution.progress() == (total, total)
        actuator_after = _actuator_settings(sim)
        for before, after in zip(actuator_before, actuator_after, strict=True):
            np.testing.assert_array_equal(before, after)
        return execution, execution.result(), observed, start_time, sim.timestep


def test_targets_time_and_sample_schedule(short_pan):
    execution, result, observed, start_time, timestep = short_pan
    assert isinstance(result, PhysicsExecutionResult)
    total = math.ceil((execution.path.times[-1] + SETTINGS.settle_s) / timestep)
    assert result.steps_completed == len(observed) == total
    assert result.sim_time_end_s == pytest.approx(start_time + total * timestep)
    for index, (step, target, state, _, _) in enumerate(observed, start=1):
        assert step == index
        np.testing.assert_array_equal(target, reference_at(execution.path, execution.timetable, step * timestep))
        assert state.sim_time == pytest.approx(start_time + step * timestep)
    np.testing.assert_array_equal(observed[-1][1], execution.path.waypoints[-1])
    assert [sample.step for sample in result.samples] == [*range(10, total, 10), total]


def test_benchmark_candidate_awaiting_approval_has_no_acceptance():
    fixture = load_path(FIXTURES / "physics_short_pan.yaml")
    candidate = replace(
        fixture,
        purpose="normal",
        provenance=PathProvenance(
            kind="benchmark_direct",
            basis="user_approval",
            author=fixture.provenance.author,
            created_on=fixture.provenance.created_on,
            source_case="FIXTURE",
            trace_ref="revalidation.csv#FIXTURE",
        ),
    )
    with Simulation(load_scene(candidate.scene_path)) as sim:
        kinematic = sim.new_execution(candidate, ReplayMode.KINEMATIC, timetable_rule=RULE)
        assert kinematic.advance(10**9) is ExecutionStatus.COMPLETED
        physics = sim.new_execution(candidate, ReplayMode.PHYSICS, timetable_rule=RULE, physics=SETTINGS)
        assert physics.advance(10**9) is ExecutionStatus.COMPLETED
        assert physics.result().acceptance is Acceptance.NOT_EVALUATED


def test_tracking_and_final_acceptance(short_pan):
    execution, result, observed, _, _ = short_pan
    joint_errors = np.array([state.positions - target for _, target, state, _, _ in observed])
    tcp_errors = np.array([pose_error(ref_tcp, tcp) for _, _, _, ref_tcp, tcp in observed])
    for sample in result.samples:
        _, target, state, ref_tcp, tcp = observed[sample.step - 1]
        np.testing.assert_array_equal(sample.ref_positions, target)
        np.testing.assert_array_equal(sample.positions, state.positions)
        np.testing.assert_array_equal(sample.velocities, state.velocities)
        np.testing.assert_array_equal(sample.joint_error, joint_errors[sample.step - 1])
        assert sample.sim_time_s == state.sim_time
        # timeseries.csv 계약의 참조·실제 Pose 열에 대응하는 두 Pose다.
        assert sample.ref_tcp == ref_tcp
        assert sample.tcp == tcp
        assert (sample.tcp_position_error_m, sample.tcp_rotation_error_rad) == tuple(tcp_errors[sample.step - 1])

    summary = result.tracking_summary
    np.testing.assert_array_equal(summary.max_abs_joint_error, np.max(np.abs(joint_errors), axis=0))
    np.testing.assert_allclose(summary.rms_joint_error, np.sqrt(np.mean(joint_errors**2, axis=0)), atol=1e-15)
    assert summary.max_tcp_position_error_m == np.max(tcp_errors[:, 0])
    assert summary.max_tcp_rotation_error_rad == np.max(tcp_errors[:, 1])
    final_error = observed[-1][2].positions - execution.path.waypoints[-1]
    np.testing.assert_array_equal(result.final_error, final_error)
    expected_pass = np.max(np.abs(final_error)) <= SETTINGS.final_reach_tolerance_rad
    assert result.forbidden_contacts == ()
    assert result.acceptance is (Acceptance.PASS if expected_pass else Acceptance.FAIL)
    assert result.acceptance_reasons == (() if expected_pass else (AcceptanceReason.FINAL_REACH_EXCEEDED,))


def test_hold_finishes_without_evaluating_test_path():
    path = load_path(FIXTURES / "physics_hold.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, ReplayMode.PHYSICS)
        assert execution.advance(10**6) is ExecutionStatus.COMPLETED
        result = execution.result()
        assert result.settle_s == SETTINGS.settle_s
        assert result.settle_s == TOLERANCES.replay_settle_s
        assert result.final_reach_tolerance_rad == SETTINGS.final_reach_tolerance_rad
        assert result.acceptance is Acceptance.NOT_EVALUATED
        assert not result.acceptance_reasons
        for sample in result.samples:
            np.testing.assert_array_equal(sample.ref_positions, path.waypoints[0])


def test_completion_can_fail_the_final_reach_check():
    path = load_path(FIXTURES / "physics_short_pan.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        settings = replace(SETTINGS, final_reach_tolerance_rad=1e-12)
        execution = sim.new_execution(path, ReplayMode.PHYSICS, physics=settings)
        assert execution.advance(10**6) is ExecutionStatus.COMPLETED
        result = execution.result()
        assert np.max(np.abs(result.final_error)) > settings.final_reach_tolerance_rad
        assert result.acceptance is Acceptance.FAIL
        assert result.acceptance_reasons == (AcceptanceReason.FINAL_REACH_EXCEEDED,)


def test_stops_at_first_forbidden_contact():
    path = load_path(FIXTURES / "physics_arc_box.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, ReplayMode.PHYSICS, physics=SETTINGS)
        assert execution.advance(10**6) is ExecutionStatus.STOPPED
        result = execution.result()
        assert result.stop_reason is StopReason.FORBIDDEN_CONTACT
        (forbidden,) = result.forbidden_contacts
        assert forbidden.contact.category == "obstacle"
        assert forbidden.step == result.steps_completed < execution.progress()[1]
        assert forbidden.sim_time_s == result.sim_time_end_s == sim.time()
        assert result.samples[-1].step == forbidden.step
        assert result.acceptance is Acceptance.FAIL
        assert {AcceptanceReason.NOT_COMPLETED, AcceptanceReason.FORBIDDEN_CONTACT} <= set(result.acceptance_reasons)


def test_rejects_invalid_first_waypoint_without_mutation():
    path = load_path(FIXTURES / "kin_start_in_probe.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        before = sim.joint_state()
        with pytest.raises(CoreError) as exc:
            sim.new_execution(path, ReplayMode.PHYSICS, timetable_rule=RULE, physics=SETTINGS)
        assert exc.value.code is ErrorCode.INVALID_START_STATE
        assert sim.active_execution() is None
        assert sim.joint_state() == before


@pytest.mark.parametrize("bad_step", [1, 3])
def test_stops_before_using_nonfinite_joint_state(bad_step):
    path = load_path(FIXTURES / "physics_short_pan.yaml")
    with Simulation(load_scene(path.scene_path)) as sim:
        steps = []

        def on_tick(step):
            steps.append(step)
            if step == bad_step:
                sim._data.qvel[0] = np.nan

        execution = sim.new_execution(path, ReplayMode.PHYSICS, physics=SETTINGS, on_tick=on_tick)
        assert execution.advance(10**6) is ExecutionStatus.STOPPED
        result = execution.result()
        assert result.stop_reason is StopReason.NUMERICAL_ERROR
        assert result.steps_completed == bad_step
        assert steps == list(range(1, bad_step + 1))
        assert result.acceptance is Acceptance.FAIL
        assert AcceptanceReason.NOT_COMPLETED in result.acceptance_reasons
        assert [sample.step for sample in result.samples] == ([bad_step - 1] if bad_step > 1 else [])
        assert np.isfinite(result.final_error).all()
        assert sim.active_execution() is None


def test_shared_pose_error_every_step_and_record(monkeypatch, repo_root, replay_config_file):
    import csv
    import struct

    from motionlab_core import replay
    from motionlab_core.replay_run import execute_replay, load_replay_config

    original = replay._pose_error_poses
    observed = []

    def record(a, b):
        result = original(a, b)
        assert struct.pack("<dd", *result) == struct.pack("<dd", *pose_error(a, b))
        observed.append((a, b, result))
        return result

    monkeypatch.setattr(replay, "_pose_error_poses", record)
    config = load_replay_config(replay_config_file(
        "physics", path=repo_root / "benchmark/e01_v6/paths/dev-free-long-simple-direct.yaml",
        timetable=f"{{rule: constant_joint_speed, max_joint_speed_rad_s: {RULE.max_joint_speed_rad_s}, "
                  f"min_segment_s: {RULE.min_segment_s}}}",
    ))
    run = execute_replay(config)
    assert run.status == "completed"
    with (run.run_dir / "summary.csv").open(newline="", encoding="utf-8") as file:
        (summary,) = csv.DictReader(file)
    total = int(summary["steps_completed"])
    assert summary["acceptance"] == "PASS"
    assert len(observed) == total == int(summary["steps_requested"])
    with (run.run_dir / "timeseries.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert rows and int(rows[-1]["step"]) == total
    for row in rows:
        _, _, expected = observed[int(row["step"]) - 1]
        actual = float(row["tcp_pos_err_m"]), float(row["tcp_rot_err_rad"])
        assert struct.pack("<dd", *actual) == struct.pack("<dd", *expected)
