"""Memory batch (spec FR-022, contracts/perf-comparison.md §통계와 판정 메모리 관문, 2026-12-18 user decision).

Run after ``prepare.py`` on a new batch: ``memory.py --batch <id>``. For each Warm condition a new worker per
variant gets 3 untimed preparation requests, then ``--requests`` measured requests alternating base→candidate on odd
and candidate→base on even indices, never in parallel. After every ``--every``-th request of a worker the worker calls
``malloc_trim(0)`` and reports the RSS right after it (``trim_rss(n)``). Every request's record is checked and the two
variants' ``result_digest`` are compared. ``memory.py --batch <id> --summarize [--publish <dir>]`` judges the gate.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from bench import PREP_RUNS, STABILIZE_S, Worker, append, inspect, order, utc
from common import CONDITIONS, ROOT, VARIANTS, batch_dir, environment_info, sha, write_json
from summarize import TRIM_FROM, TRIM_TO, fmt, read_jsonl, trim_check

WARM = [c for c in CONDITIONS if c.startswith("W-")]


def measure_condition(batch, condition, requests, every, rows_file):
    config = {v: batch / "config" / v / f"{condition}.yaml" for v in VARIANTS}
    workers = {v: Worker(batch, v, f"memory-{condition}") for v in VARIANTS}
    info = {v: {"condition_id": condition, "variant": v, **workers[v].hello} for v in VARIANTS}
    try:
        for index in range(1, PREP_RUNS + 1):
            for v in order(index):
                run = workers[v].replay(config[v])
                append(batch / "prep.jsonl", {"condition_id": condition, "variant": v, "index": index,
                                              "reason": inspect(condition, run), **run})
        for index in range(1, requests + 1):
            row = {"condition_id": condition, "request": index, "order": "AB" if index % 2 else "BA"}
            for v in order(index):
                run = workers[v].replay(config[v])
                run["reason"] = inspect(condition, run)
                if index % every == 0:
                    trim = workers[v].request({"op": "trim"})
                    run.update(rss_before_trim_kb=trim.get("rss_before_trim_kb"),
                               rss_after_trim_kb=trim.get("rss_after_trim_kb"))
                row[v] = run
            digests = [row[v].get("result_digest") for v in VARIANTS]
            row["functional_match"] = bool(digests[0]) and digests[0] == digests[1]
            append(rows_file, row)
            if row["base"]["reason"] or row["candidate"]["reason"] or not row["functional_match"]:
                print(f"  {condition} request {index}: functional={row['functional_match']} "
                      f"{row['base']['reason'] or ''} {row['candidate']['reason'] or ''}", flush=True)
    finally:
        for worker in workers.values():
            worker.close()
    for v in VARIANTS:
        append(batch / "workers.jsonl", info[v])


def condition_memory(condition, rows):
    trim = {v: {r["request"]: r[v]["rss_after_trim_kb"] for r in rows
                if r[v].get("rss_after_trim_kb") is not None} for v in VARIANTS}
    invalid = [r["request"] for r in rows if r["base"].get("reason") or r["candidate"].get("reason")]
    mismatch = [r["request"] for r in rows if not r["functional_match"]]
    return {"condition_id": condition, "requests": len(rows), "invalid_requests": invalid,
            "functional_mismatch": mismatch, "trim_rss_kb": trim,
            "rss_before_trim_kb": {v: {r["request"]: r[v]["rss_before_trim_kb"] for r in rows
                                       if r[v].get("rss_before_trim_kb") is not None} for v in VARIANTS},
            **trim_check(trim["base"], trim["candidate"])}


def summarize_memory(batch):
    meta = json.loads((batch / "memory.json").read_text())
    rows = read_jsonl(batch / "memory.jsonl")
    conditions = {c: condition_memory(c, [r for r in rows if r["condition_id"] == c]) for c in meta["conditions"]}
    checks = [c[key] for c in conditions.values() for key in ("growth_pass", "level_pass")]
    complete = all(c["requests"] == meta["requests"] and not c["invalid_requests"] for c in conditions.values())
    gates = {"complete": complete,
             "functional": all(not c["functional_mismatch"] for c in conditions.values()),
             "memory": None if None in checks else all(checks)}
    gates["pass"] = gates["complete"] and gates["functional"] and gates["memory"] is True
    sources = json.loads((batch / "sources.json").read_text())
    return {"batch_id": batch.name, "stage": "memory", "meta": meta,
            "variants": {k: {"commit": v["commit"], "worktree_diff_sha256": v.get("diff_sha256")}
                         for k, v in sources.items()},
            "rule": "(1) cand trim_rss(300)-trim_rss(50) <= base + 5 MB (MB = 1,024 KiB); "
                    "(2) cand trim_rss(300) <= base trim_rss(300) x 1.05",
            "environment": {n: json.loads((batch / f"env-{n}.json").read_text())
                            for n in ("before", "after") if (batch / f"env-{n}.json").exists()},
            "conditions": conditions, "gates": gates}


def markdown(result):
    mark = {True: "통과", False: "미달", None: "—"}
    g = result["gates"]
    lines = [f"# 메모리 배치 요약 `{result['batch_id']}`", "",
             f"- base `{result['variants']['base']['commit'][:9]}`, candidate `{result['variants']['candidate']['commit'][:9]}`, "
             f"요청 {result['meta']['requests']}회, {result['meta']['every']}회마다 malloc_trim(0)",
             "- 관문: " + ", ".join(f"{k} {mark[v]}" for k, v in g.items()), f"- 규칙: {result['rule']}", "",
             f"| 조건 | base trim_rss({TRIM_FROM})→({TRIM_TO}) MB · 증가 | 후보 trim_rss({TRIM_FROM})→({TRIM_TO}) MB · 증가 "
             "| (1) 증가 ≤ base+5 MB | (2) ≤ base×1.05 | 무효·기능 불일치 |", "|---|---|---|---|---|---|"]
    for c in result["conditions"].values():
        t = c["trim_rss_kb"]
        cell = lambda v, g: (f"{fmt(t[v].get(TRIM_FROM), 1024)}→{fmt(t[v].get(TRIM_TO), 1024)} · "  # noqa: E731
                             f"{fmt(g, 1024, sign=True)}")
        lines.append(f"| {c['condition_id']} | {cell('base', c['base_growth_kb'])} | {cell('candidate', c['cand_growth_kb'])} "
                     f"| {mark[c['growth_pass']]} | {mark[c['level_pass']]} "
                     f"| {len(c['invalid_requests'])} · {len(c['functional_mismatch'])} |")
    lines += ["", "## trim_rss(n) 추이 MB (base / 후보)", ""]
    for c in result["conditions"].values():
        t = c["trim_rss_kb"]
        points = sorted(set(t["base"]) | set(t["candidate"]))
        lines.append(f"- {c['condition_id']}: " + ", ".join(
            f"{n}: {fmt(t['base'].get(n), 1024)}/{fmt(t['candidate'].get(n), 1024)}" for n in points))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--requests", type=int, default=300)
    parser.add_argument("--every", type=int, default=25)
    parser.add_argument("--conditions", help="comma-separated Warm condition IDs (default all 7)")
    parser.add_argument("--summarize", action="store_true")
    parser.add_argument("--publish", type=Path)
    args = parser.parse_args()
    batch = batch_dir(args.batch)
    if args.summarize:
        result = summarize_memory(batch)
        target = batch
        if args.publish:
            target = (args.publish if args.publish.is_absolute() else ROOT / args.publish) / batch.name
            target.mkdir(parents=True, exist_ok=False)
        write_json(target / "memory-summary.json", result)
        (target / "memory-summary.md").write_text(markdown(result), encoding="utf-8")
        (target / "commands.txt").write_text("\n".join([
            "# repository root; tools at commit " + result["meta"]["tools_commit"]
            + (" with uncommitted tests/perf changes (see memory.json tools_sha256)" if result["meta"]["tools_dirty"] else ""),
            f"$PY tests/perf/prepare.py --batch {batch.name} --base {result['variants']['base']['commit']} "
            f"--candidate {result['variants']['candidate']['commit']}",
            "$PY " + " ".join(result["meta"]["argv"]),
            f"$PY tests/perf/memory.py --batch {batch.name} --summarize --publish baseline/core-optimization/"]) + "\n")
        print(target / "memory-summary.md")
        print(json.dumps(result["gates"]))
        return 0 if result["gates"]["pass"] else 1
    selected = args.conditions.split(",") if args.conditions else WARM
    if set(selected) - set(WARM) or args.requests < 1 or args.every < 1:
        parser.error("Warm conditions only, requests and every >= 1")
    if (batch / "memory.jsonl").exists() or (batch / "pairs.jsonl").exists():
        parser.error("batch already measured; prepare a new batch")
    sources = json.loads((batch / "sources.json").read_text())
    import subprocess
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "tests/perf"],
                           capture_output=True, text=True, check=True).stdout
    meta = {"argv": sys.argv, "requests": args.requests, "every": args.every, "conditions": selected,
            "prep_runs": PREP_RUNS, "stabilize_s": STABILIZE_S, "interpreter": sys.executable,
            "candidate_is_worktree": "diff_sha256" in sources["candidate"],
            "tools_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
            "tools_dirty": bool(dirty.strip()), "started_utc": utc(),
            "tools_sha256": {p.name: sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))}}
    write_json(batch / "memory.json", meta)
    rows_file = batch / "memory.jsonl"
    rows_file.touch()
    time.sleep(STABILIZE_S)
    for condition in selected:
        measure_condition(batch, condition, args.requests, args.every, rows_file)
        print(condition, "done", time.strftime("%H:%M:%S"), flush=True)
    meta["ended_utc"] = utc()
    write_json(batch / "memory.json", meta)
    write_json(batch / "env-after.json", environment_info())
    return 0


if __name__ == "__main__":
    sys.exit(main())
