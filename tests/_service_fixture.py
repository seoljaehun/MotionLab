"""Loopback helpers for integration tests with a real or scripted peer."""

import socket
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import mujoco

from motionlab_protocol.framing import FrameReader, encode_frame
from motionlab_protocol.messages import PROTOCOL_VERSION


@contextmanager
def listening_socket(timeout: float = 5.0) -> Iterator[socket.socket]:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        listener.settimeout(timeout)
        yield listener


@contextmanager
def fake_core(exchange: Callable[[socket.socket], None], timeout: float = 5.0) -> Iterator[int]:
    """Run one scripted Core conversation and surface any thread failure."""
    with listening_socket(timeout) as listener, ThreadPoolExecutor(max_workers=1) as executor:
        def serve() -> None:
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(timeout)
                exchange(conn)

        result = executor.submit(serve)
        yield listener.getsockname()[1]
        result.result(timeout=2 * timeout)


@contextmanager
def fake_app(port: int, timeout: float = 5.0) -> Iterator[socket.socket]:
    """Send scripted bytes over a client socket, then close it on leaving the test."""
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as conn:
        yield conn


def receive_exact(conn: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = conn.recv(size - len(data))
        if not chunk:
            raise EOFError(f"received {len(data)} of {size} bytes")
        data.extend(chunk)
    return bytes(data)


class AppClient:
    """Scripted viewer speaking the shared framing over a blocking socket."""

    def __init__(self, conn: socket.socket, client_id: str = "app-1") -> None:
        self.conn = conn
        self.client_id = client_id
        self.reader = FrameReader()

    def send(self, kind: str, **fields) -> None:
        self.conn.sendall(encode_frame(dict(type=kind, **fields)))

    def receive(self, *, skip_ping: bool = True) -> tuple[dict, bytes]:
        while True:
            while (frame := self.reader.pop()) is None:
                chunk = self.conn.recv(256 * 1024)
                if not chunk:
                    raise EOFError("Core closed the connection")
                self.reader.feed(chunk)
            if not (skip_ping and frame[0]["type"] == "ping"):
                return frame

    def expect(self, kind: str) -> dict:
        message, _ = self.receive()
        assert message["type"] == kind, message
        return message

    def expect_closed(self) -> None:
        """Only pings may precede the end of the stream."""
        try:
            message, _ = self.receive()
        except (EOFError, ConnectionResetError):
            return
        raise AssertionError(f"expected the connection to close, got {message}")

    def hello(self, model_sha256: str | None = None, **overrides) -> None:
        self.send("hello", **{**dict(protocol=PROTOCOL_VERSION, client_id=self.client_id,
                                     mujoco_version=mujoco.__version__, model_sha256=model_sha256), **overrides})

    def connect(self, model_sha256: str) -> tuple[dict, dict, dict]:
        """Finish the handshake with an already loaded model."""
        self.hello(model_sha256)
        welcome = self.expect("welcome")
        self.send("ready", model_id=welcome["model_id"], model_sha256=welcome["model_sha256"])
        return welcome, self.expect("scene"), self.expect("snapshot")


@contextmanager
def app_client(port: int, client_id: str = "app-1", timeout: float = 5.0) -> Iterator[AppClient]:
    with fake_app(port, timeout) as conn:
        yield AppClient(conn, client_id)


@contextmanager
def running_server(config, catalog, base_model, port: int = 0) -> Iterator:
    """Serve one session on ``port``, by default any free one, then stop it and check the thread ended."""
    # Windows tests import this module without Core's dependencies.
    from motionlab_core.service.server import CoreServer
    from motionlab_core.service.session import Session

    with Session(config, catalog) as session, ThreadPoolExecutor(max_workers=1) as executor:
        server = CoreServer(config, session, base_model, port=port)
        result = executor.submit(server.serve)
        try:
            yield server
        finally:
            server.stop()
            result.result(timeout=10)
