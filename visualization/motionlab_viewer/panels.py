"""상태 표시 영역 (specs/003-windows-integration/contracts/viewer.md §화면 영역). 값은 ``ScreenView``의 글자를 그대로 쓴다."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QWidget

from .presenter import EMPTY, ScreenView

_BREAK = "​"  # lets long identifiers wrap instead of being cut


class _Values(QGroupBox):
    """Rows of a fixed caption and a changing, selectable value."""

    def __init__(self, title: str, rows: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.form = QFormLayout(self)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._labels: dict[str, QLabel] = {}
        for key, caption in rows.items():
            self.add_row(key, caption)

    def add_row(self, key: str, caption: str) -> None:
        label = QLabel(EMPTY)
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.form.addRow(caption, label)
        self._labels[key] = label

    def set(self, key: str, text: str) -> None:
        text = re.sub(r"([/@:+_])", rf"\1{_BREAK}", text) or EMPTY
        if self._labels[key].text() != text:
            self._labels[key].setText(text)

    def text(self, key: str) -> str:
        return self._labels[key].text().replace(_BREAK, "")


class ConnectionPanel(_Values):
    connect_requested = Signal()
    retry_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__("연결", dict(connection="상태", reason="이유", address="주소", retry="재연결",
                                    last_state="마지막 정상 상태"))
        self.connect_button = QPushButton("지금 연결")
        self.connect_button.clicked.connect(self.connect_requested)
        self.retry_button = QPushButton()
        self.retry_button.clicked.connect(lambda: self.retry_changed.emit(not self._retrying))
        buttons = QHBoxLayout()
        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.retry_button)
        self.form.addRow(buttons)
        self._retrying = True

    def show_view(self, view: ScreenView, auto_retry: bool) -> None:
        for key in ("connection", "reason", "address", "retry", "last_state"):
            self.set(key, getattr(view, key))
        self._retrying = auto_retry
        self.connect_button.setEnabled(not view.current)
        self.retry_button.setText("자동 재시도 멈춤" if auto_retry else "자동 재시도 시작")


class IdentityPanel(_Values):
    def __init__(self) -> None:
        super().__init__("식별", dict(model_id="모델", scene_title="장면", scene_id="장면 ID", edited="편집"))

    def show_view(self, view: ScreenView) -> None:
        for key in ("model_id", "scene_title", "scene_id", "edited"):
            self.set(key, getattr(view, key))


class StatePanel(_Values):
    def __init__(self) -> None:
        super().__init__("상태 값", dict(
            stale="표시", sim_time="시뮬레이션 시간", verdict="충돌 판정", pairs="충돌 형상쌍", min_distance="최소 거리",
            x="TCP X", y="TCP Y", z="TCP Z", roll="TCP Roll", pitch="TCP Pitch", yaw="TCP Yaw"))
        self._joint_names: tuple[str, ...] = ()

    def show_view(self, view: ScreenView) -> None:
        self.set("stale", view.stale_text or "현재 상태")
        for key in ("sim_time", "verdict", "min_distance"):
            self.set(key, getattr(view, key))
        self.set("pairs", "\n".join(view.pairs))
        for key, text in zip(("x", "y", "z", "roll", "pitch", "yaw"), view.tcp_position + view.tcp_rpy, strict=True):
            self.set(key, text)
        if not self._joint_names and view.joints:
            self._joint_names = tuple(name for name, _ in view.joints)
            for name in self._joint_names:
                self.add_row(f"joint.{name}", name)
        for name, text in view.joints:
            self.set(f"joint.{name}", text)


class PerformancePanel(_Values):
    def __init__(self) -> None:
        super().__init__("성능", dict(updates="실행 중 화면 갱신", timestep="물리 timestep"))

    def show_view(self, view: ScreenView) -> None:
        self.set("timestep", view.timestep)

    def show_updates(self, average_hz: float | None) -> None:
        self.set("updates", EMPTY if average_hz is None else f"평균 {average_hz:.1f} 회/초")
