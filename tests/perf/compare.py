"""Compare isolated Core diagnostics, replay records and approved Benchmark cases."""
import argparse
import contextlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml

from common import CONDITIONS, VARIANTS, SEED, batch_dir, sha, tree_hashes, variant_env, write_json
from records import compare_exact, summary

RUN_FIELDS = ("command", "time_utc", "git_commit", "git_dirty")


def diagnostics(src):
    # Only the isolated child imports the selected Core.
    import dataclasses
    import enum
    import math
    import struct
    from unittest.mock import patch

    import numpy as np
    from motionlab_core import Simulation, load_scene
    from motionlab_core import collision as collision_module, transforms
    from motionlab_core.contracts import Pose
    from motionlab_core.errors import CoreError
    from motionlab_core.validation import QUAT_NORM_TOL

    def encode(value):
        if isinstance(value, enum.Enum):
            return value.value
        if dataclasses.is_dataclass(value):
            return {field.name: encode(getattr(value, field.name)) for field in dataclasses.fields(value)}
        if isinstance(value, np.ndarray):
            return {"shape": list(value.shape), "dtype": str(value.dtype),
                    "readonly": not value.flags.writeable, "values": encode(value.tolist())}
        if isinstance(value, (tuple, list)):
            return [encode(item) for item in value]
        if isinstance(value, (float, np.floating)):
            return struct.pack("<d", value).hex()
        return value

    def outcome(call):
        try:
            return {"value": encode(call())}
        except (CoreError, AttributeError, TypeError, ValueError) as exc:
            return {"class": type(exc).__name__, "code": getattr(getattr(exc, "code", None), "value", None),
                    "field": getattr(exc, "field", None), "message": str(exc)}

    rng = np.random.default_rng(SEED)
    collision, fk = {}, {}
    measured_poses = []
    scenes = ("configs/scenes/default.yaml", "benchmark/scenes/single-obstacle-box-side-detour.yaml",
              "benchmark/scenes/cluttered-space-under-board-over-box.yaml")
    for scene in scenes:
        with Simulation(load_scene(src / scene)) as sim:
            ranges = np.asarray(sim._info.joint_ranges)
            home = np.array(sim.scene.initial_joint_positions)
            states = [home, *rng.uniform(ranges[:, 0], ranges[:, 1], size=(60, 6))]
            checker = sim.collision
            pairs = checker.pairs.checked
            pair = pairs[0]
            collision[scene] = [
                {"state": outcome(lambda: checker.check_state(q)),
                 "distance": outcome(lambda: checker.distance(pair.geom1, pair.geom2, q)),
                 "interval": outcome(lambda: checker.check_interval(q, q + (home - q) * 0.01))}
                for q in states
            ]
            collision[scene].append({
                "bad_state": outcome(lambda: checker.check_state([math.nan] * 6)),
                "bad_interval": outcome(lambda: checker.check_interval(home, [0] * 5)),
                "bad_distance": outcome(lambda: checker.distance("unknown", pair.geom2, home)),
            })
            margin = checker.policy.margin_m
            report_max = checker.policy.distance_report_max_m
            pair_ids = {(item.geom1_id, item.geom2_id): i for i, item in enumerate(pairs)}
            boundaries = {
                "ties": (report_max / 2, report_max / 2),
                "margin_below": (math.nextafter(margin, -math.inf), report_max),
                "margin_at": (margin, report_max),
                "margin_above": (math.nextafter(margin, math.inf), report_max),
                "multi_violation": (margin, margin),
                "nonfinite_distance": (math.nan, margin),
                "invalid_type": ("bad", report_max),
            }
            boundary_results = {}
            for name, values in boundaries.items():
                def distance(model, data, g1, g2, distmax, fromto):
                    index = pair_ids[(g1, g2)]
                    fromto[:] = 0.0
                    return values[index] if index < len(values) else report_max
                with patch.object(collision_module, "_geom_distance", distance):
                    boundary_results[name] = outcome(lambda: checker.check_state(home))
            collision[scene].append(boundary_results)
            measured_poses.append((sim.kinematics.tcp_pose(home), sim.kinematics.tcp_pose(states[1])))
            fk[scene] = [{"tcp": outcome(lambda: sim.kinematics.tcp_pose(q)),
                          "link": outcome(lambda: sim.kinematics.link_pose("wrist_3_link", q))}
                         for q in states]

    def quaternion():
        q = rng.normal(size=4)
        return q / np.linalg.norm(q)

    matrices = [np.eye(3), *[transforms.quat_to_matrix(quaternion()) for _ in range(200)]]
    for axis in np.eye(3):
        for angle in (1e-14, 0.1, math.pi / 2, math.pi - 1e-10, math.pi):
            matrices.append(transforms.quat_to_matrix([math.cos(angle / 2), *(axis * math.sin(angle / 2))]))
    for scale in (0.5, 1.0, 2.0):
        for sign in (-1, 1):
            matrices.append(np.diag([1 + sign * scale * QUAT_NORM_TOL / 2, 1, 1]))
            m = np.eye(3)
            m[0, 1] = sign * scale * QUAT_NORM_TOL
            matrices.append(m)
    matrices.extend([np.diag([1, 1, -1]), np.zeros((3, 3)), np.full((3, 3), math.nan),
                     np.full((3, 3), math.inf), np.eye(3) * 1e200, np.eye(4), "bad", np.eye(3).astype(complex)])
    with np.errstate(over="ignore", invalid="ignore"):
        rotation = [{"check": outcome(lambda: transforms._check_rotation(m, "R")),
                     "quat": outcome(lambda: transforms.matrix_to_quat(m))} for m in matrices]

    origin = Pose([0, 0, 0], [1, 0, 0, 0])
    poses = measured_poses + [(Pose(rng.normal(size=3), quaternion()), Pose(rng.normal(size=3), quaternion())) for _ in range(200)]
    for angle in (0, 1e-14, 1e-8, math.pi - 1e-10, math.pi):
        poses.append((origin, Pose([0, 0, 0], [math.cos(angle / 2), math.sin(angle / 2), 0, 0])))
    for q in ([0, 0, 0, 0], [-1, 0, 0, 0], [2, 0, 0, 0], [math.nan, 0, 0, 0],
              [math.inf, 0, 0, 0], *[[1 + s * QUAT_NORM_TOL, 0, 0, 0] for s in (0.5, 1, 2)]):
        poses.append((origin, Pose([0, 0, 0], q)))
    poses.extend([(origin, Pose([math.nan, 0, 0], [1, 0, 0, 0])),
                  (Pose([math.inf, 0, 0], [1, 0, 0, 0]), origin), (origin, None)])
    return {"collision": collision, "rotation": {"matrices": rotation, "fk": fk},
            "pose_error": [outcome(lambda: transforms.pose_error(a, b)) for a, b in poses]}


def child(batch, variant, operation, condition=None):
    import motionlab_core

    src = batch / "src" / variant
    if not Path(motionlab_core.__file__).resolve().is_relative_to(src):
        raise RuntimeError("Core import outside variant")
    if operation == "diagnostics":
        return diagnostics(src)
    if operation == "replay":
        from motionlab_core.replay_run import execute_replay, load_replay_config
        result = execute_replay(load_replay_config(batch / "config" / variant / f"{condition}.yaml"))
        return {"record": str(result.run_dir), "exit_code": int(result.status != "completed"),
                "error_code": result.error_code}
    from motionlab_casegen.revalidate import cmd_revalidate_catalog
    runs = batch / "raw" / variant / "benchmark"
    runs.mkdir(parents=True)  # one revalidation per batch, so the record folder is unambiguous
    with contextlib.redirect_stdout(sys.stderr):
        code = cmd_revalidate_catalog(src / "benchmark/catalog.yaml", sys.argv, runs_dir=runs)
    record, = runs.glob("revalidate-*")
    return {"record": str(record), "exit_code": code}


def run_child(batch, variant, operation, condition=None):
    args = [sys.executable, str(Path(__file__).resolve()), "--batch", batch.name,
            "--child", variant, operation]
    if condition:
        args.append(condition)
    label = "-".join(filter(None, (variant, operation, condition)))
    with (batch / "logs" / f"{label}.log").open("w") as log:
        result = subprocess.run(args, cwd=batch / "src" / variant, env=variant_env(batch, variant),
                                stdout=subprocess.PIPE, stderr=log, text=True, check=True)
    value = json.loads(result.stdout)
    write_json(batch / "raw" / f"{label}.json", value)
    return value


def differences(a, b, path=""):
    if type(a) is not type(b):
        return [path]
    if isinstance(a, dict):
        return [*sorted(f"{path}/{k}" for k in a.keys() ^ b.keys()),
                *[item for k in sorted(a.keys() & b.keys()) for item in differences(a[k], b[k], f"{path}/{k}")]]
    if isinstance(a, list):
        if len(a) != len(b):
            return [path]
        return [item for i, (x, y) in enumerate(zip(a, b)) for item in differences(x, y, f"{path}/{i}")]
    return [] if a == b else [path]


def compare_diagnostics(batch):
    a, b = (run_child(batch, variant, "diagnostics") for variant in VARIANTS)
    return {name: {"differences": differences(a[name], b[name]), "cases": len(a[name])} for name in a}


def compare_replays(batch):
    reports = {}
    for condition in CONDITIONS:
        a, b = (run_child(batch, variant, "replay", condition) for variant in VARIANTS)
        report = compare_exact(Path(a["record"]), Path(b["record"]))
        for key in ("exit_code", "error_code"):
            if a[key] != b[key]:
                report["differences"].append(key)
        if a["exit_code"] or b["exit_code"]:
            report["differences"].append("replay failed")
        report["equal"] = not report["differences"]
        row = summary(Path(a["record"]))
        report.update(samples=row["sample_count"], steps=row["steps_completed"], verdict=row["verdict"],
                      acceptance=row["acceptance"], records=[a, b])
        reports[condition] = report
        print(condition, "differences", len(report["differences"]), flush=True)
    return reports


def compare_benchmark(batch):
    """Revalidate the official catalog with each variant and compare the fresh records."""
    inputs = {variant: tree_hashes(batch / "src" / variant / "benchmark", ("scenes", "cases"))
              | {"catalog.yaml": sha(batch / "src" / variant / "benchmark/catalog.yaml")} for variant in VARIANTS}
    diff = [] if inputs["base"] == inputs["candidate"] else ["Benchmark input differs between variants"]

    def records(variant):
        folder = Path(run_child(batch, variant, "benchmark")["record"])
        report = yaml.safe_load((folder / "report.yaml").read_text(encoding="utf-8"))
        rows = {}
        for case in report["cases"]:
            fresh = yaml.safe_load(Path(case["fresh_record"]).read_text(encoding="utf-8")) if "fresh_record" in case else {}
            row = {key: value for key, value in fresh.items() if key not in ("resources", "search")}
            row["identity"] = {k: v for k, v in row.get("identity", {}).items() if k not in RUN_FIELDS}
            for mode in ("kinematic", "physics"):
                row[mode] = {k: v for k, v in row.get(mode, {}).items() if k not in ("run_id", "run_dir")}
            rows[case["case"]] = {"result": case["result"], "differences": case["differences"], "record": row}
        return rows

    a, b = (records(variant) for variant in VARIANTS)
    counts = {variant: dict(Counter(row["result"] for row in rows.values())) for variant, rows in zip(VARIANTS, (a, b))}
    diff += differences(a, b)
    if not a or any(set(count) != {"MATCH"} for count in counts.values()):
        diff.append("official case differs from its stored validation record")
    return {"rows": len(a), "counts": counts, "differences": diff, "inputs": inputs["base"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--diagnostics", action="store_true")
    parser.add_argument("--replays", action="store_true")
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--child", nargs="+", help=argparse.SUPPRESS)
    args = parser.parse_args()
    batch = batch_dir(args.batch)
    if args.child:
        print(json.dumps(child(batch, *args.child), ensure_ascii=False))
        return 0
    operations = [(args.diagnostics, "diagnostics", compare_diagnostics),
                  (args.replays, "replays", compare_replays), (args.benchmark, "benchmark", compare_benchmark)]
    if not any(enabled for enabled, _, _ in operations):
        parser.error("select at least one comparison")
    failed = False
    for enabled, name, compare in operations:
        if enabled:
            report = compare(batch)
            write_json(batch / f"compare-{name}.json", report)
            count = len(report["differences"]) if name == "benchmark" else sum(
                len(row["differences"]) for row in report.values())
            print(name, "differences", count, flush=True)
            failed |= count != 0
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
