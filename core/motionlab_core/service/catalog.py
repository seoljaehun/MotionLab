"""장면·경로·Benchmark 목록 (specs/003-windows-integration/data-model.md §CatalogScene, §CatalogPath).

Benchmark 자산은 파일로만 읽고 ``motionlab_benchmark``를 import하지 않는다(research R5).
"""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from motionlab_protocol.messages import ProtocolCode

from ..contracts import JointPath, SceneDefinition
from ..errors import CoreError, ErrorCode
from ..model import compute_model_id
from ..paths import load_path
from ..scene import compute_scene_id, load_scene
from ..yaml_io import load_yaml
from .config import BenchmarkConfig, ServiceConfig

Error = dict[str, str]


class RequestError(Exception):
    """A refused request, carrying a Core or protocol code for the response."""

    def __init__(self, code: str, message: str, field: str | None = None) -> None:
        super().__init__(f"[{code}] {message}")
        self.code, self.message, self.field = str(code), message, field


@dataclass(frozen=True)
class CatalogScene:
    key: str
    title: str
    source: str  # scenes | benchmark
    scene_id: str | None = None
    definition: SceneDefinition | None = None
    error: Error | None = None
    benchmark: dict[str, Any] | None = None
    path_ids: tuple[str, ...] = ()

    def message(self) -> dict[str, Any]:
        return dict(key=self.key, title=self.title, source=self.source, scene_id=self.scene_id, error=self.error,
                    benchmark=self.benchmark, path_ids=list(self.path_ids))


@dataclass(frozen=True)
class CatalogPath:
    path_id: str
    file: Path
    path: JointPath | None = None
    error: Error | None = None

    @property
    def scene_id(self) -> str | None:
        return None if self.path is None else str(self.path.scene_id)

    @property
    def purpose(self) -> str | None:
        return None if self.path is None else self.path.purpose.value

    @property
    def kind(self) -> str | None:
        return None if self.path is None else self.path.provenance.kind.value

    @property
    def approved(self) -> bool:
        return self.path is not None and self.path.provenance.approval is not None

    @property
    def source_case(self) -> str | None:
        return None if self.path is None else self.path.provenance.source_case

    @property
    def waypoint_count(self) -> int | None:
        return None if self.path is None else len(self.path.waypoints)

    def message(self) -> dict[str, Any]:
        return dict(path_id=self.path_id, scene_id=self.scene_id, purpose=self.purpose, kind=self.kind,
                    approved=self.approved, source_case=self.source_case, waypoint_count=self.waypoint_count,
                    error=self.error)


@dataclass(frozen=True)
class Catalog:
    scenes: tuple[CatalogScene, ...]
    paths: tuple[CatalogPath, ...]

    def scene(self, key: str) -> CatalogScene:
        return _usable((scene for scene in self.scenes if scene.key == key), "scene", key)

    def path(self, path_id: str) -> CatalogPath:
        return _usable((path for path in self.paths if path.path_id == path_id), "path", path_id)

    def message(self) -> dict[str, Any]:
        return dict(scenes=[scene.message() for scene in self.scenes], paths=[path.message() for path in self.paths])


def _usable(matches: Iterable[Any], kind: str, name: str) -> Any:
    entry = next(iter(matches), None)
    field = "key" if kind == "scene" else "path_id"
    if entry is None:
        raise RequestError(ProtocolCode.NOT_FOUND, f"{kind} {name!r} is not in the catalog", field)
    if entry.error is not None:
        raise RequestError(entry.error["code"], entry.error["message"], field)
    return entry


def load_catalog(config: ServiceConfig) -> Catalog:
    """Read every configured asset, keeping unusable entries visible with their error."""
    paths = [entry for folder in config.path_dirs for entry in _path_entries(folder)]
    scenes = [entry for folder in config.scene_dirs for entry in _scene_entries(folder)]
    if config.benchmark is not None:
        paths += _path_entries(config.benchmark.paths)
        scenes += _benchmark_entries(config.benchmark)

    paths = _reject_duplicate_paths(paths)
    scenes = _unique_scene_keys(scenes)
    grouped: dict[str, list[str]] = {}
    for path in paths:
        if path.error is None:
            grouped.setdefault(path.scene_id, []).append(path.path_id)
    return Catalog(
        tuple(replace(scene, path_ids=tuple(grouped.get(scene.scene_id, ()))) for scene in scenes), tuple(paths))


def _error(exc: CoreError) -> Error:
    message = f"{exc.field}: {exc.message}" if exc.field else exc.message
    return dict(code=exc.code.value, message=message)


def _files(folder: Path) -> list[Path]:
    """A missing folder is returned itself, so reading it reports an error entry."""
    return sorted(folder.glob("*.yaml")) if folder.is_dir() else [folder]


def _declared(file: Path, field: str) -> str | None:
    """The name written in an otherwise unusable file, if it can be read."""
    try:
        value = load_yaml(file, error_code=ErrorCode.INVALID_INPUT)[field]
    except (CoreError, LookupError, TypeError):
        return None
    return value if isinstance(value, str) and value else None


def _scene_fields(load: Callable[[], SceneDefinition]) -> dict[str, Any]:
    try:
        definition = load()
        return dict(definition=definition, scene_id=str(compute_scene_id(definition, compute_model_id())))
    except CoreError as exc:
        return dict(error=_error(exc))


def _scene_entries(folder: Path) -> list[CatalogScene]:
    entries = []
    for file in _files(folder):
        fields = _scene_fields(lambda: load_scene(file))
        name = fields["definition"].name if "definition" in fields else _declared(file, "name")
        key, title = (f"scene/{name}", name) if name else (f"file/{file.name}", file.name)
        entries.append(CatalogScene(key, title, "scenes", **fields))
    return entries


def _unique_scene_keys(scenes: list[CatalogScene]) -> list[CatalogScene]:
    """Scenes sharing a key are all unusable, as either choice would be a guess."""
    counts = Counter(scene.key for scene in scenes)
    used: Counter[str] = Counter()
    result = []
    for scene in scenes:
        if counts[scene.key] > 1:
            used[scene.key] += 1
            error = scene.error or dict(code=ErrorCode.INVALID_SCENE.value,
                                        message=f"{scene.key!r} is defined more than once")
            scene = replace(scene, key=f"{scene.key}#{used[scene.key]}", definition=None, scene_id=None, error=error)
        result.append(scene)
    return result


def _path_entries(folder: Path) -> list[CatalogPath]:
    entries = []
    for file in _files(folder):
        try:
            path = load_path(file)
            entries.append(CatalogPath(path.path_id, file, path))
        except CoreError as exc:
            name = _declared(file, "path_id") or f"file/{file.name}"
            entries.append(CatalogPath(name, file, error=_error(exc)))
    return entries


def _reject_duplicate_paths(paths: list[CatalogPath]) -> list[CatalogPath]:
    counts = Counter(path.path_id for path in paths)
    return [
        path if counts[path.path_id] == 1 else replace(path, error=dict(
            code=ErrorCode.INVALID_PATH.value, message=f"path_id {path.path_id!r} is defined more than once"))
        for path in paths
    ]


def _benchmark_entries(config: BenchmarkConfig) -> list[CatalogScene]:
    try:
        data = load_yaml(config.cases, error_code=ErrorCode.INVALID_CONFIG)
        cases = data.get("cases") if isinstance(data, dict) else None
        if not isinstance(cases, list):
            raise CoreError(ErrorCode.INVALID_CONFIG, f"{config.cases} has no case list", field="cases")
        rows = _revalidation(config.revalidation)
    except CoreError as exc:
        name = config.cases.name
        return [CatalogScene(f"file/{name}", name, "benchmark", error=_error(exc))]
    return [_benchmark_entry(config.cases, index, case, rows) for index, case in enumerate(cases)]


def _revalidation(file: Path) -> dict[str, dict[str, str]]:
    try:
        with file.open(encoding="utf-8", newline="") as stream:
            return {row["case_id"]: row for row in csv.DictReader(stream)}
    except (OSError, UnicodeDecodeError, csv.Error, KeyError) as exc:
        raise CoreError(ErrorCode.INVALID_CONFIG, f"cannot read {file}: {exc}", field="revalidation") from exc


def _benchmark_entry(cases_file: Path, index: int, case: Any, rows: dict[str, dict[str, str]]) -> CatalogScene:
    case_id = case.get("case_id") if isinstance(case, dict) else None
    if not isinstance(case_id, str) or not case_id:
        error = dict(code=ErrorCode.INVALID_SCENE.value, message=f"cases[{index}] has no case_id")
        return CatalogScene(f"file/{cases_file.name}[{index}]", f"cases[{index}]", "benchmark", error=error)

    row = rows.get(case_id)

    def load() -> SceneDefinition:
        if not isinstance(case.get("scene_file"), str):
            raise CoreError(ErrorCode.INVALID_SCENE, f"case {case_id} has no scene file", field="scene_file")
        definition = load_scene(cases_file.parent / case["scene_file"])
        if row is None:
            raise CoreError(ErrorCode.INVALID_SCENE, f"case {case_id} has no revalidation result")
        actual = str(compute_scene_id(definition, compute_model_id()))
        if row.get("core_scene_id") != actual:
            raise CoreError(ErrorCode.MODEL_SCENE_MISMATCH,
                            f"revalidated {row.get('core_scene_id')!r}, but the scene file is {actual}")
        return definition

    benchmark = None if row is None else dict(
        comparison=row.get("comparison"), reason_code=row.get("reason_code") or None, reason=row.get("reason") or None,
        uses=[use for use in (row.get("uses") or "").split(";") if use],
        q_start=case.get("q_start"), q_goal=case.get("q_goal"))
    return CatalogScene(f"case/{case_id}", case_id, "benchmark", benchmark=benchmark, **_scene_fields(load))
