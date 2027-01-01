"""Batch statistics and gate decision from ``pairs.jsonl`` (contracts/perf-comparison.md §통계와 판정).

Every number is computed from raw ns / s / kB values and judged before rounding. The statistics functions at
the top are pure so ``tests/unit/test_perf_summarize.py`` can check them against hand-computed values.
``--publish <dir>`` writes ``<dir>/<batch-id>/summary.json``, ``summary.md`` and ``commands.txt`` (data-model §3.4).
"""
import argparse
import hashlib
import json
import shlex
import sys
from pathlib import Path

import numpy as np

BOOTSTRAP = 5000
SEED = 20261218
REPRESENTATIVE = ("W-K-CYL", "W-P-CYL")
P50_MIN_IMPROVEMENT_PCT = 10.0  # spec FR-022
P95_MAX_REGRESSION_PCT = 5.0
CPU_MAX_INCREASE_PCT = 5.0
RSS_MAX_EXTRA_GROWTH_PP = 5.0  # latency-batch RSS diagnostic only (memory gate moved to memory.py, 2026-12-18)
RSS_MAX_LATE_RATIO = 1.05
TRIM_MAX_EXTRA_GROWTH_KB = 5 * 1024  # spec FR-022 memory gate (1): 5 MB, MB = 1,024 KiB (2026-12-18)
TRIM_MAX_RATIO = 1.05  # spec FR-022 memory gate (2)
TRIM_FROM, TRIM_TO = 50, 300
EARLY_REQUESTS = range(1, 11)
LATE_REQUESTS = range(31, 41)
CROSS_IMPACT_PCT = 5.0
TOP_SLOW = 2


def quantile(values, q):
    return float(np.quantile(np.asarray(values, dtype=float), q, method="linear"))


def improvement_pct(base, candidate):
    return (base - candidate) / base * 100


def increase_pct(base, candidate):
    """p95 regression, CPU p50 increase and RSS increase share this formula."""
    return (candidate - base) / base * 100


def speed_ratio(base, candidate):
    return base / candidate


def cpu_seconds(run):
    return run["cpu_user_s"] + run["cpu_system_s"]


def _q(values, q):
    return np.quantile(values, q, axis=1, method="linear")


BOOTSTRAP_STATISTICS = {
    "p50_improvement_pct": lambda b, c: improvement_pct(_q(b, 0.5), _q(c, 0.5)),
    "p95_change_pct": lambda b, c: increase_pct(_q(b, 0.95), _q(c, 0.95)),
    "pair_diff_median_ns": lambda b, c: _q(b - c, 0.5),
    "p50_increase_pct": lambda b, c: increase_pct(_q(b, 0.5), _q(c, 0.5)),  # CPU
}
ELAPSED_CI = ("p50_improvement_pct", "p95_change_pct", "pair_diff_median_ns")


def bootstrap_ci(base, candidate, statistic, seed=SEED, resamples=BOOTSTRAP):
    """95% CI of ``statistic`` over ``resamples`` draws of pair indices with replacement."""
    b, c = np.asarray(base, dtype=float), np.asarray(candidate, dtype=float)
    index = np.random.default_rng(seed).integers(0, b.size, size=(resamples, b.size))
    values = BOOTSTRAP_STATISTICS[statistic](b[index], c[index])
    return [quantile(values, 0.025), quantile(values, 0.975)]


def condition_summary(condition, pairs, seed=SEED):
    """Statistics of one condition; invalid pairs are listed and left out of every statistic."""
    valid = [p for p in pairs if p["valid"]]
    result = {"condition_id": condition, "representative": condition in REPRESENTATIVE, "n_pairs": len(pairs),
              "n_valid": len(valid), "supplements": sum(p.get("supplement", False) for p in pairs),
              "invalid": [{"pair_index": p["pair_index"], "reason": p["invalid_reason"]} for p in pairs if not p["valid"]],
              "functional_mismatch": [p["pair_index"] for p in valid if not p["functional_match"]]}
    if not valid:
        return result
    b = np.array([p["base"]["elapsed_ns"] for p in valid], dtype=float)
    c = np.array([p["candidate"]["elapsed_ns"] for p in valid], dtype=float)
    bcpu = [cpu_seconds(p["base"]) for p in valid]
    ccpu = [cpu_seconds(p["candidate"]) for p in valid]
    diff = b - c
    result.update(
        base_p50_ns=quantile(b, 0.5), base_p95_ns=quantile(b, 0.95),
        cand_p50_ns=quantile(c, 0.5), cand_p95_ns=quantile(c, 0.95),
        base_mean_ns=float(b.mean()), cand_mean_ns=float(c.mean()),
        base_min_ns=float(b.min()), cand_min_ns=float(c.min()), base_max_ns=float(b.max()), cand_max_ns=float(c.max()),
        pair_diff_median_ns=quantile(diff, 0.5), pair_diff_iqr_ns=quantile(diff, 0.75) - quantile(diff, 0.25),
        cand_faster_pairs=int((diff > 0).sum()),
        base_cpu_p50_s=quantile(bcpu, 0.5), cand_cpu_p50_s=quantile(ccpu, 0.5),
    )
    result.update(
        p50_saving_ns=result["base_p50_ns"] - result["cand_p50_ns"],
        p50_improvement_pct=improvement_pct(result["base_p50_ns"], result["cand_p50_ns"]),
        speed_ratio=speed_ratio(result["base_p50_ns"], result["cand_p50_ns"]),
        p95_change_pct=increase_pct(result["base_p95_ns"], result["cand_p95_ns"]),
        cpu_p50_increase_pct=increase_pct(result["base_cpu_p50_s"], result["cand_cpu_p50_s"]),
        ci95={name: bootstrap_ci(b, c, name, seed) for name in ELAPSED_CI},
    )
    result["ci95"]["cpu_p50_increase_pct"] = bootstrap_ci(bcpu, ccpu, "p50_increase_pct", seed)
    slow = sorted(valid, key=lambda p: max(p["base"]["elapsed_ns"], p["candidate"]["elapsed_ns"]), reverse=True)
    result["top_slow"] = [{"pair_index": p["pair_index"], "order": p["order"],
                           "started_utc": [p[v].get("started_utc") for v in ("base", "candidate")],
                           "elapsed_ms": [p[v]["elapsed_ns"] / 1e6 for v in ("base", "candidate")],
                           "cpu_s": [cpu_seconds(p[v]) for v in ("base", "candidate")]} for p in slow[:TOP_SLOW]]
    return result


def rss_window(pairs, variant, window):
    """p50 of the worker RSS right after the given measured requests; None unless every request is present."""
    by_request = {p[variant]["measured_request"]: p[variant]["rss_kb"] for p in pairs
                  if p[variant].get("measured_request") is not None and p[variant].get("rss_kb") is not None}
    values = [by_request[i] for i in window if i in by_request]
    return quantile(values, 0.5) if len(values) == len(window) else None


def trim_check(base_trim, cand_trim):
    """Memory gate (spec FR-022, 2026-12-18) on RSS right after malloc_trim(0), keyed by measured request number:
    (1) candidate trim_rss(300) − trim_rss(50) ≤ base's + 5 MB, (2) candidate trim_rss(300) ≤ base × 1.05."""
    if any(n not in t for t in (base_trim, cand_trim) for n in (TRIM_FROM, TRIM_TO)):
        return {"base_growth_kb": None, "cand_growth_kb": None, "growth_pass": None, "level_pass": None}
    base_growth = base_trim[TRIM_TO] - base_trim[TRIM_FROM]
    cand_growth = cand_trim[TRIM_TO] - cand_trim[TRIM_FROM]
    return {"base_growth_kb": base_growth, "cand_growth_kb": cand_growth,
            "growth_pass": cand_growth <= base_growth + TRIM_MAX_EXTRA_GROWTH_KB,
            "level_pass": cand_trim[TRIM_TO] <= base_trim[TRIM_TO] * TRIM_MAX_RATIO}


def memory_check(base_early, base_late, cand_early, cand_late):
    """Latency-batch RSS diagnostic: growth vs base + 5%p and late vs base × 1.05 (not a gate since 2026-12-18)."""
    if None in (base_early, base_late, cand_early, cand_late):
        return {"base_increase_pct": None, "cand_increase_pct": None, "growth_pass": None, "level_pass": None}
    base_increase = increase_pct(base_early, base_late)
    cand_increase = increase_pct(cand_early, cand_late)
    return {"base_increase_pct": base_increase, "cand_increase_pct": cand_increase,
            "growth_pass": cand_increase <= base_increase + RSS_MAX_EXTRA_GROWTH_PP,
            "level_pass": cand_late <= base_late * RSS_MAX_LATE_RATIO}


def worker_rss(condition, pairs, workers):
    row = {"condition_id": condition}
    for variant in ("base", "candidate"):
        row[f"{variant}_early_kb"] = rss_window(pairs, variant, EARLY_REQUESTS)
        row[f"{variant}_late_kb"] = rss_window(pairs, variant, LATE_REQUESTS)
        info = next((w for w in workers if w["condition_id"] == condition and w["variant"] == variant), {})
        row[f"{variant}_diagnostic"] = {key: info.get(key) for key in (
            "rss_after_prep_kb", "rss_before_trim_kb", "rss_after_trim_kb", "measured_requests")}
    row.update(memory_check(row["base_early_kb"], row["base_late_kb"], row["candidate_early_kb"],
                            row["candidate_late_kb"]))
    return row


def decide(conditions, rss, target):
    """Gates of one batch (spec FR-022), judged on the conditions it measured."""
    measured = list(conditions.values())
    reps = [c for c in measured if c["representative"]]
    gates = {
        "pairs": all(c["n_valid"] >= target for c in measured),
        "functional": all(not c["functional_mismatch"] for c in measured),
        "p50": all(c.get("p50_improvement_pct", -np.inf) >= P50_MIN_IMPROVEMENT_PCT for c in reps) if reps else None,
        "p95": all(c.get("p95_change_pct", np.inf) <= P95_MAX_REGRESSION_PCT for c in measured),
        "cpu": all(c.get("cpu_p50_increase_pct", np.inf) <= CPU_MAX_INCREASE_PCT for c in measured),
    }
    gates["pass"] = all(v is not False for v in gates.values())
    recheck = {}
    for c in measured:
        if "ci95" not in c:
            continue
        ci = c["ci95"]
        reasons = [name for name, hit in (
            ("a: p95 change > 5%", c["p95_change_pct"] > P95_MAX_REGRESSION_PCT),
            ("b: p95 change CI upper > 5%", ci["p95_change_pct"][1] > P95_MAX_REGRESSION_PCT),
            ("c: representative p50 improvement CI lower < 10%",
             c["representative"] and ci["p50_improvement_pct"][0] < P50_MIN_IMPROVEMENT_PCT),
            ("d: CPU p50 increase or its CI upper > 5%",
             c["cpu_p50_increase_pct"] > CPU_MAX_INCREASE_PCT or ci["cpu_p50_increase_pct"][1] > CPU_MAX_INCREASE_PCT),
        ) if hit]
        if reasons:
            recheck[c["condition_id"]] = reasons
    cross = [c["condition_id"] for c in measured if not c["representative"]
             and c.get("p50_improvement_pct", 0.0) <= -CROSS_IMPACT_PCT]
    return {"gates": gates, "recheck": recheck,
            "recheck_targets": sorted(set(recheck) | set(REPRESENTATIVE)) if recheck else [],
            "cross_impact": cross}


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(batch, seed=SEED):
    meta = json.loads((batch / "bench.json").read_text())
    sources = json.loads((batch / "sources.json").read_text())
    pairs = read_jsonl(batch / "pairs.jsonl")
    conditions = {c: condition_summary(c, [p for p in pairs if p["condition_id"] == c], seed)
                  for c in meta["conditions"]}
    workers = read_jsonl(batch / "workers.jsonl")
    rss = [worker_rss(c, [p for p in pairs if p["condition_id"] == c], workers)
           for c in meta["conditions"] if c.startswith("W-")]
    variants = {}
    for name, item in sources.items():
        tree = {k: v for k, v in item["hashes"].items() if k.split("/")[0] in ("core", "configs")}
        variants[name] = {"commit": item["commit"], "worktree_diff_sha256": item.get("diff_sha256"),
                          "core_from": item.get("core_from"),
                          "tree_digest": hashlib.sha256(json.dumps(tree, sort_keys=True).encode()).hexdigest()}
    env = {name: json.loads((batch / f"env-{name}.json").read_text())
           for name in ("before", "after") if (batch / f"env-{name}.json").exists()}
    return {"batch_id": batch.name, "stage": meta["stage"], "target_pairs": meta["pairs"],
            "conditions_measured": meta["conditions"], "bootstrap": {"resamples": BOOTSTRAP, "seed": seed},
            "quantile": 'numpy.quantile(values, q, method="linear")', "variants": variants, "bench": meta,
            "environment": env, "conditions": conditions, "worker_rss": rss,
            **decide(conditions, rss, meta["pairs"])}


def fmt(value, scale=1.0, digits=1, sign=False):
    if value is None:
        return "—"
    return f"{value / scale:{'+' if sign else ''},.{digits}f}"


def markdown(result):
    g = result["gates"]
    core_from = result["variants"]["base"].get("core_from")
    lines = [f"# 성능 비교 요약 `{result['batch_id']}` ({result['stage']})", "",
             f"- base `{result['variants']['base']['commit'][:9]}`"
             + (f"(최적화 파일 3개는 `{core_from[:9]}`)" if core_from else "") + ", candidate "
             f"`{result['variants']['candidate']['commit'][:9]}`, 목표 {result['target_pairs']}쌍, "
             f"bootstrap {result['bootstrap']['resamples']}회 seed {result['bootstrap']['seed']}",
             "- 관문: " + ", ".join(f"{k} {'—' if v is None else ('통과' if v else '미달')}" for k, v in g.items()),
             f"- 대상 재확인 조건: {result['recheck'] or '없음'}",
             f"- 교차 영향(대표 외 p50 5% 이상 악화): {result['cross_impact'] or '없음'}", "",
             "| 조건 | 유효/전체 | base p50 / p95 ms | cand p50 / p95 ms | 절감 ms | p50 개선 [95% CI] | 속도비 "
             "| p95 변화 [95% CI] | 쌍 차이 중앙값 ms [95% CI] · IQR | CPU p50 s base/cand · 증가 [95% CI] | 기능 불일치 |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in result["conditions"].values():
        if "ci95" not in c:
            lines.append(f"| {c['condition_id']} | 0/{c['n_pairs']} | — | — | — | — | — | — | — | — | — |")
            continue
        ci = c["ci95"]
        name = f"**{c['condition_id']}**" if c["representative"] else c["condition_id"]
        lines.append(
            f"| {name} | {c['n_valid']}/{c['n_pairs']} | {fmt(c['base_p50_ns'], 1e6)} / {fmt(c['base_p95_ns'], 1e6)} "
            f"| {fmt(c['cand_p50_ns'], 1e6)} / {fmt(c['cand_p95_ns'], 1e6)} | {fmt(c['p50_saving_ns'], 1e6)} "
            f"| {fmt(c['p50_improvement_pct'], sign=True)}% [{fmt(ci['p50_improvement_pct'][0], sign=True)}, "
            f"{fmt(ci['p50_improvement_pct'][1], sign=True)}] | {c['speed_ratio']:.2f} "
            f"| {fmt(c['p95_change_pct'], sign=True)}% [{fmt(ci['p95_change_pct'][0], sign=True)}, "
            f"{fmt(ci['p95_change_pct'][1], sign=True)}] "
            f"| {fmt(c['pair_diff_median_ns'], 1e6)} [{fmt(ci['pair_diff_median_ns'][0], 1e6)}, "
            f"{fmt(ci['pair_diff_median_ns'][1], 1e6)}] · {fmt(c['pair_diff_iqr_ns'], 1e6)} "
            f"| {c['base_cpu_p50_s']:.3f}/{c['cand_cpu_p50_s']:.3f} · {fmt(c['cpu_p50_increase_pct'], sign=True)}% "
            f"[{fmt(ci['cpu_p50_increase_pct'][0], sign=True)}, {fmt(ci['cpu_p50_increase_pct'][1], sign=True)}] "
            f"| {len(c['functional_mismatch'])} |")
    lines += ["", "## Warm 워커 RSS 진단 (측정 요청 1–10번째 p50 → 31–40번째 p50, 판정 아님)", "",
              "| 조건 | base early→late MB · 증가 | 후보 early→late MB · 증가 | (1) 증가율 ≤ base+5%p | (2) late ≤ base×1.05 "
              "| 진단: 준비 직후 / trim 전→후 MB (base · 후보) |", "|---|---|---|---|---|---|"]
    mark = {True: "통과", False: "미달", None: "—"}
    for r in result["worker_rss"]:
        diag = " · ".join(f"{fmt(d['rss_after_prep_kb'], 1024)} / {fmt(d['rss_before_trim_kb'], 1024)}→"
                          f"{fmt(d['rss_after_trim_kb'], 1024)}" for d in (r["base_diagnostic"], r["candidate_diagnostic"]))
        lines.append(f"| {r['condition_id']} | {fmt(r['base_early_kb'], 1024)}→{fmt(r['base_late_kb'], 1024)} · "
                     f"{fmt(r['base_increase_pct'], digits=2, sign=True)}% | {fmt(r['candidate_early_kb'], 1024)}→"
                     f"{fmt(r['candidate_late_kb'], 1024)} · {fmt(r['cand_increase_pct'], digits=2, sign=True)}% "
                     f"| {mark[r['growth_pass']]} | {mark[r['level_pass']]} | {diag} |")
    lines += ["", "## 무효·보충과 상위 지연 쌍", ""]
    for c in result["conditions"].values():
        slow = "; ".join(f"#{s['pair_index']} {s['order']} {s['started_utc'][0]} "
                         f"{s['elapsed_ms'][0]:,.1f}/{s['elapsed_ms'][1]:,.1f} ms "
                         f"CPU {s['cpu_s'][0]:.3f}/{s['cpu_s'][1]:.3f} s" for s in c.get("top_slow", []))
        lines.append(f"- {c['condition_id']}: 무효 {len(c['invalid'])}건 {c['invalid'] or ''}, "
                     f"보충 {c['supplements']}쌍. 상위 지연(base/cand): {slow or '—'}")
    return "\n".join(lines) + "\n"


def commands(result, batch):
    sources = result["variants"]
    prepare = ["$PY", "tests/perf/prepare.py", "--batch", batch.name, "--base", sources["base"]["commit"],
               "--candidate", sources["candidate"]["commit"] if not sources["candidate"]["worktree_diff_sha256"]
               else "WORKTREE"]
    if sources["base"].get("core_from"):
        prepare += ["--base-core-from", sources["base"]["core_from"]]
    bench = ["$PY", *result["bench"]["argv"]]
    summary = ["$PY", "tests/perf/summarize.py", "--batch", batch.name, "--publish", "baseline/core-optimization/"]
    tools = result["bench"]["tools_commit"] + (" with uncommitted tests/perf changes (see bench.tools_sha256)"
                                               if result["bench"]["tools_dirty"] else "")
    return "\n".join(["# repository root; tools at commit " + tools,
                      *(shlex.join(c).replace("'$PY'", "$PY") for c in (prepare, bench, summary))]) + "\n"


def main():
    from common import ROOT, batch_dir, write_json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--publish", type=Path, help="directory that receives <batch-id>/summary.*")
    args = parser.parse_args()
    batch = batch_dir(args.batch)
    result = summarize(batch)
    target = batch
    if args.publish:
        target = (args.publish if args.publish.is_absolute() else ROOT / args.publish) / batch.name
        target.mkdir(parents=True, exist_ok=False)
    write_json(target / "summary.json", result)
    (target / "summary.md").write_text(markdown(result), encoding="utf-8")
    (target / "commands.txt").write_text(commands(result, batch), encoding="utf-8")
    print(target / "summary.md")
    print(json.dumps({"gates": result["gates"], "recheck": result["recheck"]}, ensure_ascii=False))
    return 0 if result["gates"]["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
