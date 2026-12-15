"""Benchmark 사례 재검증 (T021, specs/002-benchmark-path-execution research R3, data-model §RevalidationRecord).

``python -m motionlab_benchmark.revalidate --cases benchmark/e01_v6/cases.yaml --output-dir runs``

- 사례마다 변환 장면을 1단계 Core로 합성하고 충돌 정책 ``collision-policy/1``로 시작·목표 상태, 시작–목표 직접 구간,
  기능 사례의 추가 상태(``q_rad``·``bracket``)를 판정한다.
- 원본 기대 결과와 비교해 ``MATCH``·``MISMATCH``·``EXCLUDED``·``INCOMPLETE`` 중 하나를 붙인다. 순서는 research R3의
  상태 순서 표(EXCLUDED → INCOMPLETE → MISMATCH → MATCH)를 따른다. Core 판정 기준은 바꾸지 않는다(docs/decisions.md DEC-004).
- 재검증 결과는 기대값이 아니다. 비교의 기준은 원본 기대 결과뿐이다(헌법 III).
- 출력: ``cases.yaml`` 옆의 ``revalidation.csv``·``revalidation-report.md``, 그리고 ``<output-dir>/<RunId>/``
  (``summary.csv``에 환경·시간·CPU·메모리, 같은 실행의 ``revalidation.csv``·``revalidation-report.md`` 사본).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from motionlab_core import CollisionChecker, CoreError, load_scene
from motionlab_core.config import DEFAULT_COLLISION_POLICY_PATH, REPO_ROOT, CollisionPolicyConfig, load_collision_policy
from motionlab_core.contracts import COLLISION_POLICY_VERSION, MENAGERIE_COMMIT, IntervalCheckResult, StateCheckResult
from motionlab_core.errors import ErrorCode
from motionlab_core.model import compute_model_id
from motionlab_core.recording import ResourceMeter, environment_info, new_run_id, utc_now, write_summary
from motionlab_core.scene import compose_scene

from .convert import ConversionExcluded, _missing_required_field, _validate_converted_case

__all__ = [
    "COMPARISONS",
    "CSV_COLUMNS",
    "SCENE_SCHEMA",
    "USES",
    "RevalidationRun",
    "main",
    "revalidate",
    "revalidate_case",
]

COMPARISONS = ("MATCH", "MISMATCH", "EXCLUDED", "INCOMPLETE")
USES = ("normal_state", "expected_collision", "near", "error", "normal_replay_candidate")
SCENE_SCHEMA = "specs/001-core-foundation/contracts/scene-schema.md"  # 변환 장면 파일 형식

# contracts/benchmark-trace.md §revalidation.csv 열. source_dataset·source_sha256은 spec SC-002(원본 식별자·버전·SHA)
CSV_COLUMNS: tuple[str, ...] = (
    "case_id", "kind", "original_type", "source_dataset", "source_sha256",
    "core_model_id", "core_scene_id", "collision_policy_version", "collision_policy_sha256", "scene_schema",
    "start_verdict", "start_error_code", "goal_verdict", "goal_error_code",
    "direct_verdict", "direct_first_invalid_s", "direct_first_invalid_category", "extra_verdicts",
    "comparison", "reason_code", "reason", "difference", "uses", "run_id",
)  # fmt: skip

SUMMARY_COLUMNS: tuple[str, ...] = (
    "run_id", "status", "error_message", "started_at_utc", "ended_at_utc",
    "python_version", "platform", "mujoco_version", "numpy_version", "scipy_version", "pyyaml_version", "psutil_version",
    "git_commit", "git_dirty", "model_id", "menagerie_commit",
    "cases_file", "cases_sha256", "source_dataset", "source_manifest_sha256",
    "collision_policy_version", "collision_policy_sha256",
    "case_count", "match_count", "mismatch_count", "excluded_count", "incomplete_count",
    "wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib",
)  # fmt: skip

# 원본 형상쌍 범주 → Core PairCategory 값(contracts/collision-policy.md §판정 대상 형상쌍)
_CATEGORY = {"OBS": "obstacle", "SELF": "self", "FLOOR": "floor", "BASE": "base"}

_REASONS = {
    "ENDPOINT_INVALID_UNDER_CORE_MARGIN": "시작·목표 상태가 Core 정책(margin 포함)으로 무효다. 원본 전제는 유효한 끝점이다",
    "ENDPOINT_INPUT_REJECTED": "끝점 관절 값이 Core 입력 검증에서 거절됐다",
    "DIRECT_NOT_INVALID": "원본은 직접 구간 충돌(rejected_collision)인데 Core 구간 판정이 INVALID가 아니다",
    "CATEGORY_DIFFERS": "Core 첫 무효 표본의 형상쌍 범주가 원본 범주와 겹치지 않는다",
    "EXPECTED_INPUT_ERROR_DIFFERS": "원본은 관절 한계 밖 끝점인데 Core가 OUT_OF_RANGE로 거절하지 않았다",
    "ENDPOINT_VALID_UNDER_CORE": "원본은 충돌 끝점(invalid_endpoint)인데 Core 상태 판정이 INVALID가 아니다",
    "POLICY_THRESHOLD_DIFFERS": "원본 정책 문턱값과 Core margin이 달라 상태 판정이 다르다",
    "CORE_CHECK_INCOMPLETE": "비교에 쓰는 Core 판정이 미완료(INCOMPLETE)다",
}


# ---------------------------------------------------------------------------
# 판정 요약
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Check:
    verdict: str  # VALID · INVALID · INCOMPLETE, 입력 오류면 ""
    error_code: str  # 입력 오류 code, 없으면 ""
    result: StateCheckResult | IntervalCheckResult | None = None
    message: str = ""

    @property
    def text(self) -> str:
        return self.verdict or f"ERROR:{self.error_code}"


def _state(checker: CollisionChecker, q: Any) -> _Check:
    try:
        result = checker.check_state(q)
    except CoreError as exc:
        return _Check("", exc.code.value, None, exc.message)
    return _Check(result.verdict.value, "", result)


def _interval(checker: CollisionChecker, q0: Any, q1: Any) -> _Check:
    try:
        result = checker.check_interval(q0, q1)
    except CoreError as exc:
        return _Check("", exc.code.value, None, exc.message)
    return _Check(result.verdict.value, "", result)


def _describe_state(label: str, check: _Check) -> str:
    if check.error_code:
        return f"{label}: input rejected {check.error_code} ({check.message})"
    result = check.result
    assert isinstance(result, StateCheckResult)
    text = f"{label}: {check.verdict}"
    if result.incomplete_reason is not None:
        text += f" ({result.incomplete_reason.value})"
    md = result.min_distance
    if md is not None:
        text += f", min distance {md.distance!r} m ({md.geom1}–{md.geom2}, {md.category.value})"
    return text


def _describe_interval(check: _Check) -> str:
    if check.error_code:
        return f"direct: input rejected {check.error_code}"
    result = check.result
    assert isinstance(result, IntervalCheckResult)
    text = f"direct: {check.verdict}, samples {result.checked_count}/{result.sample_count}"
    if result.incomplete_reason is not None:
        text += f" ({result.incomplete_reason.value})"
    if result.first_invalid is not None:
        pairs = ", ".join(
            f"{v.geom1}–{v.geom2} {v.category.value} {v.distance!r} m" for v in result.first_invalid.result.violations
        )
        text += f", first invalid s = {result.first_invalid.s!r} ({pairs})"
    return text


def _first_invalid_categories(check: _Check) -> list[str]:
    result = check.result
    if not isinstance(result, IntervalCheckResult) or result.first_invalid is None:
        return []
    return sorted({v.category.value for v in result.first_invalid.result.violations})


# ---------------------------------------------------------------------------
# 비교 (research R3)
# ---------------------------------------------------------------------------


def _family(case: Mapping[str, Any]) -> str:
    if case["kind"] == "performance":
        return "performance"
    family = case["original_type"]
    case_id = case["case_id"]
    if family.startswith("EDGE-HIT"):
        return "edge_hit"
    if family == "NEAR-CONTACT":
        return "near_contact"
    if family in ("INVALID-START", "INVALID-GOAL"):
        if case_id.endswith("-bounds"):
            return "bounds"
        if case_id.endswith("-collision"):
            return "endpoint_collision"
    raise ValueError(f"{case_id}: no comparison rule for family {family!r}")


def _endpoint(case: Mapping[str, Any]) -> str:
    return "start" if case["original_type"] == "INVALID-START" else "goal"


class _Outcome:
    """비교에 쓰는 판정(``used``)과 불일치 목록에서 상태를 정한다."""

    def __init__(self) -> None:
        self.used: list[tuple[str, _Check]] = []
        self.mismatches: list[tuple[str, str]] = []  # (사유 코드, 차이)

    def use(self, label: str, check: _Check) -> None:
        self.used.append((label, check))

    def mismatch(self, code: str, difference: str) -> None:
        self.mismatches.append((code, difference))

    def decide(self) -> tuple[str, str, str]:
        incomplete = [(label, c) for label, c in self.used if c.verdict == "INCOMPLETE"]
        if incomplete:
            diff = "; ".join(
                _describe_interval(c) if label == "direct" else _describe_state(label, c) for label, c in incomplete
            )
            return "INCOMPLETE", "CORE_CHECK_INCOMPLETE", diff
        if self.mismatches:
            codes = list(dict.fromkeys(code for code, _ in self.mismatches))
            return "MISMATCH", "|".join(codes), "; ".join(diff for _, diff in self.mismatches)
        return "MATCH", "", ""


def _compare(case: Mapping[str, Any], checks: Mapping[str, Any]) -> tuple[str, str, str, list[str]]:
    family = _family(case)
    expectation = case["original_expectation"] or {}
    out = _Outcome()
    start, goal, direct, extra = checks["start"], checks["goal"], checks["direct"], checks["extra"]
    uses: list[str] = []

    if family == "performance":
        for label, check in (("start", start), ("goal", goal)):
            out.use(label, check)
            if check.error_code:
                out.mismatch("ENDPOINT_INPUT_REJECTED", _describe_state(label, check))
            elif check.verdict == "INVALID":
                out.mismatch("ENDPOINT_INVALID_UNDER_CORE_MARGIN", _describe_state(label, check) + ", expected valid")
        uses = ["normal_state"] + (["normal_replay_candidate"] if direct and direct.verdict == "VALID" else [])
    elif family == "edge_hit":
        if direct is None:
            label, check = ("start", start) if start.error_code else ("goal", goal)
            out.mismatch("ENDPOINT_INPUT_REJECTED", _describe_state(label, check))
        else:
            out.use("direct", direct)
            original = sorted(
                {_CATEGORY.get(p["category"], p["category"]) for p in expectation["collision"]["pairs"]}
            )
            if direct.verdict != "INVALID":
                out.mismatch("DIRECT_NOT_INVALID", _describe_interval(direct) + ", expected rejected_collision")
            elif not set(_first_invalid_categories(direct)) & set(original):
                out.mismatch(
                    "CATEGORY_DIFFERS",
                    f"{_describe_interval(direct)}; original categories {original}",
                )
        uses = ["expected_collision"]
    elif family == "bounds":
        label = _endpoint(case)
        check = start if label == "start" else goal
        if check.error_code != ErrorCode.OUT_OF_RANGE.value:
            out.mismatch("EXPECTED_INPUT_ERROR_DIFFERS", _describe_state(label, check) + ", expected OUT_OF_RANGE")
        uses = ["error"]
    elif family == "endpoint_collision":
        label = _endpoint(case)
        check = start if label == "start" else goal
        out.use(label, check)
        if check.error_code:
            out.mismatch("ENDPOINT_INPUT_REJECTED", _describe_state(label, check))
        elif check.verdict == "VALID":
            out.mismatch("ENDPOINT_VALID_UNDER_CORE", _describe_state(label, check) + ", expected invalid_endpoint")
        uses = ["error"]
    else:  # near_contact
        states = expectation.get("states", {})
        threshold = expectation.get("threshold_m")
        for label, check in extra:
            if label not in states:
                continue  # 원본 기대가 있는 상태만 비교한다
            out.use(label, check)
            if check.error_code:
                out.mismatch("ENDPOINT_INPUT_REJECTED", _describe_state(label, check))
            elif check.verdict.lower() != states[label]:
                out.mismatch(
                    "POLICY_THRESHOLD_DIFFERS",
                    f"{_describe_state(label, check)}; original {states[label]} (threshold {threshold!r} m)",
                )
        uses = ["near"]

    comparison, code, difference = out.decide()
    return comparison, code, difference, (uses if comparison == "MATCH" else [])


# ---------------------------------------------------------------------------
# 사례 하나
# ---------------------------------------------------------------------------


def _policy_sha(policy: CollisionPolicyConfig) -> str:
    path = Path(policy.source) if policy.source else DEFAULT_COLLISION_POLICY_PATH
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return repr(value)
    return str(value)


def revalidate_case(
    case: Mapping[str, Any],
    *,
    base_dir: str | Path,
    policy: CollisionPolicyConfig | None = None,
    dataset_id: str = "",
) -> dict[str, str]:
    """변환한 사례 하나를 재검증하고 ``revalidation.csv`` 한 행(``run_id`` 제외)을 돌려준다.

    Args:
        case: ``cases.yaml``의 사례 하나.
        base_dir: ``scene_file``의 기준 폴더(``cases.yaml``이 있는 폴더).
        policy: 충돌 정책. 없으면 ``configs/collision/default.yaml``.
        dataset_id: 원본 데이터셋 ID(기록용).
    """
    policy = load_collision_policy() if policy is None else policy
    row = dict.fromkeys(CSV_COLUMNS, "")
    del row["run_id"]
    row.update(
        case_id=case["case_id"],
        kind=case["kind"],
        original_type=case["original_type"],
        source_dataset=dataset_id,
        source_sha256=case["source"]["sha256"],
        collision_policy_version=COLLISION_POLICY_VERSION,
        collision_policy_sha256=_policy_sha(policy),
        scene_schema=SCENE_SCHEMA,
    )
    excluded = case.get("excluded")
    exclusion_stage = "read/conversion"
    if not excluded:
        try:
            _validate_converted_case(case)
            scene_file = Path(base_dir) / case["scene_file"]
            if not scene_file.is_file():
                raise _missing_required_field(f"scene_file ({case['scene_file']})")
            composed = compose_scene(load_scene(scene_file))
        except ConversionExcluded as exc:
            excluded = {"reason_code": exc.reason_code, "reason": exc.reason}
            exclusion_stage = "revalidation input check"
        except CoreError as exc:
            if exc.code is not ErrorCode.INVALID_SCENE or isinstance(exc.__cause__, OSError):
                raise
            excluded = {"reason_code": exc.code.value, "reason": str(exc)}
            exclusion_stage = "revalidation input check"
    if excluded:
        row.update(comparison="EXCLUDED", reason_code=excluded["reason_code"], reason=excluded["reason"])
        row["difference"] = f"not revalidated (excluded at {exclusion_stage})"
        return row

    checker = CollisionChecker(composed, policy=policy)
    row.update(core_model_id=str(composed.scene.model_id), core_scene_id=str(composed.scene.scene_id))

    def endpoint(q: Any) -> _Check | None:
        return None if q is None else _state(checker, q)

    start, goal = endpoint(case.get("q_start")), endpoint(case.get("q_goal"))
    direct = None
    if start is not None and goal is not None and not (start.error_code or goal.error_code):
        direct = _interval(checker, case["q_start"], case["q_goal"])
    extra = [(item["label"], _state(checker, item["q"])) for item in case.get("q_extra") or []]

    for name, check in (("start", start), ("goal", goal)):
        if check is not None:
            row[f"{name}_verdict"] = check.verdict
            row[f"{name}_error_code"] = check.error_code
    if direct is not None:
        row["direct_verdict"] = direct.verdict or f"ERROR:{direct.error_code}"
        result = direct.result
        if isinstance(result, IntervalCheckResult) and result.first_invalid is not None:
            row["direct_first_invalid_s"] = _fmt(float(result.first_invalid.s))
            row["direct_first_invalid_category"] = "|".join(_first_invalid_categories(direct))
    row["extra_verdicts"] = ";".join(f"{label}={check.text}" for label, check in extra)

    comparison, code, difference, uses = _compare(
        case, {"start": start, "goal": goal, "direct": direct, "extra": extra}
    )
    row.update(
        comparison=comparison,
        reason_code=code,
        reason=" / ".join(_REASONS[c] for c in code.split("|")) if code else "",
        difference=difference,
        uses=";".join(uses),
    )
    return row


# ---------------------------------------------------------------------------
# 데이터셋 전체와 기록
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RevalidationRun:
    run_id: str
    run_dir: Path
    rows: list[dict[str, str]]
    csv_path: Path
    report_path: Path


def _write_csv(path: Path, rows: Sequence[Mapping[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _integrity_now(doc: Mapping[str, Any], repo_root: Path) -> list[tuple[str, str, str]]:
    """원본 파일을 지금 다시 잰 결과: (경로, 변환 때 SHA-256, 지금 SHA-256 또는 사유)."""
    result = []
    for f in doc["source_integrity"]["files"]:
        path = repo_root / f["path"]
        now = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "(원본 없음, 확인 못 함)"
        result.append((f["path"], f["sha256_before"], now))
    return result


def _report(
    doc: Mapping[str, Any], rows: Sequence[Mapping[str, str]], run_id: str, started: str, repo_root: Path
) -> str:
    counts = Counter(r["comparison"] for r in rows)
    lines = [
        "# Benchmark 재검증 보고 (E01 v6 → MotionLab Core)",
        "",
        "`python -m motionlab_benchmark.revalidate`가 만든 파일이다. 직접 고치지 않는다. 형식과 규칙은",
        "`specs/002-benchmark-path-execution/contracts/benchmark-trace.md`, research R1–R3를 따른다.",
        "재검증 결과는 기대값이 아니다. 비교 기준은 원본 기대 결과뿐이고, Core 판정 기준은 바꾸지 않았다(docs/decisions.md DEC-004).",
        "",
        "## 실행",
        "",
        f"- RunId: `{run_id}` (시작 {started})",
        f"- 원본: `{doc['source']['dataset_id']}`, manifest SHA-256 `{doc['source']['manifest_sha256']}`",
        f"- 변환 규칙: `{doc['conversion_rule']}`, 투영 규칙: `{doc['source']['projection_rule']}`",
        f"- Core 모델: `{compute_model_id()}`, 충돌 정책: `{COLLISION_POLICY_VERSION}`",
        "",
        "## 요약",
        "",
        "| 비교 상태 | 사례 수 |",
        "| --- | --- |",
        *(f"| `{c}` | {counts.get(c, 0)} |" for c in COMPARISONS),
        f"| 합계 | {len(rows)} |",
        "",
        "## 원본 파일 SHA-256 전후 비교 (spec SC-003)",
        "",
    ]
    integrity = doc["source_integrity"]
    lines.append(
        "변환 실행 전후: " + ("변화 없음" if integrity["unchanged"] else "**변화 있음**")
        + f" (파일 {len(integrity['files'])}개)"
    )  # fmt: skip
    now = _integrity_now(doc, repo_root)
    available = [x for x in now if not x[2].startswith("(")]
    if available:
        same = all(before == current for _, before, current in available)
        lines.append(
            f"재검증 시점 재확인: {'변화 없음' if same else '**변화 있음**'} (확인한 파일 {len(available)}/{len(now)}개)"
        )
    else:
        lines.append("재검증 시점 재확인: 원본 저장소가 없어 확인하지 못함")
    lines += ["", "| 파일 | SHA-256 (변환 전) | 변환 후 |", "| --- | --- | --- |"]
    for f in integrity["files"]:
        mark = "같음" if f["sha256_before"] == f["sha256_after"] else f"`{f['sha256_after']}`"
        lines.append(f"| `{f['path']}` | `{f['sha256_before']}` | {mark} |")

    for status, title in (("MISMATCH", "불일치"), ("EXCLUDED", "제외"), ("INCOMPLETE", "검증 미완료")):
        selected = [r for r in rows if r["comparison"] == status]
        lines += ["", f"## {title} (`{status}`, {len(selected)}개)", ""]
        if not selected:
            lines.append("없음")
            continue
        lines += ["| 사례 | 사유 코드 | 사유 | 차이 |", "| --- | --- | --- | --- |"]
        for r in selected:
            diff = r["difference"].replace("|", "\\|")
            lines.append(f"| `{r['case_id']}` | `{r['reason_code']}` | {r['reason']} | {diff} |")

    lines += ["", "## 용도 분류 (`MATCH`)", "", "| 사례 | 종류 | 용도 |", "| --- | --- | --- |"]
    for r in rows:
        if r["comparison"] == "MATCH":
            lines.append(f"| `{r['case_id']}` | {r['original_type']} | {r['uses'].replace(';', ', ')} |")
    return "\n".join(lines) + "\n"


def revalidate(
    cases_path: str | Path,
    output_dir: str | Path,
    *,
    policy: CollisionPolicyConfig | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> RevalidationRun:
    """``cases.yaml``의 모든 사례를 재검증하고 기록을 쓴다."""
    meter = ResourceMeter()
    started = utc_now()
    env = environment_info()  # 기록 대상 git 상태는 출력 파일을 쓰기 전에 잰다
    cases_path = Path(cases_path)
    policy = load_collision_policy() if policy is None else policy
    doc = yaml.safe_load(cases_path.read_text(encoding="utf-8"))
    base_dir = cases_path.parent
    dataset_id = doc["source"]["dataset_id"]
    run_id = new_run_id()
    rows = []
    for case in doc["cases"]:
        row = revalidate_case(case, base_dir=base_dir, policy=policy, dataset_id=dataset_id)
        row["run_id"] = run_id
        rows.append(row)
        meter.sample()

    csv_path = base_dir / "revalidation.csv"
    report_path = base_dir / "revalidation-report.md"
    _write_csv(csv_path, rows)
    report_path.write_text(_report(doc, rows, run_id, started, Path(repo_root)), encoding="utf-8")

    run_dir = Path(output_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    shutil.copy2(csv_path, run_dir / "revalidation.csv")
    shutil.copy2(report_path, run_dir / "revalidation-report.md")
    counts = Counter(r["comparison"] for r in rows)
    summary = {
        "run_id": run_id,
        "status": "completed",
        "started_at_utc": started,
        **env,
        "model_id": str(compute_model_id()),
        "menagerie_commit": MENAGERIE_COMMIT,
        "cases_file": str(cases_path),
        "cases_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "source_dataset": dataset_id,
        "source_manifest_sha256": doc["source"]["manifest_sha256"],
        "collision_policy_version": COLLISION_POLICY_VERSION,
        "collision_policy_sha256": _policy_sha(policy),
        "case_count": len(rows),
        **{f"{c.lower()}_count": counts.get(c, 0) for c in COMPARISONS},
        **meter.finish(),
        "ended_at_utc": utc_now(),
    }
    write_summary(run_dir / "summary.csv", summary, SUMMARY_COLUMNS)
    return RevalidationRun(run_id=run_id, run_dir=run_dir, rows=rows, csv_path=csv_path, report_path=report_path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m motionlab_benchmark.revalidate", description="Benchmark 사례 재검증")
    parser.add_argument("--cases", required=True, help="cases.yaml 경로")
    parser.add_argument("--output-dir", required=True, help="실행 기록 폴더(<RunId>/를 만든다)")
    args = parser.parse_args(argv)
    try:
        run = revalidate(args.cases, args.output_dir)
    except (OSError, yaml.YAMLError, CoreError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    counts = Counter(r["comparison"] for r in run.rows)
    print(
        f"run {run.run_id}: " + ", ".join(f"{c} {counts.get(c, 0)}" for c in COMPARISONS)
        + f"; wrote {run.csv_path}, {run.report_path}, {run.run_dir}"
    )  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
