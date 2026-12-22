"""``env-check``·``direct``·``plan``·``validate`` 명령 (contracts/casegen-cli.md, quickstart §0·§3).

작업 폴더는 후보 파일의 폴더(``experiment/benchmark-generation/<type_id>/<case_id>/``)다:

- ``direct-result.yaml``: 끝점·목표 Pose·직접 연결 판정과 의도 비교. 이때의 기대 판정과 후보 파일 해시를 고정한다.
- ``plan/attempt-<n>-<method>-<seed>/``: 시도별 요청·출력·stderr. ``plan-result.yaml``: 시도 목록, 채택, 정리 전후 경로.

``validate``는 탐색과 별도로 다시 검증하고 공식 자산 위치(기본 ``benchmark/``)에 장면·경로·검증 기록을 쓴다:
``scenes/<type_id>-<case_id>.yaml``, ``cases/<type_id>/<case_id>/{direct,reference,validation}.yaml``. 카탈로그·검토 목록 등록과
승인은 하지 않는다(``review.py``). 승인된 사례(``approval.yaml``의 결정이 ``approved*``)와 공식 카탈로그·검토 목록에 올라 있는 사례는
덮어쓰지 않는다. 검증 본체(``measure_case``)는 ``revalidate-catalog``도 쓴다.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import traceback
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from motionlab_core import CoreError, load_path, load_scene
from motionlab_core.benchmark_catalog import file_sha256
from motionlab_core.config import DEFAULT_COLLISION_POLICY_PATH, DEFAULT_TOLERANCES_PATH, REPO_ROOT, load_tolerances
from motionlab_core.contracts import JointPath, PathProvenance
from motionlab_core.model import compute_model_id
from motionlab_core.recording import ResourceMeter
from motionlab_core.scene import compute_scene_id

from . import metrics
from .attempt import DEFAULT_RANGE_RAD, DEFAULT_SCHEDULE, AttemptSpec, child_command, run_attempt, run_search
from .candidate import Candidate, CandidateError, check_expectation_unchanged, load_candidate
from .context import CaseContext
from .dense import dense_validate, segment_samples
from .direct import run_direct
from .endpoints import EndpointError, check_endpoints, pose_record
from .execute import execute_path
from .gates import edge_valid
from .passage import check_passage, passage_record
from .records import auto_result, meets_clearance, ompl_version, run_info, write_path_file, write_validation, write_yaml
from .shortcut import choose_reference, shortcut
from .timing import reference_times

__all__ = ["APPROVED_DECISIONS", "DEFAULT_ASSETS", "DEFAULT_ENV_CHECK", "DEFAULT_RUNS", "CaseSpec", "InputError",
           "candidate_ref", "cmd_direct", "cmd_env_check", "cmd_plan", "cmd_validate", "listed_in", "measure_case",
           "verify_path"]

DEFAULT_ASSETS = REPO_ROOT / "benchmark"
DEFAULT_RUNS = REPO_ROOT / "runs" / "casegen"
DEFAULT_ENV_CHECK = REPO_ROOT / "experiment" / "benchmark-generation" / "env-check.yaml"
DEFAULT_SCENE = REPO_ROOT / "configs" / "scenes" / "default.yaml"
DIRECT_RECORD = "direct-result.yaml"
PLAN_RECORD = "plan-result.yaml"
AUTHOR = "MotionLab"
APPROVED_DECISIONS = ("approved", "approved_kinematic_only")

# 4는 계약 표에 없는 예기치 않은 오류다. 실패(1)와 섞이지 않게 따로 둔다(contracts/casegen-cli.md §공통 규칙).
EXIT_OK, EXIT_FAIL, EXIT_INPUT, EXIT_UNRESOLVED, EXIT_ERROR = 0, 1, 2, 3, 4


class InputError(Exception):
    """명령 입력 오류(종료 코드 2)."""


def _say(**items: Any) -> None:
    for key, value in items.items():
        print(f"{key}: {value}")


def _load(candidate_path: str | Path) -> Candidate:
    try:
        return load_candidate(candidate_path)
    except CandidateError as exc:
        raise InputError(str(exc)) from None


def _context(cand: Candidate) -> CaseContext:
    try:
        return CaseContext.from_file(cand.scene_path)
    except CoreError as exc:
        raise InputError(f"scene {cand.scene_path}: {exc}") from None


def _read_record(cand: Candidate, name: str, hint: str) -> dict[str, Any]:
    path = cand.work_dir / name
    if not path.exists():
        raise InputError(f"{path} not found; run `{hint}` first")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _direct_record(cand: Candidate) -> dict[str, Any]:
    record = _read_record(cand, DIRECT_RECORD, "direct")
    try:
        check_expectation_unchanged(cand, record)
    except CandidateError as exc:
        raise InputError(str(exc)) from None
    if record.get("candidate_sha256") != cand.sha256:
        raise InputError("the candidate file changed after `direct`; run `direct` again")
    if record.get("result") != "COMPLETED":
        raise InputError(f"`direct` did not complete ({record.get('result')}): {record.get('error')}")
    return record


def _run(argv: Sequence[str] | None, body: Any) -> int:
    try:
        return body()
    except InputError as exc:
        _say(result="INPUT_ERROR", error=exc)
        return EXIT_INPUT
    except Exception as exc:  # noqa: BLE001 - 판정이 아닌 오류
        traceback.print_exc()
        _say(result="ERROR", error=f"{type(exc).__name__}: {exc}")
        return EXIT_ERROR


# ---------------------------------------------------------------------------
# direct
# ---------------------------------------------------------------------------


def cmd_direct(candidate_path: str | Path, argv: Sequence[str] | None = None) -> int:
    def body() -> int:
        cand = _load(candidate_path)
        info = run_info(argv)
        out = cand.work_dir / DIRECT_RECORD
        base = {"run": info, "candidate": str(cand.path), "candidate_sha256": cand.sha256,
                "type_id": cand.type_id, "case_id": cand.case_id, "expected_direct": cand.expected_direct,
                "expected_reason": cand.expected_reason, "intended_violation": cand.type.intended_violation}
        with _context(cand) as ctx:
            try:
                ends = check_endpoints(ctx, cand.start_q, cand.goal_q)
            except EndpointError as exc:
                write_yaml(out, {**base, "result": "INPUT_ERROR", "error": {"code": exc.code, "field": exc.field,
                                                                             "message": exc.message}})
                raise InputError(str(exc)) from None
            report = run_direct(ctx, ends.start_q, ends.goal_q, expected=cand.expected_direct,
                                intended=cand.type.intended_violation)
        write_yaml(out, {**base, "result": "COMPLETED", "endpoints": _endpoint_record(ends),
                         "direct": report.record(), "verdict": report.verdict, "intent": report.intent,
                         "action": report.action})
        _say(direct=report.verdict, intent=report.intent, action=report.action, reason=report.intent_reason,
             record=out)
        return EXIT_OK

    return _run(argv, body)


def _endpoint_record(ends: Any) -> dict[str, Any]:
    start_tcp, goal_tcp = ends.start_tcp, ends.goal_tcp
    return {
        "start_q": ends.start_q.tolist(), "reference_goal_q": ends.goal_q.tolist(),
        "start_verdict": ends.start_check.verdict.value, "goal_verdict": ends.goal_check.verdict.value,
        "start_tcp_pose": pose_record(start_tcp), "goal_tcp_pose": pose_record(goal_tcp),
        "fk_check": {"position_error_m": ends.fk_position_error_m, "orientation_error_rad": ends.fk_orientation_error_rad,
                     "within_tolerance": ends.fk_within_tolerance},
        "start_tcp_mm": (start_tcp.position * 1000.0).tolist(), "goal_tcp_mm": (goal_tcp.position * 1000.0).tolist(),
        "position_diff_mm": metrics.position_diff_mm(start_tcp.position, goal_tcp.position),
        "orientation_change_deg": metrics.orientation_change_deg(start_tcp.quaternion, goal_tcp.quaternion),
        "joint_delta_deg": metrics.joint_deltas_deg(ends.start_q, ends.goal_q),
    }


# ---------------------------------------------------------------------------
# 경로 검증 (plan의 채택 조건, validate의 별도 실행)
# ---------------------------------------------------------------------------


def verify_path(ctx: CaseContext, waypoints: Any, start: Any, goal: Any, min_clearance_m: float) -> tuple[bool, str, dict]:
    """끝점 일치, 모든 구간 Core 구간 검사, 조밀 검증, 최소 여유 거리. ``(통과, 요약, 상세)``."""
    wps = np.asarray(waypoints, dtype=np.float64)
    detail: dict[str, Any] = {}
    if len(wps) < 2 or not np.array_equal(wps[0], np.asarray(start)) or not np.array_equal(wps[-1], np.asarray(goal)):
        return False, "path does not run from start_q to reference_goal_q", detail
    core = _core_checks(ctx, wps)
    detail["core"] = core
    if not core["passed"]:
        return False, f"Core interval check: {core['violations']} invalid, {core['incomplete']} incomplete", detail
    dense = dense_validate(ctx, wps)
    detail["dense"] = dense
    if not dense.passed:
        return False, (f"dense check: {dense.violation_count} invalid, {dense.incomplete_count} incomplete, "
                       f"{dense.error_count} errors"), detail
    clearance = min(dense.criterion.distance, core["min_distance_m"])
    detail["clearance_m"] = clearance
    if not meets_clearance(clearance, min_clearance_m):
        return False, f"minimum clearance {clearance:.4f} m < {min_clearance_m} m", detail
    return True, "ok", detail


def _core_checks(ctx: CaseContext, wps: np.ndarray) -> dict[str, Any]:
    """구간마다 Core 구간 검사(공식 정책)와, 같은 표본 간격에서 잰 최소 거리."""
    planned = checked = violations = incomplete = 0
    segments = []
    best = best_all = None
    for i in range(len(wps) - 1):
        try:
            result = ctx.check_interval(wps[i], wps[i + 1])
        except Exception as exc:  # noqa: BLE001
            segments.append({"segment": i, "verdict": "ERROR", "error": str(exc)})
            incomplete += 1
            continue
        planned += result.sample_count
        checked += result.checked_count
        verdict = result.verdict.value
        if verdict == "INVALID":
            violations += 1
        elif verdict == "INCOMPLETE":
            incomplete += 1
        segments.append({"segment": i, "verdict": verdict, "samples": result.sample_count})
        for q in segment_samples(wps[i], wps[i + 1], ctx.policy.max_joint_step_rad):
            try:
                c = ctx.clearance(q)
            except Exception:  # noqa: BLE001
                incomplete += 1
                continue
            if best is None or c.criterion.distance < best.distance:
                best = c.criterion
            if best_all is None or c.overall.distance < best_all.distance:
                best_all = c.overall
    return {
        "policy": {"margin_m": ctx.policy.margin_m, "max_joint_step_rad": ctx.policy.max_joint_step_rad,
                   "max_samples": ctx.policy.max_samples},
        "planned_samples": planned, "checked_samples": checked, "violations": violations, "incomplete": incomplete,
        "segments": segments,
        "min_distance_m": float("nan") if best is None else best.distance,
        "min_distance_pair": None if best is None else [best.geom1, best.geom2],
        "min_distance_all_pairs_m": None if best_all is None else best_all.distance,
        "min_distance_all_pairs_pair": None if best_all is None else [best_all.geom1, best_all.geom2],
        "passed": violations == 0 and incomplete == 0 and best is not None,
    }


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------


def cmd_plan(candidate_path: str | Path, argv: Sequence[str] | None = None, *,
             schedule: Sequence[AttemptSpec] = DEFAULT_SCHEDULE) -> int:
    def body() -> int:
        cand = _load(candidate_path)
        record = _direct_record(cand)
        if record["action"] != "search":
            raise InputError(f"`plan` runs only for the intended BLOCKED direct connection; direct action is "
                             f"{record['action']!r} ({record['direct']['intent_reason']})")
        tol = load_tolerances()
        threshold = tol.replay_min_clearance_m
        start, goal = list(cand.start_q), list(cand.goal_q)
        request = {"scene": str(cand.scene_path), "start_q": start, "goal_q": goal, "min_clearance_m": threshold,
                   "range_rad": DEFAULT_RANGE_RAD}
        out = cand.work_dir / PLAN_RECORD
        info = run_info(argv)
        meter = ResourceMeter()
        with _context(cand) as ctx:
            def verify(wps: Any) -> tuple[bool, str]:
                ok, summary, _ = verify_path(ctx, wps, start, goal, threshold)
                return ok, summary

            search = run_search(request, cand.work_dir / "plan", verify=verify, schedule=schedule)
            doc: dict[str, Any] = {
                "run": info, "candidate_sha256": cand.sha256, "status": search.status,
                "budget_s": search.budget_s, "range_rad": DEFAULT_RANGE_RAD, "min_clearance_m": threshold,
                "schedule": [{"method": s.method, "seed": s.seed, "time_limit_s": s.time_limit_s} for s in search.schedule],
                "attempts": [a.record() for a in search.attempts], "adopted_attempt": search.adopted,
            }
            if search.status == "FOUND":
                raw = np.asarray(search.waypoints, dtype=np.float64)
                simplified = shortcut(raw, lambda a, b: edge_valid(ctx, a, b, threshold))
                chosen, used, failure = choose_reference(raw, simplified, verify)
                doc.update(raw_waypoints=raw.tolist(), shortcut_waypoints=simplified.tolist(),
                           shortcut_used=used, shortcut_failure=failure, reference_waypoints=chosen.tolist())
        doc["resources"] = meter.finish()
        write_yaml(out, doc)
        _say(plan=search.status, adopted_attempt=search.adopted,
             attempts=", ".join(f"{a.method}/{a.seed}={a.result}" for a in search.attempts), record=out)
        return EXIT_OK if search.status == "FOUND" else EXIT_UNRESOLVED

    return _run(argv, body)


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def cmd_validate(candidate_path: str | Path, argv: Sequence[str] | None = None, *,
                 assets_root: str | Path = DEFAULT_ASSETS, runs_dir: str | Path = DEFAULT_RUNS) -> int:
    def body() -> int:
        return _validate(Path(candidate_path), argv, Path(assets_root).resolve(), Path(runs_dir).resolve())

    return _run(argv, body)


@dataclass(frozen=True)
class CaseSpec:
    """검증 입력 하나. ``validate``는 후보 파일과 작업 기록에서, ``revalidate-catalog``는 승인된 자산과 저장된 검증 기록에서 만든다."""

    type_id: str
    case_id: str
    scene_def: Any  # SceneDefinition
    scene_bytes: bytes
    start_q: tuple[float, ...]
    goal_q: tuple[float, ...]
    expected_direct: str
    expected_reason: str
    intended_violation: str | None
    direct_action: str  # use_direct · search (직접 연결 기록의 처리)
    direct_verdict: str  # 직접 연결 기록의 판정
    reference: np.ndarray
    search_doc: dict[str, Any]
    external_refs: list[dict[str, Any]]
    candidate: str | None
    candidate_sha256: str | None
    created_on: str
    passage: dict[str, Any] | None = None  # 통로 정의(후보 파일 또는 저장된 검증 기록)


def candidate_ref(path: Path) -> str:
    """후보 파일 위치. 저장소 안이면 저장소 기준 상대 경로다."""
    path = Path(path).resolve()
    return path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else str(path)


def listed_in(assets: Path, type_id: str, case_id: str) -> list[str]:
    """자산 위치의 공식 카탈로그·검토 목록 중 이 사례가 올라 있는 파일 이름."""
    found = []
    for name in ("catalog.yaml", "review.yaml"):
        file = assets / name
        if not file.exists():
            continue
        data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
        if any(isinstance(e, dict) and e.get("type_id") == type_id and e.get("case_id") == case_id
               for e in data.get("cases") or []):
            found.append(name)
    return found


def _validate(candidate_path: Path, argv: Sequence[str] | None, assets: Path, runs: Path) -> int:
    cand = _load(candidate_path)
    direct_rec = _direct_record(cand)
    t, c = cand.type_id, cand.case_id
    scene_name = f"{t}-{c}"
    case_dir = assets / "cases" / t / c
    approval = case_dir / "approval.yaml"
    if approval.exists():
        decision = (yaml.safe_load(approval.read_text(encoding="utf-8")) or {}).get("decision")
        if decision in APPROVED_DECISIONS:
            raise InputError(f"{case_dir} has an approval record ({decision}); an approved case is not overwritten")
    listed = listed_in(assets, t, c)
    if listed:
        raise InputError(f"{t}/{c} is listed in {', '.join(listed)}; record a decision (e.g. revise) before "
                         "validating it again")
    scene_def = load_scene(cand.scene_path)
    if scene_def.name != scene_name:
        raise InputError(f"scene name must be {scene_name!r}, got {scene_def.name!r}")
    initial = scene_def.initial_joint_positions
    if initial is None or tuple(float(v) for v in initial) != cand.start_q:
        raise InputError("the scene's initial_joint_positions must equal start_q")

    if cand.passage is not None:
        try:
            check_passage(cand.passage, scene_def)
        except ValueError as exc:
            raise InputError(str(exc)) from None

    search_doc: dict[str, Any] = {"used": False, "attempts": [], "status": None}
    if direct_rec["action"] == "use_direct":
        reference = np.array([cand.start_q, cand.goal_q], dtype=np.float64)
    elif direct_rec["action"] == "search":
        plan = _read_record(cand, PLAN_RECORD, "plan")
        if plan.get("candidate_sha256") != cand.sha256:
            raise InputError("the candidate file changed after `plan`; run `direct` and `plan` again")
        if plan["status"] != "FOUND":
            raise InputError(f"no reference path: plan status {plan['status']}")
        reference = np.array(plan["reference_waypoints"], dtype=np.float64)
        search_doc = {
            "used": True, "status": plan["status"], "budget_s": plan["budget_s"], "range_rad": plan["range_rad"],
            "attempts": plan["attempts"], "adopted_attempt": plan["adopted_attempt"],
            "shortcut_used": plan["shortcut_used"], "shortcut_failure": plan["shortcut_failure"],
            "raw_waypoint_count": len(plan["raw_waypoints"]), "shortcut_waypoint_count": len(plan["shortcut_waypoints"]),
            "raw_waypoints": plan["raw_waypoints"], "record": str(cand.work_dir / PLAN_RECORD),
        }
    else:
        raise InputError(f"no reference path: direct action is {direct_rec['action']!r}")

    spec = CaseSpec(
        type_id=t, case_id=c, scene_def=scene_def, scene_bytes=cand.scene_path.read_bytes(), start_q=cand.start_q,
        goal_q=cand.goal_q, expected_direct=cand.expected_direct, expected_reason=cand.expected_reason,
        intended_violation=cand.type.intended_violation, direct_action=direct_rec["action"],
        direct_verdict=direct_rec["verdict"], reference=reference, search_doc=search_doc,
        external_refs=[dict(r) for r in cand.external_refs], candidate=candidate_ref(cand.path),
        candidate_sha256=cand.sha256, created_on=dt.date.today().isoformat(),
        passage=None if cand.passage is None else dict(cand.passage),
    )
    doc = measure_case(spec, argv, assets, runs)
    validation_file = case_dir / "validation.yaml"
    write_validation(validation_file, doc)
    result = doc["auto_result"]["result"]
    _say(validate=result, failed_checks=",".join(doc["auto_result"]["failed_checks"]) or "-",
         physics=doc["physics"]["acceptance"], min_clearance_m=doc["clearance"]["min_distance_m"],
         record=validation_file)
    return EXIT_OK if result == "PASS" else EXIT_FAIL


def measure_case(spec: CaseSpec, argv: Sequence[str] | None, assets: Path, runs: Path) -> dict[str, Any]:
    """장면·직접 연결·참조 경로 파일을 ``assets``에 쓰고 검증해 검증 기록(data-model §CaseValidation)을 돌려준다.

    파일 이름: ``scenes/<type>-<case>.yaml``, ``cases/<type>/<case>/{direct,reference}.yaml``. 검증 기록 파일은 쓰지 않는다.
    """
    meter = ResourceMeter()
    stages: dict[str, float] = {}
    clock = [dt.datetime.now()]

    def stage(name: str) -> None:
        now = dt.datetime.now()
        stages[name] = (now - clock[0]).total_seconds()
        clock[0] = now

    t, c = spec.type_id, spec.case_id
    scene_name = f"{t}-{c}"
    case_dir = assets / "cases" / t / c
    reference = np.asarray(spec.reference, dtype=np.float64)
    stage("load")

    tol = load_tolerances()
    threshold = tol.replay_min_clearance_m
    model_id = compute_model_id()
    scene_sid = compute_scene_id(spec.scene_def, model_id)
    scene_id = str(scene_sid)
    with CaseContext(spec.scene_def) as ctx:
        try:
            ends = check_endpoints(ctx, spec.start_q, spec.goal_q, tolerances=tol)
        except EndpointError as exc:
            raise InputError(str(exc)) from None
        direct = run_direct(ctx, ends.start_q, ends.goal_q, expected=spec.expected_direct,
                            intended=spec.intended_violation)
        stage("endpoints_direct")
        ok, summary, detail = verify_path(ctx, reference, spec.start_q, spec.goal_q, threshold)
        core, dense = detail.get("core"), detail.get("dense")
        stage("path_checks")

        # 경로 파일
        scene_file = assets / "scenes" / f"{scene_name}.yaml"
        scene_file.parent.mkdir(parents=True, exist_ok=True)
        scene_file.write_bytes(spec.scene_bytes)
        trace = f"benchmark/cases/{t}/{c}/validation.yaml"
        provenance = {"kind": "benchmark_generated", "source_case": f"{t}/{c}", "trace_ref": trace, "author": AUTHOR,
                      "created_on": spec.created_on}
        in_memory = JointPath(path_id=f"{t}_{c}_ref", model_id=model_id, scene_id=scene_sid, waypoints=reference,
                              provenance=PathProvenance(basis="user_approval", **provenance), purpose="normal")
        times, rule = reference_times(in_memory, tol)
        scene_ref = f"../../../scenes/{scene_name}.yaml"
        direct_file, reference_file = case_dir / "direct.yaml", case_dir / "reference.yaml"
        write_path_file(direct_file, path_id=f"{t}_{c}_direct", scene_ref=scene_ref, scene_id=scene_id,
                        purpose="normal" if spec.expected_direct == "VALID" else "expected_collision",
                        waypoints=[spec.start_q, spec.goal_q], times=None, provenance={**provenance, "basis": "analytic"})
        write_path_file(reference_file, path_id=f"{t}_{c}_ref", scene_ref=scene_ref, scene_id=scene_id,
                        purpose="normal", waypoints=reference, times=times,
                        provenance={**provenance, "basis": "user_approval"})

        # 저장 후 다시 읽어 같은 검증
        reload: dict[str, Any] = {"passed": False}
        try:
            loaded = load_path(reference_file)
            loaded_direct = load_path(direct_file)
            same = (np.array_equal(loaded.waypoints, reference) and loaded.times is not None
                    and np.array_equal(loaded.times, times) and loaded_direct.waypoints.shape == (2, 6))
            ok2, summary2, detail2 = verify_path(ctx, loaded.waypoints, spec.start_q, spec.goal_q, threshold)
            same_numbers = (ok2 and detail2["core"]["min_distance_m"] == core["min_distance_m"]
                            and detail2["dense"].criterion.distance == dense.criterion.distance)
            reload = {"passed": bool(same and ok2 and same_numbers), "bit_exact": bool(same), "checks": summary2,
                      "same_numbers": bool(same_numbers)}
        except CoreError as exc:
            reload = {"passed": False, "error": str(exc)}
        stage("write_reload")

        # 실측치(조밀 표본 기준)
        passage_doc = None
        path_doc: dict[str, Any] = {
            "waypoint_count": int(len(reference)),
            "max_joint_interval_rad": metrics.max_joint_interval_rad(reference),
            "joint_path_length_rad": metrics.joint_path_length_rad(reference),
        }
        if dense is not None and dense.samples:
            qs = np.array([s.q for s in dense.samples])
            tcp = np.array([ctx.tcp_pose(q).position for q in qs])
            margin, joint = metrics.joint_limit_margin_deg(qs, ctx.joint_ranges)
            path_doc.update(tcp_path_length_m=metrics.tcp_path_length_m(tcp), detour_m=metrics.detour_m(tcp),
                            joint_limit_margin_deg=margin, joint_limit_margin_joint=joint)
            if spec.passage is not None and dense.passed:
                passage_doc = passage_record(ctx, spec.passage, qs)
        stage("metrics")

    kinematic = execute_path(reference_file, "kinematic", output_dir=runs)
    stage("kinematic")
    physics = execute_path(reference_file, "physics", output_dir=runs)
    stage("physics")

    clearance_value = detail.get("clearance_m")
    clearance_ok = clearance_value is not None and meets_clearance(clearance_value, threshold)
    expected_action = "use_direct" if spec.direct_action == "use_direct" else "search"
    checks = {
        "endpoints": bool(ends.fk_within_tolerance),
        "direct_intent": direct.intent == "MATCH" and direct.action == expected_action
        and direct.verdict == spec.direct_verdict,
        "core": bool(core and core["passed"]),
        "dense": bool(dense is not None and dense.passed),
        "clearance": bool(clearance_ok),
        "reload": bool(reload["passed"]),
        "kinematic": kinematic.result == "PASS",
    }
    result, failed = auto_result(checks)
    info = run_info(argv)
    return {
        "identity": {
            "type_id": t, "case_id": c, "model_id": str(model_id), "scene_id": scene_id,
            "scene_sha256": file_sha256(scene_file),
            "collision_policy_sha256": file_sha256(DEFAULT_COLLISION_POLICY_PATH),
            "tolerances_sha256": file_sha256(DEFAULT_TOLERANCES_PATH),
            "direct_sha256": file_sha256(direct_file), "reference_sha256": file_sha256(reference_file),
            "candidate": spec.candidate, "candidate_sha256": spec.candidate_sha256, "versions": info["versions"],
            "platform": info["platform"], "command": info["command"], "time_utc": info["time_utc"],
            "git_commit": info["git_commit"], "git_dirty": info["git_dirty"],
        },
        "endpoints": {**_endpoint_record(ends), "expected_direct": spec.expected_direct,
                      "expected_reason": spec.expected_reason},
        "direct": direct.record(),
        "search": spec.search_doc,
        "clearance": {
            "threshold_m": threshold, "min_distance_m": clearance_value,
            "min_distance_pair": None if dense is None or dense.criterion is None
            else [dense.criterion.geom1, dense.criterion.geom2],
            "min_distance_all_pairs_m": None if dense is None or dense.overall is None else dense.overall.distance,
            "min_distance_all_pairs_pair": None if dense is None or dense.overall is None
            else [dense.overall.geom1, dense.overall.geom2],
            "excluded_fixed_pairs": [["floor", "shoulder_link/0"], ["pose_base_proxy", "upper_arm_link/0"]],
            "meets_threshold": bool(clearance_ok),
            **({} if passage_doc is None else {"passage": passage_doc}),
        },
        "path": path_doc,
        "checks": {"summary": summary, "core": core, "dense": None if dense is None else dense.record(),
                   "reload": reload},
        "timing": {"rule": rule.rule, "max_joint_speed_rad_s": rule.max_joint_speed_rad_s,
                   "min_segment_s": rule.min_segment_s, "total_s": float(times[-1]), "times": times.tolist()},
        "kinematic": kinematic.record(),
        "physics": {**physics.record(), "acceptance": physics.result},
        "resources": {**meter.finish(), "stages_s": stages},
        "external_refs": [dict(r) for r in spec.external_refs],
        "auto_result": {"result": result, "failed_checks": failed, "checks": checks},
    }


# ---------------------------------------------------------------------------
# env-check (spec FR-012)
# ---------------------------------------------------------------------------


def _probe(method: str, seed: int, folder: Path) -> dict[str, Any]:
    folder.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"env_probe": True, "method": method, "seed": seed})
    stderr_file = folder / f"probe-{method}-{seed}-stderr.txt"
    with open(stderr_file, "wb") as err:
        proc = subprocess.run(child_command(), input=payload.encode(), stdout=subprocess.PIPE, stderr=err,
                              cwd=REPO_ROOT, env=_env(), timeout=120)
    text = stderr_file.read_text(encoding="utf-8", errors="replace")
    out: dict[str, Any] = {"method": method, "seed": seed, "exit_code": proc.returncode,
                           "nanobind_leak_lines": sum("leaked" in line for line in text.splitlines()),
                           "stderr": str(stderr_file)}
    try:
        out.update(json.loads(proc.stdout.decode().strip().splitlines()[-1]))
    except (ValueError, IndexError) as exc:
        out["error"] = f"unreadable output: {exc}"
    return out


def _env() -> dict[str, str]:
    from .attempt import _child_env

    return _child_env()


def cmd_env_check(argv: Sequence[str] | None = None, *, output: str | Path = DEFAULT_ENV_CHECK) -> int:
    output = Path(output)
    folder = output.parent / "env-check"
    info = run_info(argv)
    problems: list[str] = []
    probes = [_probe("rrt_connect", 101, folder), _probe("rrt_connect", 101, folder / "repeat"),
              _probe("prm", 404, folder)]
    for p in probes:
        if p["exit_code"] != 0 or "error" in p:
            problems.append(f"{p['method']}/{p['seed']}: exit {p['exit_code']} {p.get('error', '')}".strip())
        elif not (p.get("exact") and p.get("endpoints_match")):
            problems.append(f"{p['method']}/{p['seed']}: no exact solution with matching endpoints")
        elif not (p["callbacks"]["state"] > 0 and p["callbacks"]["motion"] > 0):
            problems.append(f"{p['method']}/{p['seed']}: Python validity callbacks were not called")
    seed_repeatable = probes[0].get("waypoints") is not None and probes[0].get("waypoints") == probes[1].get("waypoints")
    if not seed_repeatable:
        problems.append("rrt_connect seed 101 gave different paths in two processes")

    # Core 판정을 콜백으로 쓰는 6차원 최소 탐색(빈 장면, Home → pan +0.5)
    home = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
    goal = [home[0] + 0.5, *home[1:]]
    core_attempt = run_attempt(1, AttemptSpec("rrt_connect", 101, 10.0),
                               {"scene": str(DEFAULT_SCENE), "start_q": home, "goal_q": goal,
                                "min_clearance_m": load_tolerances().replay_min_clearance_m,
                                "range_rad": DEFAULT_RANGE_RAD}, folder / "core-6d")
    if not core_attempt.accepted:
        problems.append(f"6-D Core-callback attempt: {core_attempt.result} ({core_attempt.reason})")

    try:
        import mujoco  # noqa: F401
        import numpy  # noqa: F401
    except ImportError as exc:  # pragma: no cover - 환경 문제
        problems.append(f"import failed: {exc}")
    status = "OK" if not problems else "FAIL"
    doc = {
        "run": info, "status": status, "problems": problems,
        "versions": {**info["versions"], "ompl_expected": "2.0.2"},
        "ompl_version_matches": ompl_version() == "2.0.2",
        "probes": [{k: v for k, v in p.items() if k != "waypoints"} | {"waypoint_count": len(p.get("waypoints") or [])}
                   for p in probes],
        "seed_repeatable": seed_repeatable,
        "core_attempt": core_attempt.record(),
        "user_action": [] if not problems else [
            "Ubuntu motionlab conda 환경에 conda-forge ompl 2.0.2가 필요하다(research R2). 설치·갱신은 사용자가 한다."],
    }
    if ompl_version() != "2.0.2":
        problems.append(f"ompl version {ompl_version()} (research R2 confirmed 2.0.2)")
        doc["status"] = status = "FAIL"
    write_yaml(output, doc, header="motionlab_casegen env-check (spec FR-012, research R2)")
    _say(env_check=status, ompl=info["versions"]["ompl"], python=info["versions"]["python"],
         mujoco=info["versions"]["mujoco"], numpy=info["versions"]["numpy"], seed_repeatable=seed_repeatable,
         problems="; ".join(problems) or "-", record=output)
    return EXIT_OK if status == "OK" else EXIT_FAIL


