"""Loopback helpers for integration tests with a real or scripted peer."""

import socket
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager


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
