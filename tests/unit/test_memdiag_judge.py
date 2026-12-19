"""메모리 재판정 식 시험(spec FR-022, 2026-12-19 사용자 결정). 기대값은 규칙 식을 손으로 계산한 값이다."""

import importlib.util
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parents[1] / "perf"
sys.path.insert(0, str(_DIR))
_SPEC = importlib.util.spec_from_file_location("perf_memdiag", _DIR / "memdiag.py")
memdiag = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(memdiag)

MB = 1024


def w(start, end):
    return {0: start, 50: start, 300: end}


def test_median_of_three_workers():
    base = [w(100 * MB, 100 * MB), w(100 * MB, 101 * MB), w(100 * MB, 130 * MB)]
    cand = [w(100 * MB, 104 * MB), w(100 * MB, 105 * MB), w(100 * MB, 200 * MB)]
    c = memdiag.judge_condition(base, cand)
    assert c["base_growth_kb"] == 1 * MB and c["cand_growth_kb"] == 5 * MB
    assert c["base_level_kb"] == 101 * MB and c["cand_level_kb"] == 105 * MB
    assert c["growth_pass"] is True  # 5 <= 1 + 5
    assert c["level_pass"] is True  # 105 <= 106.05


def test_growth_boundary():
    base = [w(100 * MB, 100 * MB)] * 3
    assert memdiag.judge_condition(base, [w(95 * MB, 100 * MB)] * 3)["growth_pass"] is True
    assert memdiag.judge_condition(base, [w(95 * MB, 100 * MB + 1)] * 3)["growth_pass"] is False


def test_level_boundary():
    base = [w(100 * MB, 100 * MB)] * 3
    assert memdiag.judge_condition(base, [w(105 * MB, 105 * MB)] * 3)["level_pass"] is True
    assert memdiag.judge_condition(base, [w(105 * MB, 105 * MB + 1)] * 3)["level_pass"] is False


def test_incomplete_records():
    base = [w(1, 1)] * 3
    assert memdiag.judge_condition(base, [w(1, 1)] * 2)["growth_pass"] is None
    assert memdiag.judge_condition(base, [{0: 1, 50: 1}] * 3)["level_pass"] is None
