"""외부 입력 검증 도구.

필수 필드, 배열 차원, 유한값, 관절 한계, Quaternion 노름, 모델·장면 일치를 확인하고
위반 종류마다 다른 ErrorCode를 올린다(spec FR-024, data-model.md §오류).

장면 정의 안의 형식 오류는 모두 INVALID_SCENE이어야 하므로(data-model.md §오류),
각 함수는 ``code``를 받아 모든 위반을 그 code 하나로 바꿀 수 있다.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .contracts import JOINT_COUNT, ModelId, SceneId
from .errors import CoreError, ErrorCode

__all__ = [
    "QUAT_NORM_TOL",
    "check_finite",
    "check_ids",
    "check_joint_positions",
    "check_quaternion",
    "check_range",
    "check_vector",
]

# 출처: data-model.md 공통 규칙 — Quaternion 노름이 1 ± 1e-9를 벗어나면 입력 오류
QUAT_NORM_TOL = 1e-9


def _err(default: ErrorCode, code: ErrorCode | None, message: str, name: str | None) -> CoreError:
    return CoreError(code or default, message, field=name)


def check_vector(
    value: Any,
    length: int,
    *,
    name: str | None = None,
    code: ErrorCode | None = None,
) -> np.ndarray:
    """1차원 길이 ``length``의 유한한 float64 배열(읽기 전용 사본)을 돌려준다.

    숫자로 바꿀 수 없으면 INVALID_INPUT, 모양이 다르면 DIMENSION_MISMATCH, NaN·무한대는 NON_FINITE.
    """
    if value is None:
        raise _err(ErrorCode.INVALID_INPUT, code, "required value is missing", name)
    if isinstance(value, (str, bytes)) or _has_bool(value):
        raise _err(ErrorCode.INVALID_INPUT, code, "expected real numbers", name)
    try:
        arr = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise _err(ErrorCode.INVALID_INPUT, code, f"expected real numbers: {exc}", name) from exc
    if arr.shape != (length,):
        raise _err(ErrorCode.DIMENSION_MISMATCH, code, f"expected length {length}, got shape {arr.shape}", name)
    check_finite(arr, name=name, code=code)
    arr.flags.writeable = False
    return arr


def check_finite(values: Any, *, name: str | None = None, code: ErrorCode | None = None) -> None:
    """NaN·무한대가 있으면 NON_FINITE."""
    arr = np.asarray(values, dtype=np.float64)
    bad = np.flatnonzero(~np.isfinite(arr))
    if bad.size:
        raise _err(ErrorCode.NON_FINITE, code, f"non-finite value at index {int(bad[0])}: {arr.flat[bad[0]]}", name)


def check_range(
    values: Any,
    lower: Any,
    upper: Any,
    *,
    name: str | None = None,
    code: ErrorCode | None = None,
) -> None:
    """``lower ≤ value ≤ upper``(경계 포함)이 아니면 OUT_OF_RANGE. 잘라내지 않는다(spec FR-016)."""
    v = np.asarray(values, dtype=np.float64)
    lo = np.broadcast_to(np.asarray(lower, dtype=np.float64), v.shape)
    hi = np.broadcast_to(np.asarray(upper, dtype=np.float64), v.shape)
    bad = np.flatnonzero((v < lo) | (v > hi))
    if bad.size:
        i = int(bad[0])
        raise _err(
            ErrorCode.OUT_OF_RANGE,
            code,
            f"value {v.flat[i]!r} at index {i} outside [{lo.flat[i]!r}, {hi.flat[i]!r}]",
            name,
        )


def check_joint_positions(
    value: Any,
    limits: Any,
    *,
    name: str | None = "joint_positions",
    code: ErrorCode | None = None,
) -> np.ndarray:
    """관절각 6개를 길이·유한값·관절 한계 순서로 확인한다.

    Args:
        limits: ``(6, 2)`` 배열, 행마다 ``[lower, upper]`` [rad]. 원본 MJCF에서 읽은 값(spec FR-002).
    """
    q = check_vector(value, JOINT_COUNT, name=name, code=code)
    lim = np.asarray(limits, dtype=np.float64)
    if lim.shape != (JOINT_COUNT, 2):
        raise ValueError(f"limits must have shape ({JOINT_COUNT}, 2), got {lim.shape}")
    check_range(q, lim[:, 0], lim[:, 1], name=name, code=code)
    return q


def check_quaternion(value: Any, *, name: str | None = "quaternion", code: ErrorCode | None = None) -> np.ndarray:
    """``(w, x, y, z)`` 단위 Quaternion인지 확인한다. 노름이 ``1 ± QUAT_NORM_TOL`` 밖이면 INVALID_INPUT."""
    q = check_vector(value, 4, name=name, code=code)
    norm = float(np.linalg.norm(q))
    if abs(norm - 1.0) > QUAT_NORM_TOL:
        raise _err(ErrorCode.INVALID_INPUT, code, f"quaternion norm {norm!r} is not 1 ± {QUAT_NORM_TOL}", name)
    return q


def check_ids(
    model_id: ModelId,
    scene_id: SceneId,
    *,
    expected_model_id: ModelId,
    expected_scene_id: SceneId,
    name: str | None = None,
) -> None:
    """상태·snapshot의 모델·장면 ID가 현재 장면과 다르면 MODEL_SCENE_MISMATCH."""
    if model_id != expected_model_id:
        raise CoreError(
            ErrorCode.MODEL_SCENE_MISMATCH,
            f"model_id {model_id} does not match current {expected_model_id}",
            field=name or "model_id",
        )
    if scene_id != expected_scene_id:
        raise CoreError(
            ErrorCode.MODEL_SCENE_MISMATCH,
            f"scene_id {scene_id} does not match current {expected_scene_id}",
            field=name or "scene_id",
        )


def _has_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return True
    if isinstance(value, np.ndarray):
        return value.dtype == np.bool_
    if isinstance(value, (list, tuple)):
        return any(_has_bool(v) for v in value)
    return False
