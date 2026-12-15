"""Benchmark 원본 판독 (T019, specs/002-benchmark-path-execution research R1, contracts/benchmark-trace.md §source.yaml).

- manifest는 ``source.yaml``에 적힌 경로로만 찾고, SHA-256을 승인 값과 대조한다. 원본 파일은 읽기 모드로만 연다.
- 판독 실패는 두 수준이다. manifest 없음·SHA-256 불일치·형식 식별자 불일치·금지 키 검출은 :class:`SourceError`(전체 오류)이고,
  개별 원본 파일 없음·SHA-256 불일치는 그 사례만 제외(``SOURCE_MISSING``·``SOURCE_HASH_MISMATCH``)한다.
- 공개 필드 투영 규칙은 원본 폴더의 발행 판독기 ``load_revised.py``와 같다(그 파일을 import하지는 않는다).
"""

from __future__ import annotations

import hashlib
import json
import posixpath
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from motionlab_core.config import REPO_ROOT
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.yaml_io import check_keys, expect_type, load_yaml

__all__ = [
    "FORBIDDEN_KEYS",
    "MANIFEST_SCHEMA",
    "PROJECTION_RULE",
    "PUBLIC_FUNCTIONAL_FIELDS",
    "PUBLIC_PERFORMANCE_FIELDS",
    "SourceCase",
    "SourceDataset",
    "SourceError",
    "SourceRead",
    "find_forbidden",
    "load_source",
    "read_cases",
]

MANIFEST_SCHEMA = "E1-fixture-manifest-revised-core/1"
PROJECTION_RULE = "e01-public/1"  # 아래 공개 필드 목록의 버전(research R1)

PUBLIC_PERFORMANCE_FIELDS: tuple[str, ...] = (
    "scene_id", "split_id", "construction_style", "scene", "scene_hash", "q_start", "q_goal", "start_hash",
    "goal_hash", "model_id", "model_hash", "collision_policy_id", "collision_policy_hash", "task",
)  # fmt: skip
PUBLIC_FUNCTIONAL_FIELDS: tuple[str, ...] = (
    "case_id", "family", "scene", "q_start", "q_goal", "q_rad", "status", "bracket_rad", "bracket",
    "threshold_m", "distances_m", "statuses", "min_distance_m", "collision",
)  # fmt: skip
FORBIDDEN_KEYS = frozenset(
    {"seed", "seeds", "p0", "p1", "witness", "anchors", "verification", "proof", "generation", "parent", "source"}
)

_SOURCE_KEYS = (
    "dataset_id", "manifest_path", "manifest_sha256", "manifest_schema", "projection_rule", "selection",
)  # fmt: skip
_SELECTION_KEYS = ("performance_split", "functional")
_MANIFEST_IDS = ("scene_hash", "start_hash", "goal_hash")
_CODE = ErrorCode.INVALID_CONFIG


class SourceError(Exception):
    """원본 전체를 믿을 수 없는 판독 실패. 어떤 사례도 변환하지 않는다(CLI 종료 코드 2)."""


@dataclass(frozen=True)
class SourceDataset:
    """``source.yaml`` (data-model §SourceDataset). ``read_at_utc``는 재검증 실행 기록에 남긴다."""

    dataset_id: str
    manifest_path: str  # 저장소 루트 기준 상대 경로(파일에 적힌 그대로)
    manifest_sha256: str
    manifest_schema: str
    projection_rule: str
    performance_split: str
    functional: str  # "all"
    repo_root: Path

    def __post_init__(self) -> None:
        if self.performance_split != "DEV":
            raise SourceError(f"selection.performance_split must be 'DEV', got {self.performance_split!r}")

    @property
    def manifest_file(self) -> Path:
        return self.repo_root / self.manifest_path

    def as_record(self) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "manifest_path": self.manifest_path,
            "manifest_sha256": self.manifest_sha256,
            "manifest_schema": self.manifest_schema,
            "projection_rule": self.projection_rule,
            "selection": {"performance_split": self.performance_split, "functional": self.functional},
        }


@dataclass(frozen=True)
class SourceCase:
    """판독한 사례 하나. 제외한 사례는 ``public``이 ``None``이고 ``excluded``에 (사유 코드, 설명)이 있다."""

    case_id: str
    kind: str  # performance · functional
    original_type: str  # 성능 사례 evaluation_type, 기능 사례 family
    source_path: str  # 저장소 루트 기준 상대 경로
    source_sha256: str  # manifest에 적힌 값
    ids: Mapping[str, str]  # manifest의 scene_hash·start_hash·goal_hash(있을 때)
    public: Mapping[str, Any] | None
    excluded: tuple[str, str] | None = None


@dataclass(frozen=True)
class SourceRead:
    dataset: SourceDataset
    cases: tuple[SourceCase, ...]
    file_hashes: Mapping[str, str] = field(default_factory=dict)  # 읽은 파일(저장소 루트 기준) → 읽기 전 SHA-256

    def current_hashes(self) -> dict[str, str | None]:
        """지금 다시 잰 SHA-256(파일이 없어졌으면 ``None``)."""
        result: dict[str, str | None] = {}
        for rel in self.file_hashes:
            path = self.dataset.repo_root / rel
            result[rel] = _sha256(path.read_bytes()) if path.is_file() else None
        return result

    def unchanged_after_read(self) -> bool:
        return self.current_hashes() == dict(self.file_hashes)


# ---------------------------------------------------------------------------
# source.yaml
# ---------------------------------------------------------------------------


def load_source(path: str | Path, *, repo_root: str | Path = REPO_ROOT) -> SourceDataset:
    """``source.yaml``을 읽는다. 형식 오류는 :class:`SourceError`."""
    try:
        data = load_yaml(path, error_code=_CODE)
        check_keys(data, allowed=_SOURCE_KEYS, required=_SOURCE_KEYS, error_code=_CODE)
        values = {k: expect_type(data[k], str, path=k, error_code=_CODE) for k in _SOURCE_KEYS if k != "selection"}
        selection = check_keys(
            data["selection"], allowed=_SELECTION_KEYS, required=_SELECTION_KEYS, path="selection", error_code=_CODE
        )
        split = expect_type(selection["performance_split"], str, path="selection.performance_split", error_code=_CODE)
        functional = expect_type(selection["functional"], str, path="selection.functional", error_code=_CODE)
    except CoreError as exc:
        raise SourceError(f"invalid source file {path}: {exc}") from exc
    if functional != "all":
        raise SourceError(f"{path}: selection.functional must be 'all', got {functional!r}")
    if values["projection_rule"] != PROJECTION_RULE:
        raise SourceError(f"{path}: projection_rule must be {PROJECTION_RULE!r}, got {values['projection_rule']!r}")
    return SourceDataset(
        dataset_id=values["dataset_id"],
        manifest_path=values["manifest_path"],
        manifest_sha256=values["manifest_sha256"],
        manifest_schema=values["manifest_schema"],
        projection_rule=values["projection_rule"],
        performance_split=split,
        functional=functional,
        repo_root=Path(repo_root),
    )


# ---------------------------------------------------------------------------
# 판독
# ---------------------------------------------------------------------------


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_forbidden(value: Any, path: str = "") -> list[str]:
    """금지 키(대소문자 무시)가 있는 필드 경로 목록. 중첩 매핑·목록을 모두 본다."""
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            here = f"{path}.{key}" if path else str(key)
            if str(key).lower() in FORBIDDEN_KEYS:
                found.append(here)
            found.extend(find_forbidden(item, here))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            found.extend(find_forbidden(item, f"{path}[{i}]"))
    return found


def _project(raw: Mapping[str, Any], fields: tuple[str, ...]) -> dict[str, Any]:
    return {k: raw[k] for k in fields if k in raw}


def _check_public(case_id: str, public: Mapping[str, Any]) -> None:
    found = find_forbidden(public)
    if found:
        raise SourceError(f"{case_id}: forbidden key(s) remain after public-field projection: {found}")


class _Reader:
    """manifest 기준으로 원본 파일을 읽고 읽은 파일의 SHA-256을 모은다. 같은 파일은 한 번만 읽는다."""

    def __init__(self, dataset: SourceDataset, manifest_dir: str) -> None:
        self.dataset = dataset
        self.manifest_dir = manifest_dir
        self.hashes: dict[str, str] = {}
        self._bytes: dict[str, bytes | None] = {}

    def resolve(self, ref_path: str) -> str:
        return posixpath.normpath(posixpath.join(self.manifest_dir, ref_path))

    def read(self, rel: str) -> bytes | None:
        if rel not in self._bytes:
            path = self.dataset.repo_root / rel
            try:
                with path.open("rb") as f:  # 읽기 모드로만 연다
                    data: bytes | None = f.read()
            except FileNotFoundError:
                data = None
            except OSError as exc:
                raise SourceError(f"cannot read source file {rel}: {exc}") from exc
            if data is not None:
                self.hashes[rel] = _sha256(data)
            self._bytes[rel] = data
        return self._bytes[rel]


def _excluded(base: dict[str, Any], code: str, reason: str) -> SourceCase:
    return SourceCase(**base, public=None, excluded=(code, reason))


def _check_file(reader: _Reader, rel: str, expected_sha: str) -> tuple[bytes | None, tuple[str, str] | None]:
    data = reader.read(rel)
    if data is None:
        return None, ("SOURCE_MISSING", f"source file not found: {rel}")
    actual = reader.hashes[rel]
    if actual != expected_sha:
        return None, ("SOURCE_HASH_MISMATCH", f"source file SHA-256 {actual} differs from manifest value {expected_sha}")
    return data, None


def _load_json(rel: str, data: bytes) -> Any:
    try:
        return json.loads(data)
    except ValueError as exc:
        raise SourceError(f"source file {rel} is not valid JSON: {exc}") from exc


def read_cases(dataset: SourceDataset) -> SourceRead:
    """DEV 성능 사례와 기능 사례 전부를 manifest 순서로 판독한다(spec FR-007)."""
    manifest_rel = posixpath.normpath(dataset.manifest_path)
    reader = _Reader(dataset, posixpath.dirname(manifest_rel))
    data = reader.read(manifest_rel)
    if data is None:
        raise SourceError(f"manifest not found: {dataset.manifest_file}")
    actual = reader.hashes[manifest_rel]
    if actual != dataset.manifest_sha256:
        raise SourceError(f"manifest SHA-256 {actual} differs from approved value {dataset.manifest_sha256}")
    manifest = _load_json(manifest_rel, data)
    if manifest.get("schema") != dataset.manifest_schema or dataset.manifest_schema != MANIFEST_SCHEMA:
        raise SourceError(
            f"manifest schema {manifest.get('schema')!r} is not the supported {MANIFEST_SCHEMA!r} "
            f"(source.yaml: {dataset.manifest_schema!r})"
        )

    cases: list[SourceCase] = []
    for row in manifest["performance_records"]:
        if row["split_id"] != dataset.performance_split:
            continue
        cases.append(_performance_case(reader, row))
    functional_files: dict[str, dict[str, Any]] = {}
    for row in manifest["functional_records"]:
        cases.append(_functional_case(reader, row, functional_files))
    return SourceRead(dataset=dataset, cases=tuple(cases), file_hashes=dict(reader.hashes))


def _performance_case(reader: _Reader, row: Mapping[str, Any]) -> SourceCase:
    rel = reader.resolve(row["source"]["path"])
    base = {
        "case_id": row["scene_id"],
        "kind": "performance",
        "original_type": row["evaluation_type"],
        "source_path": rel,
        "source_sha256": row["source"]["sha256"],
        "ids": {k: row[k] for k in _MANIFEST_IDS if k in row},
    }
    data, problem = _check_file(reader, rel, row["source"]["sha256"])
    if problem is not None or data is None:
        return _excluded(base, *problem)  # type: ignore[misc]
    public = _project(_load_json(rel, data), PUBLIC_PERFORMANCE_FIELDS)
    public["evaluation_type"] = row["evaluation_type"]
    _check_public(base["case_id"], public)
    return SourceCase(**base, public=public)


def _functional_case(reader: _Reader, row: Mapping[str, Any], files: dict[str, dict[str, Any]]) -> SourceCase:
    rel = reader.resolve(row["source"]["path"])
    base = {
        "case_id": row["case_id"],
        "kind": "functional",
        "original_type": row["family"],
        "source_path": rel,
        "source_sha256": row["source"]["sha256"],
        "ids": {},
    }
    data, problem = _check_file(reader, rel, row["source"]["sha256"])
    if problem is not None or data is None:
        return _excluded(base, *problem)  # type: ignore[misc]
    if rel not in files:
        files[rel] = {x["case_id"]: x for x in _load_json(rel, data)}
    raw = files[rel].get(row["case_id"])
    if raw is None:
        return _excluded(base, "SOURCE_MISSING", f"case {row['case_id']} not found in {rel}")
    public = _project(raw, PUBLIC_FUNCTIONAL_FIELDS)
    _check_public(base["case_id"], public)
    return SourceCase(**base, public=public)
