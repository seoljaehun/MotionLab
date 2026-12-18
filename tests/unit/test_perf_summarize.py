"""성능 집계 식 시험. 기대값은 contracts/perf-comparison.md §통계와 판정의 식을 손으로 계산한 값이다."""

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

_PATH = Path(__file__).resolve().parents[1] / "perf" / "summarize.py"
_SPEC = importlib.util.spec_from_file_location("perf_summarize", _PATH)
summarize = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(summarize)


def run(elapsed_ns, user, system):
    return {"elapsed_ns": elapsed_ns, "cpu_user_s": user, "cpu_system_s": system, "started_utc": "t"}


def pair(index, base, candidate, valid=True, functional=True):
    return {"pair_index": index, "order": "AB" if index % 2 else "BA", "base": base, "candidate": candidate,
            "valid": valid, "invalid_reason": None if valid else "data loss", "functional_match": functional,
            "supplement": False}


def test_linear_quantile():
    assert summarize.quantile([4, 1, 3, 2], 0.5) == 2.5
    # 정렬 [1, 2, 3, 4], 위치 0.95 × 3 = 2.85 → 3 + 0.85 × (4 − 3)
    assert summarize.quantile([4, 1, 3, 2], 0.95) == pytest.approx(3.85, abs=1e-12)
    # 1..40, 위치 0.95 × 39 = 37.05 → 38 + 0.05
    assert summarize.quantile(range(1, 41), 0.95) == pytest.approx(38.05, abs=1e-12)


def test_rate_formulas():
    assert summarize.improvement_pct(200.0, 150.0) == 25.0
    assert summarize.increase_pct(200.0, 210.0) == 5.0
    assert summarize.increase_pct(200.0, 150.0) == -25.0
    assert summarize.speed_ratio(100.0, 80.0) == 1.25
    assert summarize.cpu_seconds(run(0, 0.25, 0.5)) == 0.75


def test_bootstrap_is_fixed_seed_pair_resampling():
    base = [100.0, 130.0, 120.0, 160.0, 110.0]
    cand = [90.0, 100.0, 115.0, 120.0, 105.0]
    first = summarize.bootstrap_ci(base, cand, "p50_improvement_pct", seed=7, resamples=200)
    assert first == summarize.bootstrap_ci(base, cand, "p50_improvement_pct", seed=7, resamples=200)
    # 기본 seed는 배치 요약에 기록하는 고정값이다
    assert summarize.bootstrap_ci(base, cand, "pair_diff_median_ns") == summarize.bootstrap_ci(
        base, cand, "pair_diff_median_ns", seed=20261218, resamples=5000)
    # 직접 구현: 쌍 인덱스를 함께 복원추출하고 표본마다 p50 개선율, 그 2.5·97.5% 분위수
    index = np.random.default_rng(7).integers(0, 5, size=(200, 5))
    values = []
    for row in index:
        b = np.quantile(np.take(base, row), 0.5, method="linear")
        c = np.quantile(np.take(cand, row), 0.5, method="linear")
        values.append((b - c) / b * 100)
    expected = [np.quantile(values, q, method="linear") for q in (0.025, 0.975)]
    assert first == pytest.approx(expected, abs=1e-12)
    assert summarize.bootstrap_ci([100.0] * 4, [90.0] * 4, "p95_change_pct") == pytest.approx([-10.0, -10.0])


def test_condition_summary_excludes_invalid_pairs():
    pairs = [
        pair(1, run(100, 0.10, 0.02), run(90, 0.10, 0.01)),
        pair(2, run(200, 0.20, 0.03), run(180, 0.20, 0.05)),
        pair(3, run(300, 0.30, 0.01), run(270, 0.28, 0.02)),
        pair(4, run(10_000, 9.0, 0.0), run(1, 0.0, 0.0), valid=False),
    ]
    result = summarize.condition_summary("W-K-CYL", pairs)
    assert (result["n_pairs"], result["n_valid"]) == (4, 3)
    assert result["invalid"] == [{"pair_index": 4, "reason": "data loss"}]
    assert (result["base_p50_ns"], result["cand_p50_ns"]) == (200.0, 180.0)
    assert result["p50_improvement_pct"] == pytest.approx(10.0, abs=1e-12)
    # p95: 위치 1.9 → base 200 + 0.9 × 100 = 290, cand 180 + 0.9 × 90 = 261
    assert result["base_p95_ns"] == pytest.approx(290.0) and result["cand_p95_ns"] == pytest.approx(261.0)
    assert result["p95_change_pct"] == pytest.approx((261 - 290) / 290 * 100)
    # CPU = user + system: base [0.12, 0.23, 0.31], cand [0.11, 0.25, 0.30]
    assert result["cpu_p50_increase_pct"] == pytest.approx((0.25 - 0.23) / 0.23 * 100)
    assert result["pair_diff_median_ns"] == 20.0
    assert result["functional_mismatch"] == []


def test_worker_rss_growth():
    rows = summarize.worker_rss([{"condition_id": "W-K-CYL", "variant": "candidate", "target": 40,
                                  "rss_after_prep_kb": 200_000, "rss_after_target_kb": 210_000}])
    assert rows[0]["increase_pct"] == 5.0


def condition(cid, p50=20.0, p95=0.0, cpu=0.0, ci=None, mismatch=()):
    return {"condition_id": cid, "representative": cid in summarize.REPRESENTATIVE, "n_valid": 40,
            "functional_mismatch": list(mismatch), "p50_improvement_pct": p50, "p95_change_pct": p95,
            "cpu_p50_increase_pct": cpu,
            "ci95": ci or {"p50_improvement_pct": [p50, p50], "p95_change_pct": [p95, p95],
                           "cpu_p50_increase_pct": [cpu, cpu]}}


def rss(increase):
    return [{"variant": "candidate", "increase_pct": increase}, {"variant": "base", "increase_pct": 50.0}]


def gates(**overrides):
    conds = {"W-K-CYL": condition("W-K-CYL"), "W-P-CYL": condition("W-P-CYL"), "C-K-FREE": condition("C-K-FREE")}
    conds.update(overrides)
    return conds


@pytest.mark.parametrize(("key", "value", "passed"), [
    ("p50", 10.0, True), ("p50", math.nextafter(10.0, 0.0), False),
    ("p95", 5.0, True), ("p95", math.nextafter(5.0, 10.0), False),
    ("cpu", 5.0, True), ("cpu", math.nextafter(5.0, 10.0), False),
])
def test_gate_boundaries(key, value, passed):
    target = "W-P-CYL" if key == "p50" else "C-K-FREE"
    kwargs = {"p50": value} if key == "p50" else {key: value}
    decision = summarize.decide(gates(**{target: condition(target, **kwargs)}), rss(0.0), 40)
    assert decision["gates"][key] is passed
    assert decision["gates"]["pass"] is passed


@pytest.mark.parametrize(("increase", "passed"), [(5.0, True), (math.nextafter(5.0, 10.0), False)])
def test_memory_gate_uses_candidate_workers(increase, passed):
    decision = summarize.decide(gates(), rss(increase), 40)
    assert decision["gates"]["memory"] is passed


def test_functional_mismatch_and_short_pairs_fail():
    assert summarize.decide(gates(**{"C-K-FREE": condition("C-K-FREE", mismatch=[3])}), rss(0.0), 40)[
        "gates"]["functional"] is False
    short = condition("C-K-FREE")
    short["n_valid"] = 39
    assert summarize.decide(gates(**{"C-K-FREE": short}), rss(0.0), 40)["gates"]["pairs"] is False


def test_recheck_conditions_follow_ci_rules():
    ci = {"p50_improvement_pct": [9.9, 30.0], "p95_change_pct": [-3.0, 5.1], "cpu_p50_increase_pct": [-1.0, 1.0]}
    decision = summarize.decide(gates(**{"W-P-CYL": condition("W-P-CYL", p50=20.0, ci=ci)}), rss(0.0), 40)
    assert decision["gates"]["pass"] is True
    assert decision["recheck"] == {"W-P-CYL": ["b: p95 change CI upper > 5%",
                                               "c: representative p50 improvement CI lower < 10%"]}
    assert decision["recheck_targets"] == ["W-K-CYL", "W-P-CYL"]
    assert summarize.decide(gates(), rss(0.0), 40)["recheck_targets"] == []
