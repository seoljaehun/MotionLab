"""연결, 3차원 화면과 상태 영역을 묶은 창 (specs/003-windows-integration/contracts/viewer.md)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget

from .connection import ViewerConnection
from .panels import ConnectionPanel, IdentityPanel, PerformancePanel, StatePanel
from .presenter import ScreenView, present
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
        self._closed = False

        self.renderer = Renderer(shadows=settings.shadows, reflections=settings.reflections)
        self.view = View3D(self.renderer, settings)
        self.transport = QtTransport(settings, self.renderer, self)

        self.connection_panel = ConnectionPanel()
        self.identity_panel = IdentityPanel()
        self.state_panel = StatePanel()
        self.performance_panel = PerformancePanel()
        self.camera_button = QPushButton("시점 초기화")
        self._lay_out()

        self.camera_button.clicked.connect(self.view.reset_camera)
        self.connection_panel.connect_requested.connect(self.transport.connect_now)
        self.connection_panel.retry_changed.connect(self.transport.set_auto_retry)
        self.view.state_drawn.connect(
            lambda: self.performance_panel.show_updates(self.view.meter.average_hz))
        self.transport.updated.connect(self.refresh)
        self.transport.start()

    @property
    def connection(self) -> ViewerConnection:
        return self.transport.connection

    def _lay_out(self) -> None:
        scrolled = QWidget()
        layout = QVBoxLayout(scrolled)
        for widget in (self.state_panel, self.performance_panel, self.camera_button):
            layout.addWidget(widget)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(scrolled)
        # Connection and identifiers never scroll away (spec FR-012).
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

    def refresh(self) -> None:
        connection = self.connection
        view = present(connection.state, connection.reason, address=self._address, auto_retry=connection.auto_retry,
                       welcome=connection.welcome, scene=connection.scene, snapshot=connection.snapshot)
        shown = view, connection.auto_retry
        if shown != self._shown:
            self._shown = shown
            self.connection_panel.show_view(*shown)
            for panel in (self.identity_panel, self.state_panel, self.performance_panel):
                panel.show_view(view)
        self.view.show_state(connection.scene, connection.snapshot, view.stale_text)

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._closed:
            self._closed = True
            self.transport.shutdown()
            self.view.release()
        super().closeEvent(event)
