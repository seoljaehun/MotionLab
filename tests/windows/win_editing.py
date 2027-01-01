"""T033: 화면에서 장면·장애물·관절 조작 (specs/003-windows-integration/spec.md FR-013–FR-017, SC-014, SC-015)."""

import math
import unittest

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from _app import choose_case, spin, viewer, wait_live, wait_until
from _core import core_state, without_identity
from tests.reference.ref_kinematics import quat_wxyz_to_matrix

SCENE, CASE = "scene/three-obstacles", "case/single-obstacle/arc-detour"  # tests/windows/service.yaml
REPEATS = 20  # research R10


def enter(number, text):
    """Type into a field and press Enter, as the user does."""
    number.setFocus()
    number.selectAll()
    QTest.keyClicks(number, text)
    QTest.keyClick(number, Qt.Key.Key_Return)


def obstacle(window, name):
    return next(item for item in window.connection.scene["definition"]["obstacles"] if item["name"] == name)


class EditingTest(unittest.TestCase):
    def reflected(self, window, action):
        """Run one input and return the time until its result was drawn."""
        commands, count = window.commands, len(window.commands_sent)
        commands.last_reflect_s = None
        action()
        wait_until(lambda: commands.last_reflect_s is not None and len(window.commands_sent) > count, 5)
        return commands.last_reflect_s

    def choose_scene(self, window, key):
        choose_case(window, key)
        QTest.mouseClick(window.scene_panel.apply_button, Qt.MouseButton.LeftButton)

    def choose_obstacle(self, window, name):
        choices = window.obstacle_panel.choices
        choices.setCurrentIndex(choices.findData(name))

    def assert_drawn(self, window):
        """The drawn obstacles are those of the current scene."""
        shown = window.renderer.drawn_obstacles()
        defined = window.connection.scene["definition"]["obstacles"]
        self.assertEqual(len(shown), len(defined))
        for geom, item in zip(shown, defined, strict=True):
            np.testing.assert_allclose(geom.pos, item["position"], atol=1e-6)
            np.testing.assert_allclose(geom.mat, quat_wxyz_to_matrix(np.array(item["orientation"])), atol=1e-6)

    def assert_same_as_core(self, window, port):
        """Compare the closed window's last values with what Core holds."""
        _, _, scene, snapshot = core_state(port)
        self.assertEqual(window.connection.scene, scene)
        self.assertEqual(without_identity(window.connection.snapshot), without_identity(snapshot))

    def test_scene_obstacle_and_joint_input(self):
        with self.windows.start_core(SCENE) as port:
            with viewer(port) as window:
                wait_live(window)
                joints, edits = window.joint_panel, window.obstacle_panel.inputs

                self.reflected(window, lambda: enter(joints.inputs[0], "30"))
                positions = window.connection.snapshot["positions"]
                self.assertAlmostEqual(positions[0], math.pi / 6, delta=1e-12)
                self.assertEqual(positions[1:], window.connection.scene["definition"]["initial_joint_positions"][1:])
                self.assertEqual(joints.sliders[0].value(), 3000)

                # (field, index, text, Core field, Core value): lengths in mm, angles in degrees, full box length
                for field, index, text, check in (
                    ("position", 0, "450", lambda item: self.assertAlmostEqual(item["position"][0], 0.45, delta=1e-12)),
                    ("orientation_rpy", 2, "90", lambda item: np.testing.assert_allclose(
                        item["orientation"], [math.sqrt(0.5), 0, 0, math.sqrt(0.5)], atol=1e-12)),
                    ("size", 2, "300", lambda item: self.assertAlmostEqual(item["size"][2], 0.15, delta=1e-12)),
                ):
                    with self.subTest(field=field):
                        self.choose_obstacle(window, "table")
                        self.reflected(window, lambda: enter(edits[field, index], text))
                        check(obstacle(window, "table"))
                        self.assertEqual(window.connection.snapshot["positions"], positions)
                        self.assertEqual(window.identity_panel.text("edited"), "편집됨")
                        self.assert_drawn(window)

                self.reflected(window, lambda: enter(edits["position", 0], "0"))
                self.assertEqual(window.state_panel.text("verdict"), "충돌")

                self.choose_obstacle(window, "ball")
                self.assertFalse(edits["size", 1].isVisible())
                self.reflected(window, lambda: self.choose_scene(window, SCENE))
                self.assertEqual(window.identity_panel.text("edited"), "—")
                self.assertEqual(obstacle(window, "table")["position"], [0.5, 0.0, 0.2])

                self.reflected(window, lambda: self.choose_scene(window, CASE))
                self.assertEqual(window.connection.scene["scene_key"], CASE)
                self.assertEqual(window.scene_panel.text("status"), "승인됨")
                self.assertIn("BLOCKED", window.scene_panel.text("expected"))
                self.assert_drawn(window)
                benchmark = next(entry["benchmark"] for entry in window.connection.welcome["catalog"]["scenes"]
                                 if entry["key"] == CASE)
                for button, pose in ((window.scene_panel.start_button, "start_q"),
                                     (window.scene_panel.goal_button, "reference_goal_q")):
                    self.reflected(window, lambda: QTest.mouseClick(button, Qt.MouseButton.LeftButton))
                    self.assertEqual(window.connection.snapshot["positions"], benchmark[pose])
                window.grab().save(str(self.windows.run_dir / "editing.png"))
            self.assert_same_as_core(window, port)

    def test_rejected_input_returns_to_core_values(self):
        with self.windows.start_core(SCENE) as port:
            with viewer(port) as window:
                wait_live(window)
                before = window.connection.scene, window.connection.snapshot
                self.choose_obstacle(window, "table")
                for number, text, code in (
                    (window.joint_panel.inputs[2], "185", "OUT_OF_RANGE"),
                    (window.obstacle_panel.inputs["size", 0], "-10", "INVALID_SCENE"),
                ):
                    with self.subTest(code=code):
                        shown = number.text()
                        self.reflected(window, lambda: enter(number, text))
                        self.assertEqual(number.text(), shown)
                        self.assertIn(code, window.identity_panel.text("result"))
                self.assertIn("INVALID_SCENE", window.obstacle_panel.text("error"))
                count = len(window.commands_sent)
                number = window.joint_panel.inputs[0]
                shown = number.text()
                enter(number, "abc")
                spin(0.2)
                self.assertEqual((number.text(), len(window.commands_sent)), (shown, count))
                self.assertIn("숫자가 아님", window.identity_panel.text("result"))
                self.assertEqual((window.connection.scene, window.connection.snapshot), before)
            self.assert_same_as_core(window, port)

    def test_fast_input_ends_at_the_last_values(self):
        with self.windows.start_core(SCENE) as port:
            with viewer(port) as window:
                wait_live(window)
                edits, slider = window.obstacle_panel.inputs, window.joint_panel.sliders[1]
                for step in range(1, 31):
                    slider.setValue(-9000 + 10 * step)
                    for name in ("table", "post"):
                        self.choose_obstacle(window, name)
                        enter(edits["position", 2], str(300 + step))
                    spin(0.005)
                wait_until(lambda: obstacle(window, "table")["position"][2] == 0.33
                           and obstacle(window, "post")["position"][2] == 0.33
                           and abs(window.connection.snapshot["positions"][1] - math.radians(-87)) < 1e-12, 15)
                wait_live(window)
                spin(0.3)
                self.assertLess(len(window.commands_sent), 90)  # intermediate values were skipped
                self.assert_drawn(window)
            self.assert_same_as_core(window, port)

    def test_every_command_is_reflected_in_time(self):
        limit = self.windows.tolerances()["windows_max_command_reflect_s"]
        with self.windows.start_core(SCENE) as port, viewer(port) as window:
            wait_live(window)
            self.choose_obstacle(window, "table")
            joint, position = window.joint_panel.inputs[0], window.obstacle_panel.inputs["position", 0]
            actions = {
                "set_joints": lambda index: enter(joint, str(index + 1)),
                "set_joints_rejected": lambda index: enter(joint, str(400 + index)),
                "edit_obstacle": lambda index: enter(position, str(500 + index + 1)),
                "select_scene": lambda index: self.choose_scene(window, SCENE if index % 2 else CASE),
            }
            for name, action in actions.items():
                with self.subTest(command=name):
                    times = [self.reflected(window, lambda: action(index)) for index in range(REPEATS)]
                    self.windows.measure(self.id(), f"max_reflect[{name}]", max(times), "s")
                    self.windows.measure(self.id(), f"mean_reflect[{name}]", sum(times) / len(times), "s")
                    self.assertLessEqual(max(times), limit)


if __name__ == "__main__":
    unittest.main()
