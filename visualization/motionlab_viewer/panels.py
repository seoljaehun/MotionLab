"""상태 표시와 조작 영역 (specs/003-windows-integration/contracts/viewer.md §화면 영역). 값은 ``ScreenView``의 글자를 그대로 쓴다."""

from __future__ import annotations

import math
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QWidget,
)

from motionlab_protocol.units import RAD_TO_DEG

from .presenter import (
    EMPTY,
    MODES,
    ExecutionView,
    PathOption,
    SceneChoice,
    SceneOption,
    ScreenView,
    format_input,
    scene_options,
)

# 결과 표시 색. Benchmark 장애물 팔레트와 구별돼야 한다(005 spec FR-003, tests/unit/test_benchmark_palette.py).
_SUCCESS_COLOR = "#1b7f3b"
_FAILURE_COLOR = "#b3261e"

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
        super().__init__("식별", dict(model_id="모델", scene_title="장면", scene_id="장면 ID", edited="편집",
                                    execution="실행", result="마지막 조작"))

    def show_view(self, view: ScreenView) -> None:
        for key in ("model_id", "scene_title", "scene_id", "edited", "execution"):
            self.set(key, getattr(view, key))

    def show_result(self, text: str) -> None:
        self.set("result", text)

    def paint_result(self) -> None:
        """Draw the last result now instead of at the next event."""
        self._labels["result"].repaint()


class _Choices(QComboBox):
    """A list that scrolling over the panel does not change."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()

    def replace(self, items: list[tuple[str, str]], current: str | None, *, allow_empty: bool = False) -> None:
        """Set ``(label, key)`` items without reporting a change by the user.

        Without ``allow_empty`` an unknown ``current`` selects the first item; with it, nothing is selected.
        """
        blocked = self.blockSignals(True)
        self.clear()
        for label, key in items:
            self.addItem(label, key)
        index = self.findData(current) if current is not None else -1
        self.setCurrentIndex(index if index >= 0 or allow_empty or not items else 0)
        self.blockSignals(blocked)


class _Slider(QSlider):
    """An angle in 0.01 degree steps that scrolling over the panel does not change."""

    def __init__(self) -> None:
        super().__init__(Qt.Orientation.Horizontal)

    def wheelEvent(self, event: QWheelEvent) -> None:
        event.ignore()


class NumberEdit(QLineEdit):
    """A number that is reported on Enter or when the focus leaves, and only if the user changed it.

    Any finite number is accepted: Core decides what is valid (spec FR-017).
    """

    entered = Signal(float)
    refused = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._shown = ""
        self.editingFinished.connect(self._finish)

    def show_number(self, value: float, *, discard_input: bool = False) -> None:
        self._shown = format_input(value)
        if (discard_input or not self.isModified()) and self.text() != self._shown:
            self.setText(self._shown)  # also clears the modified flag

    def _finish(self) -> None:
        if not self.isModified():
            return
        text = self.text().strip()
        self.setModified(False)
        if text == self._shown:
            return
        try:
            value = float(text)
        except ValueError:
            value = math.nan
        if math.isfinite(value):
            self.entered.emit(value)
        else:
            self.setText(self._shown)
            self.refused.emit(text)


class ScenePanel(_Values):
    """[유형] → [사례] → [적용] (specs/005-benchmark-case-generation/contracts/catalog-protocol.md §화면)."""

    apply_requested = Signal(str)
    pose_requested = Signal(list)

    def __init__(self) -> None:
        super().__init__("장면", {})
        self.types = _Choices()
        self.form.addRow("유형", self.types)
        self.choices = _Choices()
        self.form.addRow("사례", self.choices)
        for key, caption in dict(error="오류", status="상태", description="설명", intent="관찰 의도",
                                 expected="기대 직접 판정", lock="잠금").items():
            self.add_row(key, caption)
        self.apply_button = QPushButton("적용")
        self.start_button = QPushButton("시작 자세 보기")
        self.goal_button = QPushButton("목표 자세 보기")
        self.form.addRow(self.apply_button)
        poses = QHBoxLayout()
        poses.addWidget(self.start_button)
        poses.addWidget(self.goal_button)
        self.form.addRow(poses)
        self.choice = SceneChoice()
        self._all: dict[str, SceneOption] = {}
        self._applied: str | None = None
        self.types.currentIndexChanged.connect(self._type_chosen)
        self.choices.currentIndexChanged.connect(self._case_chosen)
        self.apply_button.clicked.connect(lambda: self.apply_requested.emit(self.choice.key))
        self.start_button.clicked.connect(lambda: self.pose_requested.emit(self._all[self._applied].start))
        self.goal_button.clicked.connect(lambda: self.pose_requested.emit(self._all[self._applied].goal))

    def set_welcome(self, welcome: dict) -> None:
        self.choice.set_welcome(welcome)
        self._all = {option.key: option for option in scene_options(welcome)}
        self._applied = None
        self._redraw()

    def show_applied(self, key: str | None, requested: str | None = None) -> None:
        """Follow the scene that Core holds, or the user's selection that waits for its scene.

        The poses belong to Core's scene, not to the choice.
        """
        self._applied = key
        if self.choice.follow(key, requested):
            self._redraw()
        else:
            self._show_choice()

    def show_lock(self, text: str) -> None:
        self.set("lock", text)

    def _type_chosen(self) -> None:
        self.choice.choose_group(self.types.currentData())
        self._redraw()

    def _case_chosen(self) -> None:
        self.choice.choose(self.choices.currentData())
        self._show_choice()

    def _redraw(self) -> None:
        self.types.replace([(group.label, group.group) for group in self.choice.groups], self.choice.group,
                           allow_empty=True)
        self.choices.replace([(option.label, option.key) for option in self.choice.options], self.choice.key,
                             allow_empty=True)
        self._show_choice()

    def _show_choice(self) -> None:
        option = self.choice.option
        for key in ("error", "status", "description", "intent", "expected"):
            self.set(key, "" if option is None else getattr(option, key))
        self.apply_button.setEnabled(option is not None and option.usable)
        applied = self._all.get(self._applied)
        is_applied = option is not None and applied is not None and option.key == applied.key
        self.start_button.setEnabled(is_applied and applied.start is not None)
        self.goal_button.setEnabled(is_applied and applied.goal is not None)


_SIZE_CAPTIONS = {
    "box": ("가로 X (mm)", "세로 Y (mm)", "높이 Z (mm)"),
    "cylinder": ("반지름 (mm)", "높이 (mm)"),
    "sphere": ("반지름 (mm)",),
}
_OBSTACLE_ROWS = [*(("position", index, f"위치 {axis} (mm)") for index, axis in enumerate("XYZ")),
                  *(("orientation_rpy", index, f"{axis} (°)") for index, axis in enumerate(("Roll", "Pitch", "Yaw"))),
                  *(("size", index, "") for index in range(3))]


class ObstaclePanel(_Values):
    edited = Signal(str, str, int, float)  # obstacle, field, index, value in display units
    refused = Signal(str)

    def __init__(self) -> None:
        super().__init__("장애물", {})
        self.choices = _Choices()
        self.form.addRow("장애물", self.choices)
        self.inputs: dict[tuple[str, int], NumberEdit] = {}
        for field, index, caption in _OBSTACLE_ROWS:
            number = NumberEdit()
            number.entered.connect(lambda value, field=field, index=index: self.edited.emit(
                self.choices.currentData(), field, index, value))
            number.refused.connect(self.refused)
            self.form.addRow(QLabel(caption), number)
            self.inputs[field, index] = number
        self.add_row("error", "거절 이유")
        self._shape: str | None = None
        self._shown: str | None = None

    def show_obstacles(self, obstacles: list[dict], values, error: str, *, discard_input: bool) -> None:
        """``values(name)`` gives the numbers of one obstacle in display units."""
        names = [obstacle["name"] for obstacle in obstacles]
        if names != [self.choices.itemData(index) for index in range(self.choices.count())]:
            self.choices.replace([(name, name) for name in names], self.choices.currentData())
        name = self.choices.currentData()
        shape = next((obstacle["shape"] for obstacle in obstacles if obstacle["name"] == name), None)
        if shape != self._shape or self._shown is None:
            self._shape = shape
            captions = _SIZE_CAPTIONS.get(shape, ())
            for (field, index), number in self.inputs.items():
                visible = shape is not None and (field != "size" or index < len(captions))
                self.form.setRowVisible(number, visible)
                if visible and field == "size":
                    self.form.labelForField(number).setText(captions[index])
        discard_input = discard_input or name != self._shown
        self._shown = name or ""
        if name is not None:
            for field, numbers in values(name).items():
                for index, value in enumerate(numbers):
                    self.inputs[field, index].show_number(value, discard_input=discard_input)
        self.set("error", error if names else "이 장면에는 편집할 장애물이 없음")


class JointPanel(QGroupBox):
    edited = Signal(int, float)  # joint, degrees
    refused = Signal(str)

    def __init__(self) -> None:
        super().__init__("관절 (°)")
        self._form = QFormLayout(self)
        self.inputs: list[NumberEdit] = []
        self.sliders: list[QSlider] = []

    def set_joints(self, names: list[str], ranges: list[list[float]]) -> None:
        while self._form.rowCount():
            self._form.removeRow(0)
        self.inputs, self.sliders = [], []
        for index, (name, (lower, upper)) in enumerate(zip(names, ranges, strict=True)):
            number, slider = NumberEdit(), _Slider()
            # Rounded inwards, so the ends of the slider stay within the limits.
            slider.setRange(math.ceil(lower * RAD_TO_DEG * 100), math.floor(upper * RAD_TO_DEG * 100))
            slider.setPageStep(100)
            number.setToolTip(f"{format_input(lower * RAD_TO_DEG)} ~ {format_input(upper * RAD_TO_DEG)} °")
            number.setMaximumWidth(80)
            number.entered.connect(lambda value, index=index: self.edited.emit(index, value))
            number.refused.connect(self.refused)
            slider.valueChanged.connect(lambda value, index=index: self.edited.emit(index, value / 100))
            row = QHBoxLayout()
            row.addWidget(number)
            row.addWidget(slider, 1)
            self._form.addRow(name.removesuffix("_joint"), row)
            self.inputs.append(number)
            self.sliders.append(slider)

    def show_joints(self, degrees: tuple[float, ...], *, discard_input: bool) -> None:
        for value, number, slider in zip(degrees, self.inputs, self.sliders, strict=True):
            number.show_number(value, discard_input=discard_input)
            if not slider.isSliderDown():
                blocked = slider.blockSignals(True)
                slider.setValue(round(value * 100))
                slider.blockSignals(blocked)


class ExecutionPanel(_Values):
    start_requested = Signal(str, str)  # path_id, mode
    control_requested = Signal(str)  # pause, resume, stop or reset

    def __init__(self) -> None:
        super().__init__("실행", {})
        self.paths, self.modes = _Choices(), _Choices()
        self.modes.replace([(text, mode) for mode, text in MODES.items()], None)
        self.form.addRow("경로", self.paths)
        for key, caption in dict(purpose="용도", approved="승인", error="경로 오류").items():
            self.add_row(key, caption)
        self.form.addRow("모드", self.modes)
        self.buttons = {name: QPushButton(text) for name, text in dict(
            start="시작", pause="일시정지", resume="재개", stop="정지", reset="초기화").items()}
        grid = QGridLayout()
        for index, button in enumerate(self.buttons.values()):
            grid.addWidget(button, index // 3, index % 3)
        self.form.addRow(grid)
        for key, caption in dict(block="안내", path="실행한 경로", status="실행 상태", progress="진행 위치",
                                 pause_cause="일시정지 이유").items():
            self.add_row(key, caption)
        self._options: dict[str, PathOption] = {}
        self._startable = False
        self.paths.currentIndexChanged.connect(self._show_choice)
        self.buttons["start"].clicked.connect(
            lambda: self.start_requested.emit(self.paths.currentData(), self.modes.currentData()))
        for name in ("pause", "resume", "stop", "reset"):
            self.buttons[name].clicked.connect(lambda _=False, name=name: self.control_requested.emit(name))

    def set_paths(self, options: tuple[PathOption, ...]) -> None:
        self._options = {option.path_id: option for option in options}
        self.paths.replace([(option.path_id, option.path_id) for option in options], self.paths.currentData())
        self._show_choice()

    def show_view(self, view: ExecutionView, path_notice: str) -> None:
        for key in ("path", "status", "progress", "pause_cause"):
            self.set(key, getattr(view, key))
        self.set("block", view.edit_block or path_notice)
        self._startable = not view.active
        for key, enabled in dict(pause=view.can_pause, resume=view.can_resume, stop=view.can_stop).items():
            self.buttons[key].setEnabled(enabled)
        self._show_choice()

    def _show_choice(self) -> None:
        option = self._options.get(self.paths.currentData())
        for key in ("purpose", "approved", "error"):
            self.set(key, "" if option is None else getattr(option, key))
        self.buttons["start"].setEnabled(self._startable and option is not None and option.usable)


class ResultPanel(_Values):
    def __init__(self) -> None:
        super().__init__("결과", dict(outcome="결과", details="근거", record_dir="기록 폴더"))
        self._shown: str | None = None

    def show_view(self, view: ExecutionView) -> None:
        for key in ("outcome", "details", "record_dir"):
            self.set(key, getattr(view, key))
        if view.outcome == self._shown:
            return
        self._shown = view.outcome
        tone = _SUCCESS_COLOR if view.succeeded else _FAILURE_COLOR
        color = "" if view.outcome == EMPTY else f"color: {tone}"
        self._labels["outcome"].setStyleSheet(f"font-weight: bold; {color}")


class TrackingPanel(QGroupBox):
    """Reference, actual and error of every joint. Filled only by physics executions."""

    def __init__(self) -> None:
        super().__init__("추종 (물리 기반 실행)")
        self._grid = QGridLayout(self)
        for column, text in enumerate(("관절", "참조", "실제", "오차")):
            self._grid.addWidget(QLabel(text), 0, column)
        self.cells: list[list[QLabel]] = []
        self.tcp_error = QLabel(EMPTY)
        self.tcp_error.setAlignment(Qt.AlignmentFlag.AlignRight)

    def set_joints(self, names: list[str]) -> None:
        for label in (label for row in self.cells for label in row):
            self._grid.removeWidget(label)
            label.deleteLater()
        self.cells = []
        for index, name in enumerate(names, start=1):
            row = [QLabel(name.removesuffix("_joint")), *(QLabel(EMPTY) for _ in range(3))]
            for column, label in enumerate(row):
                if column:
                    label.setAlignment(Qt.AlignmentFlag.AlignRight)
                self._grid.addWidget(label, index, column)
            self.cells.append(row)
        if self._grid.indexOf(self.tcp_error) < 0:
            self._grid.addWidget(QLabel("TCP 위치 오차"), len(names) + 1, 0, 1, 2)
            self._grid.addWidget(self.tcp_error, len(names) + 1, 2, 1, 2)

    def show_view(self, view: ExecutionView) -> None:
        for index, row in enumerate(self.cells):
            values = view.tracking[index][1:] if view.tracking else (EMPTY,) * 3
            for label, text in zip(row[1:], values, strict=True):
                label.setText(text)
        self.tcp_error.setText(view.tcp_error)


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
        super().__init__("성능", dict(updates="실행 중 화면 갱신", reflect="마지막 명령 반영", timestep="물리 timestep",
                                    physics_step="물리 step 수"))

    def show_view(self, view: ScreenView) -> None:
        self.set("timestep", view.timestep)

    def show_steps(self, view: ExecutionView) -> None:
        self.set("physics_step", view.physics_step)

    def show_updates(self, average_hz: float | None) -> None:
        self.set("updates", EMPTY if average_hz is None else f"평균 {average_hz:.1f} 회/초")

    def show_reflect(self, seconds: float | None) -> None:
        self.set("reflect", EMPTY if seconds is None else f"{seconds * 1000:.0f} ms")
