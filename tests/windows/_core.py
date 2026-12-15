"""Real and scripted Cores for Windows unittest cases."""

import select
import socket
import threading
import time
from contextlib import contextmanager

from motionlab_protocol.framing import encode_frame
from tests._service_fixture import AppClient, app_client, fake_core


def core_state(port: int):
    """Read welcome, scene and state from Core without the viewer."""
    with app_client(port, "probe", timeout=15) as app:
        app.hello()
        welcome = app.expect("welcome")
        message, blob = app.receive()
        assert message["type"] == "model"
        app.send("ready", model_id=welcome["model_id"], model_sha256=welcome["model_sha256"])
        result = welcome, blob, app.expect("scene"), app.expect("snapshot")
        app.send("bye", reason="APP_CLOSED")
        return result


def without_identity(snapshot: dict) -> dict:
    return {key: value for key, value in snapshot.items() if key not in ("seq", "captured_at")}


def replay(recorded, *, welcome=None, model=None, scene=None, snapshot=None, extra=b""):
    """A scripted Core that repeats recorded messages with the given differences, then sends ``extra``."""
    real_welcome, blob, real_scene, real_snapshot = recorded

    def exchange(conn):
        core = AppClient(conn)
        try:
            core.expect("hello")
            welcomed = {**real_welcome, **(welcome or {})}
            conn.sendall(encode_frame(welcomed))
            if welcome is None or model is not None:
                conn.sendall(encode_frame(dict(type="model", sha256=welcomed["model_sha256"]), model or blob))
                core.expect("ready")
                conn.sendall(encode_frame({**real_scene, **(scene or {})}))
                conn.sendall(encode_frame({**real_snapshot, **(snapshot or {})}) + extra)
            while True:
                core.receive()
        except (EOFError, ConnectionError):
            pass

    return fake_core(exchange, timeout=15)


class Relay:
    """Passes bytes between the viewer and Core, and can break the connection in ways that a program cannot."""

    def __init__(self, core_port: int) -> None:
        self.core_port = core_port
        self.from_app = b""  # everything the app sent
        self.frozen = False  # connections stay open, but nothing passes
        self._pairs: list[tuple[socket.socket, socket.socket]] = []
        self._lock = threading.Lock()
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port = self._listener.getsockname()[1]
        self._stopping = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cut(self) -> float:
        """Drop the open connections and return when."""
        with self._lock:
            self._drop()
            return time.monotonic()

    def freeze(self) -> float:
        with self._lock:
            self.frozen = True
            return time.monotonic()

    def thaw(self) -> None:
        """Pass new connections again. The silent ones are gone."""
        with self._lock:
            self._drop()
            self.frozen = False

    def to_app(self, data: bytes) -> float:
        """Send bytes to the app as if Core had."""
        with self._lock:
            self._pairs[-1][0].sendall(data)
            return time.monotonic()

    def close(self) -> None:
        self._stopping = True
        self._thread.join()
        self._drop()
        self._listener.close()

    def _drop(self) -> None:
        for pair in self._pairs:
            for sock in pair:
                sock.close()
        self._pairs.clear()

    def _run(self) -> None:
        while not self._stopping:
            with self._lock:
                peers = {}
                if not self.frozen:
                    for app, core in self._pairs:
                        peers[app], peers[core] = core, app
                ready, _, _ = select.select([self._listener, *peers], [], [], 0)
                for sock in ready:
                    if sock is self._listener:
                        self._accept()
                    else:
                        self._pass(sock, peers[sock])
            if not ready:
                time.sleep(0.001)

    def _accept(self) -> None:
        app, _ = self._listener.accept()
        try:
            core = socket.create_connection(("127.0.0.1", self.core_port), timeout=2)
        except OSError:
            app.close()
            return
        for sock in (app, core):
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._pairs.append((app, core))

    def _pass(self, source: socket.socket, target: socket.socket) -> None:
        if source.fileno() < 0:
            return  # its pair ended in this round
        try:
            data = source.recv(1 << 20)
            if data:
                target.sendall(data)
        except OSError:
            data = b""
        pair = next(pair for pair in self._pairs if source in pair)
        if source is pair[0]:
            self.from_app += data
        if not data:
            self._pairs.remove(pair)
            for sock in pair:
                sock.close()


@contextmanager
def relay(core_port: int):
    passing = Relay(core_port)
    try:
        yield passing
    finally:
        passing.close()
