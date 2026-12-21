"""Windows 연동 T003: 공통 통신 계약."""

import json
import struct
from pathlib import Path

import pytest

from motionlab_protocol.framing import FrameReader, ProtocolError, encode_frame
from motionlab_protocol.messages import COMMAND_NAMES, MESSAGE_TYPES, PROTOCOL_VERSION, ProtocolCode


def raw_frame(body: bytes, blob: bytes = b"") -> bytes:
    return struct.pack("!II", len(body), len(blob)) + body + blob


def test_contract_names():
    feature = Path(__file__).resolve().parents[2] / "specs/003-windows-integration"
    protocol = (feature / "contracts/protocol.md").read_text(encoding="utf-8")
    messages = protocol.split("## 메시지\n")[1].split("### 순서")[0]
    commands = protocol.split("## 명령\n")[1].split('"진행 중 실행"')[0]
    errors = (feature / "data-model.md").read_text(encoding="utf-8").split("## 오류\n")[1]

    def names(table):
        return {
            name
            for line in table.splitlines()
            if line.startswith("| `") and line.split("|")[1].strip() not in {"`type`", "`name`"}
            for name in line.split("|")[1].split("`")[1::2]
        }

    assert MESSAGE_TYPES == names(messages)
    assert COMMAND_NAMES == names(commands)
    assert set(ProtocolCode) == names(errors)
    # 005 contracts/catalog-protocol.md: 목록·장면 필드의 뜻이 바뀌어 2로 올렸다. 메시지·명령·오류 이름은 003과 같다.
    assert PROTOCOL_VERSION == 2


@pytest.mark.parametrize("fragmented", [False, True])
def test_frame_round_trip(fragmented):
    frames = [({"type": "ping"}, b""), ({"type": "model", "sha256": "a" * 64}, b"\x00\xff")]
    wire = b"".join(encode_frame(message, blob) for message, blob in frames)
    chunks = (bytes([value]) for value in wire) if fragmented else [wire]
    reader = FrameReader()
    decoded = []
    for chunk in chunks:
        reader.feed(chunk)
        while (frame := reader.pop()) is not None:
            decoded.append(frame)
    assert decoded == frames


@pytest.mark.parametrize("lengths", [(0, 0), (4 * 1024**2 + 1, 0), (2, 128 * 1024**2 + 1)])
def test_invalid_length_is_fatal(lengths):
    reader = FrameReader()
    reader.feed(struct.pack("!II", *lengths))
    with pytest.raises(ProtocolError) as raised:
        reader.pop()
    assert raised.value.code == ProtocolCode.MALFORMED_MESSAGE
    assert raised.value.close_connection


@pytest.mark.parametrize(
    "body",
    [
        b"\xff",
        b"{",
        b"[]",
        b'{"type":"ping","extra":NaN}',
        b'{"type":"ping","extra":Infinity}',
        b'{"type":"ping","extra":1e999}',
        b'{"type":"ready"}',
        b'{"type":"command","id":true,"name":"pause","args":{}}',
        b'{"type":"command","id":1,"name":"set_joints","args":{"scene_id":"scene","positions":[0]}}',
        b'{"type":"snapshot","seq":1}',
        b'{"type":"unexpected"}',
    ],
)
def test_invalid_message_preserves_next_frame(body):
    reader = FrameReader()
    reader.feed(raw_frame(body) + encode_frame({"type": "ping"}))
    with pytest.raises(ProtocolError) as raised:
        reader.pop()
    assert raised.value.code == ProtocolCode.MALFORMED_MESSAGE
    assert not raised.value.close_connection
    assert reader.pop() == ({"type": "ping"}, b"")


def test_only_model_can_carry_blob():
    reader = FrameReader()
    reader.feed(raw_frame(b'{"type":"ping"}', b"unexpected"))
    with pytest.raises(ProtocolError, match="blob"):
        reader.pop()
    with pytest.raises(ProtocolError, match="blob"):
        encode_frame({"type": "ping"}, b"unexpected")


def test_float64_wire_round_trip():
    values = [-0.0, 5e-324, 1.7976931348623157e308, 0.10000000000000002, -1.7, 0.0]
    message = {"type": "command", "id": 1, "name": "set_joints",
               "args": {"scene_id": "scene", "positions": values}}
    reader = FrameReader()
    reader.feed(encode_frame(message))
    decoded, _ = reader.pop()
    assert struct.pack("!6d", *decoded["args"]["positions"]) == struct.pack("!6d", *values)


def test_unknown_command_can_be_handled_by_server():
    message = {"type": "command", "id": 1, "name": "future_command", "args": {}}
    reader = FrameReader()
    reader.feed(raw_frame(json.dumps(message).encode()))
    assert reader.pop() == (message, b"")
