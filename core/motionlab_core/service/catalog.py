"""장면·경로·Benchmark 목록 (specs/003-windows-integration/data-model.md §CatalogScene, §CatalogPath).

Benchmark 사례는 공식 카탈로그 모듈(``motionlab_core.benchmark_catalog``)로만 읽는다. 제작 도구와 OMPL을 import하지 않는다
(specs/005-benchmark-case-generation research R3·R11·R12, contracts/catalog-protocol.md).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from motionlab_protocol.messages import ProtocolCode

from ..benchmark_catalog import BenchmarkCaseEntry, BenchmarkCatalog, load_benchmark_catalog
from ..contracts import JointPath, SceneDefinition
from ..errors import CoreError, ErrorCode
from ..model import compute_model_id
from ..paths import load_path
from ..scene import compute_scene_id, load_scene
from ..yaml_io import load_yaml
from .config import ServiceConfig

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
    case: dict[str, Any] | None = None  # scene 메시지의 case 필드(Benchmark 사례만)
    appearance: dict[str, list[float]] | None = None  # 장애물 이름 → RGBA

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
    benchmark: dict[str, Any] | None = None  # welcome.catalog.benchmark

    def scene(self, key: str) -> CatalogScene:
        return _usable((scene for scene in self.scenes if scene.key == key), "scene", key)

    def path(self, path_id: str) -> CatalogPath:
        return _usable((path for path in self.paths if path.path_id == path_id), "path", path_id)

    def message(self) -> dict[str, Any]:
        benchmark = self.benchmark or dict(types=[], show_review=False)
        return dict(scenes=[scene.message() for scene in self.scenes], paths=[path.message() for path in self.paths],
                    benchmark=benchmark)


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
    grouped: dict[str, list[str]] = {}
    for path in paths:
        if path.error is None:
            grouped.setdefault(path.scene_id, []).append(path.path_id)
    scenes = [replace(scene, path_ids=tuple(grouped.get(scene.scene_id, ()))) for scene in scenes]

    benchmark = None
    if config.benchmark is not None:
        settings = config.benchmark
        review = settings.review if settings.show_review else None
        cases = load_benchmark_catalog(settings.catalog, review, collision_policy=config.collision_policy,
                                       tolerances=config.tolerances)
        for entry in cases.entries:
            scene, case_paths = _benchmark_entry(entry)
            scenes.append(scene)
            paths += case_paths
        benchmark = _benchmark_summary(cases, settings.show_review)

    paths = _reject_duplicate_paths(paths)
    unusable = {path.path_id for path in paths if path.error is not None}
    scenes = [scene if not set(scene.path_ids) & unusable
              else replace(scene, path_ids=tuple(p for p in scene.path_ids if p not in unusable))
              for scene in _unique_scene_keys(scenes)]
    return Catalog(tuple(scenes), tuple(paths), benchmark)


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


def _benchmark_entry(entry: BenchmarkCaseEntry) -> tuple[CatalogScene, list[CatalogPath]]:
    """사례 하나를 장면 항목 하나와 그 경로 두 개로 바꾼다. 경로는 그 사례에만 속한다(path_ids)."""
    title = entry.display_name or entry.key
    if entry.error is not None:
        return CatalogScene(entry.key, title, "benchmark", error=_error(entry.error), benchmark=entry.summary()), []
    case_input, reference = entry.case_input(), entry.case_reference()
    paths = [CatalogPath(reference.reference_path.path_id, reference.reference_file, reference.reference_path),
             CatalogPath(reference.direct_path.path_id, reference.direct_file, reference.direct_path)]
    scene = CatalogScene(
        entry.key, title, "benchmark", scene_id=entry.scene_id, definition=case_input.scene,
        benchmark=entry.summary(), path_ids=entry.path_ids, case=entry.scene_case(),
        appearance={name: list(rgba) for name, rgba in entry.appearance.items()},
    )
    return scene, paths


def _benchmark_summary(cases: BenchmarkCatalog, show_review: bool) -> dict[str, Any]:
    """``welcome.catalog.benchmark``: 유형 순서와 유형별 사례 키(공식 사례 뒤 검토 후보)."""
    return dict(
        types=[dict(order=t.order, type_id=t.type_id, title=t.title,
                    case_keys=[entry.key for entry in cases.cases_of(t.type_id)]) for t in cases.types],
        show_review=show_review,
    )
