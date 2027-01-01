"""T052: 단절 표시, 재연결과 종료 (specs/003-windows-integration/spec.md SC-006, SC-007, SC-010)."""

import ctypes
import hashlib
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from itertools import product
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from _app import spin, viewer, wait_live, wait_until
from _core import core_state, relay, replay, without_identity
from motionlab_viewer.connection import ConnectionState
from motionlab_viewer.settings import DEFAULT_SETTINGS_PATH

REPO = Path(__file__).resolve().parents[2]
PATH = "single-obstacle_arc-detour-high_ref"  # 4.5 s: in both modes longer than the time Core needs to notice silence
REPEATS = 3


def frame(body: bytes) -> bytes:
    return struct.pack("!II", len(body), 0) + body


BAD_MESSAGES = dict(length=bytes(8), not_json=frame(b"{"), unknown_type=frame(b'{"type":"nothing"}'),
                    missing_field=frame(b'{"type":"snapshot","seq":9}'))


class Watch:
    """What the window shows from now on."""

    def __init__(self, window) -> None:
        self.window = window
        self.lost_at = self.stale_drawn_at = None
        self.states = []
        window.transport.updated.connect(self._changed)
        window.view.frameSwapped.connect(self._drawn)

    def _changed(self) -> None:
        shown = self.window.connection.state, self.window.connection_panel.text("connection")
        if self.lost_at is None and shown == (ConnectionState.LOST, "끊김"):
            self.lost_at = time.monotonic()
        if not self.states or self.states[-1] != shown:
            self.states.append(shown)

    def _drawn(self) -> None:
        if self.stale_drawn_at is None and self.lost_at is not None and self.window.view._stale_text:
            self.stale_drawn_at = time.monotonic()

    def stop(self) -> None:
        self.window.transport.updated.disconnect(self._changed)
        self.window.view.frameSwapped.disconnect(self._drawn)


def close_windows(title: str, known: set[int]) -> bool:
    """Press X on every new top-level window with this title."""
    closed = False
    for handle in windows(title) - known:
        ctypes.windll.user32.PostMessageW(ctypes.c_void_p(handle), 0x0010, 0, 0)  # WM_CLOSE
        closed = True
    return closed


def windows(title: str) -> set[int]:
    user32, found = ctypes.windll.user32, set()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def visit(handle, _):
        text = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(ctypes.c_void_p(handle), text, 256)
        if text.value == title and user32.IsWindowVisible(ctypes.c_void_p(handle)):
            found.add(handle)
        return True

    user32.EnumWindows(visit, None)
    return found


class ConnectionTest(unittest.TestCase):
    @contextmanager
    def losing(self, window, cause):
        """Measure from the loss to its display, then check that nothing looks normal while the block runs."""
        limit = self.windows.tolerances()["windows_max_disconnect_display_s"]
        watch = Watch(window)
        lost = cause()
        wait_until(lambda: watch.stale_drawn_at is not None, 10)
        elapsed = watch.stale_drawn_at - lost
        self.assertIn("현재 상태 아님", window.state_panel.text("stale"))
        self.assertFalse(window.execution_panel.isEnabled())
        self.assertFalse(window.joint_panel.isEnabled())
        index = next(i for i, (state, _) in enumerate(watch.states) if state is ConnectionState.LOST)
        yield elapsed
        after = watch.states[index:]
        watch.stop()
        self.assertFalse([shown for shown in after if shown[0] is ConnectionState.LIVE or shown[1] == "정상"], after)
        self.assertLessEqual(elapsed, limit)

    def assert_shows_core(self, window, port):
        """Compare after closing the window: Core takes one app at a time."""
        shown = window.connection.snapshot
        window.close()
        _, _, scene, snapshot = core_state(port)
        self.assertEqual(without_identity(snapshot), without_identity(shown))
        self.assertEqual(scene, window.connection.scene)

    def start_path(self, window, mode="PHYSICS"):
        scene = next(item for item in window.connection.welcome["catalog"]["scenes"] if PATH in item["path_ids"])
        window.commands.select_scene(scene["key"])
        wait_until(lambda: window.connection.scene["scene_key"] == scene["key"])
        window.commands.start(PATH, mode)
        wait_until(lambda: self.execution(window, "status") == "RUNNING" and self.execution(window, "tick") > 0)

    @staticmethod
    def execution(window, field):
        execution = window.connection.snapshot["execution"]
        return None if execution is None else execution[field]

    def test_loss_is_shown_in_time_and_recovers(self):
        times = dict(closed=[], silent=[])
        with self.windows.start_core("scene/three-obstacles") as port, relay(port) as link:
            with viewer(link.port) as window:
                wait_live(window)
                for _ in range(REPEATS):
                    for kind, cause, reason in (("closed", link.cut, "TCP_CLOSED"), ("silent", link.freeze, "TIMEOUT")):
                        reasons = []
                        with self.losing(window, cause) as elapsed:
                            times[kind].append(elapsed)
                            reasons.append(window.connection.reason and window.connection.reason.code)
                            if kind == "silent":
                                spin(1.5)  # attempts that get no answer do not look normal either
                        if kind == "silent":
                            link.thaw()
                        wait_live(window)
                        self.assertEqual(window.connection_panel.text("connection"), "정상")
                        self.assertEqual(window.state_panel.text("stale"), "현재 상태")
                        self.assertIn(reasons[0], (reason, None))  # None: the next attempt has already begun
                self.assert_shows_core(window, port)
        for kind, values in times.items():
            self.windows.measure(self.id(), f"max_disconnect_display[{kind}]", max(values), "s")

    def test_run_waits_for_the_user_after_a_loss(self):
        with self.windows.start_core("scene/default") as port, relay(port) as link:
            for mode, cause in product(("KINEMATIC", "PHYSICS"), ("cut", "freeze")):
                with self.subTest(mode=mode, cause=cause), viewer(link.port) as window:
                    wait_live(window)
                    self.start_path(window, mode)
                    with self.losing(window, getattr(link, cause)):
                        # Core has paused the run, so the last state must not look like the current one.
                        shown = window.identity_panel.text("execution")
                        self.assertIn("실행 중", shown)
                        self.assertIn("현재 상태 아님", shown)
                        window.grab().save(str(self.windows.run_dir / f"lost-{cause}-{mode}.png"))
                    link.thaw()
                    wait_live(window)
                    self.assertEqual(self.execution(window, "status"), "PAUSED")
                    self.assertEqual(window.execution_panel.text("pause_cause"), "통신이 끊겨 멈춤")
                    shown = window.identity_panel.text("execution")
                    self.assertTrue(shown.endswith("— 일시정지"), shown)
                    tick = self.execution(window, "tick")
                    spin(0.5)
                    self.assertEqual(self.execution(window, "tick"), tick)
                    window.grab().save(str(self.windows.run_dir / f"paused-after-{cause}-{mode}.png"))
                    window.commands.control("resume")
                    run_id = self.execution(window, "run_id")
                    wait_until(lambda: window.connection.result is not None
                               and window.connection.result["run_id"] == run_id, 60)
                    self.assertEqual(window.connection.result["mode"], mode)
                    self.assertEqual(window.connection.result["outcome"], "PASS" if mode == "PHYSICS" else "VALID")
                    record_dir = window.connection.result["record_dir"]
                compared = self.windows.compare_with_headless(record_dir)  # blocks, so after closing the window
                self.assertEqual(compared["recorded"], compared["headless"])
                self.assertEqual(compared["different_tables"], [])

    def test_unanswered_command_is_reported_and_not_repeated(self):
        with self.windows.start_core("scene/default") as port, relay(port) as link:
            with viewer(link.port) as window:
                wait_live(window)
                before = window.connection.snapshot["positions"]
                with self.losing(window, link.freeze):
                    pass
                link.thaw()
                wait_live(window)
                link.freeze()
                window.commands.set_joint(0, 10.0)
                wait_until(lambda: window.connection.state is ConnectionState.LOST)
                self.assertIn("결과 미확인", window.identity_panel.text("result"))
                link.thaw()
                wait_live(window)
                spin(0.5)
                self.assertEqual(len(window.commands_sent), 1)
                self.assertIn("결과 미확인", window.identity_panel.text("result"))
                self.assertEqual(window.connection.snapshot["positions"], before)

    def test_core_restart_and_retry_controls(self):
        with viewer(47581) as window:
            with self.windows.start_core("scene/three-obstacles"):
                wait_live(window, 20)
            wait_until(lambda: window.connection.state is not ConnectionState.LIVE)
            first_server = window.connection.welcome["server_id"]
            self.assertIn("현재 상태 아님", window.state_panel.text("stale"))

            window.connection_panel.retry_button.click()
            self.assertIn("멈춤", window.connection_panel.text("retry"))
            wait_until(lambda: window.connection.state is ConnectionState.LOST)
            attempt = window.connection.attempt
            with self.windows.start_core("scene/default") as port:
                spin(2.5)
                self.assertEqual(window.connection.attempt, attempt)
                window.connection_panel.connect_button.click()
                wait_live(window)
                self.assertNotEqual(window.connection.welcome["server_id"], first_server)
                self.assertEqual(window.connection.scene["scene_key"], "scene/default")
                self.assert_shows_core(window, port)

    def test_second_app_is_told_that_core_is_in_use(self):
        with self.windows.start_core("scene/default") as port:
            with viewer(port) as first:
                wait_live(first)
                with viewer(port) as second:
                    wait_until(lambda: second.connection.state is ConnectionState.REJECTED)
                    self.assertIn("다른 앱이 사용 중", second.connection_panel.text("reason"))
                    attempt = second.connection.attempt
                    spin(2.5)
                    self.assertEqual(second.connection.attempt, attempt)  # no automatic attempts
                    self.assertIs(first.connection.state, ConnectionState.LIVE)
                    first.close()
                    second.connection_panel.connect_button.click()
                    wait_live(second)

    def test_broken_model_and_messages_are_never_shown_as_normal(self):
        with self.windows.start_core("scene/three-obstacles") as port:
            recorded = core_state(port)
        broken = b"not a model" * 100
        changes = dict(model_sha256=hashlib.sha256(broken).hexdigest(), model_size=len(broken))
        with replay(recorded, welcome=changes, model=broken) as port, viewer(port) as window:
            wait_until(lambda: window.connection.state is ConnectionState.REJECTED)
            self.assertIn("모델을 읽을 수 없음", window.connection_panel.text("reason"))
            self.assertIsNone(window.view.drawn_seq)

        for name, bad in BAD_MESSAGES.items():
            with self.subTest(message=name), self.windows.start_core("scene/default") as port, relay(port) as link:
                with viewer(link.port) as window:
                    wait_live(window)
                    reasons = []
                    window.transport.updated.connect(lambda: reasons.append(window.connection_panel.text("reason")))
                    with self.losing(window, lambda: link.to_app(bad)):
                        self.assertTrue([text for text in reasons if "통신 형식 오류" in text], reasons)
                    wait_live(window)  # reconnects by itself

    def test_closing_asks_only_while_a_run_would_be_paused(self):
        questions = []

        def answer(button_text):
            box = QApplication.activeModalWidget()
            if not isinstance(box, QMessageBox):
                QTimer.singleShot(20, lambda: answer(button_text))
                return
            questions.append(box.text())
            box.grab().save(str(self.windows.run_dir / "close-question.png"))
            next(button for button in box.buttons() if button.text() == button_text).click()

        with self.windows.start_core("scene/default") as port:
            with viewer(port) as window:
                del window.confirm_close  # ask for real
                wait_live(window)
                self.start_path(window)
                QTimer.singleShot(1000, lambda: answer("취소"))
                window.close()
                self.assertTrue(window.isVisible())
                self.assertIs(window.connection.state, ConnectionState.LIVE)
                self.assertEqual(self.execution(window, "status"), "RUNNING")
                QTimer.singleShot(20, lambda: answer("닫기"))
                window.close()
                self.assertFalse(window.isVisible())
                self.assertEqual(len(questions), 2)
                self.assertIn("일시정지", questions[0])
            execution = core_state(port)[3]["execution"]
            self.assertEqual((execution["status"], execution["pause_cause"]), ("PAUSED", "CONNECTION_LOST"))
            with viewer(port) as window:
                del window.confirm_close
                wait_live(window)
                window.close()  # paused already: no question, or this would block
                self.assertFalse(window.isVisible())

    def test_closed_app_process_ends_and_core_takes_the_next_one(self):
        with self.windows.start_core("scene/default") as port, relay(port) as link:
            with tempfile.TemporaryDirectory() as directory:
                config = Path(directory) / "viewer.toml"
                lines = DEFAULT_SETTINGS_PATH.read_text(encoding="utf-8").splitlines()
                config.write_text("\n".join(f"port = {link.port}" if line.startswith("port") else line
                                            for line in lines), encoding="utf-8")
                known = windows("MotionLab")
                process = subprocess.Popen([sys.executable, str(REPO / "visualization/run_viewer.py"),
                                            "--config", str(config)])
                try:
                    wait_until(lambda: b'"ready"' in link.from_app, 30)
                    spin(1)
                    self.assertIsNone(process.poll())
                    self.assertTrue(close_windows("MotionLab", known))
                    self.assertEqual(process.wait(timeout=10), 0)
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()
            wait_until(lambda: b"APP_CLOSED" in link.from_app)
            started = time.monotonic()
            core_state(port)
            self.windows.measure(self.id(), "next_connection", time.monotonic() - started, "s")


if __name__ == "__main__":
    unittest.main()
