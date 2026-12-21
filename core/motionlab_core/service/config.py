"""Core 서비스 YAML 설정 (specs/003-windows-integration/contracts/service.md).

``benchmark`` 절은 specs/005-benchmark-case-generation/contracts/catalog-format.md §서비스 설정의 형식이다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config import REPO_ROOT, _number
from ..contracts import TimetableRule
from ..errors import CoreError, ErrorCode
from ..yaml_io import check_keys, expect_type, join_path, load_yaml

DEFAULT_SERVICE_CONFIG_PATH = REPO_ROOT / "configs" / "service" / "default.yaml"
_CODE = ErrorCode.INVALID_CONFIG
_REQUIRED = (
    "port", "initial_scene", "scene_dirs", "path_dirs", "collision_policy", "tolerances",
    "output_dir", "timetable", "heartbeat_s", "timeout_s", "publish_hz",
)
_BENCHMARK_KEYS = ("catalog", "review", "show_review")
_TIMETABLE_KEYS = ("rule", "max_joint_speed_rad_s", "min_segment_s")


@dataclass(frozen=True)
class BenchmarkConfig:
    catalog: Path  # 공식 카탈로그
    review: Path | None = None  # 검토 목록
    show_review: bool = False  # True이고 review가 있으면 검토 후보를 목록에 함께 보인다


@dataclass(frozen=True)
class ServiceConfig:
    port: int
    initial_scene: str
    scene_dirs: tuple[Path, ...]
    path_dirs: tuple[Path, ...]
    collision_policy: Path
    tolerances: Path
    output_dir: Path
    timetable: TimetableRule
    heartbeat_s: float
    timeout_s: float
    publish_hz: float
    benchmark: BenchmarkConfig | None = None


def _path(value: Any, base: Path, field: str) -> Path:
    name = expect_type(value, str, path=field, error_code=_CODE)
    if not name.strip():
        raise CoreError(_CODE, "must not be empty", field=field)
    try:
        return (base / Path(name).expanduser()).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise CoreError(_CODE, f"invalid path: {exc}", field=field) from exc


def _paths(raw: Mapping[str, Any], base: Path, key: str) -> tuple[Path, ...]:
    entries = expect_type(raw[key], list, path=key, error_code=_CODE)
    return tuple(_path(entry, base, join_path(key, index)) for index, entry in enumerate(entries))


def _timetable(data: Any) -> TimetableRule:
    table = check_keys(data, allowed=_TIMETABLE_KEYS, required=_TIMETABLE_KEYS, path="timetable", error_code=_CODE)
    rule = expect_type(table["rule"], str, path="timetable.rule", error_code=_CODE)
    speed = _number(table, "max_joint_speed_rad_s", "timetable")
    duration = _number(table, "min_segment_s", "timetable")
    try:
        return TimetableRule(speed, duration, rule=rule)
    except CoreError as exc:
        raise CoreError(_CODE, exc.message, field=join_path("timetable", exc.field or "rule")) from exc


def load_service_config(path: str | Path = DEFAULT_SERVICE_CONFIG_PATH) -> ServiceConfig:
    """Load config and resolve paths relative to its location."""
    source = Path(path).resolve()
    raw = check_keys(load_yaml(source, error_code=_CODE), allowed=(*_REQUIRED, "benchmark"),
                     required=_REQUIRED, error_code=_CODE)
    base = source.parent
    port = expect_type(raw["port"], int, path="port", error_code=_CODE)
    if not 1024 <= port <= 65535:
        raise CoreError(_CODE, "must be within 1024–65535", field="port")
    initial_scene = expect_type(raw["initial_scene"], str, path="initial_scene", error_code=_CODE)
    heartbeat = _number(raw, "heartbeat_s", None)
    timeout = _number(raw, "timeout_s", None)
    if timeout < 2 * heartbeat:
        raise CoreError(_CODE, "must be at least twice heartbeat_s", field="timeout_s")

    benchmark = None
    if "benchmark" in raw:
        # 이전 키(cases, revalidation, paths)는 알 수 없는 키로 거부된다(E01 활성 참조 제거).
        fields = check_keys(raw["benchmark"], allowed=_BENCHMARK_KEYS, required=("catalog",),
                            path="benchmark", error_code=_CODE)
        benchmark = BenchmarkConfig(
            catalog=_path(fields["catalog"], base, "benchmark.catalog"),
            review=None if fields.get("review") is None else _path(fields["review"], base, "benchmark.review"),
            show_review=expect_type(fields.get("show_review", False), bool, path="benchmark.show_review",
                                    error_code=_CODE),
        )

    return ServiceConfig(
        port=port,
        initial_scene=initial_scene,
        scene_dirs=_paths(raw, base, "scene_dirs"),
        path_dirs=_paths(raw, base, "path_dirs"),
        collision_policy=_path(raw["collision_policy"], base, "collision_policy"),
        tolerances=_path(raw["tolerances"], base, "tolerances"),
        output_dir=_path(raw["output_dir"], base, "output_dir"),
        timetable=_timetable(raw["timetable"]),
        heartbeat_s=heartbeat,
        timeout_s=timeout,
        publish_hz=_number(raw, "publish_hz", None),
        benchmark=benchmark,
    )
