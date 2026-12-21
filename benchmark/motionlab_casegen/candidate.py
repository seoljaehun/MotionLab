"""후보 파일 읽기·검증 (contracts/casegen-cli.md §후보 파일, spec FR-006).

후보 파일은 ``experiment/benchmark-generation/<type_id>/<case_id>/candidate.yaml``이고 상대 경로는 그 파일 기준이다. 기대 직접 판정은
제작자가 사례 의도에서 정해 근거와 함께 적고 직접 연결을 실행하기 전에 고정한다. 판정 결과에 맞춰 바꾸지 않는다.

여기서는 형식(키·타입·식별자·6축 숫자)과 유형 규칙만 본다. 값의 유한성·관절 한계·충돌은 ``endpoints``가 기존 Core code로 판정한다.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from motionlab_core.benchmark_catalog import BenchmarkType, load_benchmark_types
from motionlab_core.errors import CoreError
from motionlab_core.yaml_io import load_yaml
from motionlab_core.errors import ErrorCode

__all__ = ["DIRECT_EXPECTATIONS", "Candidate", "CandidateError", "check_expectation_unchanged", "load_candidate"]

DIRECT_EXPECTATIONS = ("VALID", "BLOCKED")
_ID_RE = re.compile(r"[a-z0-9-]{1,40}")  # data-model §식별자 case_id
_REQUIRED = ("type_id", "case_id", "display_name", "description", "motion_intent", "representative", "scene",
             "start_q", "reference_goal_q", "expected_direct")
_KEYS = (*_REQUIRED, "appearance", "external_refs")
_EXTERNAL_KEYS = ("name", "url", "concept")


class CandidateError(Exception):
    """후보 파일 형식·규칙 위반. 명령의 입력 오류(종료 코드 2)다."""

    code = ErrorCode.INVALID_CONFIG.value

    def __init__(self, message: str, field: str | None = None) -> None:
        self.message = message
        self.field = field
        super().__init__(f"[{self.code}] {field + ': ' if field else ''}{message}")


@dataclass(frozen=True)
class Candidate:
    path: Path
    sha256: str
    type: BenchmarkType
    case_id: str
    display_name: str
    description: str
    motion_intent: str
    representative: bool
    scene_path: Path
    start_q: tuple[float, ...]
    goal_q: tuple[float, ...]
    expected_direct: str
    expected_reason: str
    appearance: Mapping[str, str] = field(default_factory=dict)
    external_refs: tuple[Mapping[str, str], ...] = ()

    @property
    def type_id(self) -> str:
        return self.type.type_id

    @property
    def work_dir(self) -> Path:
        return self.path.parent

    @property
    def key(self) -> str:
        return f"{self.type_id}/{self.case_id}"


def load_candidate(path: str | Path, *, types_path: str | Path | None = None) -> Candidate:
    file = Path(path).resolve()
    try:
        raw = file.read_bytes()
        data = load_yaml(file, error_code=ErrorCode.INVALID_CONFIG, content=raw)
        types, _ = load_benchmark_types() if types_path is None else load_benchmark_types(types_path)
    except CoreError as exc:
        raise CandidateError(exc.message, exc.field) from None
    except OSError as exc:
        raise CandidateError(f"cannot read {file}: {exc}") from None
    if not isinstance(data, Mapping):
        raise CandidateError("expected a mapping")
    unknown = sorted(set(data) - set(_KEYS))
    if unknown:
        raise CandidateError(f"unknown keys {unknown}", unknown[0])
    for key in _REQUIRED:
        if key not in data:
            raise CandidateError("required", key)

    by_id = {t.type_id: t for t in types}
    type_id = data["type_id"]
    if type_id not in by_id:
        raise CandidateError(f"unknown type_id {type_id!r}", "type_id")
    kind = by_id[type_id]
    case_id = data["case_id"]
    if not isinstance(case_id, str) or not _ID_RE.fullmatch(case_id):
        raise CandidateError(f"case_id must match {_ID_RE.pattern}", "case_id")
    texts = {key: _text(data[key], key) for key in ("display_name", "description", "motion_intent")}
    representative = data["representative"]
    if not isinstance(representative, bool):
        raise CandidateError("expected true or false", "representative")
    scene = _text(data["scene"], "scene")

    expected = data["expected_direct"]
    if not isinstance(expected, Mapping) or set(expected) != {"verdict", "reason"}:
        raise CandidateError("expected {verdict, reason}: the expected direct verdict and its basis", "expected_direct")
    verdict = expected["verdict"]
    if verdict not in DIRECT_EXPECTATIONS:
        raise CandidateError(f"expected one of {DIRECT_EXPECTATIONS}", "expected_direct.verdict")
    reason = _text(expected["reason"], "expected_direct.reason")
    # data-model §BenchmarkType: open-space는 모든 사례 VALID, 대표 사례는 유형의 기대 판정을 따른다
    if kind.expected_direct == "VALID" and verdict != "VALID":
        raise CandidateError(f"every {type_id} case expects a VALID direct connection", "expected_direct.verdict")
    if representative and kind.expected_direct is not None and verdict != kind.expected_direct:
        raise CandidateError(f"a representative {type_id} case expects {kind.expected_direct}", "expected_direct.verdict")
    if verdict == "BLOCKED" and kind.intended_violation is None:
        raise CandidateError(f"{type_id} has no intended violation", "expected_direct.verdict")

    appearance = data.get("appearance", {}) or {}
    if not isinstance(appearance, Mapping) or not all(isinstance(k, str) and isinstance(v, str)
                                                      for k, v in appearance.items()):
        raise CandidateError("expected {<obstacle name>: <palette colour>}", "appearance")
    refs = data.get("external_refs", []) or []
    if not isinstance(refs, list):
        raise CandidateError("expected a list", "external_refs")
    for i, ref in enumerate(refs):
        if not isinstance(ref, Mapping) or set(ref) != set(_EXTERNAL_KEYS):
            raise CandidateError(f"expected keys {_EXTERNAL_KEYS}", f"external_refs[{i}]")
        for key in _EXTERNAL_KEYS:
            _text(ref[key], f"external_refs[{i}].{key}")

    return Candidate(
        path=file,
        sha256="sha256:" + hashlib.sha256(raw).hexdigest(),
        type=kind,
        case_id=case_id,
        representative=representative,
        scene_path=(file.parent / scene).resolve(),
        start_q=_joints(data["start_q"], "start_q"),
        goal_q=_joints(data["reference_goal_q"], "reference_goal_q"),
        expected_direct=verdict,
        expected_reason=reason,
        appearance=dict(appearance),
        external_refs=tuple(dict(r) for r in refs),
        **texts,
    )


def check_expectation_unchanged(candidate: Candidate, record: Mapping[str, Any]) -> None:
    """직접 연결 기록의 기대 판정과 지금 후보 파일의 기대 판정이 같은지 본다(spec FR-006: 실행 뒤 바꾸지 않음)."""
    recorded = record.get("expected_direct")
    if recorded not in DIRECT_EXPECTATIONS:
        raise CandidateError("the direct-connection record has no expected verdict; run `direct` first",
                             "expected_direct")
    if candidate.expected_direct != recorded:
        raise CandidateError(
            f"expected verdict changed after the direct run ({recorded} → {candidate.expected_direct}); "
            "redesign the scene or endpoints instead",
            "expected_direct.verdict",
        )


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CandidateError("expected a non-empty string", where)
    return value


def _joints(value: Any, where: str) -> tuple[Any, ...]:
    if not isinstance(value, list) or len(value) != 6:
        raise CandidateError("expected 6 joint values [rad]", where)
    for i, v in enumerate(value):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise CandidateError("expected a number", f"{where}[{i}]")
    return tuple(float(v) for v in value)
