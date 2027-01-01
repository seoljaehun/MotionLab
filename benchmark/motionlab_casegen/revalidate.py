"""공식 카탈로그 재검증 ``revalidate-catalog`` (data-model §다시 검증할 때의 대조, spec SC-010, FR-039).

- 탐색은 다시 하지 않는다. 승인된 참조 경로의 waypoint가 재현 자산이다(spec Edge Cases).
- 사례마다 임시 자산 위치에 승인 전과 같은 장면·직접 연결·참조 경로 파일을 다시 쓰고(``measure_case``), 같은 검증을 돌려 저장된
  ``validation.yaml``과 대조한다. 승인 전 참조 경로는 승인된 파일에서 ``provenance.approval``만 뺀 것이라 ``identity``의 경로 해시도
  그대로 비교된다.
- 같아야 하는 것: ``identity``의 해시·모델 ID·장면 ID, ``endpoints``, ``direct``, ``clearance``, ``path``, ``checks``, ``timing``,
  ``kinematic``의 판정·수치, ``physics``의 ``acceptance``·금지 접촉 수·최종 관절 오차, ``auto_result``. 새 허용차는 없다.
- 빼는 것: 시각, Git 커밋, 실행 명령, 기록 폴더, ``resources``, ``search``. 패키지 버전이 다르면 비교하지 않고 환경 불일치로 보고한다.

결과는 ``<runs>/revalidate-<UTC 시각>/report.yaml``과 사례별 새 검증 기록(``<type>-<case>-validation.yaml``)으로 남는다.
"""

from __future__ import annotations

import datetime as dt
import math
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from motionlab_core import load_scene
from motionlab_core.benchmark_catalog import load_benchmark_catalog

from .commands import EXIT_FAIL, EXIT_OK, CaseSpec, InputError, _run, _say, measure_case
from .records import dump_yaml, run_info, write_yaml

__all__ = ["COMPARED_IDENTITY", "cmd_revalidate_catalog", "compare_validation"]

COMPARED_IDENTITY = ("type_id", "case_id", "model_id", "scene_id", "scene_sha256", "collision_policy_sha256",
                     "tolerances_sha256", "direct_sha256", "reference_sha256", "candidate_sha256")
FULL_SECTIONS = ("endpoints", "direct", "clearance", "path", "checks", "timing", "auto_result")
KINEMATIC_SKIPPED = ("run_id", "run_dir")
PHYSICS_COMPARED = ("acceptance", "forbidden_contact_count", "final_error_max_rad")
MAX_DIFFS = 20


def _same(a: Any, b: Any, where: str, out: list[str]) -> None:
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        for key in sorted(set(a) | set(b), key=str):
            if key not in a or key not in b:
                out.append(f"{where}.{key}: {'missing in stored' if key not in a else 'missing in fresh'}")
            else:
                _same(a[key], b[key], f"{where}.{key}", out)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{where}: length {len(a)} → {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{where}[{i}]", out)
        return
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))
                                       and not isinstance(a, bool) and not isinstance(b, bool)):
        out.append(f"{where}: {a!r} → {b!r}")
        return
    if a != b:
        out.append(f"{where}: {a!r} → {b!r}")


def compare_validation(stored: Mapping[str, Any], fresh: Mapping[str, Any]) -> tuple[str, list[str]]:
    """``(MATCH | MISMATCH | ENV_MISMATCH, 차이 목록)``. ``fresh``는 YAML로 쓴 뒤 다시 읽은 값이어야 한다."""
    s_versions, f_versions = stored["identity"].get("versions"), fresh["identity"].get("versions")
    if s_versions != f_versions:
        return "ENV_MISMATCH", [f"identity.versions: {s_versions!r} → {f_versions!r}"]
    diffs: list[str] = []
    for key in COMPARED_IDENTITY:
        _same(stored["identity"].get(key), fresh["identity"].get(key), f"identity.{key}", diffs)
    for section in FULL_SECTIONS:
        _same(stored[section], fresh[section], section, diffs)
    _same({k: v for k, v in stored["kinematic"].items() if k not in KINEMATIC_SKIPPED},
          {k: v for k, v in fresh["kinematic"].items() if k not in KINEMATIC_SKIPPED}, "kinematic", diffs)
    _same({k: stored["physics"].get(k) for k in PHYSICS_COMPARED},
          {k: fresh["physics"].get(k) for k in PHYSICS_COMPARED}, "physics", diffs)
    return ("MATCH" if not diffs else "MISMATCH"), diffs


def _spec(entry: Any, folder: Path, stored: Mapping[str, Any], intended: str | None) -> CaseSpec:
    ref_file = folder / "reference.yaml"
    approved_ref = yaml.safe_load(ref_file.read_text(encoding="utf-8"))
    ends = stored["endpoints"]
    search = stored["search"]
    scene_path = folder.parents[2] / "scenes" / f"{entry.type_id}-{entry.case_id}.yaml"
    return CaseSpec(
        type_id=entry.type_id, case_id=entry.case_id, scene_def=load_scene(scene_path),
        scene_bytes=scene_path.read_bytes(), start_q=tuple(float(v) for v in ends["start_q"]),
        goal_q=tuple(float(v) for v in ends["reference_goal_q"]), expected_direct=ends["expected_direct"],
        expected_reason=ends["expected_reason"], intended_violation=intended,
        direct_action="search" if search.get("used") else "use_direct", direct_verdict=stored["direct"]["verdict"],
        reference=np.array(approved_ref["waypoints"], dtype=np.float64), search_doc=dict(search),
        external_refs=[dict(r) for r in stored.get("external_refs") or []],
        candidate=stored["identity"].get("candidate"), candidate_sha256=stored["identity"].get("candidate_sha256"),
        created_on=str(approved_ref["provenance"]["created_on"]),
        passage=(stored["clearance"].get("passage") or {}).get("definition"),
    )


def cmd_revalidate_catalog(catalog_path: str | Path, argv: Sequence[str] | None = None, *,
                           runs_dir: str | Path) -> int:
    def body() -> int:
        catalog_file = Path(catalog_path).resolve()
        if not catalog_file.exists():
            raise InputError(f"{catalog_file} not found")
        assets = catalog_file.parent
        runs = Path(runs_dir).resolve()
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_dir = runs / f"revalidate-{stamp}"
        out_dir.mkdir(parents=True, exist_ok=True)
        catalog = load_benchmark_catalog(catalog_file)
        intended = {t.type_id: t.intended_violation for t in catalog.types}
        results = []
        for entry in catalog.entries:
            row: dict[str, Any] = {"case": entry.key}
            if entry.error is not None:
                row.update(result="ERROR", differences=[f"[{entry.error.code.value}] {entry.error.field or ''} "
                                                        f"{entry.error.message}".strip()])
                results.append(row)
                _say(case=entry.key, result="ERROR")
                continue
            folder = assets / "cases" / entry.type_id / entry.case_id
            stored = yaml.safe_load((folder / "validation.yaml").read_text(encoding="utf-8"))
            spec = _spec(entry, folder, stored, intended.get(entry.type_id))
            with tempfile.TemporaryDirectory(prefix="revalidate-") as tmp:
                fresh = measure_case(spec, argv, Path(tmp), out_dir / "runs")
                fresh_ref = yaml.safe_load((Path(tmp) / "cases" / entry.type_id / entry.case_id /
                                            "reference.yaml").read_text(encoding="utf-8"))
            fresh = yaml.safe_load(dump_yaml(fresh))
            fresh_file = out_dir / f"{entry.type_id}-{entry.case_id}-validation.yaml"
            write_yaml(fresh_file, fresh)
            result, diffs = compare_validation(stored, fresh)
            approved_ref = yaml.safe_load((folder / "reference.yaml").read_text(encoding="utf-8"))
            approved_ref["provenance"] = {k: v for k, v in approved_ref["provenance"].items() if k != "approval"}
            if approved_ref != fresh_ref:
                diffs.append("reference.yaml differs from the regenerated pre-approval file beyond provenance.approval")
                result = "MISMATCH" if result == "MATCH" else result
            row.update(result=result, differences=diffs[:MAX_DIFFS], difference_count=len(diffs),
                       fresh_record=str(fresh_file))
            results.append(row)
            _say(case=entry.key, result=result, differences=len(diffs))
        overall = "MATCH" if all(r["result"] == "MATCH" for r in results) else "MISMATCH"
        report = out_dir / "report.yaml"
        write_yaml(report, {"run": run_info(argv), "catalog": str(catalog_file), "result": overall,
                            "case_count": len(results), "cases": results},
                   header="revalidate-catalog 결과 (specs/005-benchmark-case-generation/data-model.md §다시 검증할 때의 대조)")
        _say(revalidate_catalog=overall, cases=len(results), record=report)
        return EXIT_OK if overall == "MATCH" else EXIT_FAIL

    return _run(argv, body)
