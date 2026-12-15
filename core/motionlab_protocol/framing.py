"""Length-prefixed UTF-8 JSON and optional MJB bytes for the shared TCP protocol."""

import json
import struct
from math import isfinite

from .messages import ProtocolError, validate_message

_HEADER = struct.Struct("!II")
MAX_JSON_LENGTH = 4 * 1024**2
MAX_BLOB_LENGTH = 128 * 1024**2


def _check_length(json_length: int, blob_length: int) -> None:
    if not (1 <= json_length <= MAX_JSON_LENGTH and 0 <= blob_length <= MAX_BLOB_LENGTH):
        raise ProtocolError("invalid frame lengths", close_connection=True)


def _check_blob(message: dict, blob: bytes) -> None:
    if bool(blob) != (message["type"] == "model"):
        raise ProtocolError("only a model message must carry a blob")


def encode_frame(message: dict, blob: bytes = b"") -> bytes:
    validate_message(message)
    _check_blob(message, blob)
    try:
        body = json.dumps(message, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (ValueError, TypeError, RecursionError) as exc:
        raise ProtocolError(f"invalid JSON: {exc}") from exc
    _check_length(len(body), len(blob))
    return _HEADER.pack(len(body), len(blob)) + body + blob


def _finite_float(text: str) -> float:
    value = float(text)
    if not isfinite(value):
        raise ValueError(f"non-finite number {text}")
    return value


class FrameReader:
    """Buffer TCP chunks and pop complete frames one at a time.

    After a malformed payload, pop() can continue at the next frame. A length
    error leaves the stream position undefined and requires closing the connection.
    """

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, chunk: bytes) -> None:
        self._buffer.extend(chunk)

    def pop(self) -> tuple[dict, bytes] | None:
        if len(self._buffer) < _HEADER.size:
            return None
        json_length, blob_length = _HEADER.unpack_from(self._buffer)
        _check_length(json_length, blob_length)
        json_end = _HEADER.size + json_length
        frame_end = json_end + blob_length
        if len(self._buffer) < frame_end:
            return None

        body = self._buffer[_HEADER.size:json_end]
        blob = bytes(memoryview(self._buffer)[json_end:frame_end])
        del self._buffer[:frame_end]
        try:
            message = json.loads(body.decode("utf-8"), parse_float=_finite_float,
                                 parse_constant=_finite_float)
        except (ValueError, RecursionError) as exc:
            raise ProtocolError(f"invalid JSON: {exc}") from exc
        validate_message(message)
        _check_blob(message, blob)
        return message, blob
