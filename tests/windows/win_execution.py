"""T041: 화면에서 시작한 경로 실행 (specs/003-windows-integration/spec.md FR-019–FR-024, SC-003, SC-004, SC-015)."""

import unittest

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QScrollArea

from _app import choose_case, spin, viewer, wait_live, wait_until
from _core import core_state, replay, without_identity
from tests._service_fixture import app_client
from tests.reference.ref_kinematics import ref_tcp_pose

# The official Benchmark (benchmark/catalog.yaml): three free direct connections and three detours succeed,
# the blocked direct connection collides.
OFFICIAL_SERVICE = "configs/service/default.yaml"
OFFICIAL_NORMAL = ("open-space_short-move_direct", "open-space_long-move_direct", "open-space_large-pose-change_direct",
                   "single-obstacle_box-side-detour_ref", "single-obstacle_cylinder-detour_ref",
                   "single-obstacle_box-overpass_ref")
OFFICIAL_COLLISION = "single-obstacle_box-side-detour_direct"
# The test Benchmark catalog (tests/windows/service.yaml, tests/fixtures/benchmark-gen/README.md) serves the rest.
FREE = "open-space_pan-left_ref"
CASE = "case/single-obstacle/arc-detour"
MODES = ("KINEMATIC", "PHYSICS")
REPEATS = 20  # research R10
STATUS = {"start": "실행 중", "pause": "일시정지", "resume": "실행 중", "stop": "중단됨 (USER_STOP)",
          "reset": "중단됨 (USER_STOP)"}


def click(button):
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def core_result(port):
    """Read scene, last result and state from Core without the viewer."""
    with app_client(port, "probe", timeout=15) as app:
        app.hello()
        welcome = app.expect("welcome")
        app.receive()
        app.send("ready", model_id=welcome["model_id"], model_sha256=welcome["model_sha256"])
        messages = app.expect("scene"), app.expect("result"), app.expect("snapshot")
        app.send("bye", reason="APP_CLOSED")
        return messages


class ExecutionTest(unittest.TestCase):
    def save(self, window, name):
        """Save the app's own drawing only, never other windows on the screen."""
        for part, widget in dict(window=window, run=window.execution_panel, result=window.result_panel,
                                 tracking=window.tracking_panel).items():
            widget.grab().save(str(self.windows.run_dir / f"{name}-{part}.png"))
        window.view.grabFramebuffer().save(str(self.windows.run_dir / f"{name}-3d.png"))

    def open_path(self, window, path_id):
        """Apply the scene of a path, then choose the path."""
        scene = next(item for item in window.connection.welcome["catalog"]["scenes"] if path_id in item["path_ids"])
        panel = window.scene_panel
        if window.connection.scene["scene_key"] != scene["key"]:
            choose_case(window, scene["key"])
            click(panel.apply_button)
            wait_until(lambda: window.connection.scene["scene_key"] == scene["key"])
            wait_live(window)
        paths = window.execution_panel.paths
        self.assertGreaterEqual(paths.findData(path_id), 0)
        paths.setCurrentIndex(paths.findData(path_id))

    def choose_mode(self, window, mode):
        modes = window.execution_panel.modes
        modes.setCurrentIndex(modes.findData(mode))

    def press(self, window, name):
        """Click one control and return the time until its result was drawn."""
        commands, count = window.commands, len(window.commands_sent)
        button = window.execution_panel.buttons[name]
        self.assertTrue(button.isEnabled(), name)
        commands.last_reflect_s = None
        click(button)
        wait_until(lambda: commands.last_reflect_s is not None and len(window.commands_sent) > count, 5)
        return commands.last_reflect_s

    def run_to_end(self, window):
        """Start, and return the result and what every drawn frame showed."""
        frames = []

        def drawn():  # only collects: see assert_markers
            snapshot = window.connection.snapshot
            if window.view.drawn_seq == snapshot["seq"] and snapshot["execution"] is not None:
                marker = window.renderer.drawn_reference()
                frames.append((snapshot["execution"], None if marker is None else np.array(marker.pos)))

        window.view.state_drawn.connect(drawn)
        try:
            self.press(window, "start")
            run_id = window.connection.snapshot["execution"]["run_id"]
            for panel in (window.scene_panel, window.obstacle_panel, window.joint_panel):
                self.assertFalse(panel.isEnabled())
            self.assertIn("끝내야", window.execution_panel.text("block"))
            wait_until(lambda: window.connection.result is not None
                       and window.connection.result["run_id"] == run_id, 60)
            wait_live(window)
        finally:
            window.view.state_drawn.disconnect(drawn)
        self.assertTrue(window.joint_panel.isEnabled())
        return window.connection.result, frames

    def assert_markers(self, frames, mode):
        """The marker is at Core's reference TCP, which an independent kinematics confirms.

        Takes 20 ms for each frame. Blocking the open window that long would slow it down or end its connection.
        """
        markers = 0
        for execution, marker in frames:
            reference = execution.get("ref_tcp_position") if execution["status"] == "RUNNING" else None
            self.assertEqual(marker is None, reference is None)
            if marker is not None:
                markers += 1
                np.testing.assert_allclose(marker, reference, atol=1e-6)  # drawn in single precision
                expected, _ = ref_tcp_pose(np.array(execution["ref_positions"]))
                np.testing.assert_allclose(marker, expected, atol=1e-6)
        self.assertEqual(markers > 0, mode == "PHYSICS")

    def assert_shown(self, window, result):
        judgement = result["verdict" if result["mode"] == "KINEMATIC" else "acceptance"]
        text = window.result_panel.text
        self.assertIn(f"({result['outcome']})", text("outcome"))
        self.assertIn(judgement, text("details"))
        self.assertEqual(text("record_dir"), result["record_dir"])

    def assert_same_as_headless(self, result, limit):
        """Blocks for seconds, so the viewer must be closed."""
        compared = self.windows.compare_with_headless(result["record_dir"])
        self.assertEqual(compared["recorded"], compared["headless"])
        self.assertEqual(compared["different_tables"], [])
        self.assertIsNone(result["record_error"])
        judgement = result["verdict" if result["mode"] == "KINEMATIC" else "acceptance"]
        self.assertEqual(judgement, compared["headless"]["verdict" if result["mode"] == "KINEMATIC" else "acceptance"])
        self.assertEqual(result["stop_reason"] or "", compared["headless"]["stop_reason"])
        self.assertLessEqual(abs(compared["realtime_ratio"] - 1), limit)

    def test_approved_paths_give_the_headless_judgement(self):
        tolerances = self.windows.tolerances()
        results = []
        with self.windows.start_core("scene/default", OFFICIAL_SERVICE) as port:
            with viewer(port) as window:
                wait_live(window)
                for path_id in (*OFFICIAL_NORMAL, OFFICIAL_COLLISION):
                    self.open_path(window, path_id)
                    for mode in MODES:
                        with self.subTest(path=path_id, mode=mode):
                            self.choose_mode(window, mode)
                            result, frames = self.run_to_end(window)
                            rate = window.view.meter.average_hz
                            self.assertEqual((result["path_id"], result["mode"]), (path_id, mode))
                            self.assert_shown(window, result)
                            results.append((result, frames))
                            succeeded = "성공" in window.result_panel.text("outcome")
                            self.assertEqual(succeeded, path_id != OFFICIAL_COLLISION)
                            self.windows.measure(self.id(), f"update_rate[{path_id},{mode}]", rate, "Hz")
                            self.assertGreaterEqual(rate, tolerances["windows_min_display_updates_hz"])
                self.save(window, "execution")
                self.assertEqual(window.connection.attempt, 1)  # never reconnected
                shown = window.connection.scene, window.connection.result, window.connection.snapshot
            scene, result, snapshot = core_result(port)
            self.assertEqual(shown[:2], (scene, result))
            self.assertEqual(without_identity(shown[2]), without_identity(snapshot))
        self.assertEqual(len(results), (len(OFFICIAL_NORMAL) + 1) * len(MODES))
        for result, frames in results:
            with self.subTest(path=result["path_id"], mode=result["mode"]):
                self.assert_markers(frames, result["mode"])
                self.assert_same_as_headless(result, tolerances["windows_realtime_ratio_tolerance"])

    def test_every_control_is_reflected_in_time(self):
        limit = self.windows.tolerances()["windows_max_command_reflect_s"]
        times = {name: [] for name in STATUS}
        with self.windows.start_core("scene/default") as port:
            with viewer(port) as window:
                wait_live(window)
                self.open_path(window, FREE)
                initial = window.connection.snapshot["positions"]
                for index in range(REPEATS):
                    self.choose_mode(window, MODES[index % 2])
                    for name, status in STATUS.items():
                        times[name].append(self.press(window, name))
                        self.assertEqual(window.execution_panel.text("status"), status)
                        execution = window.connection.snapshot["execution"]
                        self.assertEqual(execution["mode"], MODES[index % 2])
                        if name == "pause":
                            self.assertEqual(window.execution_panel.text("pause_cause"), "사용자가 멈춤")
                            if index < len(MODES):
                                self.save(window, f"paused-{MODES[index]}")
                    self.assertEqual(window.connection.snapshot["positions"], initial)
                    self.assertEqual(window.connection.snapshot["sim_time_s"], 0.0)
                shown = window.connection.snapshot
            self.assertEqual(without_identity(core_result(port)[2]), without_identity(shown))
        for name, values in times.items():
            self.assertEqual(len(values), REPEATS)
            self.windows.measure(self.id(), f"max_reflect[{name}]", max(values), "s")
            self.windows.measure(self.id(), f"mean_reflect[{name}]", sum(values) / len(values), "s")
            self.assertLessEqual(max(values), limit, name)

    def test_mode_and_status_stay_visible_when_scrolled(self):
        with self.windows.start_core("scene/default") as port, viewer(port) as window:
            wait_live(window)
            window.resize(window.width(), 500)
            shown = window.identity_panel
            self.assertEqual(shown.text("execution"), "실행 없음")
            self.open_path(window, FREE)
            bar = window.findChild(QScrollArea).verticalScrollBar()
            for mode, text in zip(MODES, ("기구학적 재생", "물리 기반 실행"), strict=True):
                with self.subTest(mode=mode):
                    self.choose_mode(window, mode)
                    self.press(window, "start")
                    self.press(window, "pause")
                    bar.setValue(bar.maximum())
                    spin(0.1)
                    self.assertTrue(window.execution_panel.visibleRegion().isEmpty())
                    label = shown._labels["execution"]
                    self.assertEqual(label.visibleRegion().boundingRect(), label.rect())
                    self.assertEqual(shown.text("execution"), f"{text} — 일시정지")
                    window.grab().save(str(self.windows.run_dir / f"scrolled-{mode}.png"))
                    bar.setValue(0)
                    self.press(window, "stop")
                    self.assertEqual(shown.text("execution"), f"{text} — 중단됨 (USER_STOP)")

    def test_unreadable_path_is_shown_without_blocking_the_others(self):
        message = "cannot read YAML file /home/user/motionlab/configs/paths/a-rather-long-file-name.yaml: not found"
        with self.windows.start_core(CASE) as port:
            recorded = core_state(port)
        unreadable = dict(path_id="file/a-rather-long-file-name.yaml", scene_id=None, purpose=None, kind=None,
                          approved=False, source_case=None, waypoint_count=None,
                          error=dict(code="INVALID_PATH", message=message))
        catalog = recorded[0]["catalog"]
        welcome = dict(catalog={**catalog, "paths": [*catalog["paths"], unreadable]})
        with replay(recorded, welcome=welcome, model=recorded[1]) as port, viewer(port) as window:
            wait_live(window)
            panel = window.execution_panel
            self.assertTrue(panel.buttons["start"].isEnabled())
            for part in (unreadable["path_id"], "INVALID_PATH", message):
                self.assertIn(part, panel.text("block"))
            label = panel._labels["block"]
            window.findChild(QScrollArea).ensureWidgetVisible(label)
            spin(0.1)
            self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
            window.grab().save(str(self.windows.run_dir / "unreadable-path.png"))

    def test_start_is_blocked_for_an_edited_scene(self):
        with self.windows.start_core(CASE) as port, viewer(port) as window:
            wait_live(window)
            panel, start = window.execution_panel, window.execution_panel.buttons["start"]
            self.assertTrue(start.isEnabled())
            number = window.obstacle_panel.inputs["position", 0]
            number.setFocus()
            number.selectAll()
            QTest.keyClicks(number, "900")
            QTest.keyClick(number, Qt.Key.Key_Return)
            wait_until(lambda: window.connection.scene["edited"])
            self.assertFalse(start.isEnabled())
            self.assertIn("원래 장면을 다시 적용", panel.text("block"))
            click(window.scene_panel.apply_button)
            wait_until(lambda: not window.connection.scene["edited"])
            self.assertTrue(start.isEnabled())


if __name__ == "__main__":
    unittest.main()
