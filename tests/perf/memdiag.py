"""Memory diagnosis for the memory-batch shortfall (diagnostic only, never used for a gate verdict).

Question: does the candidate really hold more memory than base in W-K-BOX and W-K-EDGE, or is the RSS
difference allocator layout and worker-to-worker variation?

Run after ``prepare.py`` on a new batch::

    memdiag.py --batch <id> [--conditions W-K-BOX,W-K-EDGE,W-K-FREE] [--workers 3] [--requests 100]
    memdiag.py --batch <id> --summarize

Each worker is a fresh process importing only its variant's copy. Workers run one at a time, never in
parallel, alternating the variant that starts each round. After 3 preparation requests (checkpoint 0) and after
every ``--every``-th request the worker runs ``gc.collect()`` and ``malloc_trim(0)`` and records RSS, glibc
``mallinfo2`` (bytes the allocator has handed out and not freed), CPython allocated block count and live
object count. Plain workers do not trace. One extra worker per variant and condition runs under
``tracemalloc`` (``--trace-requests``) and also stores the top allocation sites and live object types.
"""
import argparse
import collections
import ctypes
import gc
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

from common import ROOT, VARIANTS, batch_dir, sha, variant_env, write_json

PREP = 3
DEFAULT_CONDITIONS = ("W-K-BOX", "W-K-EDGE", "W-K-FREE")
MB = 1024  # KiB
GATE_FROM, GATE_TO, GATE_WORKERS = 50, 300, 3


def judge_condition(base, candidate):
    """Memory gate (spec FR-022, 2026-12-19 user decision) on per-worker ``{n: in_use_kb}`` maps.

    Medians over the workers: (1) candidate in_use(300) - in_use(50) <= base same + 5 MB,
    (2) candidate in_use(300) <= base in_use(300) x 1.05. ``None`` when records are incomplete.
    """
    runs = {"base": base, "candidate": candidate}
    if any(len(r) != GATE_WORKERS or any(GATE_FROM not in w or GATE_TO not in w for w in r) for r in runs.values()):
        return {"growth_pass": None, "level_pass": None}
    growth = {v: statistics.median(w[GATE_TO] - w[GATE_FROM] for w in r) for v, r in runs.items()}
    level = {v: statistics.median(w[GATE_TO] for w in r) for v, r in runs.items()}
    return {"base_growth_kb": growth["base"], "cand_growth_kb": growth["candidate"],
            "base_level_kb": level["base"], "cand_level_kb": level["candidate"],
            "growth_pass": growth["candidate"] <= growth["base"] + 5 * MB,
            "level_pass": level["candidate"] <= level["base"] * 1.05}


class MallInfo2(ctypes.Structure):
    _fields_ = [(name, ctypes.c_size_t) for name in (
        "arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks", "fsmblks", "uordblks", "fordblks", "keepcost")]


def child(args):
    import psutil
    import tracemalloc

    libc = ctypes.CDLL("libc.so.6")
    libc.mallinfo2.restype = MallInfo2
    proc = psutil.Process()
    if args.trace:
        tracemalloc.start(1)
    import motionlab_core
    from motionlab_core.replay_run import execute_replay, load_replay_config

    batch = batch_dir(args.batch)
    expected = str(batch / "src" / args.variant) + "/"
    if not str(motionlab_core.__file__).startswith(expected):
        raise RuntimeError(f"{args.variant} imported Core outside its copy: {motionlab_core.__file__}")
    config = batch / "config" / args.variant / f"{args.condition}.yaml"
    out = Path(args.out)

    def strip(name):
        return name.replace(str(batch / "src" / args.variant) + "/", "<src>/")

    def checkpoint(n):
        gc.collect()
        libc.malloc_trim(0)
        info = libc.mallinfo2()
        row = {"n": n, "rss_kb": proc.memory_info().rss // 1024,
               "malloc_in_use_kb": (info.uordblks + info.hblkhd) // 1024,
               "malloc_free_kb": info.fordblks // 1024, "malloc_arena_kb": info.arena // 1024,
               "py_blocks": sys.getallocatedblocks(), "gc_objects": len(gc.get_objects())}
        if args.trace:
            row["traced_kb"] = tracemalloc.get_traced_memory()[0] // 1024
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    def run():
        result = execute_replay(load_replay_config(config))
        if result.status != "completed":
            raise RuntimeError(f"replay {result.status} {result.error_code}")

    for _ in range(PREP):
        run()
    checkpoint(0)
    first = None
    for n in range(1, args.requests + 1):
        run()
        if n % args.every == 0:
            checkpoint(n)
            if args.trace and first is None:
                first = tracemalloc.take_snapshot()
    if args.trace:
        gc.collect()
        last = tracemalloc.take_snapshot()
        types = collections.Counter(f"{getattr(type(o), '__module__', '?')}.{type(o).__qualname__}" for o in gc.get_objects())
        detail = {
            "by_line": [{"site": strip(f"{s.traceback[0].filename}:{s.traceback[0].lineno}"), "kb": s.size / 1024,
                         "count": s.count} for s in last.statistics("lineno")[:40]],
            "growth_since_first": [{"site": strip(f"{d.traceback[0].filename}:{d.traceback[0].lineno}"),
                                    "kb": d.size_diff / 1024, "count": d.count_diff}
                                   for d in last.compare_to(first, "lineno")[:25]] if first else [],
            "types": types.most_common(60),
        }
        write_json(out.with_suffix(".trace.json"), detail)


def measure(args):
    batch = batch_dir(args.batch)
    root = batch / "memdiag"
    if root.exists():
        sys.exit("batch already diagnosed; prepare a new batch")
    root.mkdir()
    conditions = args.conditions.split(",") if args.conditions else list(DEFAULT_CONDITIONS)
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "tests/perf"],
                           capture_output=True, text=True, check=True).stdout.strip()
    meta = {"tools_dirty": bool(dirty), "argv": sys.argv, "conditions": conditions, "workers": args.workers, "requests": args.requests,
            "every": args.every, "trace_requests": args.trace_requests, "prep": PREP, "started_utc": time.time(),
            "tools_commit": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
            "tools_sha256": {p.name: sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))}}
    write_json(root / "meta.json", meta)
    plan = []
    for condition in conditions:
        for w in range(1, args.workers + 1):
            for v in (VARIANTS if w % 2 else VARIANTS[::-1]):
                plan.append((condition, v, f"w{w}", args.requests, False))
        if args.trace_requests:
            for v in VARIANTS:
                plan.append((condition, v, "trace", args.trace_requests, True))
    for i, (condition, v, name, requests, trace) in enumerate(plan, 1):
        out = root / f"{condition}-{v}-{name}.jsonl"
        cmd = [sys.executable, str(Path(__file__).resolve()), "--child", "--batch", args.batch, "--variant", v,
               "--condition", condition, "--requests", str(requests), "--every", str(args.every), "--out", str(out)]
        if trace:
            cmd.append("--trace")
        with (root / f"{condition}-{v}-{name}.log").open("w") as log:
            code = subprocess.run(cmd, env=variant_env(batch, v), cwd=Path(__file__).parent,
                                  stdout=log, stderr=subprocess.STDOUT).returncode
        print(f"[{i}/{len(plan)}] {condition} {v} {name} exit={code} {time.strftime('%H:%M:%S')}", flush=True)
        if code:
            sys.exit(f"worker failed; see {out.with_suffix('.log')}")
    meta["ended_utc"] = time.time()
    write_json(root / "meta.json", meta)


def summarize(args):
    root = batch_dir(args.batch) / "memdiag"
    meta = json.loads((root / "meta.json").read_text())
    keys = ("rss_kb", "malloc_in_use_kb", "py_blocks", "gc_objects")
    lines = [f"# 메모리 진단 `{args.batch}` (판정에 쓰지 않음)", "",
             f"- 워커 {meta['workers']}개/비교군, 요청 {meta['requests']}회, {meta['every']}회마다 gc.collect + malloc_trim(0) 뒤 기록",
             "- rss: trim 뒤 RSS, malloc: mallinfo2 uordblks+hblkhd(할당기가 내주고 아직 해제되지 않은 양), "
             "blocks: CPython 할당 블록 수, objects: gc 추적 객체 수", ""]
    result = {}
    for condition in meta["conditions"]:
        lines += [f"## {condition}", "", "| 비교군·워커 | " + " | ".join(f"{k} 0→끝" for k in keys) + " |",
                  "|---|" + "---|" * len(keys)]
        result[condition] = {}
        for v in VARIANTS:
            for path in sorted(root.glob(f"{condition}-{v}-*.jsonl")):
                rows = [json.loads(line) for line in path.read_text().splitlines()]
                name = path.stem.rsplit("-", 1)[1]
                result[condition][f"{v}-{name}"] = rows
                cells = []
                for k in keys:
                    a, b = rows[0][k], rows[-1][k]
                    unit = 1024 if k.endswith("_kb") else 1
                    cells.append(f"{a / unit:.1f}→{b / unit:.1f}" if unit > 1 else f"{a}→{b}")
                lines.append(f"| {v} {name} | " + " | ".join(cells) + " |")
        lines.append("")
        traces = {v: root / f"{condition}-{v}-trace.trace.json" for v in VARIANTS}
        if all(p.exists() for p in traces.values()):
            data = {v: json.loads(p.read_text()) for v, p in traces.items()}
            types = {v: dict(data[v]["types"]) for v in VARIANTS}
            diff = sorted(((t, types["candidate"].get(t, 0) - types["base"].get(t, 0))
                           for t in set(types["base"]) | set(types["candidate"])), key=lambda x: -abs(x[1]))
            lines += ["객체 타입 수 차이(후보 − base, tracemalloc 워커 끝):", ""]
            lines += [f"- {t}: {d:+d}" for t, d in diff[:12] if d]
            sites = {v: {s["site"]: s["kb"] for s in data[v]["by_line"]} for v in VARIANTS}
            sdiff = sorted(((s, sites["candidate"].get(s, 0) - sites["base"].get(s, 0))
                            for s in set(sites["base"]) | set(sites["candidate"])), key=lambda x: -abs(x[1]))
            lines += ["", "할당 위치별 크기 차이 KB(후보 − base, 상위 40 위치 기준):", ""]
            lines += [f"- {s}: {d:+.1f}" for s, d in sdiff[:12] if abs(d) >= 1]
            lines += ["", "후보 워커의 첫 기록 이후 증가 상위:", ""]
            lines += [f"- {g['site']}: {g['kb']:+.1f} KB ({g['count']:+d})" for g in data["candidate"]["growth_since_first"][:8]]
            lines.append("")
    write_json(root / "summary.json", result)
    (root / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(root / "summary.md")


def judge(args):
    batch = batch_dir(args.batch)
    root = batch / "memdiag"
    meta = json.loads((root / "meta.json").read_text())
    sources = json.loads((batch / "sources.json").read_text())
    core_from = sources["base"].get("core_from")
    result, lines = {}, [f"# 메모리 재판정 `{args.batch}`", "",
                         f"- base `{sources['base']['commit'][:9]}`"
                         + (f"(최적화 파일 3개는 `{core_from[:9]}`)" if core_from else "") + f", candidate `{sources['candidate']['commit'][:9]}`, "
                         f"비교군별 워커 {meta['workers']}개, 요청 {meta['requests']}회, {meta['every']}회마다 gc.collect + malloc_trim(0) 뒤 기록",
                         f"- 도구 커밋 `{meta['tools_commit'][:9]}`" + (" (미커밋 변경 있음)" if meta.get("tools_dirty") else ""),
                         "- 규칙(spec FR-022, 2026-12-19 사용자 결정): 워커 중앙값으로 (1) 후보 in_use(300)−in_use(50) ≤ base + 5 MB, "
                         "(2) 후보 in_use(300) ≤ base × 1.05. in_use = mallinfo2 uordblks+hblkhd. RSS는 진단", "",
                         "| 조건 | base in_use(300) MB · 증가 | 후보 in_use(300) MB · 증가 | (1) | (2) | 워커별 후보 in_use(300) | trim 뒤 RSS(300) 중앙값 base/후보 |",
                         "|---|---|---|---|---|---|---|"]
    mark = {True: "통과", False: "미달", None: "기록 부족"}
    for condition in meta["conditions"]:
        rows = {v: [[json.loads(x) for x in p.read_text().splitlines()]
                    for p in sorted(root.glob(f"{condition}-{v}-w*.jsonl"))] for v in VARIANTS}
        use = {v: [{r["n"]: r["malloc_in_use_kb"] for r in w} for w in rows[v]] for v in VARIANTS}
        rss = {v: statistics.median(w[-1]["rss_kb"] for w in rows[v]) for v in VARIANTS}
        c = judge_condition(use["base"], use["candidate"])
        result[condition] = {**c, "in_use_kb": use, "rss_median_end_kb": rss}
        if c["growth_pass"] is None:
            lines.append(f"| {condition} | — | — | 기록 부족 | 기록 부족 | — | — |")
            continue
        lines.append(f"| {condition} | {c['base_level_kb'] / MB:.2f} · {c['base_growth_kb'] / MB:+.2f} "
                     f"| {c['cand_level_kb'] / MB:.2f} · {c['cand_growth_kb'] / MB:+.2f} | {mark[c['growth_pass']]} "
                     f"| {mark[c['level_pass']]} | {', '.join(f'{w[GATE_TO] / MB:.2f}' for w in use['candidate'])} "
                     f"| {rss['base'] / MB:.1f}/{rss['candidate'] / MB:.1f} |")
    checks = [c[k] for c in result.values() for k in ("growth_pass", "level_pass")]
    gate = None if None in checks else all(checks)
    lines[2:2] = [f"- 메모리 관문: {mark[gate] if gate is not None else '기록 부족'}"]
    target = root
    if args.publish:
        target = (args.publish if args.publish.is_absolute() else ROOT / args.publish) / batch.name
        target.mkdir(parents=True, exist_ok=False)
    write_json(target / "judge.json", {"batch_id": batch.name, "meta": meta, "sources": {
        k: v["commit"] for k, v in sources.items()}, "base_core_from": core_from, "conditions": result, "memory_gate": gate})
    (target / "judge.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(target / "judge.md")
    print(json.dumps({"memory_gate": gate}))
    return 0 if gate else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--conditions")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--every", type=int, default=25)
    parser.add_argument("--trace-requests", type=int, default=50)
    parser.add_argument("--summarize", action="store_true")
    parser.add_argument("--judge", action="store_true")
    parser.add_argument("--publish", type=Path)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--variant")
    parser.add_argument("--condition")
    parser.add_argument("--out")
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    if args.child:
        child(args)
    elif args.judge:
        sys.exit(judge(args))
    elif args.summarize:
        summarize(args)
    else:
        measure(args)


if __name__ == "__main__":
    main()
