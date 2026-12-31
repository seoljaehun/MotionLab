"""T039: replay-config-and-records.md 기록 계약과 반복 실행 일치."""

import csv
import hashlib

import pytest

from motionlab_core.recording import SUMMARY_COLUMNS
from motionlab_core.replay_run import execute_replay, load_replay_config

_EXTRA_SUMMARY = """
mode path_id path_sha256 path_kind path_basis path_source_case path_approved_by path_approved_on
benchmark_trace_ref timetable_source timetable_rule max_joint_speed_rad_s min_segment_s path_duration_s stop_reason
verdict first_invalid_index first_invalid_path_time_s invalid_count sample_count
acceptance acceptance_reasons final_error_max_rad final_reach_tolerance_rad settle_s forbidden_contact_count
max_joint_error_rad max_tcp_pos_err_m max_tcp_rot_err_rad
""".split()
_VOLATILE = {
    "run_id", "started_at_utc", "ended_at_utc", "wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib",
}
_Q = [f"q{i}" for i in range(1, 7)]
_TCP = "tcp_x tcp_y tcp_z tcp_qw tcp_qx tcp_qy tcp_qz".split()
_TABLES = {
    "timetable.csv": ["index", "time_s", *_Q, "source", "rule", "max_joint_speed_rad_s", "min_segment_s"],
    "samples.csv": ["index", "segment", "s", "path_time_s", *_Q, *_TCP,
                    "verdict", "min_distance_m", "min_pair", "violations"],
    "timeseries.csv": ["step", "sim_time_s", *("ref_" + q for q in _Q), *_Q, *("qd" + q[1:] for q in _Q),
                       *("err_" + q for q in _Q), *("ref_" + col for col in _TCP), *_TCP,
                       "tcp_pos_err_m", "tcp_rot_err_rad"],
    "contacts.csv": "step sim_time_s geom1 geom2 category distance_m pos_x pos_y pos_z force_x force_y force_z".split(),
}


def read_summary(run_dir):
    with (run_dir / "summary.csv").open(newline="", encoding="utf-8") as file:
        (row,) = csv.DictReader(file)
    return row


@pytest.mark.parametrize("mode", ["kinematic", "physics"])
def test_records_and_exact_repeat(mode, replay_config_file):
    config = load_replay_config(replay_config_file(mode))
    first, second = (execute_replay(config) for _ in range(2))
    assert first.run_id != second.run_id
    expected_tables = {"timetable.csv", *({"samples.csv"} if mode == "kinematic" else {"timeseries.csv", "contacts.csv"})}
    assert {p.name for p in first.run_dir.iterdir()} == expected_tables | {"summary.csv", "config.yaml", "path.yaml", "run.log"}
    assert (first.run_dir / "path.yaml").read_bytes() == config.path.read_bytes()
    assert (first.run_dir / "config.yaml").read_bytes() == config.source.read_bytes()
    for name in expected_tables:
        with (first.run_dir / name).open(newline="", encoding="utf-8") as file:
            assert next(csv.reader(file)) == _TABLES[name]
        assert (first.run_dir / name).read_bytes() == (second.run_dir / name).read_bytes()

    row = read_summary(first.run_dir)
    assert list(row) == [*SUMMARY_COLUMNS, *_EXTRA_SUMMARY]
    for field in ("model_id", "menagerie_commit", "scene_id", "python_version", "config_sha256", "collision_policy_sha256",
                  "wall_time_s", "sim_time_end_s", "cpu_user_s", "rss_peak_mib"):
        assert row[field]
    assert float(row["wall_time_s"]) > 0
    assert row["status"] == "completed"
    assert row["resources_released"] == "true"
    assert row["path_sha256"] == hashlib.sha256(config.path.read_bytes()).hexdigest()
    assert row["mode"] == mode
    assert not row["benchmark_trace_ref"]
    assert {k: v for k, v in row.items() if k not in _VOLATILE} == {
        k: v for k, v in read_summary(second.run_dir).items() if k not in _VOLATILE
    }
    if mode == "kinematic":
        assert row["steps_requested"] == row["steps_completed"] == "0"
        assert float(row["sim_time_end_s"]) == 0
        assert row["verdict"] == "VALID"
    else:
        assert int(row["steps_completed"]) == int(row["steps_requested"]) == 1202  # ceil((0.403 + 2) / 0.002)
        assert float(row["sim_time_end_s"]) == pytest.approx(2.404)
        assert row["acceptance"] == "PASS"


def test_benchmark_trace(repo_root, replay_config_file):
    config = load_replay_config(replay_config_file(
        "kinematic", path=repo_root / "benchmark/cases/single-obstacle/box-side-detour/direct.yaml",
    ))
    row = read_summary(execute_replay(config).run_dir)
    assert row["path_source_case"] == "single-obstacle/box-side-detour"
    assert row["benchmark_trace_ref"] == "benchmark/cases/single-obstacle/box-side-detour/validation.yaml"
    assert row["verdict"] == "INVALID"
    assert row["first_invalid_index"]


def test_config_copy_matches_loaded_settings(replay_config_file):
    source = replay_config_file("kinematic")
    loaded = source.read_bytes()
    config = load_replay_config(source)
    source.write_text("mode: physics\n", encoding="utf-8")
    run = execute_replay(config)
    assert (run.run_dir / "config.yaml").read_bytes() == loaded
    row = read_summary(run.run_dir)
    assert row["config_sha256"] == hashlib.sha256(loaded).hexdigest()
    assert row["mode"] == "kinematic"


def test_forbidden_contact_is_recorded(fixtures_dir, replay_config_file):
    config = load_replay_config(replay_config_file(path=fixtures_dir / "paths/physics_arc_box.yaml"))
    run = execute_replay(config)
    row = read_summary(run.run_dir)
    assert run.status == row["status"] == "stopped"
    assert row["stop_reason"] == "FORBIDDEN_CONTACT"
    assert row["forbidden_contact_count"] == "1"
    assert row["acceptance"] == "FAIL"
    assert row["resources_released"] == "true"
    with (run.run_dir / "contacts.csv").open(newline="", encoding="utf-8") as file:
        (contact,) = csv.DictReader(file)
    assert contact["step"] == row["steps_completed"]
    assert contact["sim_time_s"] == row["sim_time_end_s"]
    assert "probe" in (contact["geom1"], contact["geom2"])
    assert contact["category"] == "obstacle"
    assert any(float(contact[f"force_{axis}"]) != 0 for axis in "xyz")


@pytest.mark.parametrize(("mode", "flag", "file"), [("kinematic", "samples", "samples.csv"),
                                                   ("physics", "timeseries", "timeseries.csv")])
def test_optional_files(mode, flag, file, replay_config_file):
    run = execute_replay(load_replay_config(replay_config_file(mode, **{flag: "false"})))
    assert not (run.run_dir / file).exists()
    if mode == "physics":
        assert (run.run_dir / "contacts.csv").is_file()
