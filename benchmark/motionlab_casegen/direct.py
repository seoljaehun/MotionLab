"""직접 연결 판정과 유형 의도 비교 (research R4, spec FR-007).

- 직접 연결 ``q(t) = q_start + t·(q_goal − q_start)``를 공식 정책의 Core 구간 검사로 판정한다:
  ``VALID`` · ``BLOCKED``(Core ``INVALID``) · ``INCOMPLETE`` · ``ERROR``(예외).
- Core 구간 검사는 첫 위반에서 멈추므로, 위반 범주 집합은 같은 구간의 조밀 표본(``dense``, h = 정책 간격/2) 전체와 Core 첫 위반의
  범주를 합쳐 구한다. 범주 집합이 의도 범주 하나뿐일 때만 의도한 위반이다.
- 처리(FR-007): 유효·의도 충족 → ``use_direct``, 유효·의도 우회 → ``redesign``, 의도한 위반 → ``search``,
  다른 위반·섞인 위반·미완료·오류 → ``report``(탐색하지 않음).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from motionlab_core.contracts import Verdict

from .context import CaseContext, ClearanceIncomplete
from .dense import half_step, segment_samples

__all__ = ["DirectReport", "compare_intent", "run_direct"]


@dataclass
class DirectReport:
    verdict: str
    expected: str
    intended: str | None
    intent: str = "NOT_EVALUATED"
    intent_reason: str = ""
    action: str = "report"
    sample_count: int = 0
    checked_count: int = 0
    first_invalid: dict[str, Any] | None = None
    incomplete_reason: str | None = None
    error: str | None = None
    categories: tuple[str, ...] = ()
    category_first_t: dict[str, float] = field(default_factory=dict)
    dense_h: float | None = None
    dense_sample_count: int = 0
    dense_incomplete: int = 0
    min_distance: dict[str, Any] | None = None

    def record(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "expected": self.expected,
            "intended_violation": self.intended,
            "intent": self.intent,
            "intent_reason": self.intent_reason,
            "action": self.action,
            "core_samples": {"planned": self.sample_count, "checked": self.checked_count},
            "first_invalid": self.first_invalid,
            "incomplete_reason": self.incomplete_reason,
            "error": self.error,
            "categories": list(self.categories),
            "category_first_t": dict(self.category_first_t),
            "dense": {"h_rad": self.dense_h, "sample_count": self.dense_sample_count,
                      "incomplete": self.dense_incomplete},
            "min_distance": self.min_distance,
        }


def compare_intent(
    verdict: str, expected: str, intended: str | None, categories: Sequence[str]
) -> tuple[str, str, str]:
    """``(intent, 이유, 처리)``. intent는 ``MATCH`` · ``INTENT_MISMATCH`` · ``NOT_EVALUATED``."""
    cats = set(categories)
    if verdict not in ("VALID", "BLOCKED"):
        return "NOT_EVALUATED", f"direct connection is {verdict}; not searched", "report"
    if verdict == "VALID":
        if expected == "VALID":
            return "MATCH", "valid direct connection as intended", "use_direct"
        return "INTENT_MISMATCH", "direct connection is VALID but the case intends a detour", "redesign"
    if expected == "VALID":
        return "INTENT_MISMATCH", f"direct connection is BLOCKED ({sorted(cats)}) but VALID was expected", "report"
    if intended is None or intended not in cats:
        return "INTENT_MISMATCH", f"intended category {intended!r} is not among violations {sorted(cats)}", "report"
    if cats != {intended}:
        return "INTENT_MISMATCH", f"other categories mixed in with {intended!r}: {sorted(cats)}", "report"
    return "MATCH", f"blocked only by {intended!r} as intended", "search"


def run_direct(ctx: CaseContext, start_q: Any, goal_q: Any, *, expected: str, intended: str | None) -> DirectReport:
    report = DirectReport(verdict="ERROR", expected=expected, intended=intended)
    start = np.asarray(start_q, dtype=np.float64)
    goal = np.asarray(goal_q, dtype=np.float64)
    try:
        core = ctx.check_interval(start, goal)
    except Exception as exc:  # noqa: BLE001 - 오류는 판정이 아니다
        report.error = f"{type(exc).__name__}: {exc}"
        report.intent, report.intent_reason, report.action = compare_intent("ERROR", expected, intended, ())
        return report
    report.sample_count, report.checked_count = core.sample_count, core.checked_count
    if core.verdict is Verdict.INCOMPLETE:
        report.verdict = "INCOMPLETE"
        report.incomplete_reason = None if core.incomplete_reason is None else core.incomplete_reason.value
    elif core.verdict is Verdict.INVALID:
        report.verdict = "BLOCKED"
        first = core.first_invalid
        state = first.result
        # 첫 위반 형상쌍 중 거리가 가장 작은 쌍의 범주를 대표로 적고 모든 쌍을 함께 남긴다
        worst = min(state.violations, key=lambda v: v.distance)
        report.first_invalid = {
            "t": first.s,
            "index": first.index,
            "joint_positions": [float(v) for v in state.joint_positions],
            "category": worst.category.value,
            "pairs": [[v.geom1, v.geom2, v.category.value, v.distance] for v in state.violations],
        }
    else:
        report.verdict = "VALID"

    categories = set()
    if report.first_invalid is not None:
        categories.update(p[2] for p in report.first_invalid["pairs"])
        for p in report.first_invalid["pairs"]:
            report.category_first_t.setdefault(p[2], report.first_invalid["t"])
    _scan_dense(ctx, start, goal, report, categories)
    report.categories = tuple(sorted(categories))

    verdict_for_intent = report.verdict
    if report.verdict == "BLOCKED" and report.dense_incomplete:
        verdict_for_intent = "INCOMPLETE"  # 범주 집합이 불완전하면 의도를 판정하지 않는다
    report.intent, report.intent_reason, report.action = compare_intent(
        verdict_for_intent, expected, intended, report.categories)
    return report


def _scan_dense(ctx: CaseContext, start: np.ndarray, goal: np.ndarray, report: DirectReport, categories: set[str]) -> None:
    h = half_step(ctx.policy)
    samples = segment_samples(start, goal, h)
    n = len(samples) - 1
    report.dense_h, report.dense_sample_count = h, len(samples)
    best = best_all = None
    for k, q in enumerate(samples):
        t = k / n
        try:
            state = ctx.check_state(q)
            clearance = ctx.clearance(q)
        except (ClearanceIncomplete, Exception):  # noqa: BLE001
            report.dense_incomplete += 1
            continue
        if state.verdict is Verdict.INCOMPLETE:
            report.dense_incomplete += 1
        for v in state.violations:
            categories.add(v.category.value)
            first = report.category_first_t.get(v.category.value)
            if first is None or t < first:
                report.category_first_t[v.category.value] = t
        if best is None or clearance.criterion.distance < best.distance:
            best = clearance.criterion
        if best_all is None or clearance.overall.distance < best_all.distance:
            best_all = clearance.overall
    if best is not None and best_all is not None:
        report.min_distance = {
            "criterion_m": best.distance, "criterion_pair": [best.geom1, best.geom2],
            "all_pairs_m": best_all.distance, "all_pairs_pair": [best_all.geom1, best_all.geom2],
        }
