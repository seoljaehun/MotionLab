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


def warm_pairs(base_rss, cand_rss):
    return [{"pair_index": i, "base": {"measured_request": i, "rss_kb": b},
             "candidate": {"measured_request": i, "rss_kb": c}} for i, (b, c) in enumerate(zip(base_rss, cand_rss), 1)]


def test_rss_windows_use_p50_of_requests_1_10_and_31_40():
    base = [100.0] * 9 + [500.0] + [120.0] * 20 + [110.0, 130.0] * 5
    cand = [200.0 + i for i in range(40)]
    pairs = warm_pairs(base, cand)
    assert summarize.rss_window(pairs, "base", summarize.EARLY_REQUESTS) == 100.0  # 이상값 하나는 p50에 영향 없음
    assert summarize.rss_window(pairs, "base", summarize.LATE_REQUESTS) == 120.0
    # 후보 31–40번째: 230..239, p50 = 234.5
    assert summarize.rss_window(pairs, "candidate", summarize.LATE_REQUESTS) == 234.5
    assert summarize.rss_window(pairs[:39], "candidate", summarize.LATE_REQUESTS) is None


@pytest.mark.parametrize(("cand_late", "growth", "level"), [
    (210.0, True, True),  # 후보 +5% = base 0% + 5%p, late 210 = 200 × 1.05
    (math.nextafter(210.0, 300.0), False, False),
])
def test_memory_gate_boundaries(cand_late, growth, level):
    # base early 200 → late 200(0%), 후보 early 200 → late
    result = summarize.memory_check(200.0, 200.0, 200.0, cand_late)
    assert result["base_increase_pct"] == 0.0
    assert (result["growth_pass"], result["level_pass"]) == (growth, level)


def test_memory_gate_growth_allows_base_growth_plus_5pp():
    # base 200 → 220(+10%), 후보 200 → 230(+15%) 통과 / 200 → 230.5(+15.25%) 미달, late는 둘 다 ≤ 231
    assert summarize.memory_check(200.0, 220.0, 200.0, 230.0)["growth_pass"] is True
    assert summarize.memory_check(200.0, 220.0, 200.0, 230.5)["growth_pass"] is False


def test_memory_gate_level_is_independent_of_growth():
    # 후보가 처음부터 base보다 6% 크면 증가율이 같아도 (2)에서 미달
    result = summarize.memory_check(1000.0, 1000.0, 1060.0, 1060.0)
    assert (result["growth_pass"], result["level_pass"]) == (True, False)


def condition(cid, p50=20.0, p95=0.0, cpu=0.0, ci=None, mismatch=()):
    return {"condition_id": cid, "representative": cid in summarize.REPRESENTATIVE, "n_valid": 40,
            "functional_mismatch": list(mismatch), "p50_improvement_pct": p50, "p95_change_pct": p95,
            "cpu_p50_increase_pct": cpu,
            "ci95": ci or {"p50_improvement_pct": [p50, p50], "p95_change_pct": [p95, p95],
                           "cpu_p50_increase_pct": [cpu, cpu]}}


def rss(growth=True, level=True):
    return [{"condition_id": "W-K-CYL", "growth_pass": growth, "level_pass": level}]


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
    decision = summarize.decide(gates(**{target: condition(target, **kwargs)}), rss(), 40)
    assert decision["gates"][key] is passed
    assert decision["gates"]["pass"] is passed


def test_latency_batches_do_not_judge_memory():
    # 2026-12-18 사용자 결정: 지연 배치의 RSS는 진단만, 메모리 관문은 메모리 배치에서 판정
    decision = summarize.decide(gates(), rss(False, False), 40)
    assert "memory" not in decision["gates"] and decision["gates"]["pass"] is True


MB = 1024  # KiB


@pytest.mark.parametrize(("cand_300", "growth", "level"), [
    (205 * MB, True, True),  # 후보 증가 5 MB = base 0 + 5 MB, 205 ≤ 200 × 1.05 = 210
    (205 * MB + 1, False, True),
    (211 * MB, False, False),
])
def test_trim_gate_boundaries(cand_300, growth, level):
    base = {50: 200 * MB, 300: 200 * MB}
    cand = {50: 200 * MB, 300: cand_300}
    result = summarize.trim_check(base, cand)
    assert (result["growth_pass"], result["level_pass"]) == (growth, level)


def test_trim_gate_level_boundary_and_base_growth():
    # base 100 → 120 MB(+20 MB): 후보 +25 MB까지 (1) 통과. (2) 후보 300번째 ≤ 120 × 1.05 = 126 MB
    base = {25: 1, 50: 100 * MB, 300: 120 * MB}
    assert summarize.trim_check(base, {50: 101 * MB, 300: 126 * MB}) == {
        "base_growth_kb": 20 * MB, "cand_growth_kb": 25 * MB, "growth_pass": True, "level_pass": True}
    assert summarize.trim_check(base, {50: 101 * MB, 300: 126 * MB + 1})["level_pass"] is False
    assert summarize.trim_check(base, {50: 101 * MB})["growth_pass"] is None


def test_functional_mismatch_and_short_pairs_fail():
    assert summarize.decide(gates(**{"C-K-FREE": condition("C-K-FREE", mismatch=[3])}), rss(), 40)[
        "gates"]["functional"] is False
    short = condition("C-K-FREE")
    short["n_valid"] = 39
    assert summarize.decide(gates(**{"C-K-FREE": short}), rss(), 40)["gates"]["pairs"] is False


def test_recheck_conditions_follow_ci_rules():
    ci = {"p50_improvement_pct": [9.9, 30.0], "p95_change_pct": [-3.0, 5.1], "cpu_p50_increase_pct": [-1.0, 1.0]}
    decision = summarize.decide(gates(**{"W-P-CYL": condition("W-P-CYL", p50=20.0, ci=ci)}), rss(), 40)
    assert decision["gates"]["pass"] is True
    assert decision["recheck"] == {"W-P-CYL": ["b: p95 change CI upper > 5%",
                                               "c: representative p50 improvement CI lower < 10%"]}
    assert decision["recheck_targets"] == ["W-K-CYL", "W-P-CYL"]
    assert summarize.decide(gates(), rss(), 40)["recheck_targets"] == []
