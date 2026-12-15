"""T049: 잘못된 메시지와 명령 (specs/003-windows-integration/contracts/protocol.md §프레임, spec SC-005)."""

import json
import struct
import time

import pytest

from motionlab_protocol.framing import encode_frame
from tests._service_fixture import app_client
from tests.integration.test_service_disconnect import (  # noqa: F401  (parts and server are fixtures)
    connected,
    logged,
    parts,
    server,
    start_running,
    wait_for,
    wait_paused,
)
from tests.integration.test_service_runs import Q, TIMEOUT, observed, run_control, until, wait_result


def frame(body: bytes) -> bytes:
    return struct.pack("!II", len(body), 0) + body


def raw_command(name, **args):
    return frame(json.dumps(dict(type="command", id=1, name=name, args=args)).encode())


BAD_LENGTHS = [struct.pack("!II", 0, 0), struct.pack("!II", 2**31, 0), struct.pack("!II", 2, 2**31)]
# The answer to each kind of fault. A command that could be read is answered by its ID.
FAULTS = dict(
    unknown_command=(raw_command("no_such_command"), "response", "UNKNOWN_COMMAND"),
    out_of_range=(raw_command("set_joints", scene_id="{scene}", positions=[99.0] * 6), "response", "OUT_OF_RANGE"),
    other_scene=(raw_command("set_joints", scene_id="other", positions=Q), "response", "MODEL_SCENE_MISMATCH"),
    unknown_path=(raw_command("start", path_id="none", mode="PHYSICS"), "response", "NOT_FOUND"),
    no_run=(raw_command("pause"), "response", "INVALID_STATE"),
    missing_field=(raw_command("start", path_id="slow-pan"), "error", "MALFORMED_MESSAGE"),
    wrong_field=(raw_command("set_joints", scene_id="{scene}", positions=[0.0] * 5), "error", "MALFORMED_MESSAGE"),
    not_json=(frame(b"{"), "error", "MALFORMED_MESSAGE"),
    not_utf8=(frame(b"\xff\xfe"), "error", "MALFORMED_MESSAGE"),
    not_finite=(frame(b'{"type":"ping","x":NaN}'), "error", "MALFORMED_MESSAGE"),
    unknown_type=(frame(b'{"type":"nothing"}'), "error", "MALFORMED_MESSAGE"),
    unexpected_type=(encode_frame(dict(type="bye", reason="APP_CLOSED")).replace(b"APP_CLOSED", b"BAD_REASON"),
                     "error", "MALFORMED_MESSAGE"),
)


def with_scene(data: bytes, app) -> bytes:
    body = data[8:].replace(b"{scene}", app.scene["scene_id"].encode())
    return frame(body)


@pytest.mark.parametrize("name", FAULTS)
def test_fault_is_answered_and_changes_nothing(server, name):  # noqa: F811
    data, kind, code = FAULTS[name]
    with connected(server) as app:
        before = observed(server.session)
        app.conn.sendall(with_scene(data, app))
        answer = app.expect(kind)
        assert answer["code"] == code and answer["message"]
        assert observed(server.session) == before
        app.next_id = 1
        assert run_control(app, "set_joints", scene_id=app.scene["scene_id"], positions=Q)["positions"] == Q


def test_command_before_the_handshake_ends(server):  # noqa: F811
    before = observed(server.session)
    with app_client(server.port, timeout=TIMEOUT) as app:
        app.hello(server.base_model.sha256)
        welcome = app.expect("welcome")
        app.conn.sendall(raw_command("reset"))
        assert app.expect("response")["code"] == "NOT_READY"
        assert observed(server.session) == before
        app.send("ready", model_id=welcome["model_id"], model_sha256=welcome["model_sha256"])
        scene_id = app.expect("scene")["scene_id"]
        app.expect("snapshot")
        app.next_id = 0
        assert run_control(app, "set_joints", scene_id=scene_id, positions=Q)["positions"] == Q


def test_split_and_joined_frames_are_complete_commands(server):  # noqa: F811
    with connected(server) as app:
        commands = [encode_frame(dict(type="command", id=number, name="set_joints", args=dict(
            scene_id=app.scene["scene_id"], positions=[value * number / 4 for value in Q]))) for number in (1, 2, 3, 4)]
        stream = b"".join(commands)
        cuts = (3, 11, len(commands[0]) + 5, len(stream))  # inside a header, a body, and the second header
        for begin, end in zip((0, *cuts), cuts):
            app.conn.sendall(stream[begin:end])
            time.sleep(0.02)
        answers = [m for m in until(app, lambda m: m.get("id") == 4) if m["type"] == "response"]
        assert [(m["id"], m["status"]) for m in answers] == [(n, "applied") for n in (1, 2, 3, 4)]
        assert observed(server.session)["positions"] == Q


def test_malformed_message_does_not_disturb_a_run(server):  # noqa: F811
    with connected(server) as app:
        start_running(app)
        app.conn.sendall(frame(b"{"))
        until(app, lambda m: m["type"] == "error")
        assert until(app, lambda m: m["type"] == "result")[-1]["outcome"] == "PASS"
    assert [event for event, _ in logged(server.session.last_result)] == ["START", "END"]


@pytest.mark.parametrize("header", BAD_LENGTHS, ids=["empty", "long_json", "long_blob"])
def test_bad_length_closes_only_the_connection(server, header):  # noqa: F811
    with connected(server) as app:
        before = observed(server.session)
        app.conn.sendall(header)
        assert app.expect("error")["code"] == "MALFORMED_MESSAGE"
        app.expect_closed()
    wait_for(lambda: server._holder is None)
    assert observed(server.session) == before
    with connected(server) as app:
        assert run_control(app, "set_joints", scene_id=app.scene["scene_id"], positions=Q)["positions"] == Q


def test_bad_length_during_a_run_pauses_it(server):  # noqa: F811
    with connected(server) as app:
        start_running(app)
        app.conn.sendall(BAD_LENGTHS[0])
        wait_paused(server)
    assert observed(server.session)["execution"]["pause_cause"] == "CONNECTION_LOST"
    server.session.apply("stop", {})
    assert ("DISCONNECTED", "PROTOCOL_ERROR") in logged(wait_result(server.session))
