"""끝점 검증과 목표 TCP Pose (spec FR-006, FR-013, data-model §BenchmarkCase ``goal_tcp_pose``).

- 시작·목표 관절 상태는 유한 float64 6축, 원본 MJCF 관절 한계 안, 공식 정책 단일 상태 ``VALID``여야 한다. 입력 오류는 Core
  code(``DIMENSION_MISMATCH``·``NON_FINITE``·``OUT_OF_RANGE``)를 그대로 쓴다. 판정이 ``VALID``가 아니면 시작은 기존 code
  ``INVALID_START_STATE``, 목표는 ``INVALID_INPUT``이다(새 code를 만들지 않음, data-model §오류).
- 목표 TCP Pose는 공개 FK(``Kinematics.tcp_pose``)로 구한다. 기록 형식(``repr`` 실수)으로 쓰고 다시 읽은 값이 FK와 ``fk`` 허용차
  (``configs/validation/tolerances.yaml``) 안인지 확인한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import yaml

from motionlab_core.config import Tolerances, load_tolerances
from motionlab_core.contracts import Pose, StateCheckResult, Verdict
from motionlab_core.errors import CoreError
from motionlab_core.transforms import pose_error

from .context import CaseContext

__all__ = ["EndpointError", "EndpointReport", "check_endpoints", "pose_from_record", "pose_record"]


class EndpointError(Exception):
    def __init__(self, code: str, message: str, field: str) -> None:
        self.code = code
        self.message = message
        self.field = field
        super().__init__(f"[{code}] {field}: {message}")


@dataclass(frozen=True)
class EndpointReport:
    start_q: np.ndarray
    goal_q: np.ndarray
    start_check: StateCheckResult
    goal_check: StateCheckResult
    start_tcp: Pose
    goal_tcp: Pose
    fk_position_error_m: float  # 기록 형식으로 쓰고 읽은 목표 Pose와 FK의 차
    fk_orientation_error_rad: float
    fk_within_tolerance: bool


def pose_record(pose: Pose) -> dict[str, list[float]]:
    return {"position": [float(v) for v in pose.position], "quaternion": [float(v) for v in pose.quaternion]}


def pose_from_record(record: dict[str, Any]) -> Pose:
    return Pose(position=np.array(record["position"], dtype=float), quaternion=np.array(record["quaternion"], dtype=float))


def check_endpoints(ctx: CaseContext, start_q: Any, goal_q: Any, *, tolerances: Tolerances | None = None) -> EndpointReport:
    tol = load_tolerances() if tolerances is None else tolerances
    checks = {}
    for name, q, code in (("start_q", start_q, "INVALID_START_STATE"), ("reference_goal_q", goal_q, "INVALID_INPUT")):
        try:
            result = ctx.check_state(q)
        except CoreError as exc:
            raise EndpointError(exc.code.value, exc.message, name) from None
        if result.verdict is not Verdict.VALID:
            pairs = ", ".join(f"{v.geom1}–{v.geom2} {v.distance:.4f} m" for v in result.violations)
            raise EndpointError(code, f"state is {result.verdict.value} under the official policy ({pairs})", name)
        checks[name] = result
    start = checks["start_q"].joint_positions
    goal = checks["reference_goal_q"].joint_positions
    goal_tcp = ctx.tcp_pose(goal)
    restored = pose_from_record(yaml.safe_load(yaml.safe_dump(pose_record(goal_tcp))))
    pos_err, rot_err = pose_error(goal_tcp, restored)
    return EndpointReport(
        start_q=start,
        goal_q=goal,
        start_check=checks["start_q"],
        goal_check=checks["reference_goal_q"],
        start_tcp=ctx.tcp_pose(start),
        goal_tcp=goal_tcp,
        fk_position_error_m=pos_err,
        fk_orientation_error_rad=rot_err,
        fk_within_tolerance=pos_err <= tol.fk_position_m and rot_err <= tol.fk_orientation_rad,
    )
