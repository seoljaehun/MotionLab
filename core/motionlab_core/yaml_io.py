"""엄격한 YAML 읽기.

장면 정의와 실행 설정은 중복 키, 알 수 없는 키, 타입 불일치를 거절한다
(specs/001-core-foundation/research.md YAML 결정, contracts/scene-schema.md, contracts/run-config-and-records.md).
PyYAML 기본 로더는 중복 키를 조용히 덮어쓰므로 중복 키를 거절하는 로더를 쓴다.

오류 code는 호출자가 정한다: 장면은 INVALID_SCENE, 설정은 INVALID_CONFIG.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from .errors import CoreError, ErrorCode

__all__ = ["check_keys", "expect_type", "join_path", "load_yaml"]


class _DuplicateKeyError(yaml.YAMLError):
    def __init__(self, key: Any, line: int) -> None:
        super().__init__(f"duplicate key {key!r} (line {line})")
        self.key = key
        self.line = line


class _StrictLoader(yaml.SafeLoader):
    """같은 매핑 안의 중복 키를 거절하는 SafeLoader."""

    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[Any, Any]:
        if not isinstance(node, MappingNode):
            raise ConstructorError(None, None, f"expected a mapping node, but found {node.id}", node.start_mark)
        self.flatten_mapping(node)  # merge key(<<) 처리
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            try:
                hash(key)
            except TypeError:
                raise ConstructorError(
                    "while constructing a mapping", node.start_mark, "found unhashable key", key_node.start_mark
                ) from None
            if key in seen:
                raise _DuplicateKeyError(key, key_node.start_mark.line + 1)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _StrictLoader.construct_mapping)


def join_path(parent: str | None, child: str | int) -> str:
    """필드 경로를 잇는다: ``join_path("obstacles", 1)`` → ``obstacles[1]``."""
    if isinstance(child, int):
        return f"{parent or ''}[{child}]"
    return f"{parent}.{child}" if parent else str(child)


def load_yaml(path: str | Path, *, error_code: ErrorCode, content: bytes | None = None) -> Any:
    """YAML 파일을 읽는다. 읽기·파싱 실패와 중복 키는 ``CoreError(error_code)``다."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8") if content is None else content.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CoreError(error_code, f"cannot read YAML file {p}: {exc}") from exc
    try:
        return yaml.load(text, Loader=_StrictLoader)  # noqa: S506 - SafeLoader 기반
    except _DuplicateKeyError as exc:
        raise CoreError(error_code, f"{p}: duplicate key {exc.key!r} at line {exc.line}", field=str(exc.key)) from exc
    except yaml.YAMLError as exc:
        raise CoreError(error_code, f"{p}: invalid YAML: {exc}") from exc


def check_keys(
    mapping: Any,
    *,
    allowed: Collection[str],
    required: Collection[str] = (),
    path: str | None = None,
    error_code: ErrorCode,
) -> Mapping[str, Any]:
    """매핑인지, 알 수 없는 키·빠진 필수 키가 없는지 확인하고 매핑을 돌려준다."""
    if not isinstance(mapping, Mapping):
        raise CoreError(error_code, f"expected a mapping, got {_type_name(mapping)}", field=path)
    for key in mapping:
        if not isinstance(key, str):
            raise CoreError(error_code, f"key must be a string, got {_type_name(key)} {key!r}", field=path)
    unknown = sorted(k for k in mapping if k not in allowed)
    if unknown:
        raise CoreError(
            error_code,
            f"unknown key(s) {unknown}; allowed: {sorted(allowed)}",
            field=join_path(path, unknown[0]),
        )
    missing = [k for k in required if k not in mapping]
    if missing:
        raise CoreError(error_code, f"missing required key(s) {missing}", field=join_path(path, missing[0]))
    return mapping


def expect_type(value: Any, types: type | tuple[type, ...], *, path: str | None, error_code: ErrorCode) -> Any:
    """값의 타입을 확인하고 값을 돌려준다.

    - ``bool``은 ``int``·``float`` 자리에서 거절한다(YAML ``true``가 1로 통과하지 않게).
    - ``float`` 자리에서는 ``int``도 받고 ``float``로 바꿔 돌려준다.
    """
    wanted = types if isinstance(types, tuple) else (types,)
    if isinstance(value, bool):
        if bool in wanted:
            return value
        raise CoreError(error_code, f"expected {_names(wanted)}, got bool", field=path)
    if isinstance(value, wanted):
        return value
    if float in wanted and isinstance(value, int):
        return float(value)
    raise CoreError(error_code, f"expected {_names(wanted)}, got {_type_name(value)}", field=path)


def _type_name(value: Any) -> str:
    return "null" if value is None else type(value).__name__


def _names(types: tuple[type, ...]) -> str:
    return " or ".join(t.__name__ for t in types)
