"""연결, 3차원 화면과 상태 영역을 묶은 창 (specs/003-windows-integration/contracts/viewer.md)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QMessageBox, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget

from .connection import ViewerConnection
from .panels import (
    ConnectionPanel,
    ExecutionPanel,
    IdentityPanel,
    JointPanel,
    ObstaclePanel,
    PerformancePanel,
    ResultPanel,
    ScenePanel,
    StatePanel,
    TrackingPanel,
)
from .presenter import (
    CASE_BLOCK,
    Commands,
    ExecutionView,
    ScreenView,
    closing_notice,
    is_active,
    path_options,
    present,
    present_execution,
)
from .renderer import Renderer
from .settings import ViewerSettings
from .transport import QtTransport
from .view3d import View3D


class MainWindow(QMainWindow):
    def __init__(self, settings: ViewerSettings) -> None:
        super().__init__()
        self.setWindowTitle("MotionLab")
        self._address = f"{settings.host}:{settings.port}"
        self._shown: tuple[ScreenView, bool] | None = None
        self._shown_execution: tuple[ExecutionView, str] | None = None
        self._welcome: dict | None = None
        self._scene: dict | None = None  # the paths on the screen belong to it
        self._path_notice = ""
        self._closed = False

        self.renderer = Renderer(shadows=settings.shadows, reflections=settings.reflections)
        self.view = View3D(self.renderer, settings)
        self.transport = QtTransport(settings, self.renderer, self)
        self.commands = Commands(self.connection)

        self.connection_panel = ConnectionPanel()
        self.identity_panel = IdentityPanel()
        self.scene_panel = ScenePanel()
        self.execution_panel = ExecutionPanel()
        self.result_panel = ResultPanel()
        self.tracking_panel = TrackingPanel()
        self.obstacle_panel = ObstaclePanel()
        self.joint_panel = JointPanel()
        self.state_panel = StatePanel()
        self.performance_panel = PerformancePanel()
        self.camera_button = QPushButton("시점 초기화")
        self._lay_out()

        self.camera_button.clicked.connect(self.view.reset_camera)
        self.connection_panel.connect_requested.connect(self.transport.connect_now)
        self.connection_panel.retry_changed.connect(self.transport.set_auto_retry)
        self.scene_panel.apply_requested.connect(self._command(self.commands.select_scene))
        self.scene_panel.pose_requested.connect(self._command(self.commands.show_pose))
        self.execution_panel.start_requested.connect(self._command(self.commands.start))
        self.execution_panel.control_requested.connect(self._command(self.commands.control))
        self.obstacle_panel.edited.connect(self._command(self.commands.edit_obstacle))
        self.obstacle_panel.choices.currentIndexChanged.connect(self.refresh)
        self.obstacle_panel.refused.connect(self._command(
            lambda text: self.commands.refuse_input(text, obstacle=True)))
        self.joint_panel.edited.connect(self._command(self.commands.set_joint))
        self.joint_panel.refused.connect(self._command(self.commands.refuse_input))
        self.view.state_drawn.connect(self._on_state_drawn)
        self.transport.updated.connect(self.refresh)
        self.transport.start()

    @property
    def connection(self) -> ViewerConnection:
        return self.transport.connection

    def _lay_out(self) -> None:
        scrolled = QWidget()
        layout = QVBoxLayout(scrolled)
        for widget in (self.scene_panel, self.execution_panel, self.result_panel, self.tracking_panel,
                       self.obstacle_panel, self.joint_panel, self.state_panel, self.performance_panel,
                       self.camera_button):
            layout.addWidget(widget)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(scrolled)
        # The connection, the identifiers and the execution status never scroll away (spec FR-012).
        column = QWidget()
        layout = QVBoxLayout(column)
        layout.addWidget(self.connection_panel)
        layout.addWidget(self.identity_panel)
        layout.addWidget(scroll, 1)
        column.setMinimumWidth(360)

        container = QWidget.createWindowContainer(self.view, self)
        container.setMinimumSize(320, 240)
        container.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        splitter = QSplitter()
        splitter.addWidget(container)
        splitter.addWidget(column)
        splitter.setStretchFactor(0, 1)
        splitter.setSizes([900, 380])
        splitter.setChildrenCollapsible(False)
        self.setCentralWidget(splitter)
        available = self.screen().availableGeometry().size() * 0.9
        self.resize(available.boundedTo(QSize(1280, 800)))

    def _command(self, action: Callable[..., None]) -> Callable[..., None]:
        def run(*args: object) -> None:
            action(*args)
            self.refresh()

        return run

    def _on_state_drawn(self) -> None:
        self.commands.painted(self.view.drawn_seq)
        self.performance_panel.show_updates(self.view.meter.average_hz)
        self.performance_panel.show_reflect(self.commands.last_reflect_s)

    def refresh(self) -> None:
        connection = self.connection
        self.commands.pump()
        view = present(connection.state, connection.reason, address=self._address, auto_retry=connection.auto_retry,
                       welcome=connection.welcome, scene=connection.scene, snapshot=connection.snapshot)
        shown = view, connection.auto_retry
        if shown != self._shown:
            self._shown = shown
            self.connection_panel.show_view(*shown)
            for panel in (self.identity_panel, self.state_panel, self.performance_panel):
                panel.show_view(view)
        self._show_controls(view.controls_enabled)
        self.view.show_state(connection.scene, connection.snapshot, view.stale_text)

    def _show_controls(self, enabled: bool) -> None:
        connection, commands = self.connection, self.commands
        if connection.welcome is not self._welcome:
            self._welcome = connection.welcome
            self.scene_panel.set_welcome(self._welcome)
            self.joint_panel.set_joints(self._welcome["joint_names"], self._welcome["joint_ranges"])
            self.tracking_panel.set_joints(self._welcome["joint_names"])
            self._scene = self._shown_execution = None
        self._show_execution()
        self.execution_panel.setEnabled(enabled)
        active = is_active(connection.snapshot)
        enabled = enabled and not active
        for panel in (self.scene_panel, self.obstacle_panel, self.joint_panel):
            panel.setEnabled(enabled)
        self.scene_panel.show_lock(CASE_BLOCK if active else "")
        if connection.snapshot is not None:
            self.scene_panel.show_applied(connection.scene["scene_key"], commands.requested_scene)
            self.obstacle_panel.show_obstacles(connection.scene["definition"]["obstacles"], commands.obstacle_values,
                                               commands.obstacle_error, discard_input=not enabled)
            self.joint_panel.show_joints(commands.joint_values(), discard_input=not enabled)
        self.identity_panel.show_result(commands.result)
        if commands.rejection_waiting:
            self.identity_panel.paint_result()
            commands.rejection_shown()
            self.performance_panel.show_reflect(commands.last_reflect_s)

    def _show_execution(self) -> None:
        connection = self.connection
        if connection.scene is not None and connection.scene is not self._scene:
            self._scene = connection.scene
            options, self._path_notice = path_options(self._welcome, self._scene)
            self.execution_panel.set_paths(options)
        names = [] if self._welcome is None else self._welcome["joint_names"]
        view = present_execution(connection.snapshot, connection.result, names)
        if (view, self._path_notice) != self._shown_execution:
            self._shown_execution = view, self._path_notice
            self.execution_panel.show_view(*self._shown_execution)
            self.result_panel.show_view(view)
            self.tracking_panel.show_view(view)
            self.performance_panel.show_steps(view)

    def confirm_close(self, notice: str) -> bool:
        """Ask before closing pauses a run. Messages and pings continue while the question is open."""
        box = QMessageBox(QMessageBox.Icon.Question, self.windowTitle(), notice, parent=self)
        close = box.addButton("닫기", QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(box.addButton("취소", QMessageBox.ButtonRole.RejectRole))
        box.exec()
        return box.clickedButton() is close

    def closeEvent(self, event: QCloseEvent) -> None:
        notice = "" if self._closed else closing_notice(self.connection.state, self.connection.snapshot)
        if notice and not self.confirm_close(notice):
            event.ignore()
            return
        if not self._closed:
            self._closed = True
            self.transport.shutdown()
            self.view.release()
        super().closeEvent(event)
