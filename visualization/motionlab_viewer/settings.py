"""앱 TOML 설정 (specs/003-windows-integration/contracts/viewer.md §실행)."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from dataclasses import dataclass, fields
from math import isfinite
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[2] / "configs" / "visualization" / "default.toml"


class SettingsError(ValueError):
    pass


@dataclass(frozen=True)
class CameraSettings:
    azimuth: float
    elevation: float
    distance: float
    lookat: tuple[float, float, float]


@dataclass(frozen=True)
class ViewerSettings:
    host: str
    port: int
    connect_timeout_s: float
    retry_interval_s: float
    max_fps: float
    shadows: bool
    reflections: bool
    msaa: int
    camera: CameraSettings


def _number(value: Any) -> bool:
    return type(value) in (int, float) and isfinite(value)


def _positive(value: Any) -> bool:
    return _number(value) and value > 0


def _boolean(value: Any) -> bool:
    return type(value) is bool


_Rule = tuple[Callable[[Any], bool], str]
_POSITIVE: _Rule = (_positive, "must be a finite number > 0")
_NUMBER: _Rule = (_number, "must be a finite number")
_BOOLEAN: _Rule = (_boolean, "must be true or false")
_RULES: dict[str, _Rule] = {
    "host": (lambda value: isinstance(value, str) and bool(value.strip()), "must be a non-empty string"),
    "port": (lambda value: type(value) is int and 1 <= value <= 65535, "must be an integer within 1-65535"),
    "connect_timeout_s": _POSITIVE,
    "retry_interval_s": _POSITIVE,
    "max_fps": _POSITIVE,
    "shadows": _BOOLEAN,
    "reflections": _BOOLEAN,
    "msaa": (lambda value: type(value) is int and 0 <= value <= 16, "must be an integer within 0-16"),
    "camera": (lambda value: isinstance(value, dict), "must be a table"),
    "camera.azimuth": _NUMBER,
    "camera.elevation": _NUMBER,
    "camera.distance": _POSITIVE,
    "camera.lookat": (lambda value: isinstance(value, list) and len(value) == 3 and all(map(_number, value)),
                      "must be three finite numbers"),
}


def _table(data: dict[str, Any], kind: type, prefix: str = "") -> dict[str, Any]:
    names = [field.name for field in fields(kind)]
    for key in data:
        if key not in names:
            raise SettingsError(f"{prefix}{key}: unknown key")
    for name in names:
        if name not in data:
            raise SettingsError(f"{prefix}{name}: missing")
        check, message = _RULES[prefix + name]
        if not check(data[name]):
            raise SettingsError(f"{prefix}{name}: {message}, got {data[name]!r}")
    return data


def load_settings(path: str | Path = DEFAULT_SETTINGS_PATH) -> ViewerSettings:
    try:
        with Path(path).open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, ValueError) as exc:
        raise SettingsError(f"cannot read {path}: {exc}") from exc
    data = _table(data, ViewerSettings)
    camera = _table(data["camera"], CameraSettings, "camera.")
    return ViewerSettings(**{**data, "camera": CameraSettings(**{**camera, "lookat": tuple(camera["lookat"])})})
