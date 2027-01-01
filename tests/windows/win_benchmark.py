"""T016: 시험 카탈로그의 Benchmark 유형·사례 선택과 실행 (specs/005-benchmark-case-generation/spec.md SC-005, FR-025–FR-030).

Core는 ``tests/windows/service.yaml``(시험 카탈로그와 검토 목록)과 ``tests/windows/service-errors.yaml``(오류 사례가 섞인 목록)로
띄운다. 사례와 기대 판정은 ``tests/fixtures/benchmark-gen/README.md``다.
"""

import unittest

import mujoco
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from _app import choose_case, spin, viewer, wait_live, wait_until
from _core import core_state, relay, without_identity
from motionlab_viewer.connection import ConnectionState
from motionlab_viewer.presenter import EMPTY
from motionlab_viewer.renderer import _GOAL_RGBA, _OBSTACLE_RGBA
from tests.reference.ref_kinematics import quat_wxyz_to_matrix

ERRORS_CONFIG = "tests/windows/service-errors.yaml"
PAN_LEFT, DETOUR = "case/open-space/pan-left", "case/single-obstacle/arc-detour"
HIGH = "case/single-obstacle/arc-detour-high"
REVIEW = "case/single-obstacle/arc-review"
ERRORS = {"case/open-space/err-missing": "INVALID_CONFIG", "case/open-space/err-scene-id": "MODEL_SCENE_MISMATCH",
          "case/open-space/err-sha": "MODEL_SCENE_MISMATCH", "case/open-space/err-policy": "MODEL_SCENE_MISMATCH"}
MODES = ("KINEMATIC", "PHYSICS")
CONTROLS = {"start": "실행 중", "pause": "일시정지", "resume": "실행 중", "stop": "중단됨 (USER_STOP)",
            "reset": "중단됨 (USER_STOP)"}


def click(button):
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


def entry_of(window, key):
    return next(item for item in window.connection.welcome["catalog"]["scenes"] if item["key"] == key)


class BenchmarkTest(unittest.TestCase):
    def apply_case(self, window, key):
        choose_case(window, key)
        click(window.scene_panel.apply_button)
        wait_until(lambda: window.connection.scene["scene_key"] == key)
        wait_live(window)

    def press(self, window, name):
        commands, count = window.commands, len(window.commands_sent)
        button = window.execution_panel.buttons[name]
        self.assertTrue(button.isEnabled(), name)
        commands.last_reflect_s = None
        click(button)
        wait_until(lambda: commands.last_reflect_s is not None and len(window.commands_sent) > count, 5)

    def choose_path(self, window, path_id):
        paths = window.execution_panel.paths
        self.assertGreaterEqual(paths.findData(path_id), 0, path_id)
        paths.setCurrentIndex(paths.findData(path_id))

    def offered_paths(self, window):
        paths = window.execution_panel.paths
        return [paths.itemData(index) for index in range(paths.count())]

    def selections(self, window):
        return [message for message in window.commands_sent if message["name"] == "select_scene"]

    def test_types_and_cases_match_the_catalog(self):
        with self.windows.start_core("scene/default") as port:
            welcome, _, _, _ = core_state(port)
            with viewer(port) as window:
                wait_live(window)
                self.model_geoms = window.renderer.model.ngeom
                panel = window.scene_panel
                types = [panel.types.itemData(index) for index in range(panel.types.count())]
                benchmark = welcome["catalog"]["benchmark"]
                self.assertEqual(types, ["scenes", *(item["type_id"] for item in benchmark["types"])])
                self.assertTrue(benchmark["show_review"])
                for item in benchmark["types"][:2]:
                    panel.types.setCurrentIndex(panel.types.findData(item["type_id"]))
                    shown = [panel.choices.itemData(index) for index in range(panel.choices.count())]
                    self.assertEqual(shown, item["case_keys"])
                    self.assertEqual(panel.choices.currentIndex(), -1)  # changing the type empties the choice
                    self.assertEqual(panel.text("description"), EMPTY)  # the panel shows nothing as EMPTY
                choose_case(window, REVIEW)
                self.assertIn("승인 대기", panel.choices.currentText())
                for key in (PAN_LEFT, DETOUR):
                    with self.subTest(case=key):
                        self.apply_case(window, key)
                        entry, scene = entry_of(window, key), window.connection.scene
                        case = entry["benchmark"]
                        self.assertEqual(scene["scene_id"], entry["scene_id"])
                        self.assertEqual(scene["case"]["reference_goal_q"], case["reference_goal_q"])
                        self.assertEqual(window.connection.snapshot["positions"], case["start_q"])
                        self.assertEqual(self.offered_paths(window), entry["path_ids"])
                        self.assertEqual(panel.text("description"), case["description"])
                        self.assertEqual(panel.text("intent"), case["motion_intent"])
                        self.assertIn(case["expected_direct"], panel.text("expected"))
                        self.assert_drawn(window)
                window.grab().save(str(self.windows.run_dir / "benchmark-case.png"))
                shown = window.connection.scene, window.connection.snapshot
            _, _, scene, snapshot = core_state(port)
            self.assertEqual(shown[0], scene)
            self.assertEqual(without_identity(shown[1]), without_identity(snapshot))

    def assert_drawn(self, window):
        """Obstacles in their colour, and the goal marker as a drawn shape only (no model geometry)."""
        renderer, scene = window.renderer, window.connection.scene
        self.assertEqual(renderer.model.ngeom, self.model_geoms)
        obstacles = scene["definition"]["obstacles"]
        shown = renderer.drawn_obstacles()
        self.assertEqual(len(shown), len(obstacles))
        for geom, item in zip(shown, obstacles, strict=True):
            np.testing.assert_allclose(geom.pos, item["position"], atol=1e-6)
            expected = scene["appearance"].get(item["name"], _OBSTACLE_RGBA)
            np.testing.assert_allclose(geom.rgba, expected, atol=1e-6)
        goal = renderer.drawn_goal()
        self.assertIsNotNone(goal)
        self.assertEqual(goal.type, mujoco.mjtGeom.mjGEOM_BOX)
        self.assertNotEqual(goal.objtype, mujoco.mjtObj.mjOBJ_GEOM)  # not part of the model
        np.testing.assert_allclose(goal.rgba, _GOAL_RGBA, atol=1e-6)
        pose = scene["case"]["goal_tcp_pose"]
        np.testing.assert_allclose(goal.pos, pose["position"], atol=1e-6)
        np.testing.assert_allclose(goal.mat, quat_wxyz_to_matrix(np.array(pose["quaternion"])), atol=1e-6)

    def test_both_modes_and_every_control(self):
        with self.windows.start_core("scene/default") as port, viewer(port) as window:
            wait_live(window)
            self.model_geoms = window.renderer.model.ngeom
            self.apply_case(window, DETOUR)
            self.assert_drawn(window)
            start = window.connection.snapshot["positions"]
            for mode in MODES:
                for path_id in self.offered_paths(window):
                    with self.subTest(mode=mode, path=path_id):
                        self.choose_path(window, path_id)
                        modes = window.execution_panel.modes
                        modes.setCurrentIndex(modes.findData(mode))
                        for name, status in CONTROLS.items():
                            self.press(window, name)
                            self.assertEqual(window.execution_panel.text("status"), status)
                            if name in ("start", "pause", "resume"):
                                self.assertFalse(window.scene_panel.isEnabled())
                                self.assertIn("사례를 바꿀 수 있음", window.scene_panel.text("lock"))
                        self.assertEqual(window.connection.snapshot["positions"], start)
                        self.assertEqual(window.scene_panel.text("lock"), EMPTY)

    def test_switching_cases_clears_the_previous_run(self):
        with self.windows.start_core("scene/default") as port, viewer(port) as window:
            wait_live(window)
            self.model_geoms = window.renderer.model.ngeom
            self.apply_case(window, PAN_LEFT)
            self.choose_path(window, "open-space_pan-left_ref")
            self.press(window, "start")
            wait_until(lambda: window.connection.result is not None, 60)
            wait_live(window)
            self.assertIn("성공", window.result_panel.text("outcome"))
            self.apply_case(window, DETOUR)
            self.assertEqual(self.offered_paths(window), entry_of(window, DETOUR)["path_ids"])
            self.assertEqual(window.result_panel.text("outcome"), "—")
            self.assertIsNone(window.connection.snapshot["execution"])
            self.assert_drawn(window)
            self.apply_case(window, "scene/default")  # a prepared scene has no goal marker
            self.assertIsNone(window.renderer.drawn_goal())
            self.assertNotIn("open-space_pan-left_ref", self.offered_paths(window))

    def test_error_cases_are_shown_and_cannot_be_applied(self):
        with self.windows.start_core(PAN_LEFT, ERRORS_CONFIG) as port, viewer(port) as window:
            wait_live(window)
            panel = window.scene_panel
            for key, code in ERRORS.items():
                with self.subTest(case=key):
                    entry = entry_of(window, key)
                    self.assertEqual(entry["error"]["code"], code)
                    choose_case(window, key)
                    self.assertIn(code, panel.choices.currentText())
                    self.assertIn(code, panel.text("error"))
                    self.assertIn(entry["error"]["message"], panel.text("error"))
                    self.assertFalse(panel.apply_button.isEnabled())
                    self.assertFalse(panel.start_button.isEnabled())
            # The current case keeps running normally.
            self.assertEqual(window.connection.scene["scene_key"], PAN_LEFT)
            self.assertTrue(window.execution_panel.buttons["start"].isEnabled())
            window.grab().save(str(self.windows.run_dir / "benchmark-errors.png"))
            self.assertEqual(self.selections(window), [])

    def test_quick_selections_end_on_the_last_case(self):
        with self.windows.start_core("scene/default") as port, viewer(port) as window:
            wait_live(window)
            self.model_geoms = window.renderer.model.ngeom
            drawn = []
            window.view.state_drawn.connect(lambda: drawn.append(window.connection.scene["scene_key"]))
            for _ in range(5):  # A, then B before any answer
                choose_case(window, PAN_LEFT)
                click(window.scene_panel.apply_button)
                choose_case(window, HIGH)
                click(window.scene_panel.apply_button)
            wait_until(lambda: window.connection.scene["scene_key"] == HIGH
                       and window.commands.requested_scene is None)
            wait_live(window)
            spin(0.5)  # anything late would arrive now
            self.assertEqual(window.connection.scene["scene_key"], HIGH)
            self.assertEqual(window.scene_panel.choice.key, HIGH)
            self.assertEqual(window.connection.snapshot["positions"], entry_of(window, HIGH)["benchmark"]["start_q"])
            first = drawn.index(HIGH)
            self.assertNotIn(PAN_LEFT, drawn[first:])  # A's late state never reaches B's screen
            self.assertLessEqual(len(self.selections(window)), 2)
            self.assert_drawn(window)

    def test_the_same_case_clicked_many_times_is_applied_once(self):
        with self.windows.start_core("scene/default") as port, viewer(port) as window:
            wait_live(window)
            choose_case(window, DETOUR)
            for _ in range(10):
                click(window.scene_panel.apply_button)
            wait_until(lambda: window.connection.scene["scene_key"] == DETOUR
                       and window.commands.requested_scene is None)
            wait_live(window)
            spin(0.3)
            self.assertEqual([message["args"] for message in self.selections(window)], [dict(key=DETOUR)])

    def test_connection_loss_is_shown_with_a_case(self):
        with self.windows.start_core(DETOUR) as port, relay(port) as link, viewer(link.port) as window:
            wait_live(window)
            link.cut()
            wait_until(lambda: window.connection.state is not ConnectionState.LIVE, 5)
            self.assertNotEqual(window.connection_panel.text("connection"), "정상")
            self.assertFalse(window.scene_panel.isEnabled())
            self.assertFalse(window.execution_panel.buttons["start"].isEnabled())
            wait_live(window)
            self.assertEqual(window.connection.scene["scene_key"], DETOUR)
            self.assertEqual(window.scene_panel.choice.key, DETOUR)


if __name__ == "__main__":
    unittest.main()
