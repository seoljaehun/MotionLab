"""T005 Windows probe for receiving a Core MJB and rendering a moving robot."""

import argparse
import hashlib
import json
import math
import platform
import socket
import sys
import time
from pathlib import Path

import mujoco
import numpy as np
import OpenGL
import PySide6
from OpenGL import GL
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage, QPainter, QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLWindow
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))
from motionlab_protocol.framing import FrameReader, encode_frame
from motionlab_protocol.messages import PROTOCOL_VERSION

SAMPLE_SECONDS = 10.0
MIN_UPDATES_HZ = 20.0  # spec FR-013


def load_scene(conn: socket.socket):
    reader = FrameReader()

    def receive(expected: str) -> tuple[dict, bytes]:
        while (frame := reader.pop()) is None:
            chunk = conn.recv(256 * 1024)
            if not chunk:
                raise EOFError(f"connection closed before {expected}")
            reader.feed(chunk)
        message, blob = frame
        if message["type"] != expected:
            raise ValueError(f"expected {expected}, got {message['type']}")
        return message, blob

    conn.sendall(encode_frame(dict(type="hello", protocol=PROTOCOL_VERSION, client_id="environment-probe",
                                   mujoco_version=mujoco.__version__, model_sha256=None)))
    welcome, _ = receive("welcome")
    message, blob = receive("model")
    digest = hashlib.sha256(blob).hexdigest()
    if (welcome["protocol"] != PROTOCOL_VERSION or welcome["mujoco_version"] != mujoco.__version__
            or len(blob) != welcome["model_size"] or digest != message["sha256"]
            or digest != welcome["model_sha256"]):
        raise ValueError("model bytes, protocol or MuJoCo version disagree with welcome")
    model = mujoco.MjModel.from_binary_path("environment.mjb", {"environment.mjb": blob})
    model.geom("floor")
    conn.sendall(encode_frame(dict(type="ready", model_id=welcome["model_id"], model_sha256=digest)))
    scene, _ = receive("scene")
    snapshot, _ = receive("snapshot")
    if scene["scene_id"] != snapshot["scene_id"] or snapshot["model_id"] != welcome["model_id"]:
        raise ValueError("model or scene ID mismatch")
    base = model.geom(scene["definition"]["base_proxy"])
    if base.type[0] != mujoco.mjtGeom.mjGEOM_CYLINDER:
        raise ValueError("the base proxy in the received model is not a cylinder")
    return model, welcome["joint_names"], snapshot["positions"], len(blob)


class RenderProbe:
    def __init__(self, window, model, joint_names, positions, *, offscreen: bool):
        self.window = window
        self.model = model
        self.data = mujoco.MjData(model)
        self.adrs = [int(model.joint(name).qposadr[0]) for name in joint_names]
        self.data.qpos[self.adrs] = positions
        self.home = positions[0]
        self.camera = mujoco.MjvCamera()
        self.camera.lookat[:] = [0.0, 0.0, 0.55]
        self.camera.distance = 2.9
        self.camera.azimuth = 140
        self.camera.elevation = -24
        self.scene = mujoco.MjvScene(model, maxgeom=2000)
        self.options = mujoco.MjvOption()
        self.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = 0
        self.scene.flags[mujoco.mjtRndFlag.mjRND_REFLECTION] = 0
        self.context = None
        self.offscreen = offscreen
        self.screen_has_content = False
        self.started = None
        self.elapsed = 0.0
        self.frames = 0
        self.paints = 0
        self.painted = False
        self.gl = {}
        self.timer = QTimer(window)
        self.timer.timeout.connect(window.update)
        self.timer.start(5)
        window.frameSwapped.connect(self.swapped)

    def initialize(self):
        self.gl = {name: GL.glGetString(key).decode(errors="replace") for name, key in (
            ("gpu", GL.GL_RENDERER), ("gl_version", GL.GL_VERSION))}
        print(json.dumps(self.gl), flush=True)
        if self.offscreen:
            self.model.vis.quality.offsamples = 2
        self.context = mujoco.MjrContext(self.model, mujoco.mjtFontScale.mjFONTSCALE_100)

    def paint(self):
        if self.context is None:
            return
        width = round(self.window.width() * self.window.devicePixelRatio())
        height = round(self.window.height() * self.window.devicePixelRatio())
        if not width or not height:
            return
        # Advance the test joint on each paint, independently of socket timing.
        self.data.qpos[self.adrs[0]] = self.home + 0.25 * math.sin(time.perf_counter() * 3)
        mujoco.mj_forward(self.model, self.data)
        mujoco.mjv_updateScene(self.model, self.data, self.options, None, self.camera,
                               mujoco.mjtCatBit.mjCAT_ALL, self.scene)
        if self.offscreen:
            mujoco.mjr_resizeOffscreen(width, height, self.context)
            buffer = mujoco.mjtFramebuffer.mjFB_OFFSCREEN
        else:
            buffer = mujoco.mjtFramebuffer.mjFB_WINDOW
        mujoco.mjr_setBuffer(buffer, self.context)
        rect = mujoco.MjrRect(0, 0, width, height)
        mujoco.mjr_render(rect, self.scene, self.context)
        if self.offscreen or not self.screen_has_content:
            pixels = np.empty((height, width, 3), dtype=np.uint8)
            mujoco.mjr_readPixels(pixels, None, rect, self.context)
            self.screen_has_content = bool(np.any(pixels != pixels[0, 0]))
            if self.offscreen:
                GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self.window.defaultFramebufferObject())
                image = QImage(pixels.data, width, height, width * 3, QImage.Format.Format_RGB888)
                painter = QPainter(self.window)
                painter.drawImage(self.window.rect(), image.mirrored(False, True))
                painter.end()
        self.painted = True
        self.paints += 1

    def swapped(self):
        if not self.painted:
            return
        self.painted = False
        timestamp = time.perf_counter()
        if self.started is None:
            self.started = timestamp
            return
        self.frames += 1
        self.elapsed = timestamp - self.started
        if self.elapsed >= SAMPLE_SECONDS:
            self.timer.stop()
            QTimer.singleShot(0, self.window.close)

    def release(self):
        if self.context is not None:
            self.window.makeCurrent()
            self.context.free()
            self.context = None
            self.window.doneCurrent()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("--offscreen", action="store_true")
    args = parser.parse_args()
    with socket.create_connection(("127.0.0.1", args.port), timeout=15) as conn:
        model, names, positions, model_bytes = load_scene(conn)

        surface = QSurfaceFormat()
        # Request legacy functions as MuJoCo's renderer uses the compatibility API.
        surface.setVersion(2, 1)
        surface.setOption(QSurfaceFormat.FormatOption.DeprecatedFunctions)
        surface.setSamples(2)
        QSurfaceFormat.setDefaultFormat(surface)
        app = QApplication([sys.argv[0]])
        base = QOpenGLWidget if args.offscreen else QOpenGLWindow

        class Window(base):
            def initializeGL(self):
                probe.initialize()

            def paintGL(self):
                probe.paint()

        window = Window()
        if args.offscreen:
            window.setWindowTitle("MotionLab Windows environment test")
        else:
            window.setTitle("MotionLab Windows environment test")
        window.resize(1280, 720)
        probe = RenderProbe(window, model, names, positions, offscreen=args.offscreen)
        window.show()
        QTimer.singleShot(25000, window.close)
        exit_code = app.exec()
        probe.release()
        conn.sendall(encode_frame(dict(type="bye", reason="APP_CLOSED")))

    hz = probe.frames / probe.elapsed if probe.elapsed else 0.0
    passed = (
        exit_code == 0 and probe.screen_has_content and probe.elapsed >= SAMPLE_SECONDS
        and hz >= MIN_UPDATES_HZ
    )
    print(json.dumps(dict(
        os=platform.platform(), python=platform.python_version(), mujoco=mujoco.__version__,
        numpy=np.__version__, pyside6=PySide6.__version__, pyopengl=OpenGL.__version__,
        mode="offscreen" if args.offscreen else "window", model_bytes=model_bytes, frames=probe.frames,
        paints=probe.paints,
        seconds=probe.elapsed, display_hz=hz, rendered=probe.screen_has_content, closed=not window.isVisible(),
        passed=passed, **probe.gl)), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
