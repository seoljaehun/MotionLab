"""Drive the real viewer window from Windows unittest cases."""

import time
from contextlib import contextmanager
from dataclasses import replace

from PySide6.QtCore import QEvent, QEventLoop
from PySide6.QtWidgets import QApplication

from motionlab_viewer.connection import ConnectionState
from motionlab_viewer.main_window import MainWindow
from motionlab_viewer.settings import load_settings


def spin(seconds: float) -> None:
    wait_until(lambda: False, seconds, required=False)


def wait_until(condition, timeout: float = 10.0, *, required: bool = True) -> bool:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() >= deadline:
            if required:
                raise AssertionError(f"condition not met within {timeout} s")
            return False
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 20)
        time.sleep(0.001)
    return True


@contextmanager
def viewer(port: int, **settings):
    """Show a window connected to ``port`` and record every message type and command it sends."""
    app = QApplication.instance() or QApplication(["motionlab-viewer-test"])
    app.setQuitOnLastWindowClosed(False)
    window = MainWindow(replace(load_settings(), port=port, **settings))
    window.confirm_close = lambda notice: True  # nobody answers the question
    window.sent, window.commands_sent = [], []
    send = window.transport.send

    def record(message):
        window.sent.append(message["type"])
        if message["type"] == "command":
            window.commands_sent.append(message)
        send(message)

    window.transport.send = record
    window.show()
    try:
        yield window
    finally:
        window.close()
        spin(0.05)
        window.deleteLater()
        # processEvents() leaves deferred deletes; a window that survives until the interpreter ends crashes it.
        QApplication.sendPostedEvents(window, QEvent.Type.DeferredDelete)


def choose_case(window, key: str) -> None:
    """Choose the type of ``key``, then ``key`` itself, as the user does in the scene panel."""
    from motionlab_viewer.presenter import group_of

    panel = window.scene_panel
    group = group_of(window.connection.welcome, key)
    panel.types.setCurrentIndex(panel.types.findData(group))
    index = panel.choices.findData(key)
    if index < 0:
        raise AssertionError(f"{key} is not offered in {group}")
    panel.choices.setCurrentIndex(index)


def wait_live(window, timeout: float = 15.0) -> None:
    """Wait until the current state has reached the screen."""
    def drawn():
        connection = window.connection
        return connection.state is ConnectionState.LIVE and window.view.drawn_seq == connection.snapshot["seq"]

    if not wait_until(drawn, timeout, required=False):
        raise AssertionError(f"not live: {window.connection.state} {window.connection.reason}")
