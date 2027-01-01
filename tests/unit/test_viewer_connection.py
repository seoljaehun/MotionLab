"""T015: 앱 연결 상태기계 (specs/003-windows-integration/data-model.md §ViewerConnection).

프로토콜 버전은 2다(specs/005-benchmark-case-generation/contracts/catalog-protocol.md).
"""

import copy
import hashlib
import struct

import pytest

from motionlab_protocol.framing import encode_frame
from motionlab_viewer.connection import ConnectionState as S
from motionlab_viewer.connection import ModelLoadError, ViewerConnection

BLOB = b"compiled model"
SHA = hashlib.sha256(BLOB).hexdigest()
CONNECT_TIMEOUT_S, RETRY_S, HEARTBEAT_S, TIMEOUT_S = 3.0, 1.0, 0.5, 2.0

WELCOME = dict(
    type="welcome", protocol=2, server_id="server", model_id="model", model_sha256=SHA, model_size=len(BLOB),
    mujoco_version="3", timestep_s=0.002, joint_names=list("abcdef"), joint_ranges=[[-1, 1]] * 6,
    heartbeat_s=HEARTBEAT_S, timeout_s=TIMEOUT_S, tcp_position_tolerance_m=1e-6, tcp_rotation_tolerance_rad=1e-6,
    catalog=dict(scenes=[], paths=[], benchmark=dict(types=[], show_review=False)))


def scene(scene_id="s1"):
    return dict(type="scene", scene_key="scene/a", scene_id=scene_id, edited=False, definition=dict(
        name="a", base_proxy="base", obstacles=[], initial_joint_positions=None))


def snapshot(seq=1, scene_id="s1", model_id="model"):
    return dict(type="snapshot", seq=seq, captured_at="2026-12-15T00:00:00+00:00", model_id=model_id,
                scene_id=scene_id, sim_time_s=0.0, positions=[0.0] * 6, velocities=[0.0] * 6,
                tcp=dict(position=[0, 0, 0], quaternion=[1, 0, 0, 0], rpy=[0, 0, 0]),
                check=dict(verdict="VALID", violations=[], min_distance=None, incomplete_reason=None), execution=None)


class Harness:
    """Fake clock, transport and display around one state machine."""

    def __init__(self):
        self.now = 100.0
        self.opens = 0
        self.is_open = False
        self.sent = []
        self.loaded = []
        self.load_error = None
        self.tcp_difference = (0.0, 0.0)
        self.machine = ViewerConnection(
            self, self, client_id="app", mujoco_version="3", connect_timeout_s=CONNECT_TIMEOUT_S,
            retry_interval_s=RETRY_S, clock=lambda: self.now)

    # transport
    def open(self):
        self.opens += 1
        self.is_open = True
        self.sent = []

    def send(self, message):
        assert self.is_open
        self.sent.append(message)

    def close(self):
        self.is_open = False

    # display
    def load_model(self, blob, welcome):
        if self.load_error:
            raise ModelLoadError(self.load_error)
        self.loaded.append(blob)

    def tcp_error(self, positions, tcp):
        return self.tcp_difference

    def receive(self, *messages, blob=b""):
        self.machine.received(b"".join(
            encode_frame(message, blob if message["type"] == "model" else b"") for message in messages))

    def advance(self, seconds):
        self.now += seconds
        self.machine.tick()

    def live(self):
        self.machine.tick()
        self.machine.connected()
        self.receive(WELCOME, *([] if self.loaded else [dict(type="model", sha256=SHA)]), blob=BLOB)
        self.receive(scene(), snapshot())
        assert self.machine.state is S.LIVE


@pytest.fixture
def h():
    return Harness()


def types(h):
    return [message["type"] for message in h.sent]


def test_handshake_is_live_only_after_everything_matches(h):
    m = h.machine
    assert m.state is S.DISCONNECTED and m.retrying
    m.tick()
    assert m.state is S.CONNECTING and h.opens == 1
    m.connected()
    assert h.sent == [dict(type="hello", protocol=2, client_id="app", mujoco_version="3", model_sha256=None)]
    h.receive(WELCOME)
    assert m.state is S.CONNECTING and types(h) == ["hello"]
    h.receive(dict(type="model", sha256=SHA), blob=BLOB)
    assert h.loaded == [BLOB]
    assert h.sent[-1] == dict(type="ready", model_id="model", model_sha256=SHA)
    h.receive(scene())
    assert m.state is S.CONNECTING and m.snapshot is None
    h.receive(snapshot())
    assert m.state is S.LIVE and m.snapshot["seq"] == 1 and m.scene["scene_id"] == "s1"


def test_split_bytes_are_joined(h):
    h.machine.tick()
    h.machine.connected()
    data = encode_frame(WELCOME) + encode_frame(dict(type="model", sha256=SHA), BLOB)
    for index in range(len(data)):
        h.machine.received(data[index:index + 1])
    assert types(h) == ["hello", "ready"]


def test_retries_at_the_interval_after_a_failed_attempt(h):
    m = h.machine
    m.tick()
    m.disconnected("refused")
    assert m.state is S.LOST and m.retrying and "refused" in m.reason.message
    h.advance(RETRY_S - 0.1)
    assert h.opens == 1
    h.advance(0.1)
    assert m.state is S.CONNECTING and h.opens == 2


def test_attempt_times_out_only_without_any_bytes(h):
    h.machine.tick()
    h.machine.connected()
    for _ in range(3):  # Core pings while it checks another app
        h.advance(CONNECT_TIMEOUT_S - 0.1)
        h.receive(dict(type="ping"))
    assert h.machine.state is S.CONNECTING
    h.advance(CONNECT_TIMEOUT_S)
    assert h.machine.state is S.LOST and h.machine.reason.code == "TIMEOUT" and not h.is_open


def test_auto_retry_can_be_stopped_and_connect_now_still_works(h):
    m = h.machine
    m.tick()
    m.disconnected("refused")
    m.set_auto_retry(False)
    h.advance(10 * RETRY_S)
    assert h.opens == 1 and not m.retrying
    m.connect_now()
    assert h.opens == 2 and m.state is S.CONNECTING
    m.disconnected("refused")
    m.set_auto_retry(True)
    h.advance(RETRY_S)
    assert h.opens == 3


@pytest.mark.parametrize("code", ["BUSY", "PROTOCOL_MISMATCH", "MODEL_MISMATCH", "MALFORMED_MESSAGE"])
def test_rejection_stops_retrying_until_the_user_tries(h, code):
    m = h.machine
    m.tick()
    m.connected()
    h.receive(dict(type="reject", code=code, message="no", expected=1, actual=2))
    assert m.state is S.REJECTED and not m.retrying and not h.is_open
    assert (m.reason.code, m.reason.expected, m.reason.actual) == (code, 1, 2)
    m.disconnected("closed")
    h.advance(100)
    assert m.state is S.REJECTED and h.opens == 1
    m.connect_now()
    assert m.state is S.CONNECTING and h.opens == 2


@pytest.mark.parametrize(("changes", "code"), [
    (dict(protocol=1), "PROTOCOL_MISMATCH"), (dict(mujoco_version="4"), "MODEL_MISMATCH")])
def test_app_checks_versions_itself(h, changes, code):
    h.machine.tick()
    h.machine.connected()
    h.receive({**WELCOME, **changes})
    assert h.machine.state is S.REJECTED and h.machine.reason.code == code
    assert h.machine.reason.expected != h.machine.reason.actual


def test_unreadable_model_is_rejected(h):
    h.load_error = "bad model"
    h.machine.tick()
    h.machine.connected()
    h.receive(WELCOME, dict(type="model", sha256=SHA), blob=BLOB)
    assert h.machine.state is S.REJECTED and "bad model" in h.machine.reason.message
    assert types(h) == ["hello"]


def test_model_with_wrong_content_is_never_loaded(h):
    h.machine.tick()
    h.machine.connected()
    h.receive(WELCOME, dict(type="model", sha256=SHA), blob=b"other content")
    assert h.machine.state is S.REJECTED and h.loaded == []


def test_old_states_of_the_same_connection_are_dropped(h):
    h.live()
    h.receive(snapshot(5))
    h.receive(snapshot(4), snapshot(5))
    assert h.machine.snapshot["seq"] == 5 and h.machine.state is S.LIVE


def test_new_connection_restarts_the_sequence_and_reuses_the_model(h):
    h.live()
    h.receive(snapshot(50))
    h.machine.disconnected("closed")
    assert h.machine.state is S.LOST and h.machine.snapshot["seq"] == 50
    h.advance(RETRY_S)
    h.machine.connected()
    assert h.sent[0]["model_sha256"] == SHA
    h.receive(WELCOME)
    assert types(h) == ["hello", "ready"]
    h.receive(scene("s2"), snapshot(1, "s2"))
    assert h.machine.state is S.LIVE and h.machine.snapshot["seq"] == 1 and len(h.loaded) == 1


def test_waiting_for_the_first_state_of_a_new_scene_is_not_a_mismatch(h):
    h.live()
    h.receive(scene("s2"))
    assert h.machine.state is S.LIVE
    assert h.machine.scene["scene_id"] == h.machine.snapshot["scene_id"] == "s1"
    assert h.machine.command_scene_id == "s2"
    h.receive(snapshot(2, "s2"))
    assert h.machine.scene["scene_id"] == h.machine.snapshot["scene_id"] == "s2"


@pytest.mark.parametrize("bad", [snapshot(2, "other"), snapshot(2, model_id="other")])
def test_different_ids_are_a_mismatch_until_a_matching_scene(h, bad):
    h.live()
    h.receive(bad)
    assert h.machine.state is S.MISMATCH and h.machine.snapshot["seq"] == 1
    h.receive(snapshot(3))
    assert h.machine.state is S.MISMATCH
    h.receive(scene())
    assert h.machine.state is S.MISMATCH
    h.receive(snapshot(4))
    assert h.machine.state is S.LIVE and h.machine.reason is None


@pytest.mark.parametrize("difference", [(2e-6, 0.0), (0.0, 2e-6), (float("nan"), 0.0)])
def test_tcp_difference_prevents_live(h, difference):
    h.tcp_difference = difference
    h.machine.tick()
    h.machine.connected()
    h.receive(WELCOME, dict(type="model", sha256=SHA), scene(), snapshot(), blob=BLOB)
    assert h.machine.state is S.MISMATCH and h.machine.snapshot is None


def test_heartbeat_and_silence_while_live(h):
    h.live()
    count = len(h.sent)
    h.advance(HEARTBEAT_S)
    assert types(h)[count:] == ["ping"]
    h.receive(dict(type="ping"))
    h.advance(TIMEOUT_S - 0.01)
    assert h.machine.state is S.LIVE
    h.advance(0.02)
    assert h.machine.state is S.LOST and h.machine.reason.code == "TIMEOUT" and h.machine.retrying


def test_core_shutdown_is_lost_and_retried(h):
    h.live()
    h.receive(dict(type="bye", reason="CORE_SHUTDOWN"))
    assert h.machine.state is S.LOST and h.machine.reason.code == "CORE_SHUTDOWN" and h.machine.retrying


def test_malformed_input_never_changes_the_shown_state(h):
    h.machine.tick()
    h.machine.connected()
    h.machine.received(bytes(8))
    assert h.machine.state is S.REJECTED and h.machine.reason.code == "MALFORMED_MESSAGE"

    h.machine.connect_now()
    h.machine.connected()
    h.receive(WELCOME, dict(type="model", sha256=SHA), scene(), snapshot(), blob=BLOB)
    shown = copy.deepcopy(h.machine.snapshot)
    h.machine.received(bytes(8))
    assert h.machine.state is S.LOST and h.machine.retrying and h.machine.snapshot == shown


@pytest.mark.parametrize("early", [scene(), snapshot(), WELCOME | dict(type="welcome")])
def test_messages_out_of_order_are_a_format_error(h, early):
    h.machine.tick()
    h.machine.connected()
    if early["type"] == "welcome":
        h.receive(WELCOME)
    h.receive(early)
    assert h.machine.state is S.REJECTED and h.machine.reason.code == "MALFORMED_MESSAGE"


def test_shutdown_says_goodbye_and_stops(h):
    h.live()
    h.machine.shutdown()
    assert h.sent[-1] == dict(type="bye", reason="APP_CLOSED") and not h.is_open
    h.advance(100)
    assert h.opens == 1


def test_command_ids_restart_with_each_connection(h):
    h.live()
    m = h.machine
    first_attempt = m.attempt
    assert [m.send_command("select_scene", dict(key="a")) for _ in range(2)] == [1, 2]
    assert h.sent[-1] == dict(type="command", id=2, name="select_scene", args=dict(key="a"))
    h.receive(dict(type="response", id=1, status="applied", seq=2))
    assert [message["id"] for message in m.responses] == [1]
    m.disconnected("gone")
    m.connect_now()
    assert m.attempt != first_attempt and not m.responses
    m.connected()
    h.receive(WELCOME, scene(), snapshot())
    assert types(h) == ["hello", "ready"]  # unanswered commands are never sent again
    assert m.send_command("select_scene", dict(key="a")) == 1


def test_result_is_kept_until_another_scene_arrives(h):
    h.live()
    result = dict(type="result", run_id="r1", path_id="p", scene_id="s1", mode="KINEMATIC", status="COMPLETED",
                  stop_reason=None, stop_message=None, error_code=None, record_dir="/r", record_error=None,
                  outcome="VALID", verdict="VALID", sample_count=1, invalid_count=0, first_invalid=None)
    h.receive(snapshot(2), result)
    assert h.machine.result == result and h.machine.state is S.LIVE
    h.machine.disconnected("gone")
    assert h.machine.result == result  # the last values stay visible
    h.advance(RETRY_S)
    h.machine.connected()
    h.receive(WELCOME, scene(), result, snapshot())
    assert h.machine.result == result
    h.receive(scene("s2"), snapshot(2, "s2"))
    assert h.machine.result is None


# T051: faults and reconnection (contracts/protocol.md §프레임, §단절)

def _frame(body):
    return struct.pack("!II", len(body), 0) + body


BAD_INPUT = dict(
    length=bytes(8), not_json=_frame(b"{"), unknown_type=_frame(b'{"type":"nothing"}'),
    missing_field=_frame(b'{"type":"snapshot","seq":9}'),
)


@pytest.mark.parametrize("bad", BAD_INPUT.values(), ids=BAD_INPUT)
def test_bad_message_while_live_is_lost_and_retried(h, bad):
    h.live()
    shown = copy.deepcopy((h.machine.scene, h.machine.snapshot))
    # A good state behind the bad message must not be used either.
    h.machine.received(bad + encode_frame(snapshot(5)))
    assert h.machine.state is S.LOST and h.machine.reason.code == "MALFORMED_MESSAGE"
    assert (h.machine.scene, h.machine.snapshot) == shown and not h.is_open
    h.advance(RETRY_S)
    assert h.machine.state is S.CONNECTING and h.opens == 2


@pytest.mark.parametrize("bad", BAD_INPUT.values(), ids=BAD_INPUT)
def test_bad_message_during_a_mismatch_is_lost_and_retried(h, bad):
    h.live()
    h.receive(snapshot(2, scene_id="other"))
    assert h.machine.state is S.MISMATCH
    h.machine.received(bad)
    assert h.machine.state is S.LOST and h.machine.reason.code == "MALFORMED_MESSAGE" and h.machine.retrying


@pytest.mark.parametrize("greeted", [False, True])
@pytest.mark.parametrize("bad", BAD_INPUT.values(), ids=BAD_INPUT)
def test_bad_message_during_the_handshake_stops_retrying(h, bad, greeted):
    h.machine.tick()
    h.machine.connected()
    if greeted:
        h.receive(WELCOME)
    h.machine.received(bad)
    assert h.machine.state is S.REJECTED and h.machine.reason.code == "MALFORMED_MESSAGE"
    h.advance(100 * RETRY_S)
    assert h.opens == 1
    h.machine.connect_now()
    assert h.machine.state is S.CONNECTING


@pytest.mark.parametrize("lose", [
    lambda h: h.advance(TIMEOUT_S), lambda h: h.machine.disconnected("gone"),
    lambda h: h.receive(dict(type="bye", reason="CORE_SHUTDOWN")),
], ids=["silence", "tcp", "bye"])
def test_lost_connection_is_retried_until_the_user_stops_it(h, lose):
    h.live()
    lose(h)
    assert h.machine.state is S.LOST and h.machine.retrying
    h.machine.set_auto_retry(False)
    h.advance(100 * RETRY_S)
    assert h.machine.state is S.LOST and h.opens == 1
    h.machine.connect_now()  # works at once, also without automatic attempts
    assert h.machine.state is S.CONNECTING and h.opens == 2
    h.machine.disconnected("refused")
    h.advance(100 * RETRY_S)
    assert h.opens == 2
    h.machine.set_auto_retry(True)
    h.advance(RETRY_S)
    assert h.opens == 3
    h.machine.connected()
    h.receive(WELCOME)
    assert h.machine.state is S.CONNECTING  # not live before the state matches
    h.receive(scene(), snapshot())
    assert h.machine.state is S.LIVE
