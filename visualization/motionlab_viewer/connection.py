"""Core 연결 상태기계 (specs/003-windows-integration/data-model.md §ViewerConnection). Qt와 MuJoCo에 의존하지 않는다."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from motionlab_protocol.framing import FrameReader
from motionlab_protocol.messages import PROTOCOL_VERSION, ProtocolCode, ProtocolError


class ConnectionState(StrEnum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    LIVE = "LIVE"
    LOST = "LOST"
    REJECTED = "REJECTED"
    MISMATCH = "MISMATCH"


class ModelLoadError(Exception):
    """The received base model cannot be read."""


@dataclass(frozen=True)
class Reason:
    """Why the connection is not live. Codes outside the protocol describe what the app observed itself."""

    code: str
    message: str
    expected: Any = None
    actual: Any = None


class Transport(Protocol):
    def open(self) -> None: ...
    def send(self, message: dict) -> None: ...
    def close(self) -> None: ...


class Display(Protocol):
    def load_model(self, blob: bytes, welcome: dict) -> None: ...
    def tcp_error(self, positions: list[float], tcp: dict) -> tuple[float, float]: ...


_CONNECTED = (ConnectionState.LIVE, ConnectionState.MISMATCH)
_RETRYABLE = (ConnectionState.DISCONNECTED, ConnectionState.CONNECTING, ConnectionState.LOST)


class ViewerConnection:
    """Turns transport events into a connection state and the latest consistent scene and snapshot.

    ``scene`` and ``snapshot`` change together, only after the IDs and the displayed TCP match. They keep the last good
    values while the connection is not live.
    """

    def __init__(self, transport: Transport, display: Display, *, client_id: str, mujoco_version: str,
                 connect_timeout_s: float, retry_interval_s: float,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._transport = transport
        self._display = display
        self._client_id = client_id
        self._mujoco_version = mujoco_version
        self._connect_timeout_s = connect_timeout_s
        self._retry_interval_s = retry_interval_s
        self._clock = clock

        self.state = ConnectionState.DISCONNECTED
        self.reason: Reason | None = None
        self.welcome: dict | None = None
        self.scene: dict | None = None
        self.snapshot: dict | None = None
        self.result: dict | None = None  # of the last ended execution in the received scene
        self.auto_retry = True
        self.attempt = 0  # changes with every connection attempt
        self._next_attempt = clock()
        self._loaded_sha256: str | None = None
        self._reset_connection()

    def _reset_connection(self) -> None:
        self._open = False
        self._reader = FrameReader()
        self._greeted = False  # welcome received on this connection
        self._ready = False
        self._received_scene: dict | None = None
        self._scene_is_new = False  # no snapshot has been compared with it yet
        self._last_seq = 0
        self._last_command = 0
        self.responses: list[dict] = []  # received and not used yet
        self._core_error: str | None = None
        self._last_received = self._last_sent = self._clock()

    @property
    def retrying(self) -> bool:
        return self.auto_retry and self.state in _RETRYABLE

    @property
    def command_scene_id(self) -> str | None:
        """Scene ID for the next command: the last scene received, even before its first snapshot."""
        return None if self._received_scene is None else self._received_scene["scene_id"]

    def send_command(self, name: str, args: dict) -> int:
        """Send one command while live and return its ID. A lost command is never sent again."""
        self._last_command += 1
        self._send(dict(type="command", id=self._last_command, name=name, args=args))
        return self._last_command

    # User actions

    def connect_now(self) -> None:
        if self._open:
            self._transport.close()
        self._connect()

    def set_auto_retry(self, enabled: bool) -> None:
        self.auto_retry = enabled
        self._next_attempt = self._clock() + self._retry_interval_s

    def shutdown(self) -> None:
        self.auto_retry = False
        if self._open:
            if self._greeted:
                self._send(dict(type="bye", reason="APP_CLOSED"))
            self._close()
        self.state = ConnectionState.DISCONNECTED

    # Transport events

    def tick(self) -> None:
        """Advance timers. Call often compared with the heartbeat."""
        now = self._clock()
        if not self._open:
            if self.retrying and now >= self._next_attempt:
                self._connect()
            return
        limit = self.welcome["timeout_s"] if self._greeted else self._connect_timeout_s
        if now - self._last_received >= limit:
            self._lose(Reason("TIMEOUT", f"no data from Core for {limit:g} s"))
        elif self._greeted and now - self._last_sent >= self.welcome["heartbeat_s"]:
            self._send(dict(type="ping"))

    def connected(self) -> None:
        self._last_received = self._clock()
        self._send(dict(type="hello", protocol=PROTOCOL_VERSION, client_id=self._client_id,
                        mujoco_version=self._mujoco_version, model_sha256=self._loaded_sha256))

    def disconnected(self, message: str) -> None:
        if self._open:
            code = "TCP_CLOSED" if self._greeted else "CONNECT_FAILED"
            self._lose(Reason(code, self._core_error or message))

    def received(self, data: bytes) -> None:
        if not self._open:
            return
        self._last_received = self._clock()
        self._reader.feed(data)
        try:
            while self._open and (frame := self._reader.pop()) is not None:
                self._handle(*frame)
        except ProtocolError as exc:
            reason = Reason(ProtocolCode.MALFORMED_MESSAGE, str(exc))
            # Retrying would repeat a failed handshake forever; a live connection may recover.
            if self.state in _CONNECTED:
                self._lose(reason)
            else:
                self._refuse(reason)

    # State changes

    def _connect(self) -> None:
        self._reset_connection()
        self.attempt += 1
        self._open = True
        self.state = ConnectionState.CONNECTING
        self.reason = None
        self._transport.open()

    def _close(self) -> None:
        self._open = False
        self._transport.close()

    def _lose(self, reason: Reason) -> None:
        self._close()
        self.state = ConnectionState.LOST
        self.reason = reason
        self._next_attempt = self._clock() + self._retry_interval_s

    def _refuse(self, reason: Reason) -> None:
        self._close()
        self.state = ConnectionState.REJECTED
        self.reason = reason

    def _send(self, message: dict) -> None:
        self._last_sent = self._clock()
        self._transport.send(message)

    # Messages

    def _handle(self, message: dict, blob: bytes) -> None:
        match message["type"]:
            case "ping":
                pass
            case "result" if self._received_scene is not None:
                self.result = message
            case "response" if self._ready:
                self.responses.append(message)
            case "reject":
                self._refuse(Reason(message["code"], message["message"], message["expected"], message["actual"]))
            case "bye":
                self._lose(Reason(message["reason"], "Core ended the connection"))
            case "error":
                self._core_error = f"{message['code']}: {message['message']}"
            case "welcome" if not self._greeted:
                self._on_welcome(message)
            case "model" if self._greeted and not self._ready:
                self._on_model(message, blob)
            case "scene" if self._ready:
                self._received_scene = message
                self.result = None
                self._scene_is_new = True
            case "snapshot" if self._received_scene is not None:
                self._on_snapshot(message)
            case kind:
                raise ProtocolError(f"unexpected {kind}")

    def _on_welcome(self, welcome: dict) -> None:
        for code, field, expected in (
            (ProtocolCode.PROTOCOL_MISMATCH, "protocol", PROTOCOL_VERSION),
            (ProtocolCode.MODEL_MISMATCH, "mujoco_version", self._mujoco_version),
        ):
            if welcome[field] != expected:
                self._refuse(Reason(code, f"{field} differs", expected=welcome[field], actual=expected))
                return
        self.welcome = welcome
        self._greeted = True
        if welcome["model_sha256"] == self._loaded_sha256:
            self._send_ready()

    def _on_model(self, message: dict, blob: bytes) -> None:
        digest = hashlib.sha256(blob).hexdigest()
        if not digest == message["sha256"] == self.welcome["model_sha256"]:
            self._refuse(Reason("MODEL_LOAD_FAILED", "the received model differs from its SHA-256",
                                expected=self.welcome["model_sha256"], actual=digest))
            return
        self._loaded_sha256 = None
        try:
            self._display.load_model(blob, self.welcome)
        except ModelLoadError as exc:
            self._refuse(Reason("MODEL_LOAD_FAILED", str(exc)))
            return
        self._loaded_sha256 = digest
        # Loading blocks the event loop, so bytes waiting in the socket must not look like silence.
        self._last_received = self._clock()
        self._send_ready()

    def _send_ready(self) -> None:
        self._ready = True
        self._send(dict(type="ready", model_id=self.welcome["model_id"], model_sha256=self._loaded_sha256))

    def _on_snapshot(self, snapshot: dict) -> None:
        if snapshot["seq"] <= self._last_seq:
            return
        if self.state is ConnectionState.MISMATCH and not self._scene_is_new:
            return  # only a new scene can resolve a mismatch
        self._last_seq = snapshot["seq"]
        self._scene_is_new = False
        mismatch = self._find_mismatch(snapshot)
        if mismatch is not None:
            self.state = ConnectionState.MISMATCH
            self.reason = mismatch
            return
        self.scene, self.snapshot = self._received_scene, snapshot
        self.state = ConnectionState.LIVE
        self.reason = None

    def _find_mismatch(self, snapshot: dict) -> Reason | None:
        welcome = self.welcome
        for code, field, expected in (
            (ProtocolCode.MODEL_MISMATCH, "model_id", welcome["model_id"]),
            ("SCENE_MISMATCH", "scene_id", self._received_scene["scene_id"]),
        ):
            if snapshot[field] != expected:
                return Reason(code, f"the state has another {field}", expected, snapshot[field])
        position, rotation = self._display.tcp_error(snapshot["positions"], snapshot["tcp"])
        # Written so that NaN is a mismatch too.
        if not (position <= welcome["tcp_position_tolerance_m"] and rotation <= welcome["tcp_rotation_tolerance_rad"]):
            return Reason(ProtocolCode.MODEL_MISMATCH, "the displayed TCP differs from Core",
                          f"<= {welcome['tcp_position_tolerance_m']:g} m, "
                          f"{welcome['tcp_rotation_tolerance_rad']:g} rad", f"{position:g} m, {rotation:g} rad")
        return None
