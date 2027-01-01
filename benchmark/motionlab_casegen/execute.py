"""경로 파일의 기구학적 재생·물리 기반 실행 (research R8, spec FR-016, FR-017).

기존 재생 API(``motionlab_core.replay_run``: ``load_replay_config`` → ``execute_replay``)를 그대로 부른다. 실행 설정은 기록 폴더 옆에
만들어 남기고, 결과는 Core가 쓴 ``summary.csv``·``samples.csv``에서 읽는다.

- 기구학: 상태 ``completed``, 판정 ``VALID``, 첫 표본 = 첫 waypoint, 마지막 표본 = 마지막 waypoint(비트 단위)일 때 ``PASS``.
- 물리: 기존 합격 규칙(002 data-model §PhysicsExecutionResult) ``COMPLETED ∧ 금지 접촉 0 ∧ max|최종 관절 오차| ≤
  final_reach_tolerance_rad``. 승인 대기 경로는 Core가 ``NOT_EVALUATED``를 남기므로(사용자 승인 전) 같은 규칙을 Core 실행 결과 값에
  적용해 ``PASS``·``FAIL``을 정한다. Core가 남긴 값은 ``core_acceptance``로 함께 둔다.
- ``purpose``가 ``normal``이 아닌 경로(기대 충돌 직접 연결)는 물리 실행을 하지 않고 ``NOT_EVALUATED``다.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from motionlab_core import load_path
from motionlab_core.config import DEFAULT_COLLISION_POLICY_PATH, DEFAULT_TOLERANCES_PATH, load_tolerances
from motionlab_core.contracts import PathPurpose
from motionlab_core.replay_run import execute_replay, load_replay_config

from .records import write_yaml
from .timing import reference_rule

__all__ = ["ExecutionRecord", "execute_path"]


@dataclass
class ExecutionRecord:
    mode: str  # kinematic · physics
    ran: bool
    result: str  # PASS · FAIL · NOT_EVALUATED
    status: str | None = None  # Core 기록 상태(completed · stopped · failed)
    reasons: list[str] = field(default_factory=list)
    verdict: str | None = None
    core_acceptance: str | None = None
    final_error_max_rad: float | None = None
    final_reach_tolerance_rad: float | None = None
    forbidden_contact_count: int | None = None
    tracking: dict[str, float | None] = field(default_factory=dict)
    start_matches: bool | None = None
    end_matches: bool | None = None
    sample_count: int | None = None
    invalid_count: int | None = None
    run_id: str | None = None
    run_dir: str | None = None

    def record(self) -> dict[str, Any]:
        return dict(self.__dict__)


def _float(value: str) -> float | None:
    return None if value in ("", None) else float(value)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def execute_path(
    path_file: str | Path,
    mode: str,
    *,
    output_dir: str | Path,
    collision_policy: str | Path = DEFAULT_COLLISION_POLICY_PATH,
    tolerances: str | Path = DEFAULT_TOLERANCES_PATH,
) -> ExecutionRecord:
    if mode not in ("kinematic", "physics"):
        raise ValueError(f"unknown mode {mode!r}")
    path_file = Path(path_file).resolve()
    path = load_path(path_file)
    if mode == "physics" and path.purpose is not PathPurpose.NORMAL:
        return ExecutionRecord(mode, False, "NOT_EVALUATED",
                               reasons=[f"purpose {path.purpose.value}: physics runs only normal paths"])
    output_dir = Path(output_dir).resolve()
    config_file = output_dir / "configs" / f"{path.path_id}-{mode}.yaml"
    config: dict[str, Any] = {
        "path": str(path_file), "mode": mode, "collision_policy": str(Path(collision_policy).resolve()),
        "tolerances": str(Path(tolerances).resolve()), "output_dir": str(output_dir),
    }
    if path.times is None:  # 직접 연결 경로: 참조 경로와 같은 기존 규칙(research R7)
        rule = reference_rule(load_tolerances(tolerances))
        config["timetable"] = {"rule": rule.rule, "max_joint_speed_rad_s": rule.max_joint_speed_rad_s,
                               "min_segment_s": rule.min_segment_s}
    write_yaml(config_file, config, header="motionlab_casegen 실행 설정(specs/002-benchmark-path-execution 실행 설정 형식)")
    run = execute_replay(load_replay_config(config_file))
    summary = _read_csv(run.run_dir / "summary.csv")[0]
    rec = ExecutionRecord(mode, True, "FAIL", status=summary["status"], run_id=run.run_id, run_dir=str(run.run_dir))
    rec.final_reach_tolerance_rad = _float(summary.get("final_reach_tolerance_rad", ""))
    if mode == "kinematic":
        if summary["status"] != "completed":
            rec.reasons.append(f"run {summary['status']}: {summary.get('stop_reason') or summary.get('error_code') or ''}")
        rec.verdict = summary["verdict"] or None
        rec.sample_count = int(summary["sample_count"]) if summary["sample_count"] else None
        rec.invalid_count = int(summary["invalid_count"]) if summary["invalid_count"] else None
        rows = _read_csv(run.run_dir / "samples.csv")
        first = [float(rows[0][f"q{i}"]) for i in range(1, 7)] if rows else None
        last = [float(rows[-1][f"q{i}"]) for i in range(1, 7)] if rows else None
        rec.start_matches = first == [float(v) for v in path.waypoints[0]]
        rec.end_matches = last == [float(v) for v in path.waypoints[-1]]
        if rec.verdict != "VALID":
            rec.reasons.append(f"verdict {rec.verdict}")
        if not rec.start_matches:
            rec.reasons.append("first sample differs from the first waypoint")
        if not rec.end_matches:
            rec.reasons.append("last sample differs from the last waypoint")
        rec.result = "PASS" if not rec.reasons else "FAIL"
        return rec

    rec.core_acceptance = summary["acceptance"] or None
    rec.final_error_max_rad = _float(summary["final_error_max_rad"])
    rec.forbidden_contact_count = int(summary["forbidden_contact_count"] or 0)
    rec.tracking = {
        "max_joint_error_rad": _float(summary["max_joint_error_rad"]),
        "max_tcp_pos_err_m": _float(summary["max_tcp_pos_err_m"]),
        "max_tcp_rot_err_rad": _float(summary["max_tcp_rot_err_rad"]),
    }
    if summary["status"] != "completed":
        rec.reasons.append("NOT_COMPLETED")
    if rec.forbidden_contact_count:
        rec.reasons.append("FORBIDDEN_CONTACT")
    tol = rec.final_reach_tolerance_rad
    if rec.final_error_max_rad is None or tol is None or rec.final_error_max_rad > tol:
        rec.reasons.append("FINAL_REACH_EXCEEDED")
    rec.result = "PASS" if not rec.reasons else "FAIL"
    return rec
