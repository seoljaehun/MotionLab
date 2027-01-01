"""Paired base/candidate timing of the 13 replay conditions (contracts/perf-comparison.md).

Run after ``prepare.py`` on a new batch. The controller never imports Core: Warm requests run in one persistent
worker per variant and condition (``worker.py``), Cold runs start ``python -m motionlab_core.replay_run`` per run.
Pair i odd runs base then candidate, even runs candidate then base, never both at once. Every run is checked with
``records.result_digest`` and its workload; one pair row per line goes to ``pairs.jsonl`` (data-model §3.3).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common import CONDITIONS, ROOT, VARIANTS, batch_dir, environment_info, sha, variant_env, write_json
from records import result_digest, summary

PREP_RUNS = 3
STABILIZE_S = 60
# Kinematic sample_count and physics steps_completed, computed from the path files: samples = sum(ceil(max joint step /
# 0.005 rad)) + 1, steps = ceil((path duration + 2 s settle) / 0.002 s). None: expected collision, kinematic only.
WORKLOAD = {"open-space_long-move_ref": (423, 3107), "single-obstacle_box-side-detour_ref": (405, 3014),
            "single-obstacle_cylinder-detour_ref": (357, 2775), "single-obstacle_box-side-detour_direct": (315, None),
            "cluttered-space_under-board-over-box_ref": (628, 4129)}
WORKER = Path(__file__).with_name("worker.py")


def utc():
    return datetime.now(timezone.utc).isoformat()


def append(path, row):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def order(index):
    return VARIANTS if index % 2 == 1 else VARIANTS[::-1]


def expected(condition):
    mode, path_id = CONDITIONS[condition]
    samples, steps = WORKLOAD[path_id]
    if mode == "kinematic":
        return {"verdict": "INVALID" if steps is None else "VALID", "samples": str(samples), "steps": "0"}
    return {"verdict": "PASS", "samples": "", "steps": str(steps)}


def inspect(condition, run):
    """Add the record outcome to one run; return the reason it cannot be used, or None."""
    if run.get("error"):
        return f"run error: {run['error']}"
    if not run.get("run_dir"):
        return "data loss: no record directory"
    try:
        record = Path(run["run_dir"])
        row = summary(record)
        run.update(verdict=row["verdict"] or row["acceptance"], samples=row["sample_count"],
                   steps=row["steps_completed"], result_digest=result_digest(record))
    except (OSError, ValueError, KeyError) as exc:
        return f"data loss: {type(exc).__name__}: {exc}"
    want = expected(condition)
    got = {key: run[key] for key in want}
    if run["exit_code"] != 0 or got != want:
        return f"unexpected outcome: exit {run['exit_code']}, {got} != {want}"
    return None


def pair_row(batch, stage, condition, index, runs, target):
    reasons = {variant: inspect(condition, runs[variant]) for variant in VARIANTS}
    digests_equal = runs["base"].get("result_digest") == runs["candidate"].get("result_digest")
    functional = all(runs[v].get("result_digest") for v in VARIANTS) and digests_equal
    # A candidate that differs from base is a functional mismatch (kept and failed separately, data-model §3.3);
    # only data loss, input mismatch and instrumentation errors on equal outputs invalidate the pair.
    invalid = None
    if any(reasons.values()) and (digests_equal or not all(runs[v].get("result_digest") for v in VARIANTS)):
        invalid = "; ".join(f"{v}: {r}" for v, r in reasons.items() if r)
    return {"batch_id": batch.name, "stage": stage, "condition_id": condition, "pair_index": index,
            "order": "AB" if index % 2 == 1 else "BA", "supplement": index > target,
            "base": runs["base"], "candidate": runs["candidate"], "functional_match": bool(functional),
            "valid": invalid is None, "invalid_reason": invalid}


class Worker:
    def __init__(self, batch, variant, condition):
        self.variant = variant
        self.measured = 0
        self._log = (batch / "logs" / f"worker-{condition}-{variant}.log").open("w", encoding="utf-8")
        start = time.perf_counter_ns()
        self.proc = subprocess.Popen(
            [sys.executable, str(WORKER), batch.name, variant], cwd=batch / "src" / variant,
            env=variant_env(batch, variant), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._log,
            text=True, bufsize=1)
        self.hello = self.request({"op": "hello"})
        if not self.hello.get("ok"):
            raise RuntimeError(f"worker {variant} failed to start: {self.hello.get('error')}")
        self.hello["startup_ns"] = time.perf_counter_ns() - start

    def request(self, payload):
        start = time.perf_counter_ns()
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(f"worker {self.variant} exited with {self.proc.poll()}")
        response = json.loads(line)
        response["roundtrip_ns"] = time.perf_counter_ns() - start
        return response

    def replay(self, config):
        run = {"started_utc": utc(), "worker_pid": self.hello["pid"]}
        try:
            response = self.request({"op": "replay", "config": str(config)})
        except (OSError, RuntimeError, ValueError) as exc:
            return dict(run, exit_code=None, error=f"instrumentation: {exc}")
        if not response.pop("ok"):
            return dict(run, exit_code=None, error=response.get("error"))
        return dict(run, **response)

    def close(self):
        try:
            self.request({"op": "quit"})
        except (OSError, RuntimeError, ValueError):
            pass
        self.proc.wait(timeout=60)
        self._log.close()


def cold_run(batch, variant, condition, index):
    """From just before the child starts until it is reaped; CPU and peak RSS from the child's rusage."""
    config = batch / "config" / variant / f"{condition}.yaml"
    stem = batch / "logs" / "cold" / f"{condition}-{index:02}-{variant}"
    stem.parent.mkdir(exist_ok=True)
    command = [sys.executable, "-m", "motionlab_core.replay_run", "--config", str(config)]
    run = {"started_utc": utc()}
    with open(f"{stem}.out", "w") as out, open(f"{stem}.err", "w") as err:
        start = time.perf_counter_ns()
        process = subprocess.Popen(command, cwd=batch / "src" / variant, env=variant_env(batch, variant),
                                   stdout=out, stderr=err)
        _, status, usage = os.wait4(process.pid, 0)
        elapsed = time.perf_counter_ns() - start
    process.returncode = os.waitstatus_to_exitcode(status)
    run.update(elapsed_ns=elapsed, cpu_user_s=usage.ru_utime, cpu_system_s=usage.ru_stime, rss_kb=usage.ru_maxrss,
               exit_code=process.returncode)
    lines = Path(f"{stem}.out").read_text().split() or Path(f"{stem}.err").read_text().split()
    raw = str(batch / "raw" / variant)
    run["run_dir"] = next((word.rstrip(".;") for word in reversed(lines) if word.startswith(raw)), None)
    return run


def measure_pairs(batch, stage, condition, target, run_pair, pairs_file):
    """Measure until ``target`` valid pairs; invalid pairs are replaced the same way, at most ``target`` times."""
    valid, index = 0, 0
    while valid < target and index < 2 * target:
        index += 1
        runs = {variant: run_pair(variant, index) for variant in order(index)}
        row = pair_row(batch, stage, condition, index, runs, target)
        append(pairs_file, row)
        valid += row["valid"]
        if not row["valid"] or not row["functional_match"]:
            print(f"  {condition} pair {index}: valid={row['valid']} functional={row['functional_match']} "
                  f"{row['invalid_reason'] or ''}", flush=True)
    return valid


def warm_condition(batch, stage, condition, target, pairs_file):
    config = {variant: batch / "config" / variant / f"{condition}.yaml" for variant in VARIANTS}
    workers = {variant: Worker(batch, variant, condition) for variant in VARIANTS}
    info = {variant: {"condition_id": condition, "variant": variant, **workers[variant].hello} for variant in VARIANTS}
    try:
        for index in range(1, PREP_RUNS + 1):
            for variant in order(index):
                run = workers[variant].replay(config[variant])
                run["reason"] = inspect(condition, run)
                append(batch / "prep.jsonl", {"condition_id": condition, "variant": variant, "index": index, **run})
        for variant in VARIANTS:
            info[variant]["rss_after_prep_kb"] = workers[variant].request({"op": "rss"})["rss_kb"]

        def run_pair(variant, index):
            run = workers[variant].replay(config[variant])
            workers[variant].measured += 1
            run["measured_request"] = workers[variant].measured
            return run

        valid = measure_pairs(batch, stage, condition, target, run_pair, pairs_file)
        for variant in VARIANTS:
            trim = workers[variant].request({"op": "trim"})  # diagnostic only, after every measured request
            info[variant].update(measured_requests=workers[variant].measured, target=target,
                                 rss_before_trim_kb=trim.get("rss_before_trim_kb"),
                                 rss_after_trim_kb=trim.get("rss_after_trim_kb"))
    finally:
        for worker in workers.values():
            worker.close()
    for variant in VARIANTS:
        append(batch / "workers.jsonl", info[variant])
    return valid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--stage", required=True, choices=("pilot", "main"))
    parser.add_argument("--pairs", type=int, help="valid pairs per condition (pilot 1, main 40)")
    parser.add_argument("--conditions", help="comma-separated condition IDs (default all 13)")
    args = parser.parse_args()
    batch = batch_dir(args.batch)
    target = args.pairs or (1 if args.stage == "pilot" else 40)
    selected = args.conditions.split(",") if args.conditions else list(CONDITIONS)
    unknown = set(selected) - set(CONDITIONS)
    if unknown or target < 1:
        parser.error(f"unknown conditions {sorted(unknown)} or pairs < 1")
    sources = json.loads((batch / "sources.json").read_text())
    if (batch / "pairs.jsonl").exists():
        parser.error("batch already measured; prepare a new batch")
    if args.stage == "main" and "diff_sha256" in sources["candidate"]:
        parser.error("main batches use an approved commit, not WORKTREE")
    tools = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "tests/perf"],
                           capture_output=True, text=True, check=True).stdout
    meta = {"argv": sys.argv, "stage": args.stage, "pairs": target, "conditions": selected,
            "prep_runs": PREP_RUNS, "stabilize_s": STABILIZE_S, "interpreter": sys.executable,
            "tools_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
            "tools_dirty": bool(tools.strip()), "started_utc": utc(),
            "tools_sha256": {path.name: sha(path) for path in sorted(Path(__file__).parent.glob("*.py"))}}
    write_json(batch / "bench.json", meta)
    pairs_file = batch / "pairs.jsonl"
    pairs_file.touch()
    time.sleep(STABILIZE_S)
    valid = {}
    for condition in (c for c in selected if c.startswith("W-")):
        valid[condition] = warm_condition(batch, args.stage, condition, target, pairs_file)
        print(condition, "valid pairs", valid[condition], time.strftime("%H:%M:%S"), flush=True)
    cold = [c for c in selected if c.startswith("C-")]
    done = {c: 0 for c in cold}
    index = 0
    while cold and index < 2 * target and any(done[c] < target for c in cold):
        index += 1
        for condition in (c for c in cold if done[c] < target):
            runs = {variant: cold_run(batch, variant, condition, index) for variant in order(index)}
            row = pair_row(batch, args.stage, condition, index, runs, target)
            append(pairs_file, row)
            done[condition] += row["valid"]
            if not row["valid"] or not row["functional_match"]:
                print(f"  {condition} pair {index}: valid={row['valid']} functional={row['functional_match']} "
                      f"{row['invalid_reason'] or ''}", flush=True)
        print("cold pair", index, time.strftime("%H:%M:%S"), flush=True)
    valid.update(done)
    meta.update(ended_utc=utc(), valid_pairs=valid)
    write_json(batch / "bench.json", meta)
    write_json(batch / "env-after.json", environment_info())
    short = {c: n for c, n in valid.items() if n < target}
    print("done", "short" if short else "complete", short or "", flush=True)
    return int(bool(short))


if __name__ == "__main__":
    sys.exit(main())
