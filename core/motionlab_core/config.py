"""허용차·충돌 정책 설정 읽기.

값은 설정 파일 한 곳에만 둔다(specs/001-core-foundation/research.md R14):
- ``configs/validation/tolerances.yaml``: 검증 허용차
- ``configs/collision/default.yaml``: 충돌·유효 판정 정책(contracts/collision-policy.md)

키는 엄격하게 확인하고(알 수 없는 키·중복 키·빠진 키·타입 불일치), 수치는 유한한 양수여야 한다.
위반은 ``CoreError(INVALID_CONFIG)``다.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .contracts import JOINT_NAMES
from .errors import CoreError, ErrorCode
from .yaml_io import check_keys, expect_type, join_path, load_yaml

__all__ = [
    "DEFAULT_COLLISION_POLICY_PATH",
    "DEFAULT_TOLERANCES_PATH",
    "REPO_ROOT",
    "ActuatorResponseTolerance",
    "CollisionPolicyConfig",
    "Tolerances",
    "load_collision_policy",
    "load_tolerances",
]

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOLERANCES_PATH = REPO_ROOT / "configs" / "validation" / "tolerances.yaml"
DEFAULT_COLLISION_POLICY_PATH = REPO_ROOT / "configs" / "collision" / "default.yaml"

_CODE = ErrorCode.INVALID_CONFIG


# ---------------------------------------------------------------------------
# 충돌 정책
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CollisionPolicyConfig:
    margin_m: float  # ≥ 0. 거리 ≤ margin이면 무효
    max_joint_step_rad: float  # > 0
    max_samples: int  # > 0
    distance_report_max_m: float  # > margin_m
    source: str = ""  # 읽은 파일 경로(기록용)


def load_collision_policy(path: str | Path = DEFAULT_COLLISION_POLICY_PATH) -> CollisionPolicyConfig:
    data = load_yaml(path, error_code=_CODE)
    keys = ("margin_m", "max_joint_step_rad", "max_samples", "distance_report_max_m")
    check_keys(data, allowed=keys, required=keys, error_code=_CODE)
    # margin 0은 허용한다(collision-policy.md §단일 상태 판정 경계: margin = 0이면 맞닿음과 침투만 무효).
    margin = _number(data, "margin_m", None, allow_zero=True)
    report_max = _number(data, "distance_report_max_m", None)
    if report_max <= margin:
        # 잘린 거리가 margin 이하로 보고되면 판정과 보고가 어긋나므로 거절한다.
        raise CoreError(_CODE, f"must be greater than margin_m ({margin})", field="distance_report_max_m")
    return CollisionPolicyConfig(
        margin_m=margin,
        max_joint_step_rad=_number(data, "max_joint_step_rad", None),
        max_samples=_positive_int(data, "max_samples", None),
        distance_report_max_m=report_max,
        source=str(path),
    )


# ---------------------------------------------------------------------------
# 허용차
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ActuatorResponseTolerance:
    joint: str  # JOINT_NAMES 중 하나
    step_rad: float  # 목표 계단 입력 크기(0 아님)
    duration_s: float  # > 0
    max_error_ratio: float  # 0 < ratio < 1, 엄격 부등호로 판정


@dataclass(frozen=True)
class Tolerances:
    """``configs/validation/tolerances.yaml``의 값. 필드 이름은 ``<묶음>_<키>``다."""

    fk_position_m: float
    fk_orientation_rad: float
    jacobian_abs: float
    jacobian_fd_step_rad: float
    roundtrip_abs: float
    inverse_forward_accel_rad_s2: float
    gravity_torque_nm: float
    distance_m: float
    determinism: str  # "exact"
    actuator_response: ActuatorResponseTolerance
    contact_consistency_nm: float
    source: str = ""


_TOLERANCE_GROUPS: Mapping[str, tuple[str, ...]] = {
    "fk": ("position_m", "orientation_rad"),
    "jacobian": ("abs", "fd_step_rad"),
    "roundtrip": ("abs",),
    "inverse_forward": ("accel_rad_s2",),
    "gravity_torque": ("nm",),
    "distance": ("m",),
    "contact": ("consistency_nm",),
}
_ACTUATOR_KEYS = ("joint", "step_rad", "duration_s", "max_error_ratio")


def load_tolerances(path: str | Path = DEFAULT_TOLERANCES_PATH) -> Tolerances:
    data = load_yaml(path, error_code=_CODE)
    top = (*_TOLERANCE_GROUPS, "determinism", "actuator_response")
    check_keys(data, allowed=top, required=top, error_code=_CODE)

    values: dict[str, Any] = {}
    for group, keys in _TOLERANCE_GROUPS.items():
        sub = check_keys(data[group], allowed=keys, required=keys, path=group, error_code=_CODE)
        for key in keys:
            values[f"{group}_{key}"] = _number(sub, key, group)

    determinism = expect_type(data["determinism"], str, path="determinism", error_code=_CODE)
    if determinism != "exact":
        # 결정성은 허용차가 아니라 완전 일치다(research R14). 양수 검사 대상이 아니다.
        raise CoreError(_CODE, f"only 'exact' is supported, got {determinism!r}", field="determinism")

    ar = check_keys(
        data["actuator_response"], allowed=_ACTUATOR_KEYS, required=_ACTUATOR_KEYS, path="actuator_response", error_code=_CODE
    )
    joint = expect_type(ar["joint"], str, path="actuator_response.joint", error_code=_CODE)
    if joint not in JOINT_NAMES:
        raise CoreError(_CODE, f"unknown joint {joint!r}; expected one of {list(JOINT_NAMES)}", field="actuator_response.joint")
    step = _finite(ar, "step_rad", "actuator_response")
    if step == 0.0:
        raise CoreError(_CODE, "must not be zero", field="actuator_response.step_rad")
    ratio = _number(ar, "max_error_ratio", "actuator_response")
    if ratio >= 1.0:
        raise CoreError(_CODE, f"must be less than 1, got {ratio}", field="actuator_response.max_error_ratio")

    return Tolerances(
        **values,
        determinism=determinism,
        actuator_response=ActuatorResponseTolerance(
            joint=joint,
            step_rad=step,
            duration_s=_number(ar, "duration_s", "actuator_response"),
            max_error_ratio=ratio,
        ),
        source=str(path),
    )


# ---------------------------------------------------------------------------
# 내부 도구
# ---------------------------------------------------------------------------


def _finite(mapping: Mapping[str, Any], key: str, parent: str | None) -> float:
    path = join_path(parent, key)
    value = expect_type(mapping[key], float, path=path, error_code=_CODE)
    if not math.isfinite(value):
        raise CoreError(_CODE, f"must be finite, got {value}", field=path)
    return value


def _number(mapping: Mapping[str, Any], key: str, parent: str | None, *, allow_zero: bool = False) -> float:
    value = _finite(mapping, key, parent)
    if value < 0.0 or (value == 0.0 and not allow_zero):
        rule = "non-negative" if allow_zero else "positive"
        raise CoreError(_CODE, f"must be {rule}, got {value}", field=join_path(parent, key))
    return value


def _positive_int(mapping: Mapping[str, Any], key: str, parent: str | None) -> int:
    path = join_path(parent, key)
    value = expect_type(mapping[key], int, path=path, error_code=_CODE)
    if value <= 0:
        raise CoreError(_CODE, f"must be positive, got {value}", field=path)
    return value
