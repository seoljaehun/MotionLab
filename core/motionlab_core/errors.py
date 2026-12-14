"""Core 오류 타입.

오류 code와 뜻은 specs/001-core-foundation/data-model.md §오류와
specs/002-benchmark-path-execution/data-model.md §오류가 정본이다.
검사 미완료(INCOMPLETE)는 예외가 아니라 판정 결과이므로 여기에 두지 않는다.
"""

from __future__ import annotations

from enum import Enum

__all__ = ["CoreError", "ErrorCode"]


class ErrorCode(str, Enum):
    """CoreError의 분류. 값은 이름과 같은 문자열이다(기록·CLI 출력에 그대로 쓴다)."""

    DIMENSION_MISMATCH = "DIMENSION_MISMATCH"
    NON_FINITE = "NON_FINITE"
    OUT_OF_RANGE = "OUT_OF_RANGE"
    MODEL_SCENE_MISMATCH = "MODEL_SCENE_MISMATCH"
    INVALID_SCENE = "INVALID_SCENE"
    INVALID_CONFIG = "INVALID_CONFIG"
    INVALID_INPUT = "INVALID_INPUT"
    INVALID_STATE = "INVALID_STATE"
    RECORD_WRITE_FAILED = "RECORD_WRITE_FAILED"
    # specs/002-benchmark-path-execution/data-model.md §오류
    INVALID_PATH = "INVALID_PATH"
    INVALID_TIMING = "INVALID_TIMING"
    INVALID_START_STATE = "INVALID_START_STATE"

    def __str__(self) -> str:
        return self.value


class CoreError(Exception):
    """Core의 모든 오류.

    Attributes:
        code: 오류 분류.
        message: 사람이 읽을 설명.
        field: 문제 필드 경로(예: ``obstacles[1].size``). 특정 필드가 없으면 None.
    """

    def __init__(self, code: ErrorCode, message: str, field: str | None = None) -> None:
        if not isinstance(code, ErrorCode):
            raise TypeError(f"code must be ErrorCode, got {type(code).__name__}")
        self.code = code
        self.message = message
        self.field = field
        super().__init__(str(self))

    def __str__(self) -> str:
        where = f" {self.field}:" if self.field else ""
        return f"[{self.code.value}]{where} {self.message}"

    def __reduce__(self):  # pickle·프로세스 경계에서도 속성을 보존한다
        return (type(self), (self.code, self.message, self.field))
