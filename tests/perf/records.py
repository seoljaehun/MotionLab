"""Exact replay record comparison using the approved metadata exclusions."""
import csv
import hashlib
import json

from common import sha

NUMERIC_FILES = ("samples.csv", "timeseries.csv", "timetable.csv", "contacts.csv")
SUMMARY_COLUMNS = (
    "run_id", "status", "error_code", "error_message", "started_at_utc", "ended_at_utc",
    "python_version", "platform", "mujoco_version", "numpy_version", "scipy_version", "pyyaml_version", "psutil_version",
    "git_commit", "git_dirty",
    "model_id", "menagerie_commit", "scene_id", "config_sha256", "collision_policy_sha256",
    "timestep_s", "gravity_z", "integrator", "solver",
    "steps_requested", "steps_completed", "sim_time_end_s",
    "wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib",
    *(f"final_q{i}" for i in range(1, 7)), "resources_released",
    "mode", "path_id", "path_sha256", "path_kind", "path_basis", "path_source_case", "path_approved_by", "path_approved_on",
    "benchmark_trace_ref", "timetable_source", "timetable_rule", "max_joint_speed_rad_s", "min_segment_s", "path_duration_s",
    "stop_reason", "verdict", "first_invalid_index", "first_invalid_path_time_s", "invalid_count", "sample_count",
    "acceptance", "acceptance_reasons", "final_error_max_rad", "final_reach_tolerance_rad", "settle_s",
    "forbidden_contact_count", "max_joint_error_rad", "max_tcp_pos_err_m", "max_tcp_rot_err_rad",
)
EXCLUDED_METADATA = frozenset((
    "run_id", "started_at_utc", "ended_at_utc", "python_version", "platform",
    "mujoco_version", "numpy_version", "scipy_version", "pyyaml_version", "psutil_version",
    "git_commit", "git_dirty", "config_sha256", "wall_time_s", "cpu_user_s", "cpu_system_s",
    "rss_peak_mib", "rss_end_mib",
))


def summary(record):
    with (record / "summary.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != SUMMARY_COLUMNS:
            raise ValueError(f"Unexpected summary columns in {record}: {reader.fieldnames}")
        rows = list(reader)
    if len(rows) != 1 or None in rows[0] or None in rows[0].values():
        raise ValueError(f"Invalid summary row in {record}")
    return rows[0]


def normalize(record):
    row = summary(record)
    if row["config_sha256"] != sha(record / "config.yaml"):
        raise ValueError(f"Config hash mismatch: {record}")
    return {
        "summary": {key: value for key, value in row.items() if key not in EXCLUDED_METADATA},
        "files": {name: sha(record / name) if (record / name).is_file() else None for name in NUMERIC_FILES},
    }


def result_digest(record):
    return hashlib.sha256(json.dumps(normalize(record), sort_keys=True).encode()).hexdigest()


def compare_exact(base, candidate):
    a, b = normalize(base), normalize(candidate)
    differences = [f"summary.{key}" for key in a["summary"] if a["summary"][key] != b["summary"][key]]
    for name in NUMERIC_FILES:
        left, right = base / name, candidate / name
        if left.is_file() != right.is_file() or (left.is_file() and left.read_bytes() != right.read_bytes()):
            differences.append(name)
    return {"equal": not differences, "differences": differences,
            "base_digest": result_digest(base), "candidate_digest": result_digest(candidate)}
