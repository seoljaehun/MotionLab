"""Windows 앱 연결 하나를 받는 TCP 서버 (specs/003-windows-integration/contracts/protocol.md).

The caller's thread accepts connections. Each connection has one thread that receives and one that sends. The sender
keeps control messages in order and builds the state only when the previous send has finished, so states never queue up.
While an execution runs, the sender builds a new state ``publish_hz`` times per second.
"""

from __future__ import annotations

import logging
import select
import socket
import threading
import time
import uuid
from collections import deque
from typing import Any

import mujoco

from motionlab_protocol.framing import FrameReader, encode_frame
from motionlab_protocol.messages import PROTOCOL_VERSION, ProtocolCode, ProtocolError

from ..errors import CoreError
from ..wakeup import Wakeup
from .base_model import BaseModel
from .catalog import RequestError
from .config import ServiceConfig
from .session import Session

HOST = "127.0.0.1"
_LOG = logging.getLogger(__name__)
_RECEIVE_SIZE = 64 * 1024
_KEPT_RESPONSES = 64  # contracts/protocol.md §중복과 순서


class _Closed(Exception):
    """The connection has ended; its reason is already recorded."""


class CoreServer:
    def __init__(self, config: ServiceConfig, session: Session, base_model: BaseModel, *,
                 port: int | None = None) -> None:
        self.config = config
        self.session = session
        self.base_model = base_model
        self.server_id = uuid.uuid4().hex
        self.lock = threading.RLock()  # guards the app slot below and every connection's received/closed
        self._activity = Wakeup()  # a byte arrived or a connection closed, for the waiting candidate
        self._holder: _Connection | None = None
        self._candidate: _Connection | None = None
        self._connections: set[_Connection] = set()
        self._stopping = False
        self._wake_receiver, self._wake_sender = socket.socketpair()
        try:
            self._listener = socket.create_server((HOST, config.port if port is None else port))
        except OSError:
            self._close_wakeups()
            raise
        self.address = self._listener.getsockname()
        self.port = self.address[1]
        session.on_result = self._publish_result

    def serve(self) -> None:
        """Accept connections until ``stop()``, then close them all and release the sockets."""
        try:
            while not self._stopping:
                ready, _, _ = select.select([self._listener, self._wake_receiver], [], [])
                if self._wake_receiver in ready:
                    break
                try:
                    sock, _ = self._listener.accept()
                except OSError as exc:  # the peer may disappear before accept
                    _LOG.warning("accept failed: %s", exc)
                    continue
                connection = _Connection(self, sock)
                with self.lock:
                    self._connections.add(connection)
                connection.start()
        finally:
            self._listener.close()
            with self.lock:
                self._stopping = True
                connections = tuple(self._connections)
            for connection in connections:
                connection.finish("CORE_SHUTDOWN", dict(type="bye", reason="CORE_SHUTDOWN"))
            for connection in connections:
                connection.join()
            self._close_wakeups()

    def _close_wakeups(self) -> None:
        self._wake_receiver.close()
        self._wake_sender.close()
        self._activity.close()

    def stop(self) -> None:
        """Ask ``serve()`` to end. Safe to call from a signal handler and more than once."""
        self._stopping = True
        try:
            self._wake_sender.send(b"x")
        except OSError:
            pass  # serve() already ended

    def publish(self) -> None:
        """Send the active app a new state as soon as its previous send is done."""
        with self.lock:
            holder = self._holder
        if holder is not None:
            holder.request_snapshot()

    def _publish_result(self) -> None:
        """Send the final state and then the result. Called with the session lock held."""
        with self.lock:
            holder = self._holder
        if holder is not None:
            holder.send_result()

    def claim(self, connection: _Connection) -> bool:
        """Give the only app slot to ``connection``. False means another live app keeps it (research R8).

        Old connections are closed without ``lock``, because that takes the session lock, which always comes first.
        """
        try:
            while True:
                with self.lock:
                    holder = self._holder
                    if connection.closed or self._stopping:
                        raise _Closed
                    replacing = holder is None or holder.client_id == connection.client_id
                    if replacing:
                        self._holder = connection
                    elif self._candidate not in (None, connection):
                        return False
                    else:
                        self._candidate = connection
                        received = holder.received
                if replacing:
                    if holder is not None:
                        holder.close("REPLACED")
                    return True
                holder.send(dict(type="ping"))
                if self._is_alive(holder, received):
                    return False
                holder.close("TIMEOUT")
        finally:
            with self.lock:
                if self._candidate is connection:
                    self._candidate = None

    def _is_alive(self, holder: _Connection, received: int) -> bool:
        """Wait for any new byte from the holder. One that closes meanwhile is not alive."""
        deadline = time.monotonic() + self.config.timeout_s
        while True:
            with self.lock:
                if holder.closed or self._stopping:
                    return False
                if holder.received != received:
                    return True
            if (remaining := deadline - time.monotonic()) <= 0:
                return False
            self._activity.wait(remaining)

    def on_received(self) -> None:
        """Wake a candidate. Called with the lock held."""
        if self._candidate is not None:
            self._activity.set()

    def on_closed(self, connection: _Connection) -> None:
        with self.lock:
            if self._holder is connection:
                self._holder = None
            if self._candidate is not None:
                self._activity.set()

    def forget(self, connection: _Connection) -> None:
        with self.lock:
            self._connections.discard(connection)


class _Connection:
    def __init__(self, server: CoreServer, sock: socket.socket) -> None:
        self.server = server
        self.session = server.session
        self.client_id: str | None = None
        self.received = 0
        self.closed = False
        self._close_reason = ""
        self._active = False
        self._attached = False  # ACTIVE for the session, which must hear of the end; guarded by the session lock
        self._sock = sock
        self._timeout_s = server.config.timeout_s
        self._heartbeat_s = server.config.heartbeat_s
        self._publish_s = 1 / server.config.publish_hz
        self._next_state = 0.0  # when the next state of a running execution is due; used by the sender only
        # recv() is guarded by poll(), so this limits one whole sendall().
        sock.settimeout(self._timeout_s)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._reader = FrameReader()
        self._last_command = 0
        self._responses: dict[int, dict] = {}  # the latest ones, oldest first
        self._outgoing = threading.Lock()  # guards the fields below
        self._wake = Wakeup()  # they changed
        self._messages: deque[tuple[dict, bytes]] = deque()
        self._snapshot_due = False
        self._finishing = False
        self._finished = False  # threads ended and the wakeup is released
        self._receiver = threading.Thread(target=self._run, name="motionlab-service-receive", daemon=True)
        self._sender = threading.Thread(target=self._send_loop, name="motionlab-service-send", daemon=True)

    def start(self) -> None:
        self._sender.start()
        self._receiver.start()

    def join(self) -> None:
        self._receiver.join()  # it joins the sender before ending

    # Outgoing

    def send(self, message: dict, blob: bytes = b"") -> None:
        with self._outgoing:
            if not self._finishing:
                self._messages.append((message, blob))
                self._wake.set()

    def request_snapshot(self) -> None:
        with self._outgoing:
            if self._active and not self._finishing:
                self._snapshot_due = True
                self._wake.set()

    def send_result(self) -> None:
        """An app that is not ready yet gets the result at the end of its handshake."""
        with self._outgoing:
            active = self._active
        if active:
            self.send(self.session.snapshot())
            self.send(self.session.last_result)

    def finish(self, reason: str, message: dict) -> None:
        """Send a last message, then close."""
        with self._outgoing:
            if self._finishing:
                return
            self._messages.append((message, b""))
            self._finishing = True
            self._snapshot_due = False
            self._wake.set()
        self._mark_closed(reason)

    def close(self, reason: str) -> None:
        """Close at once, waking both threads."""
        with self._outgoing:
            self._finishing = True
            self._messages.clear()
            self._snapshot_due = False
            if not self._finished:
                self._wake.set()
        self._mark_closed(reason)
        try:
            self._sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # the peer already closed it

    def _mark_closed(self, reason: str) -> None:
        """Pause a running execution, then free the app slot, so that no late pause can hit the next app's run.

        Both are done on return, even if another thread closed the connection first.
        """
        with self.server.lock:
            if not self.closed:
                self.closed = True
                self._close_reason = reason
                _LOG.info("connection %s closed: %s", self.client_id, reason)
        with self.session.lock:
            attached, self._attached = self._attached, False
            # On shutdown the session itself ends the run.
            if attached and self._close_reason != "CORE_SHUTDOWN":
                self.session.disconnected(self._close_reason)
        self.server.on_closed(self)

    def _send_loop(self) -> None:
        try:
            while (item := self._next_message()) is not None:
                self._sock.sendall(encode_frame(*item))
            self._sock.shutdown(socket.SHUT_WR)
        except TimeoutError:
            self.close("TIMEOUT")
        except OSError:
            self.close("TCP_CLOSED")
        except Exception:
            _LOG.exception("cannot build or send a message")
            self.close("INTERNAL_ERROR")

    def _next_message(self) -> tuple[dict, bytes] | None:
        while True:
            with self._outgoing:
                if self._messages:
                    return self._messages.popleft()
                if self._finishing:
                    return None
                wait_s = self._heartbeat_s
                due = self._snapshot_due
                if self._active and self.session.running:
                    wait_s = min(wait_s, self._next_state - time.monotonic())
                    due = due or wait_s <= 0
            if due:
                # A command queues its scene and response under the same lock, so this state belongs to the last
                # scene queued before it.
                with self.session.lock:
                    with self._outgoing:
                        if self._messages or self._finishing:
                            continue
                        self._snapshot_due = False
                    now = time.monotonic()
                    # Keep the rate on average, but do not catch up after a slow send.
                    self._next_state = max(self._next_state + self._publish_s, now)
                    return self.session.snapshot(), b""
            if not self._wake.wait(wait_s) and wait_s == self._heartbeat_s:
                return dict(type="ping"), b""

    # Incoming

    def _run(self) -> None:
        try:
            self._handshake()
            while True:
                self._handle_active(self._receive())
        except _Closed:
            pass
        except ProtocolError as exc:
            # Bad lengths lose the frame boundary. Other errors reach here only before ACTIVE.
            kind = (dict(type="error") if exc.close_connection
                    else dict(type="reject", expected=None, actual=None))
            self.finish("PROTOCOL_ERROR", dict(**kind, code=ProtocolCode.MALFORMED_MESSAGE, message=str(exc)))
        except Exception:
            _LOG.exception("connection handler failed")
            self.finish("INTERNAL_ERROR", dict(type="error", code=ProtocolCode.INTERNAL_ERROR,
                                               message="unexpected Core error; see the Core log"))
        finally:
            self._sender.join()
            self._drain()
            self._sock.close()
            with self._outgoing:
                self._finished = True
                self._wake.close()
            self.server.forget(self)

    def _handshake(self) -> None:
        config, model = self.server.config, self.server.base_model
        hello = self._expect("hello", deadline=time.monotonic() + self._timeout_s)
        self.client_id = hello["client_id"]
        if hello["protocol"] != PROTOCOL_VERSION:
            self._reject(ProtocolCode.PROTOCOL_MISMATCH, "protocol versions differ", PROTOCOL_VERSION,
                         hello["protocol"])
        if hello["mujoco_version"] != mujoco.__version__:
            self._reject(ProtocolCode.MODEL_MISMATCH, "MuJoCo versions differ",
                         dict(mujoco_version=mujoco.__version__), dict(mujoco_version=hello["mujoco_version"]))
        if not self.server.claim(self):
            self._reject(ProtocolCode.BUSY, "another app is connected")

        info, tolerances = model.info, self.session.tolerances
        self.send(dict(
            type="welcome", protocol=PROTOCOL_VERSION, server_id=self.server.server_id, model_id=str(info.model_id),
            model_sha256=model.sha256, model_size=len(model.data), mujoco_version=mujoco.__version__,
            timestep_s=info.timestep, joint_names=list(info.joint_names), joint_ranges=info.joint_ranges.tolist(),
            heartbeat_s=config.heartbeat_s, timeout_s=config.timeout_s,
            tcp_position_tolerance_m=tolerances.windows_tcp_position_m,
            tcp_rotation_tolerance_rad=tolerances.windows_tcp_rotation_rad, catalog=self.session.catalog.message(),
        ))
        if hello["model_sha256"] != model.sha256:
            self.send(dict(type="model", sha256=model.sha256), model.data)

        ready = self._expect("ready")
        expected = dict(model_id=str(info.model_id), model_sha256=model.sha256)
        actual = {key: ready[key] for key in expected}
        if actual != expected:
            self._reject(ProtocolCode.MODEL_MISMATCH, "the app loaded a different model", expected, actual)
        with self.session.lock:
            if self.closed:
                raise _Closed
            self._attached = True
            self.session.reconnected()
            self.send(self.session.scene_message())
            if self.session.last_result is not None:
                self.send(self.session.last_result)
            with self._outgoing:
                self._active = True
            self.request_snapshot()
        _LOG.info("connection %s active", self.client_id)

    def _reject(self, code: ProtocolCode, message: str, expected: Any = None, actual: Any = None) -> None:
        self.finish(code, dict(type="reject", code=code, message=message, expected=expected, actual=actual))
        raise _Closed

    def _expect(self, kind: str, *, deadline: float | None = None) -> dict:
        while True:
            message = self._receive(deadline)
            if message["type"] == kind:
                return message
            if message["type"] == "command":
                self._refuse(message, ProtocolCode.NOT_READY, "the connection is not ready for commands")
            elif message["type"] != "ping":
                raise ProtocolError(f"expected {kind}, got {message['type']}")

    def _handle_active(self, message: dict) -> None:
        if message["type"] == "command":
            self._handle_command(message)
        elif message["type"] != "ping":
            self._report_malformed(f"unexpected {message['type']}")

    def _handle_command(self, command: dict) -> None:
        number = command["id"]
        if number <= self._last_command:
            if number in self._responses:
                self.send(self._responses[number])
            else:
                self._refuse(command, ProtocolCode.STALE_COMMAND, f"command {number} is too old", "id")
            return
        with self.session.lock:
            if self.closed:
                return  # a lost or replaced app must not change the state any more
            try:
                scene_changed = self.session.apply(command["name"], command["args"])
            except (CoreError, RequestError) as exc:
                response = self._refuse(command, exc.code, exc.message, exc.field)
            else:
                if scene_changed:
                    self.send(self.session.scene_message())
                response = dict(type="response", id=number, status="applied", seq=self.session.next_seq)
                self.send(response)
                self.request_snapshot()
        self._last_command = number
        self._responses[number] = response
        if len(self._responses) > _KEPT_RESPONSES:
            del self._responses[next(iter(self._responses))]

    def _refuse(self, command: dict, code: str, message: str, field: str | None = None) -> dict:
        response = dict(type="response", id=command["id"], status="rejected", code=str(code), field=field,
                        message=message)
        self.send(response)
        return response

    def _report_malformed(self, message: str) -> None:
        self.send(dict(type="error", code=ProtocolCode.MALFORMED_MESSAGE, message=message))

    def _receive(self, deadline: float | None = None) -> dict:
        """Return the next message. Without a deadline, any received byte restarts the timeout."""
        while True:
            try:
                frame = self._reader.pop()
            except ProtocolError as exc:
                if exc.close_connection or not self._active:
                    raise
                self._report_malformed(str(exc))
                continue
            if frame is not None:
                if frame[0]["type"] == "bye":
                    self.close("APP_CLOSED")
                    raise _Closed
                return frame[0]
            remaining = self._timeout_s if deadline is None else max(0.0, deadline - time.monotonic())
            if not (chunk := self._read(remaining)):
                raise _Closed
            self._reader.feed(chunk)

    def _read(self, timeout_s: float) -> bytes:
        """Read once, closing the connection when nothing arrives or the peer is gone."""
        try:
            poller = select.poll()
            poller.register(self._sock, select.POLLIN)
            if not poller.poll(timeout_s * 1000):
                self.close("TIMEOUT")
                return b""
            chunk = self._sock.recv(_RECEIVE_SIZE)
        except OSError:
            chunk = b""
        if not chunk:
            self.close("TCP_CLOSED")
            return b""
        with self.server.lock:
            self.received += len(chunk)
            self.server.on_received()
        return chunk

    def _drain(self) -> None:
        """Let the peer read the last message: closing with unread input would reset the connection."""
        deadline = time.monotonic() + self._heartbeat_s
        poller = select.poll()
        poller.register(self._sock, select.POLLIN)
        try:
            while (remaining := deadline - time.monotonic()) > 0 and poller.poll(remaining * 1000):
                if not self._sock.recv(_RECEIVE_SIZE):
                    return
        except OSError:
            pass
