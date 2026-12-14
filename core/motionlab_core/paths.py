"""경로 파일 읽기·검증, 시간표, 참조 관절 상태.

API는 specs/002-benchmark-path-execution/contracts/replay-api.md §경로와 시간표가, 파일 형식은
contracts/path-format.md가, 필드·오류 규칙은 data-model.md §재생 입력이 정본이다.

- 형식 오류(알 수 없는 키·중복 키·타입 불일치·잘못된 출처)는 ``INVALID_PATH``, 시간 정보 위반은 ``INVALID_TIMING``이다.
  waypoint 행 길이·비유한값은 1단계 code(``DIMENSION_MISMATCH``, ``NON_FINITE``)다.
- 관절 한계(``OUT_OF_RANGE``)와 실행 장면 일치(``MODEL_SCENE_MISMATCH``)는 ``validate_path``가 확인한다.
- 시간표 규칙과 참조 보간은 research R6이다: ``Δt_i = max(max_j |Δq_ij| / v, min_segment_s)``, 관절 공간 선형 보간.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from .contracts import (
    JointPath,
    PathApproval,
    PathProvenance,
    SceneId,
    Timetable,
    TimetableRule,
    TimetableSource,
)
from .errors import CoreError, ErrorCode
from .model import compute_model_id, load_robot_model
from .scene import Scene, compute_scene_id, load_scene
from .validation import check_ids
from .yaml_io import check_keys, expect_type, load_yaml

__all__ = ["build_timetable", "load_path", "reference_at", "validate_path"]

_CODE = ErrorCode.INVALID_PATH

_TOP_KEYS = ("path_id", "scene", "scene_id", "purpose", "waypoints", "times", "provenance")
_TOP_REQUIRED = ("path_id", "scene", "scene_id", "purpose", "waypoints", "provenance")
_PROV_KEYS = ("kind", "source_case", "trace_ref", "author", "created_on", "basis", "approval")
_PROV_REQUIRED = ("kind", "author", "created_on", "basis")
_APPROVAL_KEYS = ("approved_by", "approved_on", "scope", "revalidation_ref", "min_distance_m")


# ---------------------------------------------------------------------------
# 경로 파일
# ---------------------------------------------------------------------------


def load_path(path: str | Path, *, content: bytes | None = None) -> JointPath:
    """YAML 경로 파일을 읽고 형식을 검증한다.

    ``scene``은 경로 파일 위치 기준 상대 경로로 읽고, 그 장면의 ID가 파일의 ``scene_id``와 다르면
    ``MODEL_SCENE_MISMATCH``다. 장면 파일 자체의 오류는 1단계 ``load_scene``대로 ``INVALID_SCENE``이다.
    관절 한계는 확인하지 않는다(``validate_path``).
    """
    file = Path(path)
    data = load_yaml(file, error_code=_CODE, content=content)
    check_keys(data, allowed=_TOP_KEYS, required=_TOP_REQUIRED, error_code=_CODE)

    path_id = expect_type(data["path_id"], str, path="path_id", error_code=_CODE)
    scene_rel = expect_type(data["scene"], str, path="scene", error_code=_CODE)
    scene_id = _scene_id(data["scene_id"])
    purpose = expect_type(data["purpose"], str, path="purpose", error_code=_CODE)
    waypoints = expect_type(data["waypoints"], list, path="waypoints", error_code=_CODE)
    times = data.get("times")
    if times is not None:
        times = expect_type(times, list, path="times", error_code=ErrorCode.INVALID_TIMING)
    provenance = _provenance(data["provenance"])

    scene_path = (file.resolve().parent / scene_rel).resolve()
    model_id = compute_model_id()
    joint_path = JointPath(
        path_id=path_id,
        model_id=model_id,
        scene_id=scene_id,
        waypoints=waypoints,
        provenance=provenance,
        purpose=purpose,
        times=times,
        scene_path=scene_path,
    )

    actual = compute_scene_id(load_scene(scene_path), model_id)
    if actual != scene_id:
        raise CoreError(
            ErrorCode.MODEL_SCENE_MISMATCH,
            f"scene file {scene_rel} has scene_id {actual}, path file says {scene_id}",
            field="scene_id",
        )
    return joint_path


def validate_path(path: JointPath, scene: Scene) -> None:
    """실행할 장면과 모델·장면 ID가 같은지(``MODEL_SCENE_MISMATCH``), waypoint가 관절 한계 안인지(``OUT_OF_RANGE``) 확인한다.

    관절 한계는 원본 MJCF에서 읽은 값이고 경계를 포함한다(1단계 spec FR-016, 잘라내지 않음).
    """
    check_ids(path.model_id, path.scene_id, expected_model_id=scene.model_id, expected_scene_id=scene.scene_id)
    limits = _joint_ranges()
    lo, hi = limits[:, 0], limits[:, 1]
    bad = np.argwhere((path.waypoints < lo) | (path.waypoints > hi))
    if bad.size:
        i, j = (int(x) for x in bad[0])
        raise CoreError(
            ErrorCode.OUT_OF_RANGE,
            f"joint value {path.waypoints[i, j]!r} outside [{lo[j]!r}, {hi[j]!r}]",
            field=f"waypoints[{i}][{j}]",
        )


# ---------------------------------------------------------------------------
# 시간표와 참조 (research R6)
# ---------------------------------------------------------------------------


def build_timetable(path: JointPath, rule: TimetableRule | None) -> Timetable:
    """경로의 ``times``가 있으면 그대로(``source = path``), 없으면 ``rule``로 만든다(``source = rule``).

    둘 다 없으면 ``INVALID_CONFIG``(data-model §TimetableRule). 규칙: ``t_0 = 0``,
    ``t_{i+1} = t_i + max(max_j |q_{i+1,j} − q_{i,j}| / max_joint_speed_rad_s, min_segment_s)``.
    """
    if path.times is not None:
        return Timetable(times=path.times, source=TimetableSource.PATH)
    if rule is None:
        raise CoreError(
            ErrorCode.INVALID_CONFIG,
            f"path {path.path_id!r} has no times and no timetable rule was given",
            field="timetable_rule",
        )
    if not isinstance(rule, TimetableRule):
        raise CoreError(ErrorCode.INVALID_CONFIG, f"expected TimetableRule, got {type(rule).__name__}", field="timetable_rule")
    times = [0.0]
    for i in range(len(path.waypoints) - 1):
        delta = float(np.max(np.abs(path.waypoints[i + 1] - path.waypoints[i])))
        times.append(times[-1] + max(delta / rule.max_joint_speed_rad_s, rule.min_segment_s))
    return Timetable(times=times, source=TimetableSource.RULE, rule=rule)


def reference_at(path: JointPath, timetable: Timetable, t: float) -> np.ndarray:
    """참조 관절 상태 ``q_ref(t)`` [rad] (읽기 전용 float64 (6,)).

    ``t ∈ [times[i], times[i+1]]``에서 ``waypoints[i] → waypoints[i+1]`` 선형 보간, ``t ≥ duration``이면 마지막 waypoint.
    waypoint 시간에서는 그 waypoint 값을 그대로 돌려준다. ``t``가 음수·비유한이면 ``INVALID_INPUT``.
    """
    if isinstance(t, bool) or not isinstance(t, (int, float, np.integer, np.floating)) or not math.isfinite(float(t)):
        raise CoreError(ErrorCode.INVALID_INPUT, f"time must be a finite real number, got {t!r}", field="t")
    t = float(t)
    if t < 0.0:
        raise CoreError(ErrorCode.INVALID_INPUT, f"time must not be negative, got {t}", field="t")
    times = timetable.times
    if len(times) != len(path.waypoints):
        raise CoreError(
            ErrorCode.INVALID_INPUT,
            f"timetable has {len(times)} times but path has {len(path.waypoints)} waypoints",
            field="timetable",
        )
    if t >= timetable.duration_s:
        q = path.waypoints[-1]
    else:
        i = int(np.searchsorted(times, t, side="right")) - 1  # times[i] ≤ t < times[i+1]
        if t == times[i]:
            q = path.waypoints[i]
        else:
            alpha = (t - times[i]) / (times[i + 1] - times[i])
            q = path.waypoints[i] + alpha * (path.waypoints[i + 1] - path.waypoints[i])
    out = np.array(q, dtype=np.float64, copy=True)
    out.flags.writeable = False
    return out


# ---------------------------------------------------------------------------
# 내부 도구
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _joint_ranges() -> np.ndarray:
    return load_robot_model().joint_ranges


def _scene_id(value: Any) -> SceneId:
    text = expect_type(value, str, path="scene_id", error_code=_CODE)
    try:
        return SceneId(text)
    except CoreError as exc:
        raise CoreError(_CODE, exc.message, field="scene_id") from None


def _provenance(raw: Any) -> PathProvenance:
    prov = check_keys(raw, allowed=_PROV_KEYS, required=_PROV_REQUIRED, path="provenance", error_code=_CODE)
    for key in ("kind", "author", "basis", "source_case", "trace_ref"):
        if key in prov and prov[key] is not None:
            expect_type(prov[key], str, path=f"provenance.{key}", error_code=_CODE)
    approval = None
    if prov.get("approval") is not None:
        appr = check_keys(
            prov["approval"],
            allowed=_APPROVAL_KEYS,
            required=_APPROVAL_KEYS,
            path="provenance.approval",
            error_code=_CODE,
        )
        approval = PathApproval(
            approved_by=appr["approved_by"],
            approved_on=appr["approved_on"],
            scope=appr["scope"],
            revalidation_ref=appr["revalidation_ref"],
            min_distance_m=appr["min_distance_m"],
        )
    return PathProvenance(
        kind=prov["kind"],
        author=prov["author"],
        created_on=prov["created_on"],
        basis=prov["basis"],
        source_case=prov.get("source_case"),
        approval=approval,
        trace_ref=prov.get("trace_ref"),
    )


