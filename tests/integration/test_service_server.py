"""T014: 연결 확인과 상태 전송 (specs/003-windows-integration/contracts/protocol.md §연결, §순서)."""

import hashlib
import socket
import threading
import time
from dataclasses import replace

import mujoco
import pytest

from motionlab_core.contracts import JointState
from motionlab_core.service.base_model import build_base_model
from motionlab_core.service.catalog import load_catalog
from motionlab_core.service.config import load_service_config
from tests._service_fixture import app_client, running_server

HEARTBEAT_S, TIMEOUT_S = 0.1, 0.6


@pytest.fixture(scope="module")
def parts():
    config = load_service_config()
    return config, load_catalog(config), build_base_model()


@pytest.fixture
def server(parts):
    config, catalog, model = parts
    with running_server(replace(config, heartbeat_s=HEARTBEAT_S, timeout_s=TIMEOUT_S), catalog, model) as server:
        yield server


@pytest.fixture
def sha256(parts):
    return parts[2].sha256


def test_sends_model_only_when_needed_then_scene_and_snapshot(parts):
    config, catalog, model = parts
    with running_server(config, catalog, model) as server:
        with app_client(server.port) as app:
            app.hello()
            welcome = app.expect("welcome")
            message, blob = app.receive()
            assert message == dict(type="model", sha256=welcome["model_sha256"])
            assert len(blob) == welcome["model_size"]
            assert hashlib.sha256(blob).hexdigest() == welcome["model_sha256"]
            app.send("ready", model_id=welcome["model_id"], model_sha256=welcome["model_sha256"])
            scene, snapshot = app.expect("scene"), app.expect("snapshot")
            assert scene["scene_id"] == snapshot["scene_id"]
            assert snapshot["model_id"] == welcome["model_id"]
        assert (welcome["heartbeat_s"], welcome["timeout_s"]) == (config.heartbeat_s, config.timeout_s)
        assert welcome["catalog"] == catalog.message()
        assert len(welcome["catalog"]["scenes"]) == len(catalog.scenes) and len(welcome["catalog"]["benchmark"]["types"]) == 10
        assert welcome["tcp_position_tolerance_m"] == 1e-6  # research R10
        with app_client(server.port) as app:
            app.connect(welcome["model_sha256"])


@pytest.mark.parametrize(("overrides", "code", "actual"), [
    (dict(protocol=999), "PROTOCOL_MISMATCH", 999),
    (dict(mujoco_version="0.0.1"), "MODEL_MISMATCH", "0.0.1"),
])
def test_rejects_incompatible_hello(server, sha256, overrides, code, actual):
    with app_client(server.port) as app:
        app.hello(sha256, **overrides)
        reject = app.expect("reject")
        assert reject["code"] == code and actual in (reject["actual"], *_values(reject["actual"]))
        assert reject["expected"] != reject["actual"] and reject["message"]
        app.expect_closed()


def _values(value):
    return value.values() if isinstance(value, dict) else ()


def test_rejects_different_loaded_model(server, sha256):
    with app_client(server.port) as app:
        app.hello(sha256)
        welcome = app.expect("welcome")
        app.send("ready", model_id=welcome["model_id"], model_sha256="0" * 64)
        reject = app.expect("reject")
        assert reject["code"] == "MODEL_MISMATCH"
        assert reject["expected"]["model_sha256"] == sha256 and reject["actual"]["model_sha256"] == "0" * 64
        app.expect_closed()


def _raw(body: bytes) -> bytes:
    return len(body).to_bytes(4, "big") + bytes(4) + body


@pytest.mark.parametrize("payload", [
    _raw(b'{"type":"hello"}'), _raw(b"not json"), _raw(b'{"type":"nothing"}'),
    _raw(b'{"type":"bye","reason":"CORE_SHUTDOWN"}')[:-1] + b"]",
    _raw(b'{"type":"ready","model_id":"x","model_sha256":"' + b"0" * 64 + b'"}'),
])
def test_malformed_hello_is_rejected_and_closed(server, payload):
    with app_client(server.port) as app:
        app.conn.sendall(payload)
        assert app.expect("reject")["code"] == "MALFORMED_MESSAGE"
        app.expect_closed()


def test_malformed_ready_is_rejected_and_the_slot_is_freed(server, sha256):
    with app_client(server.port) as app:
        app.hello(sha256)
        app.expect("welcome")
        app.conn.sendall(_raw(b'{"type":"ready"}'))
        assert app.expect("reject")["code"] == "MALFORMED_MESSAGE"
        app.expect_closed()
        with app_client(server.port, "app-2") as other:
            other.connect(sha256)


def test_bad_frame_length_reports_an_error_and_closes(server):
    with app_client(server.port) as app:
        app.conn.sendall(bytes(8))
        assert app.expect("error")["code"] == "MALFORMED_MESSAGE"
        app.expect_closed()


def test_command_before_ready_is_not_applied(server, sha256):
    with app_client(server.port) as app:
        app.hello(sha256)
        welcome = app.expect("welcome")
        app.send("command", id=1, name="reset", args={})
        response = app.expect("response")
        assert (response["id"], response["status"], response["code"]) == (1, "rejected", "NOT_READY")
        app.send("ready", model_id=welcome["model_id"], model_sha256=sha256)
        app.expect("scene")


def test_malformed_message_keeps_an_active_connection(server, sha256):
    with app_client(server.port) as app:
        app.connect(sha256)
        app.conn.sendall(_raw(b"[]"))
        assert app.expect("error")["code"] == "MALFORMED_MESSAGE"
        app.send("command", id=1, name="no_such_command", args={})
        assert app.expect("response")["code"] == "UNKNOWN_COMMAND"


def test_listens_only_on_loopback(server):
    assert server.address[0] == "127.0.0.1"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # selects the outgoing interface without sending
        own_address = probe.getsockname()[0]
    if own_address.startswith("127."):
        pytest.skip("no non-loopback interface")
    with pytest.raises(OSError):
        socket.create_connection((own_address, server.port), timeout=1).close()


def test_second_app_is_busy_while_the_first_is_alive(server, sha256):
    with app_client(server.port) as first, app_client(server.port, "app-2") as second:
        first.connect(sha256)
        second.hello(sha256)
        assert first.receive(skip_ping=False)[0]["type"] == "ping"
        first.send("ping")
        assert second.expect("reject")["code"] == "BUSY"
        second.expect_closed()
        server.publish()
        assert first.expect("snapshot")["seq"] == 2


def test_silent_holder_is_replaced_after_the_timeout(server, sha256):
    with app_client(server.port) as first, app_client(server.port, "app-2") as second:
        first.connect(sha256)
        second.connect(sha256)
        first.expect_closed()


def test_same_client_replaces_its_old_connection(server, sha256):
    with app_client(server.port) as old, app_client(server.port) as new:
        old.connect(sha256)
        started = time.monotonic()
        new.connect(sha256)
        assert time.monotonic() - started < TIMEOUT_S
        old.expect_closed()


def test_accepts_another_app_after_disconnect(server, sha256):
    for name in ("app-1", "app-2", "app-3"):
        with app_client(server.port, name) as app:
            _, _, snapshot = app.connect(sha256)
            if name != "app-2":  # app-2 only drops TCP
                app.send("bye", reason="APP_CLOSED")
                app.expect_closed()
    assert snapshot["seq"] == 3


def test_silent_connections_time_out(server, sha256):
    with app_client(server.port) as unknown, app_client(server.port, "app-2") as active:
        active.connect(sha256)
        started = time.monotonic()
        unknown.expect_closed()
        active.expect_closed()
        assert time.monotonic() - started < 3 * TIMEOUT_S


def test_pings_keep_an_idle_connection(server, sha256):
    with app_client(server.port) as app:
        app.connect(sha256)
        deadline = time.monotonic() + 2 * TIMEOUT_S
        while time.monotonic() < deadline:
            assert app.receive(skip_ping=False)[0]["type"] == "ping"
            app.send("ping")
        server.publish()
        app.expect("snapshot")


def test_publish_sends_the_latest_state(server, sha256):
    with app_client(server.port) as app:
        _, _, first = app.connect(sha256)
        simulation = server.session.simulation
        scene = simulation.scene
        target = [value + 0.1 for value in first["positions"]]
        simulation.set_joint_state(JointState(scene.model_id, scene.scene_id, target))
        server.publish()
        snapshot = app.expect("snapshot")
        assert snapshot["seq"] > first["seq"] and snapshot["positions"] == target


def test_stop_says_goodbye(parts):
    config, catalog, model = parts
    with running_server(config, catalog, model) as server:
        with app_client(server.port) as app:
            app.connect(model.sha256)
            server.stop()
            assert app.expect("bye")["reason"] == "CORE_SHUTDOWN"
            app.expect_closed()


def test_mujoco_versions_are_reported(server, sha256):
    with app_client(server.port) as app:
        welcome, _, _ = app.connect(sha256)
        assert welcome["mujoco_version"] == mujoco.__version__


def test_idle_connection_survives_wall_clock_steps(server, sha256, monkeypatch):
    """WSL2 steps the wall clock back by seconds; a threading wait that follows it would miss heartbeats."""
    def late_wait(*args, **kwargs):
        raise AssertionError("timed waits must use the monotonic clock")

    with app_client(server.port) as app:
        app.connect(sha256)
        monkeypatch.setattr(threading.Condition, "wait", late_wait)
        for _ in range(3):
            assert app.receive(skip_ping=False)[0]["type"] == "ping"
            app.send("ping")
        monkeypatch.undo()


# T031: commands (contracts/protocol.md §순서, §중복과 순서)

TABLE = dict(name="table", position=[0.5, 0.0, 0.2], orientation_rpy=[0.0, 0.0, 0.0], size=[0.2, 0.3, 0.2])
Q = [0.3, -1.2, 1.1, -0.8, 0.5, 0.2]


@pytest.fixture
def obstacle_server(parts):
    config, catalog, model = parts
    with running_server(replace(config, initial_scene="scene/three-obstacles"), catalog, model) as server:
        yield server


def _command(app, number, command, **args):
    app.send("command", id=number, name=command, args=args)


def _until_seq(app, seq):
    """Return the first snapshot that contains the command result."""
    while (message := app.expect("snapshot"))["seq"] < seq:
        pass
    return message


def test_joint_command_is_answered_before_its_state(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        _command(app, 1, "set_joints", scene_id=scene["scene_id"], positions=Q)
        response = app.expect("response")
        assert (response["id"], response["status"]) == (1, "applied")
        assert _until_seq(app, response["seq"])["positions"] == Q


def test_rejection_reports_code_field_and_reason(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        _command(app, 1, "set_joints", scene_id=scene["scene_id"], positions=[9.0] * 6)
        _command(app, 2, "select_scene", key="scene/none")
        first, second = app.expect("response"), app.expect("response")
        assert (first["id"], first["status"], first["code"], first["field"]) == (
            1, "rejected", "OUT_OF_RANGE", "positions")
        assert (second["id"], second["status"], second["code"], second["field"]) == (
            2, "rejected", "NOT_FOUND", "key")
        assert first["message"] and second["message"]


def test_scene_change_sends_scene_then_response_then_snapshot(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        _command(app, 1, "edit_obstacle", scene_id=scene["scene_id"], **{**TABLE, "position": [0.6, 0.0, 0.2]})
        edited, response = app.expect("scene"), app.expect("response")
        snapshot = app.expect("snapshot")
        assert edited["edited"] and edited["scene_id"] != scene["scene_id"]
        assert response["status"] == "applied" and snapshot["seq"] >= response["seq"]
        assert snapshot["scene_id"] == edited["scene_id"]


def test_responses_keep_the_received_order(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        for number in range(1, 31):
            command = "set_joints" if number % 3 else "no_such_command"
            _command(app, number, command, scene_id=scene["scene_id"], positions=[number / 100] * 6)
        answered, last = [], None
        while len(answered) < 30:
            message, _ = app.receive()
            app.send("ping")  # a slow computer may need longer than timeout_s for all the answers
            if message["type"] == "response":
                answered.append(message["id"])
                last = message if message["status"] == "applied" else last
        assert answered == list(range(1, 31))
        assert _until_seq(app, last["seq"])["positions"] == [0.29] * 6


def test_repeated_id_is_applied_once(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        _command(app, 1, "set_joints", scene_id=scene["scene_id"], positions=Q)
        first = app.expect("response")
        state = _until_seq(app, first["seq"])
        _command(app, 1, "set_joints", scene_id=scene["scene_id"], positions=[0.0] * 6)
        assert app.expect("response") == first
        _command(app, 2, "no_such_command")
        assert app.expect("response")["code"] == "UNKNOWN_COMMAND"  # no state was sent in between
        assert obstacle_server.session.snapshot()["positions"] == state["positions"] == Q


def test_id_outside_the_kept_responses_is_stale(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        app.connect(sha256)
        for number in range(1, 66):
            _command(app, number, "no_such_command")
            assert app.expect("response")["id"] == number
        for number, code in ((1, "STALE_COMMAND"), (2, "UNKNOWN_COMMAND"), (65, "UNKNOWN_COMMAND")):
            _command(app, number, "no_such_command")
            response = app.expect("response")
            assert (response["id"], response["code"]) == (number, code)


def test_edit_sent_right_after_a_response_uses_a_current_scene(obstacle_server, sha256):
    """Also checks that no state of an earlier scene follows a new scene."""
    with app_client(obstacle_server.port, timeout=15) as app:
        _, scene, _ = app.connect(sha256)
        for number in range(1, 51):
            position = [0.5 + number / 1000, 0.0, 0.2]
            _command(app, number, "edit_obstacle", scene_id=scene["scene_id"], **{**TABLE, "position": position})
            while (message := app.receive()[0])["type"] != "response":
                if message["type"] == "scene":
                    scene = message
                else:
                    assert message["scene_id"] == scene["scene_id"]
            assert message["status"] == "applied", message
        assert _until_seq(app, message["seq"])["scene_id"] == scene["scene_id"]
        assert scene["definition"]["obstacles"][0]["position"] == [0.55, 0.0, 0.2]


def test_new_connection_starts_its_own_ids_and_keeps_the_scene(obstacle_server, sha256):
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        _command(app, 1, "edit_obstacle", scene_id=scene["scene_id"], **{**TABLE, "position": [0.6, 0.0, 0.2]})
        edited = app.expect("scene")
        app.expect("response")
        app.send("bye", reason="APP_CLOSED")
    with app_client(obstacle_server.port) as app:
        _, scene, _ = app.connect(sha256)
        assert scene == edited
        _command(app, 1, "select_scene", key=scene["scene_key"])
        assert app.expect("scene")["edited"] is False
        assert app.expect("response")["status"] == "applied"


def test_snapshot_never_overtakes_its_scene(obstacle_server, sha256):
    """States requested while scenes change must not reach the app before the scene they belong to."""
    with app_client(obstacle_server.port, timeout=15) as app:
        _, scene, _ = app.connect(sha256)
        done = threading.Event()

        def publish():
            while not done.is_set():
                obstacle_server.publish()

        publisher = threading.Thread(target=publish)
        publisher.start()
        try:
            for number in range(1, 21):
                _command(app, number, "select_scene", key="scene/default" if number % 2 else "scene/three-obstacles")
                while (message := app.receive()[0])["type"] != "response":
                    if message["type"] == "scene":
                        scene = message
                    else:
                        assert message["scene_id"] == scene["scene_id"]
                assert message["status"] == "applied"
        finally:
            done.set()
            publisher.join()
