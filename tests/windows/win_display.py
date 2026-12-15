"""T017: 실제 창의 표시와 일치 확인 (specs/003-windows-integration/spec.md SC-001, SC-002, SC-008)."""

import re
import unittest

import mujoco
import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QApplication

from _app import spin, viewer, wait_live, wait_until
from motionlab_viewer.connection import ConnectionState
from tests._service_fixture import AppClient, app_client, fake_core
from tests.reference.ref_kinematics import quat_wxyz_to_matrix, ref_tcp_pose

SCENES = {"scene/default": 0, "scene/three-obstacles": 3, "case/DEV-OBS-MULTI-simple": None}
GEOM_TYPES = {"box": mujoco.mjtGeom.mjGEOM_BOX, "cylinder": mujoco.mjtGeom.mjGEOM_CYLINDER,
              "sphere": mujoco.mjtGeom.mjGEOM_SPHERE}
VERDICTS = {"VALID": "충돌 없음", "INVALID": "충돌", "INCOMPLETE": "검사 미완료"}


def number(text: str) -> float:
    return float(re.match(r"-?\d+\.\d+", text)[0])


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


class DisplayTest(unittest.TestCase):
    def test_shows_core_values_and_shapes(self):
        tolerances = self.windows.tolerances()
        for key, count in SCENES.items():
            with self.subTest(scene=key), self.windows.start_core(key) as port:
                welcome, _, scene, core = core_state(port)
                self.assertEqual(scene["scene_key"], key)
                with viewer(port) as window:
                    wait_live(window)
                    self.assertEqual(without_identity(window.connection.snapshot), without_identity(core))
                    self.assert_panels(window, welcome, scene, window.connection.snapshot)
                    self.assert_robot(window, core, tolerances, key)
                    self.assert_obstacles(window, scene)
                    if count is not None:
                        self.assertEqual(len(scene["definition"]["obstacles"]), count)
                    self.assertGreater(len(scene["definition"]["obstacles"]) + (count == 0), 0)
                    self.assert_screen(window, key)

    def assert_panels(self, window, welcome, scene, core):
        state, identity = window.state_panel.text, window.identity_panel.text
        self.assertEqual(window.connection_panel.text("connection"), "정상")
        self.assertEqual(state("stale"), "현재 상태")
        self.assertEqual(identity("model_id"), core["model_id"])
        self.assertEqual(identity("scene_id"), core["scene_id"])
        self.assertEqual(identity("scene_title"), scene["scene_key"].split("/", 1)[1])
        for name, value in zip(welcome["joint_names"], core["positions"], strict=True):
            text = state(f"joint.{name.removesuffix('_joint')}")
            self.assertTrue(text.endswith("°"))
            self.assertAlmostEqual(number(text), np.degrees(value), delta=0.00501)
        for key, value in zip("xyz", core["tcp"]["position"], strict=True):
            self.assertTrue(state(key).endswith("mm"))
            self.assertAlmostEqual(number(state(key)), value * 1000, delta=0.00501)
        for key, value in zip(("roll", "pitch", "yaw"), core["tcp"]["rpy"], strict=True):
            self.assertAlmostEqual(number(state(key)), np.degrees(value), delta=0.00501)
        self.assertAlmostEqual(number(state("sim_time")), core["sim_time_s"], delta=0.000501)
        self.assertEqual(state("verdict"), VERDICTS[core["check"]["verdict"]])
        nearest = core["check"]["min_distance"]
        self.assertAlmostEqual(number(state("min_distance")), nearest["distance"] * 1000, delta=0.00501)
        self.assertIn(nearest["geom1"], state("min_distance"))
        self.assertIn(nearest["geom2"], state("min_distance"))
        self.assertEqual(len(state("pairs").splitlines()), max(1, len(core["check"]["violations"])))

    def assert_robot(self, window, core, tolerances, key):
        data = window.renderer.data
        reference, rotation = ref_tcp_pose(np.array(core["positions"]))
        for name, position in (("core", np.array(core["tcp"]["position"])), ("reference", reference)):
            difference = float(np.linalg.norm(data.site_xpos[0] - position))
            self.windows.measure(self.id(), f"tcp_position_vs_{name}[{key}]", difference, "m")
            self.assertLessEqual(difference, tolerances["windows_tcp_position_m"])
        relative = data.site_xmat[0].reshape(3, 3).T @ rotation
        skew = [relative[2, 1] - relative[1, 2], relative[0, 2] - relative[2, 0], relative[1, 0] - relative[0, 1]]
        angle = float(np.arctan2(np.linalg.norm(skew) / 2, (np.trace(relative) - 1) / 2))
        self.windows.measure(self.id(), f"tcp_rotation_vs_reference[{key}]", angle, "rad")
        self.assertLessEqual(angle, tolerances["windows_tcp_rotation_rad"])

    def assert_obstacles(self, window, scene):
        shown = window.renderer.drawn_obstacles()
        defined = scene["definition"]["obstacles"]
        self.assertEqual(len(shown), len(defined))
        for geom, obstacle in zip(shown, defined, strict=True):
            self.assertEqual(geom.type, GEOM_TYPES[obstacle["shape"]])
            np.testing.assert_allclose(geom.pos, obstacle["position"], atol=1e-6)  # MjvGeom stores float32
            np.testing.assert_allclose(geom.mat, quat_wxyz_to_matrix(np.array(obstacle["orientation"])), atol=1e-6)
            size = obstacle["size"]
            expected = {"box": size, "cylinder": [size[0], size[0], size[-1]], "sphere": size * 3}[obstacle["shape"]]
            np.testing.assert_allclose(geom.size, expected, atol=1e-6)

    def assert_screen(self, window, key):
        """The floor, the base cylinder and every obstacle are part of the drawn frame."""
        model = window.renderer.model
        drawn = {geom.objid for geom in window.renderer.scene.geoms[:window.renderer.scene.ngeom]
                 if geom.objtype == mujoco.mjtObj.mjOBJ_GEOM}
        self.assertLessEqual({model.geom("floor").id, model.geom("pose_base_proxy").id}, drawn)
        self.assertGreater(len(drawn), 10)  # robot meshes
        image = self.capture(window, key.replace("/", "-"))
        # Only the 3D area counts: the desktop compositor's output, as the user sees it.
        ratio = image.devicePixelRatio()
        corner = window.view.mapToGlobal(QPoint(0, 0)) - window.frameGeometry().topLeft()
        left, top = round(corner.x() * ratio), round(corner.y() * ratio)
        width, height = round(window.view.width() * ratio), round(window.view.height() * ratio)
        colors = {image.pixel(x, y) for x in range(left, left + width, 20) for y in range(top, top + height, 20)}
        self.assertGreater(len(colors), 20)

    def capture(self, window, name):
        window.raise_()
        spin(0.3)
        image = window.screen().grabWindow(0, *window.frameGeometry().getRect()).toImage()
        self.assertTrue(image.save(str(self.windows.run_dir / f"{name}.png")))
        return image

    def test_camera_does_not_change_core(self):
        with self.windows.start_core("scene/three-obstacles") as port:
            _, _, scene, before = core_state(port)
            with viewer(port) as window:
                wait_live(window)
                view = window.view
                seq = window.connection.snapshot["seq"]
                cameras = [self.camera(view)]
                for action in (lambda: self.drag(view, Qt.MouseButton.LeftButton),
                               lambda: self.drag(view, Qt.MouseButton.RightButton), lambda: self.wheel(view)):
                    action()
                    spin(0.1)
                    cameras.append(self.camera(view))
                    self.assertNotEqual(cameras[-1], cameras[-2])
                window.camera_button.click()
                self.assertEqual(self.camera(view), cameras[0])
                spin(0.2)
                self.assertEqual(window.connection.snapshot["seq"], seq)
                self.assertLessEqual(set(window.sent), {"hello", "ready", "ping"})
            _, _, scene_after, after = core_state(port)
            self.assertEqual(scene_after, scene)
            self.assertEqual(without_identity(after), without_identity(before))

    @staticmethod
    def camera(view):
        camera = view.camera
        return camera.azimuth, camera.elevation, camera.distance, *camera.lookat

    @staticmethod
    def drag(view, button):
        for kind, point, buttons in (
            (QMouseEvent.Type.MouseButtonPress, QPointF(200, 200), button),
            (QMouseEvent.Type.MouseMove, QPointF(260, 230), button),
            (QMouseEvent.Type.MouseButtonRelease, QPointF(260, 230), Qt.MouseButton.NoButton),
        ):
            pressed = Qt.MouseButton.NoButton if kind == QMouseEvent.Type.MouseMove else button
            QApplication.sendEvent(view, QMouseEvent(kind, point, view.mapToGlobal(point), pressed, buttons,
                                                     Qt.KeyboardModifier.NoModifier))

    @staticmethod
    def wheel(view):
        point = QPointF(200, 200)
        QApplication.sendEvent(view, QWheelEvent(
            point, view.mapToGlobal(point), QPoint(), QPoint(0, 120), Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))

    def test_connects_to_a_core_started_later(self):
        with self.windows.start_core("scene/default") as port:
            pass  # learn the configured port, then leave Core stopped
        with viewer(port) as window:
            wait_until(lambda: window.connection.state is ConnectionState.LOST, 15)
            self.assertIn("재시도 중", window.connection_panel.text("retry"))
            self.assertNotEqual(window.connection_panel.text("reason"), "—")
            with self.windows.start_core("scene/default"):
                wait_live(window, 20)
                self.assertEqual(window.connection_panel.text("connection"), "정상")
            wait_until(lambda: window.connection.state is not ConnectionState.LIVE)
            self.assertIn("현재 상태 아님", window.state_panel.text("stale"))
            image = self.capture(window, "disconnected")
            corner = window.view.mapToGlobal(QPoint(8, 8)) - window.frameGeometry().topLeft()
            banner = image.pixelColor(corner * image.devicePixelRatio())
            self.assertGreater(banner.red(), 2 * banner.blue())  # the stale banner covers the 3D view


class MismatchTest(unittest.TestCase):
    """A scripted Core replays real messages with one difference."""

    def replay(self, recorded, *, welcome=None, scene=None, snapshot=None):
        real_welcome, blob, real_scene, real_snapshot = recorded

        def exchange(conn):
            core = AppClient(conn)
            core.expect("hello")
            core.send(**{"kind": "welcome", **self.fields(real_welcome), **(welcome or {})})
            try:
                if not welcome:
                    from motionlab_protocol.framing import encode_frame

                    conn.sendall(encode_frame(dict(type="model", sha256=real_welcome["model_sha256"]), blob))
                    core.expect("ready")
                    core.send(**{"kind": "scene", **self.fields(real_scene), **(scene or {})})
                    core.send(**{"kind": "snapshot", **self.fields(real_snapshot), **(snapshot or {})})
                while True:
                    core.receive()
            except (EOFError, ConnectionError):
                pass

        return fake_core(exchange, timeout=15)

    @staticmethod
    def fields(message):
        return {key: value for key, value in message.items() if key != "type"}

    def test_differences_are_shown_as_mismatch(self):
        with self.windows.start_core("scene/three-obstacles") as port:
            recorded = core_state(port)
        _, _, _, snapshot = recorded
        moved = dict(snapshot["tcp"], position=[value + 1e-4 for value in snapshot["tcp"]["position"]])
        cases = {
            "protocol": (dict(welcome=dict(protocol=2)), ConnectionState.REJECTED, "통신 형식 버전 불일치"),
            "mujoco": (dict(welcome=dict(mujoco_version="0.0.1")), ConnectionState.REJECTED, "모델 불일치"),
            "model": (dict(snapshot=dict(model_id="other")), ConnectionState.MISMATCH, "모델 불일치"),
            "scene": (dict(snapshot=dict(scene_id="other")), ConnectionState.MISMATCH, "장면 불일치"),
            "tcp": (dict(snapshot=dict(tcp=moved)), ConnectionState.MISMATCH, "모델 불일치"),
        }
        states = set()
        for name, (changes, expected, text) in cases.items():
            with self.subTest(difference=name), self.replay(recorded, **changes) as port, viewer(port) as window:
                window.transport.updated.connect(lambda: states.add(window.connection.state))
                wait_until(lambda: window.connection.state is expected, 15)
                spin(0.3)
                self.assertIs(window.connection.state, expected)
                self.assertIn(text, window.connection_panel.text("reason"))
                self.assertIn("현재 상태 아님", window.state_panel.text("stale"))
                self.assertIsNone(window.view.drawn_seq)
        self.assertNotIn(ConnectionState.LIVE, states)

    def test_unchanged_replay_is_live(self):
        with self.windows.start_core("scene/three-obstacles") as port:
            recorded = core_state(port)
        with self.replay(recorded) as port, viewer(port) as window:
            wait_live(window)


if __name__ == "__main__":
    unittest.main()
