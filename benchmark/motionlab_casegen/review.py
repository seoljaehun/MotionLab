"""검토 목록 등록·사용자 결정 기록·유형 검토 보고 (contracts/casegen-cli.md, data-model §상태 전이·§사용자 결정별 처리·§승격).

명령의 "사례 폴더"는 자산 위치(기본 ``benchmark/``)의 ``cases/<type_id>/<case_id>/``다. 자산 위치는 그 폴더의 세 단계 위이고, 목록
파일은 자산 위치의 ``catalog.yaml``(공식)·``review.yaml``(검토)이다.

- ``promote-review``: ``validation.yaml``의 ``auto_result: PASS``이고 물리 결과가 ``PASS``·``FAIL``로 확정된 사례를 ``review.yaml``에
  ``approval_status: pending``으로 올린다. 표시 정보는 검증 기록이 가리키는 후보 파일에서 읽고, 그 해시가 검증 때와 같아야 한다.
- ``record-approval``: 결정 원문·일시를 ``approval.yaml``에 쓴다. 승인이면 승격 확인(바뀌는 필드만 바뀌고 경로 값·자산 바이트가
  그대로, 카탈로그 전체 검증 통과)을 거쳐 ``review.yaml``에서 ``catalog.yaml``로 옮긴다. 하나라도 실패하면 모든 파일을 되돌린다.
  수정·교체·제외는 검토 목록에서 빼고 결정만 기록한다. 이전 결정 기록은 ``approval-<기록 시각>-<결정>.yaml``로 남긴다.
- ``type-report``: ``<자산 위치>/validation/<type_id>-review.md``(data-model §TypeReview, spec FR-033).

목록 파일을 다시 쓸 때 머리 주석은 그대로 두고, 실수는 ``repr`` 표기다.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from motionlab_core.benchmark_catalog import file_sha256, load_benchmark_catalog, load_benchmark_types
from motionlab_core.config import DEFAULT_COLLISION_POLICY_PATH, DEFAULT_TOLERANCES_PATH, REPO_ROOT

from . import metrics
from .candidate import CandidateError, load_candidate
from .commands import APPROVED_DECISIONS, EXIT_FAIL, EXIT_OK, InputError, _run, _say
from .records import run_info, write_yaml

__all__ = ["DECISIONS", "PromotionError", "cmd_promote_review", "cmd_record_approval", "cmd_type_report",
           "with_approval"]

DECISIONS = (*APPROVED_DECISIONS, "revise", "exclude", "replace")
APPROVED_BY = "프로젝트 사용자"
DEFAULT_SCOPE = "공식 Benchmark"
CATALOG_HEADER = ("MotionLab 공식 Benchmark 카탈로그. 사용자가 승인한 사례만 둔다.\n"
                  "형식: specs/005-benchmark-case-generation/contracts/catalog-format.md, 필드: data-model.md §BenchmarkCase.")
REVIEW_HEADER = ("검토 목록: 자동 검증을 통과하고 사용자 결정을 기다리는 후보(approval_status: pending).\n"
                 "형식: specs/005-benchmark-case-generation/contracts/catalog-format.md.")
CATALOG_FORMAT = "motionlab-benchmark-catalog/1"
# 승격 때 그대로여야 하는 참조 경로 필드(data-model §승격)
KEPT_REFERENCE_FIELDS = ("path_id", "scene", "scene_id", "purpose", "waypoints", "times")


class PromotionError(Exception):
    """조건 불충족·승격 확인 실패(종료 코드 1)."""


# ---------------------------------------------------------------------------
# 사례 폴더와 목록 파일
# ---------------------------------------------------------------------------


class CaseFolder:
    def __init__(self, folder: str | Path) -> None:
        self.dir = Path(folder).resolve()
        if not self.dir.is_dir():
            raise InputError(f"{self.dir} is not a case folder")
        self.case_id = self.dir.name
        self.type_id = self.dir.parent.name
        self.assets = self.dir.parents[2]
        if self.dir.parents[1].name != "cases":
            raise InputError(f"{self.dir} is not <assets>/cases/<type_id>/<case_id>/")
        self.catalog = self.assets / "catalog.yaml"
        self.review = self.assets / "review.yaml"
        self.validation = self.dir / "validation.yaml"
        self.reference = self.dir / "reference.yaml"
        self.direct = self.dir / "direct.yaml"
        self.approval = self.dir / "approval.yaml"
        self.scene = self.assets / "scenes" / f"{self.type_id}-{self.case_id}.yaml"

    @property
    def key(self) -> str:
        return f"{self.type_id}/{self.case_id}"

    def rel(self, path: Path) -> str:
        """목록 파일 기준 상대 경로(contracts/catalog-format.md §파일 규칙)."""
        return path.relative_to(self.assets).as_posix()

    def read_validation(self) -> dict[str, Any]:
        if not self.validation.exists():
            raise InputError(f"{self.validation} not found; run `validate` first")
        return yaml.safe_load(self.validation.read_text(encoding="utf-8"))


def _read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _header(path: Path, default: str) -> str:
    if not path.exists():
        return default
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        lines.append(line[1:].lstrip(" ") if line.startswith("# ") else line[1:])
    return "\n".join(lines) or default


def read_list(path: Path, *, catalog: bool) -> dict[str, Any]:
    if not path.exists():
        data: dict[str, Any] = {"format": CATALOG_FORMAT}
        if catalog:
            raise InputError(f"{path} not found; the assets folder needs its catalog")
        data["cases"] = []
        return data
    data = _read_yaml(path) or {}
    if data.get("format") != CATALOG_FORMAT:
        raise InputError(f"{path}: expected format {CATALOG_FORMAT!r}")
    data["cases"] = list(data.get("cases") or [])
    return data


def write_list(path: Path, data: Mapping[str, Any], *, catalog: bool) -> None:
    write_yaml(path, dict(data), header=_header(path, CATALOG_HEADER if catalog else REVIEW_HEADER))


def _index(data: Mapping[str, Any], type_id: str, case_id: str) -> int | None:
    for i, e in enumerate(data["cases"]):
        if isinstance(e, Mapping) and e.get("type_id") == type_id and e.get("case_id") == case_id:
            return i
    return None


class _Snapshot:
    """파일 바이트를 기억했다가 되돌린다. 없던 파일은 지운다."""

    def __init__(self, files: Sequence[Path]) -> None:
        self.saved = {f: (f.read_bytes() if f.exists() else None) for f in files}

    def restore(self) -> None:
        for f, data in self.saved.items():
            if data is None:
                f.unlink(missing_ok=True)
            else:
                f.write_bytes(data)


def _now_minutes() -> str:
    return dt.datetime.now().replace(second=0, microsecond=0).isoformat(timespec="minutes")


def _catalog_errors(fc: CaseFolder) -> list[str]:
    catalog = load_benchmark_catalog(fc.catalog, fc.review if fc.review.exists() else None)
    return [f"{e.key}: [{e.error.code.value}] {e.error.field or ''} {e.error.message}".strip() for e in catalog.errors]


# ---------------------------------------------------------------------------
# promote-review
# ---------------------------------------------------------------------------


def cmd_promote_review(folder: str | Path, argv: Sequence[str] | None = None) -> int:
    def body() -> int:
        fc = CaseFolder(folder)
        try:
            entry = review_entry(fc)
        except PromotionError as exc:
            _say(promote_review="REJECTED", case=fc.key, reason=exc)
            return EXIT_FAIL
        catalog = read_list(fc.catalog, catalog=True)
        review = read_list(fc.review, catalog=False)
        for name, data in (("catalog.yaml", catalog), ("review.yaml", review)):
            if _index(data, fc.type_id, fc.case_id) is not None:
                _say(promote_review="REJECTED", case=fc.key, reason=f"already listed in {name}")
                return EXIT_FAIL
        snap = _Snapshot([fc.review])
        review["cases"].append(entry)
        write_list(fc.review, review, catalog=False)
        errors = _catalog_errors(fc)
        if errors:
            snap.restore()
            _say(promote_review="REJECTED", case=fc.key, reason="catalog check failed: " + "; ".join(errors))
            return EXIT_FAIL
        validation = fc.read_validation()
        physics = validation["physics"]["acceptance"]
        _say(promote_review="LISTED", case=fc.key, physics=physics,
             note="physics FAIL: rewrite the case or request an exception approval" if physics == "FAIL" else "-",
             review=fc.review)
        return EXIT_OK

    return _run(argv, body)


def review_entry(fc: CaseFolder) -> dict[str, Any]:
    """검토 목록 항목(data-model §BenchmarkCase). 조건이 맞지 않으면 ``PromotionError``."""
    v = fc.read_validation()
    auto = v["auto_result"]["result"]
    if auto != "PASS":
        raise PromotionError(f"auto_result is {auto} ({', '.join(v['auto_result']['failed_checks'])})")
    physics = v["physics"].get("acceptance")
    if physics not in ("PASS", "FAIL"):
        raise PromotionError(f"physics result must be settled as PASS or FAIL before review, got {physics}")
    ident = v["identity"]
    if (ident["type_id"], ident["case_id"]) != (fc.type_id, fc.case_id):
        raise PromotionError(f"validation record is for {ident['type_id']}/{ident['case_id']}")
    for name, file, key in (("scene", fc.scene, "scene_sha256"), ("direct path", fc.direct, "direct_sha256"),
                            ("reference path", fc.reference, "reference_sha256")):
        if not file.exists():
            raise PromotionError(f"{name} file {file} is missing")
        if file_sha256(file) != ident[key]:
            raise PromotionError(f"{name} file changed after validation; run `validate` again")
    for key, path in (("collision_policy_sha256", DEFAULT_COLLISION_POLICY_PATH),
                      ("tolerances_sha256", DEFAULT_TOLERANCES_PATH)):
        if ident[key] != file_sha256(path):
            raise PromotionError(f"{key} differs from the current settings; run `validate` again")
    if not ident.get("candidate"):
        raise PromotionError("validation record does not name its candidate file; run `validate` again")
    cand_path = Path(ident["candidate"])
    cand_path = cand_path if cand_path.is_absolute() else REPO_ROOT / cand_path
    try:
        cand = load_candidate(cand_path)
    except CandidateError as exc:
        raise PromotionError(f"candidate file {cand_path}: {exc}") from None
    if cand.sha256 != ident["candidate_sha256"]:
        raise PromotionError("candidate file changed after validation; run `direct`/`plan`/`validate` again")
    ends = v["endpoints"]
    return {
        "type_id": fc.type_id,
        "case_id": fc.case_id,
        "display_name": cand.display_name,
        "description": cand.description,
        "motion_intent": cand.motion_intent,
        "representative": cand.representative,
        "scene": {"ref": fc.rel(fc.scene), "scene_id": ident["scene_id"], "sha256": file_sha256(fc.scene)},
        "start_q": [float(x) for x in ends["start_q"]],
        "goal_tcp_pose": {"position": [float(x) for x in ends["goal_tcp_pose"]["position"]],
                          "quaternion": [float(x) for x in ends["goal_tcp_pose"]["quaternion"]]},
        "constraints": {},
        "reference_goal_q": [float(x) for x in ends["reference_goal_q"]],
        "expected_direct": ends["expected_direct"],
        "direct": {"ref": fc.rel(fc.direct), "sha256": file_sha256(fc.direct)},
        "reference": {"ref": fc.rel(fc.reference), "sha256": file_sha256(fc.reference)},
        "validation": {"ref": fc.rel(fc.validation), "sha256": file_sha256(fc.validation)},
        "approval_status": "pending",
        "appearance": dict(cand.appearance),
        "identity": {"model_id": ident["model_id"], "collision_policy_sha256": ident["collision_policy_sha256"],
                     "tolerances_sha256": ident["tolerances_sha256"]},
    }


# ---------------------------------------------------------------------------
# record-approval
# ---------------------------------------------------------------------------


def with_approval(reference: dict[str, Any], approval: dict[str, Any]) -> dict[str, Any]:
    """참조 경로 내용에 ``provenance.approval``을 채운다(승격에서 바뀌는 유일한 경로 필드)."""
    out = dict(reference)
    out["provenance"] = {**reference["provenance"], "approval": approval}
    return out


def _decided_on(text: str) -> str:
    try:
        value = dt.datetime.fromisoformat(text)
    except ValueError:
        raise InputError(f"--decided-on must be YYYY-MM-DDTHH:MM, got {text!r}") from None
    return value.isoformat(timespec="minutes")


def cmd_record_approval(
    folder: str | Path,
    decision: str,
    quote: str,
    decided_on: str,
    argv: Sequence[str] | None = None,
    *,
    scope: str = DEFAULT_SCOPE,
    exception: str | None = None,
    reference_change: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]] | None = None,
) -> int:
    """``reference_change``는 시험용이다(승격 중 경로 값이 바뀌는 경우). 기본은 ``with_approval``."""

    def body() -> int:
        fc = CaseFolder(folder)
        if decision not in DECISIONS:
            raise InputError(f"decision must be one of {DECISIONS}, got {decision!r}")
        if not quote.strip():
            raise InputError("--quote needs the user's decision in their own words")
        when = _decided_on(decided_on)
        review = read_list(fc.review, catalog=False)
        index = _index(review, fc.type_id, fc.case_id)
        catalog = None
        if index is None and decision not in APPROVED_DECISIONS:  # 승인된 사례를 나중에 수정·교체·제외(data-model §상태 전이)
            catalog = read_list(fc.catalog, catalog=True)
            index = _index(catalog, fc.type_id, fc.case_id)
        if index is None:
            raise InputError(f"{fc.key} is not in {fc.review}; approval needs a review candidate, and other decisions "
                             "need a review candidate or an approved case")
        validation = fc.read_validation()
        doc: dict[str, Any] = {
            "decision": decision, "decided_on": when, "recorded_on": _now_minutes(), "quote": quote,
            "scope": scope, "validation_sha256": file_sha256(fc.validation),
        }
        if exception:
            doc["exception"] = exception
        try:
            if decision in APPROVED_DECISIONS:
                _promote(fc, review, index, validation, doc, reference_change or with_approval)
            else:
                _withdraw(fc, review if catalog is None else catalog, index, doc, official=catalog is not None)
        except PromotionError as exc:
            _say(record_approval="REJECTED", case=fc.key, decision=decision, reason=exc)
            return EXIT_FAIL
        _say(record_approval="RECORDED", case=fc.key, decision=decision, approval=fc.approval,
             listed_in="catalog.yaml" if decision in APPROVED_DECISIONS else "-")
        return EXIT_OK

    return _run(argv, body)


def _archive_previous(fc: CaseFolder) -> Path | None:
    """이전 결정 기록을 이름을 바꿔 남긴다(승인된 사례를 되돌리면 그 승인 기록도)."""
    if not fc.approval.exists():
        return None
    old = _read_yaml(fc.approval) or {}
    stamp = str(old.get("recorded_on", "unknown")).replace(":", "").replace("-", "")
    target = fc.dir / f"approval-{stamp}-{old.get('decision', 'unknown')}.yaml"
    n = 2
    while target.exists():
        target = fc.dir / f"approval-{stamp}-{old.get('decision', 'unknown')}-{n}.yaml"
        n += 1
    fc.approval.rename(target)
    return target


def _write_approval(fc: CaseFolder, doc: Mapping[str, Any]) -> None:
    write_yaml(fc.approval, dict(doc),
               header="사용자 결정 기록. 형식: specs/005-benchmark-case-generation/data-model.md §CaseApproval")


def _withdraw(fc: CaseFolder, listing: dict[str, Any], index: int, doc: Mapping[str, Any], *, official: bool) -> None:
    """수정·교체·제외: 올라 있는 목록(검토 또는 ``official``이면 공식)에서 빼고 결정만 기록(data-model §사용자 결정별 처리)."""
    target = fc.catalog if official else fc.review
    snap = _Snapshot([target, fc.approval])
    archived = _archive_previous(fc)
    try:
        _write_approval(fc, doc)
        listing["cases"].pop(index)
        write_list(target, listing, catalog=official)
        errors = _catalog_errors(fc)
        if errors:
            raise PromotionError("catalog check failed: " + "; ".join(errors))
    except Exception:
        snap.restore()
        if archived is not None:
            archived.rename(fc.approval)
        raise


def _promote(fc: CaseFolder, review: dict[str, Any], index: int, validation: Mapping[str, Any],
             doc: dict[str, Any], change: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]) -> None:
    """승인: 승격 확인 뒤 검토 목록 → 공식 카탈로그(data-model §승격). 실패하면 모든 파일을 되돌린다."""
    physics = validation["physics"]["acceptance"]
    if doc["decision"] == "approved" and physics != "PASS":
        raise PromotionError(f"physics result is {physics}; only approved_kinematic_only with --exception "
                             "accepts a physics FAIL")
    if doc["decision"] == "approved_kinematic_only":
        if physics != "FAIL":
            raise PromotionError(f"approved_kinematic_only is for a physics FAIL case; physics is {physics}")
        if not doc.get("exception"):
            raise PromotionError("approved_kinematic_only needs --exception (reason and limits)")
    if validation["auto_result"]["result"] != "PASS":
        raise PromotionError("auto_result is not PASS")

    catalog = read_list(fc.catalog, catalog=True)
    if _index(catalog, fc.type_id, fc.case_id) is not None:
        raise PromotionError(f"{fc.key} is already in {fc.catalog}")
    entry = dict(review["cases"][index])
    entry_hashes = {k: entry[k]["sha256"] for k in ("scene", "direct", "reference", "validation")}
    files = {"scene": fc.scene, "direct": fc.direct, "reference": fc.reference, "validation": fc.validation}
    for key, file in files.items():
        if file_sha256(file) != entry_hashes[key]:
            raise PromotionError(f"{key} file changed since it was listed for review")

    before_ref = _read_yaml(fc.reference)
    before_bytes = {k: files[k].read_bytes() for k in ("scene", "direct", "validation")}
    snap = _Snapshot([fc.reference, fc.catalog, fc.review, fc.approval])
    archived = _archive_previous(fc)
    try:
        _write_approval(fc, doc)
        approval_prov = {"approved_by": APPROVED_BY, "approved_on": doc["decided_on"][:10], "scope": doc["scope"],
                         "revalidation_ref": "validation.yaml",
                         "min_distance_m": float(validation["clearance"]["min_distance_m"])}
        write_yaml(fc.reference, change(before_ref, approval_prov))

        # 승격 확인
        problems = []
        after_ref = _read_yaml(fc.reference)
        for key in KEPT_REFERENCE_FIELDS:
            if after_ref.get(key) != before_ref.get(key):
                problems.append(f"reference.yaml {key} changed during promotion")
        prov_before = {k: v for k, v in before_ref["provenance"].items() if k != "approval"}
        prov_after = {k: v for k, v in after_ref["provenance"].items() if k != "approval"}
        if prov_before != prov_after:
            problems.append("reference.yaml provenance changed beyond provenance.approval")
        for key, data in before_bytes.items():
            if files[key].read_bytes() != data:
                problems.append(f"{key} file changed during promotion")
        if _read_yaml(fc.approval)["validation_sha256"] != file_sha256(fc.validation):
            problems.append("approval.yaml validation_sha256 differs from validation.yaml")
        if problems:
            raise PromotionError("; ".join(problems))

        entry.update(approval_status=doc["decision"],
                     reference={"ref": entry["reference"]["ref"], "sha256": file_sha256(fc.reference)},
                     approval={"ref": fc.rel(fc.approval), "sha256": file_sha256(fc.approval)})
        ordered = {k: entry[k] for k in entry if k != "approval"}
        keys = list(ordered)
        at = keys.index("validation") + 1
        entry = {**{k: ordered[k] for k in keys[:at]}, "approval": entry["approval"],
                 **{k: ordered[k] for k in keys[at:]}}
        review["cases"].pop(index)
        catalog["cases"].append(entry)
        write_list(fc.review, review, catalog=False)
        write_list(fc.catalog, catalog, catalog=True)
        errors = _catalog_errors(fc)
        if errors:
            raise PromotionError("catalog check failed: " + "; ".join(errors))
    except Exception:
        snap.restore()
        if archived is not None:
            archived.rename(fc.approval)
        raise


# ---------------------------------------------------------------------------
# type-report
# ---------------------------------------------------------------------------


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "예" if value else "아니오"
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        return f"{value:.{digits}f}"
    return str(value)


def _rot_deg(q1: Sequence[float], q2: Sequence[float]) -> float:
    return metrics.orientation_change_deg(np.asarray(q1, dtype=float), np.asarray(q2, dtype=float))


def cmd_type_report(type_id: str, argv: Sequence[str] | None = None, *, assets_root: str | Path,
                    output: str | Path | None = None, service_config: str = "configs/service/review.yaml") -> int:
    def body() -> int:
        assets = Path(assets_root).resolve()
        catalog_file, review_file = assets / "catalog.yaml", assets / "review.yaml"
        if not catalog_file.exists():
            raise InputError(f"{catalog_file} not found")
        types_ref = (read_list(catalog_file, catalog=True).get("types") or "types.yaml")
        types, _ = load_benchmark_types(catalog_file.parent / types_ref)
        kind = next((t for t in types if t.type_id == type_id), None)
        if kind is None:
            raise InputError(f"unknown type_id {type_id!r}")
        out = Path(output) if output else assets / "validation" / f"{type_id}-review.md"
        text = type_report(kind, assets, catalog_file, review_file if review_file.exists() else None,
                           run_info(argv), service_config)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        _say(type_report=type_id, record=out)
        return EXIT_OK

    return _run(argv, body)


def type_report(kind: Any, assets: Path, catalog_file: Path, review_file: Path | None, info: Mapping[str, Any],
                service_config: str) -> str:
    catalog = load_benchmark_catalog(catalog_file, review_file)
    entries = catalog.cases_of(kind.type_id)
    rows = []
    for e in entries:
        folder = assets / "cases" / kind.type_id / str(e.case_id)
        v_file, a_file = folder / "validation.yaml", folder / "approval.yaml"
        v = _read_yaml(v_file) if v_file.exists() else None
        a = _read_yaml(a_file) if (e.source == "catalog" and a_file.exists()) else None
        rows.append((e, folder, v, a))
    listed = {str(e.case_id) for e in entries}
    decisions = []
    type_dir = assets / "cases" / kind.type_id
    for folder in sorted(type_dir.iterdir()) if type_dir.is_dir() else []:
        for f in sorted(folder.glob("approval*.yaml")):
            d = _read_yaml(f) or {}
            decisions.append((folder.name, f, d))
    approved = [e for e, *_ in rows if e.source == "catalog" and e.error is None]

    L: list[str] = []
    add = L.append
    add(f"# 유형 검토 보고: {kind.order:02d} {kind.title} (`{kind.type_id}`)")
    add("")
    add(f"- 작성: {info['time_utc']}, Git `{info['git_commit']}`{' (미커밋 변경 있음)' if info['git_dirty'] else ''}")
    add(f"- 명령: `{info['command']}`")
    add(f"- 유형 기대 직접 판정(대표 사례): {kind.expected_direct or '사례별'}, 의도 위반: {kind.intended_violation or '없음'}")
    add(f"- 목록: 공식 `{catalog_file.relative_to(assets).as_posix()}`"
        + (f", 검토 `{review_file.relative_to(assets).as_posix()}`" if review_file else "")
        + f" (자산 위치 `{_show(assets)}`)")
    add(f"- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview")
    add("")
    add("## 실행 명령과 선택 순서")
    add("")
    add(f"1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config {service_config}`")
    add("2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령")
    add(f"3. [유형]에서 `{kind.title}` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.")
    for i, (e, *_rest) in enumerate(rows, 1):
        add(f"   {i}. `{e.key}` — {e.display_name or '(이름 없음)'}"
            + (" [승인 대기]" if e.approval_status == "pending" else "")
            + (" [기구학 전용]" if e.physics_limited else ""))
    add("")
    add("사례별 제작 명령(검증 기록의 실행 명령):")
    add("")
    for e, _f, v, _a in rows:
        add(f"- `{e.key}`: `{v['identity']['command']}`" if v else f"- `{e.key}`: 검증 기록 없음")
    add("")
    add("## 사례 요약")
    add("")
    add("| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for e, _f, v, _a in rows:
        if e.error is not None or v is None:
            add(f"| `{e.case_id}` | {_list_name(e)} | {e.display_name or '—'} | {e.motion_intent or '—'} | — | — | — | — | "
                f"오류: {e.error.code.value if e.error else '검증 기록 없음'} |")
            continue
        physics = v["physics"]["acceptance"]
        physics_text = physics + (" — 재작성 또는 예외 승인 요청" if physics == "FAIL" and e.source == "review" else "")
        cats = ", ".join(v["direct"].get("categories") or []) or "—"
        add(f"| `{e.case_id}` | {_list_name(e)} | {e.display_name} | {e.motion_intent} | "
            f"{e.expected_direct} / {v['direct']['verdict']} | {cats} | {v['auto_result']['result']} | {physics_text} | "
            f"{_status(e)} |")
    add("")
    add("기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):")
    add("")
    for e, _f, v, _a in rows:
        if v is not None:
            add(f"- `{e.case_id}`: {v['endpoints']['expected_direct']} — {v['endpoints'].get('expected_reason') or '근거 기록 없음'}")
    add("")
    add("## 핵심 실측치")
    add("")
    add("| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | "
        "관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for e, _f, v, _a in rows:
        if v is None:
            continue
        ends, path, clr = v["endpoints"], v["path"], v["clearance"]
        pair = " – ".join(clr.get("min_distance_pair") or []) or "—"
        margin = f"{_fmt(path.get('joint_limit_margin_deg'), 1)} (J{_fmt(path.get('joint_limit_margin_joint'))})"
        add(f"| `{e.case_id}` | {_fmt(ends['position_diff_mm'], 1)} | {_fmt(ends['orientation_change_deg'], 1)} | "
            f"{_fmt(path['joint_path_length_rad'])} | {path['waypoint_count']} | {_fmt(path.get('detour_m'))} | "
            f"{_fmt(clr['min_distance_m'], 4)} | {pair} | {margin} | {_fmt(v['timing']['total_s'], 2)} | "
            f"{_fmt(v['physics'].get('final_error_max_rad'), 5)} | {_search(v['search'])} |")
    add("")
    passages = [(e, v["clearance"]["passage"]) for e, _f, v, _a in rows if v and v["clearance"].get("passage")]
    if passages:
        add("## 통로 치수와 링크 여유")
        add("")
        add("| 사례 | 폭 (m) | 높이 (m) | 길이 (m) | 통로 장애물까지 최소 거리 (m, 링크) | 링크별 최소 거리 (m) |")
        add("| --- | --- | --- | --- | --- | --- |")
        for e, p in passages:
            sides = ", ".join(f"{name} {_fmt(s['distance_m'], 4)} ({s['link'] or '—'})"
                              for name, s in p["obstacle_clearance_m"].items())
            links = ", ".join(f"{name} {_fmt(s['distance_m'], 4)}" for name, s in p["link_clearance_m"].items())
            add(f"| `{e.case_id}` | {_fmt(p['width_m'])} | {_fmt(p['height_m'])} | {_fmt(p['length_m'])} | {sides} | {links} |")
        add("")
    add("## 사례 사이 차이 (spec FR-002)")
    add("")
    valid = [(e, v) for e, _f, v, _a in rows if v is not None]
    if len(valid) < 2:
        add("비교할 사례가 2개 미만이다.")
    else:
        add("| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | "
            "목표 관절 차 max (°) |")
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for i in range(len(valid)):
            for j in range(i + 1, len(valid)):
                (ea, va), (eb, vb) = valid[i], valid[j]
                a, b = va["endpoints"], vb["endpoints"]
                add(f"| `{ea.case_id}` ↔ `{eb.case_id}` | "
                    f"{_fmt(_dist_mm(a['start_tcp_pose'], b['start_tcp_pose']), 1)} | "
                    f"{_fmt(_rot_deg(a['start_tcp_pose']['quaternion'], b['start_tcp_pose']['quaternion']), 1)} | "
                    f"{_fmt(_dist_mm(a['goal_tcp_pose'], b['goal_tcp_pose']), 1)} | "
                    f"{_fmt(_rot_deg(a['goal_tcp_pose']['quaternion'], b['goal_tcp_pose']['quaternion']), 1)} | "
                    f"{_fmt(_max_deg(a['start_q'], b['start_q']), 1)} | "
                    f"{_fmt(_max_deg(a['reference_goal_q'], b['reference_goal_q']), 1)} |")
    add("")
    add("## 참고한 외부 Benchmark")
    add("")
    refs = [(e.case_id, r) for e, _f, v, _a in rows if v for r in v.get("external_refs") or []]
    if refs:
        for case_id, r in refs:
            add(f"- `{case_id}`: {r['name']} — {r['concept']} ({r['url']})")
    else:
        add("없음")
    add("")
    add("## 사용자 결정 기록")
    add("")
    add("결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 "
        "`approval-<기록 시각>-<결정>.yaml`로 보존된다.")
    add("")
    if decisions:
        for case_id, f, d in decisions:
            add(f"- `{case_id}` `{_show(f)}`: {d.get('decision')} — 결정 {d.get('decided_on')}, 기록 {d.get('recorded_on')}, "
                f"원문 \"{d.get('quote')}\"" + (f", 예외: {d['exception']}" if d.get("exception") else ""))
    else:
        add("아직 없음")
    add("")
    add("## 미해결 사항")
    add("")
    issues = []
    if len(approved) < 2:
        issues.append(f"승인된 사례 {len(approved)}개: 유형당 2개 이상이어야 유형 완료다(spec FR-001).")
    for e, _f, v, _a in rows:
        if e.error is not None:
            issues.append(f"`{e.key}` 목록 오류 [{e.error.code.value}] {e.error.message}")
        elif v is not None and v["physics"]["acceptance"] == "FAIL" and e.source == "review":
            issues.append(f"`{e.key}` 물리 FAIL: 재작성 또는 예외 승인(`approved_kinematic_only`) 결정 필요")
        elif e.approval_status == "pending":
            issues.append(f"`{e.key}` 사용자 결정 대기")
    if kind.expected_direct is not None and kind.expected_direct != "VALID":
        if not any(e.representative and e.error is None for e, *_ in rows):
            issues.append("대표 사례가 없다(대표 사례는 유형의 기대 직접 판정을 따른다).")
    for item in issues or ["없음"]:
        add(f"- {item}")
    add("")
    return "\n".join(L)


def _show(path: Path) -> str:
    path = Path(path).resolve()
    return path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else str(path)


def _list_name(e: Any) -> str:
    return "공식" if e.source == "catalog" else "검토"


def _status(e: Any) -> str:
    return {"pending": "승인 대기", "approved": "승인", "approved_kinematic_only": "승인(기구학 전용)"}.get(
        str(e.approval_status), str(e.approval_status))


def _search(search: Mapping[str, Any]) -> str:
    if not search.get("used"):
        return "직접 연결 채택"
    adopted = search.get("adopted_attempt")
    for a in search.get("attempts") or []:
        if a.get("index") == adopted:
            return f"{a['method']} · {a['seed']} · {_fmt(a.get('wall_time_s'), 2)}"
    return f"{search.get('status')}"


def _dist_mm(a: Mapping[str, Any], b: Mapping[str, Any]) -> float:
    return float(np.linalg.norm(np.asarray(a["position"]) - np.asarray(b["position"])) * 1000.0)


def _max_deg(a: Sequence[float], b: Sequence[float]) -> float:
    return float(np.degrees(np.max(np.abs(np.asarray(a) - np.asarray(b)))))
