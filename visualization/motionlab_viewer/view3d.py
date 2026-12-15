"""3차원 창과 카메라 (specs/003-windows-integration/contracts/viewer.md §조작 규칙)."""

from __future__ import annotations

import time

import mujoco
import numpy as np
from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QSurfaceFormat, QWheelEvent
from PySide6.QtOpenGL import QOpenGLWindow

from .presenter import UpdateMeter
from .renderer import Renderer
from .settings import ViewerSettings

_GL_COLOR_BUFFER_BIT = 0x4000
_GL_DEPTH_TEST = 0x0B71
_DRAG_ACTIONS = {
    Qt.MouseButton.LeftButton: mujoco.mjtMouse.mjMOUSE_ROTATE_V,
    Qt.MouseButton.RightButton: mujoco.mjtMouse.mjMOUSE_MOVE_V,
}
_WHEEL_STEP = 0.05  # zoom for one wheel notch


def surface_format(settings: ViewerSettings) -> QSurfaceFormat:
    """Compatibility context confirmed on the target GPU (validation/windows-environment.md)."""
    surface = QSurfaceFormat()
    surface.setVersion(2, 1)
    surface.setOption(QSurfaceFormat.FormatOption.DeprecatedFunctions)
    surface.setSamples(settings.msaa)
    return surface


class View3D(QOpenGLWindow):
    """Draws only when the state, the camera or the window changed."""

    state_drawn = Signal()

    def __init__(self, renderer: Renderer, settings: ViewerSettings) -> None:
        super().__init__()
        self.setFormat(surface_format(settings))
        self.renderer = renderer
        self.meter = UpdateMeter()
        self.drawn_seq: int | None = None
        self._settings = settings
        self.camera = mujoco.MjvCamera()
        self._snapshot: dict | None = None
        self._drawing: dict | None = None
        self._stale_text = ""
        self._banner_key: tuple | None = None
        self._banner: np.ndarray | None = None
        self._pointer: QPointF | None = None
        self._last_paint = 0.0
        self._delayed = QTimer(self)
        self._delayed.setSingleShot(True)
        self._delayed.setTimerType(Qt.TimerType.PreciseTimer)
        self._delayed.timeout.connect(self.update)
        self.frameSwapped.connect(self._on_swapped)
        self.reset_camera()

    def show_state(self, scene: dict | None, snapshot: dict | None, stale_text: str) -> None:
        if snapshot is self._snapshot and stale_text == self._stale_text:
            return
        if snapshot is not None and snapshot is not self._snapshot:
            self.renderer.show(scene, snapshot)
        self._snapshot, self._stale_text = snapshot, stale_text
        self.request_update()

    def reset_camera(self) -> None:
        initial = self._settings.camera
        self.camera.azimuth, self.camera.elevation = initial.azimuth, initial.elevation
        self.camera.distance = initial.distance
        self.camera.lookat[:] = initial.lookat
        self.request_update()

    def request_update(self) -> None:
        """Redraw soon, at most ``max_fps`` times per second."""
        wait = self._last_paint + 1 / self._settings.max_fps - time.perf_counter()
        if wait <= 0:
            self.update()
        elif not self._delayed.isActive():
            self._delayed.start(max(1, round(wait * 1000)))

    def release(self) -> None:
        self._delayed.stop()
        if self.context() is not None:
            self.makeCurrent()
            self.renderer.release()
            self.doneCurrent()

    # Qt events

    def paintGL(self) -> None:
        self._last_paint = time.perf_counter()
        ratio = self.devicePixelRatio()
        width, height = round(self.width() * ratio), round(self.height() * ratio)
        if not width or not height:
            return
        functions = self.context().functions()
        if self.renderer.draw(width, height, self.camera):
            self._drawing = self._snapshot
            banner = self._make_banner(width, height, ratio)
            if banner is not None:
                functions.glDisable(_GL_DEPTH_TEST)  # MuJoCo leaves it on, which hides every copied pixel
                self.renderer.draw_banner(height, banner)
                functions.glEnable(_GL_DEPTH_TEST)
        else:
            functions.glClearColor(0.15, 0.17, 0.2, 1.0)
            functions.glClear(_GL_COLOR_BUFFER_BIT)

    def _on_swapped(self) -> None:
        snapshot, self._drawing = self._drawing, None
        if snapshot is not None:
            self.drawn_seq = snapshot["seq"]
            self.meter.painted(snapshot, time.perf_counter())
            self.state_drawn.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._pointer = event.position()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._pointer = None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        action = next((action for button, action in _DRAG_ACTIONS.items() if event.buttons() & button), None)
        if action is None or self._pointer is None:
            return
        delta = event.position() - self._pointer
        self._pointer = event.position()
        height = max(1, self.height())
        self._move_camera(action, delta.x() / height, delta.y() / height)

    def wheelEvent(self, event: QWheelEvent) -> None:
        self._move_camera(mujoco.mjtMouse.mjMOUSE_ZOOM, 0.0, -_WHEEL_STEP * event.angleDelta().y() / 120)

    def _move_camera(self, action: mujoco.mjtMouse, dx: float, dy: float) -> None:
        self.renderer.move_camera(self.camera, action, dx, dy)
        self.request_update()

    def _make_banner(self, width: int, height: int, ratio: float) -> np.ndarray | None:
        """Text bar drawn by MuJoCo, whose own fonts have no Korean glyphs."""
        if not self._stale_text:
            return None
        key = self._stale_text, width, height, ratio
        if key != self._banner_key:
            columns, rows = max(4, width // 4 * 4), min(height, round(36 * ratio))  # rows stay 4-byte aligned
            image = QImage(columns, rows, QImage.Format.Format_RGB888)
            image.fill(QColor(170, 40, 40))
            painter = QPainter(image)
            font = painter.font()
            font.setPixelSize(max(1, round(16 * ratio)))
            painter.setFont(font)
            painter.setPen(QColor("white"))
            painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, self._stale_text)
            painter.end()
            self._banner = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(rows, columns, 3).copy()
            self._banner_key = key
        return self._banner
