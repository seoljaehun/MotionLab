"""상태기계와 Core 사이의 TCP 연결 (specs/003-windows-integration/research.md R2)."""

from __future__ import annotations

import uuid

import mujoco
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QAbstractSocket, QNetworkProxy, QTcpSocket

from motionlab_protocol.framing import encode_frame

from .connection import Display, ViewerConnection
from .settings import ViewerSettings

_TICK_MS = 50  # well below heartbeat_s


class QtTransport(QObject):
    """Feeds socket events and time into ``connection`` and reports every possible change."""

    updated = Signal()

    def __init__(self, settings: ViewerSettings, display: Display, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._address = settings.host, settings.port
        self._socket = QTcpSocket(self)
        self._socket.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self.connection = ViewerConnection(
            self, display, client_id=uuid.uuid4().hex, mujoco_version=mujoco.__version__,
            connect_timeout_s=settings.connect_timeout_s, retry_interval_s=settings.retry_interval_s)
        self._socket.connected.connect(self._on_connected)
        self._socket.readyRead.connect(self._on_ready_read)
        self._socket.disconnected.connect(self._on_disconnected)
        self._socket.errorOccurred.connect(self._on_disconnected)
        self._timer = QTimer(self)
        self._timer.setInterval(_TICK_MS)
        self._timer.timeout.connect(self._on_tick)

    def start(self) -> None:
        self._timer.start()
        self._on_tick()

    def connect_now(self) -> None:
        self.connection.connect_now()
        self.updated.emit()

    def set_auto_retry(self, enabled: bool) -> None:
        self.connection.set_auto_retry(enabled)
        self.updated.emit()

    def shutdown(self) -> None:
        self._timer.stop()
        self.connection.shutdown()
        self._abort()

    # Transport protocol of ViewerConnection

    def open(self) -> None:
        self._abort()
        self._socket.connectToHost(*self._address)

    def send(self, message: dict) -> None:
        self._socket.write(encode_frame(message))

    def close(self) -> None:
        # Deliver a final bye before aborting; a stalled peer must not block the window.
        self._socket.flush()
        if self._socket.bytesToWrite():
            self._socket.waitForBytesWritten(100)
        self._abort()

    def _abort(self) -> None:
        blocked = self._socket.blockSignals(True)  # closing on purpose is not a lost connection
        self._socket.abort()
        self._socket.blockSignals(blocked)

    # Socket events

    def _on_connected(self) -> None:
        self._socket.setSocketOption(QAbstractSocket.SocketOption.LowDelayOption, 1)
        self.connection.connected()
        self.updated.emit()

    def _read(self) -> None:
        if data := self._socket.readAll().data():
            self.connection.received(data)

    def _on_ready_read(self) -> None:
        self._read()
        self.updated.emit()

    def _on_disconnected(self, *_: object) -> None:
        self._read()  # the last message explains why Core closed the connection
        self.connection.disconnected(self._socket.errorString())
        self.updated.emit()

    def _on_tick(self) -> None:
        # After a blocked event loop, waiting bytes must count before the silence is judged.
        if self._socket.state() is QAbstractSocket.SocketState.ConnectedState:
            blocked = self._socket.blockSignals(True)  # having nothing to read is reported as a timeout error
            self._socket.waitForReadyRead(0)
            self._socket.blockSignals(blocked)
            self._read()
            if self._socket.state() is QAbstractSocket.SocketState.UnconnectedState:
                self.connection.disconnected(self._socket.errorString())
        self.connection.tick()
        self.updated.emit()
