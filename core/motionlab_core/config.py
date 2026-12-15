"""허용차·충돌 정책 설정 읽기.

값은 설정 파일 한 곳에만 둔다(specs/001-core-foundation/research.md R14):
- ``configs/validation/tolerances.yaml``: 검증 허용차
- ``configs/collision/default.yaml``: 충돌·유효 판정 정책(contracts/collision-policy.md)
- ``configs/runs/*.yaml``: 실행 설정(contracts/run-config-and-records.md §실행 설정)

키는 엄격하게 확인하고(알 수 없는 키·중복 키·빠진 키·타입 불일치), 수치는 유한한 양수여야 한다.
위반은 ``CoreError(INVALID_CONFIG)``다.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .contracts import JOINT_COUNT, JOINT_NAMES
from .errors import CoreError, ErrorCode
from .yaml_io import check_keys, expect_type, join_path, load_yaml

__all__ = [
    "DEFAULT_COLLISION_POLICY_PATH",
    "DEFAULT_TOLERANCES_PATH",
    "REPO_ROOT",
    "ActuatorResponseTolerance",
    "CollisionPolicyConfig",
    "RunConfig",
    "Tolerances",
    "load_collision_policy",
    "load_run_config",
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


def load_collision_policy(
    path: str | Path = DEFAULT_COLLISION_POLICY_PATH, *, content: bytes | None = None,
) -> CollisionPolicyConfig:
    data = load_yaml(path, error_code=_CODE, content=content)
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
    replay_final_reach_tolerance_rad: float  # specs/002-benchmark-path-execution/research.md R13
    replay_settle_s: float
    replay_max_joint_speed_rad_s: float
    replay_min_segment_s: float
    replay_min_clearance_m: float
    source: str = ""
    windows_min_display_updates_hz: float | None = None
    windows_max_command_reflect_s: float | None = None
    windows_max_disconnect_display_s: float | None = None
    windows_tcp_position_m: float | None = None
    windows_tcp_rotation_rad: float | None = None
    windows_realtime_ratio_tolerance: float | None = None


_TOLERANCE_GROUPS: Mapping[str, tuple[str, ...]] = {
    "fk": ("position_m", "orientation_rad"),
    "jacobian": ("abs", "fd_step_rad"),
    "roundtrip": ("abs",),
    "inverse_forward": ("accel_rad_s2",),
    "gravity_torque": ("nm",),
    "distance": ("m",),
    "contact": ("consistency_nm",),
    "replay": ("final_reach_tolerance_rad", "settle_s", "max_joint_speed_rad_s", "min_segment_s", "min_clearance_m"),
    "windows": (
        "min_display_updates_hz", "max_command_reflect_s", "max_disconnect_display_s",
        "tcp_position_m", "tcp_rotation_rad", "realtime_ratio_tolerance",
    ),
}
_ACTUATOR_KEYS = ("joint", "step_rad", "duration_s", "max_error_ratio")


def load_tolerances(path: str | Path = DEFAULT_TOLERANCES_PATH) -> Tolerances:
    data = load_yaml(path, error_code=_CODE)
    top = (*_TOLERANCE_GROUPS, "determinism", "actuator_response")
    # Earlier headless configurations can omit the Windows group.
    check_keys(data, allowed=top, required=tuple(key for key in top if key != "windows"), error_code=_CODE)

    values: dict[str, Any] = {}
    for group, keys in _TOLERANCE_GROUPS.items():
        if group not in data:
            continue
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
# 실행 설정
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RunConfig:
    """``configs/runs/*.yaml`` (contracts/run-config-and-records.md §실행 설정).

    경로는 설정 파일이 있는 폴더 기준으로 푼 절대 경로다(작업 폴더와 무관).
    """

    scene: Path
    collision_policy: Path
    output_dir: Path  # 기록 상위 폴더. 기본값 없음(research R12)
    steps: int  # ≥ 1
    actuator_targets: tuple[float, ...] | None  # (6,) rad. None이면 장면 초기 관절 상태
    timeseries: bool = False
    timeseries_every: int = 1  # ≥ 1
    seed: int = 0  # 기록용. 계산은 난수를 쓰지 않는다
    source: Path | None = None  # 읽은 설정 파일(절대 경로)


_RUN_REQUIRED = ("scene", "collision_policy", "output_dir", "steps")
_RUN_KEYS = (*_RUN_REQUIRED, "actuator_targets", "timeseries", "timeseries_every", "seed")


def load_run_config(path: str | Path) -> RunConfig:
    """실행 설정을 읽는다. 위반은 실행 전에 ``CoreError(INVALID_CONFIG)``다(CLI 종료 코드 2)."""
    source = Path(path).resolve()
    data = load_yaml(source, error_code=_CODE)
    check_keys(data, allowed=_RUN_KEYS, required=_RUN_REQUIRED, error_code=_CODE)
    base = source.parent

    timeseries = data.get("timeseries", False)
    if not isinstance(timeseries, bool):
        raise CoreError(_CODE, f"expected bool, got {type(timeseries).__name__}", field="timeseries")
    seed = expect_type(data.get("seed", 0), int, path="seed", error_code=_CODE)
    targets = data.get("actuator_targets")

    return RunConfig(
        scene=_path(data, "scene", base),
        collision_policy=_path(data, "collision_policy", base),
        output_dir=_path(data, "output_dir", base),
        steps=_positive_int(data, "steps", None),
        actuator_targets=None if targets is None else _actuator_targets(targets),
        timeseries=timeseries,
        timeseries_every=_positive_int(data, "timeseries_every", None) if "timeseries_every" in data else 1,
        seed=seed,
        source=source,
    )


def _path(mapping: Mapping[str, Any], key: str, base: Path) -> Path:
    value = expect_type(mapping[key], str, path=key, error_code=_CODE)
    if not value.strip():
        raise CoreError(_CODE, "must not be empty", field=key)
    p = Path(value).expanduser()
    return p if p.is_absolute() else (base / p).resolve()


def _actuator_targets(raw: Any) -> tuple[float, ...]:
    """6개 유한 실수, 원본 로봇 ``ctrlrange`` 안(경계 포함, 잘라내지 않음 — FR-016과 같은 규칙)."""
    field = "actuator_targets"
    if not isinstance(raw, list) or len(raw) != JOINT_COUNT:
        raise CoreError(_CODE, f"expected a list of {JOINT_COUNT} numbers", field=field)
    values = tuple(_target_value(v, i) for i, v in enumerate(raw))
    from .model import load_robot_model  # MuJoCo 모델 컴파일은 목표가 있을 때만

    ranges = load_robot_model().ctrl_ranges
    for i, v in enumerate(values):
        lo, hi = float(ranges[i, 0]), float(ranges[i, 1])
        if not lo <= v <= hi:
            raise CoreError(
                _CODE, f"{JOINT_NAMES[i]} target {v} outside ctrlrange [{lo}, {hi}]", field=join_path(field, i)
            )
    return values


def _target_value(value: Any, index: int) -> float:
    path = join_path("actuator_targets", index)
    v = expect_type(value, float, path=path, error_code=_CODE)
    if not math.isfinite(v):
        raise CoreError(_CODE, f"must be finite, got {v}", field=path)
    return v


# ---------------------------------------------------------------------------
# 내부 도구
# ---------------------------------------------------------------------------


def _finite(mapping: Mapping[str, Any], key: str, parent: str | None) -> float:
    path = join_path(parent, key)
    try:
        value = expect_type(mapping[key], float, path=path, error_code=_CODE)
    except OverflowError as exc:
        raise CoreError(_CODE, "must be finite", field=path) from exc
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
