"""연결 상태와 Core 상태를 화면 값으로 바꾼다 (specs/003-windows-integration/contracts/viewer.md).

Qt에 의존하지 않는다. 단위 변환은 ``motionlab_protocol.units``의 계수로 여기서만 한다.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from motionlab_protocol.units import DEG_TO_RAD, M_TO_MM, RAD_TO_DEG, from_display_size, to_display_size

from .connection import ConnectionState, Reason, ViewerConnection

EMPTY = "—"
_STATES = {
    ConnectionState.DISCONNECTED: "연결 안 됨",
    ConnectionState.CONNECTING: "연결 중",
    ConnectionState.LIVE: "정상",
    ConnectionState.LOST: "끊김",
    ConnectionState.REJECTED: "거절",
    ConnectionState.MISMATCH: "불일치",
}
_REASONS = {
    "CONNECT_FAILED": "Core에 연결할 수 없음",
    "TIMEOUT": "통신 단절: 응답 없음",
    "TCP_CLOSED": "통신 단절: 연결이 닫힘",
    "CORE_SHUTDOWN": "통신 단절: Core가 종료됨",
    "BUSY": "다른 앱이 사용 중",
    "PROTOCOL_MISMATCH": "통신 형식 버전 불일치",
    "MALFORMED_MESSAGE": "통신 형식 오류",
    "MODEL_MISMATCH": "모델 불일치",
    "SCENE_MISMATCH": "장면 불일치",
    "MODEL_LOAD_FAILED": "모델을 읽을 수 없음",
}
_REJECTIONS = {
    "OUT_OF_RANGE": "입력 오류: 허용 범위를 벗어남",
    "INVALID_SCENE": "입력 오류: 잘못된 장면 값",
    "INVALID_INPUT": "입력 오류: 잘못된 값",
    "MODEL_SCENE_MISMATCH": "장면 불일치: 현재 장면이 아님",
    "INVALID_STATE": "지금은 할 수 없음",
    "NOT_FOUND": "대상을 찾을 수 없음",
    "STALE_COMMAND": "오래된 명령",
    "UNKNOWN_COMMAND": "지원하지 않는 명령",
}
_COMPARISONS = {"MATCH": "일치", "MISMATCH": "불일치", "EXCLUDED": "제외", "INCOMPLETE": "검사 미완료"}
_USES = {"normal_state": "정상 상태", "expected_collision": "기대 충돌", "near": "근접", "error": "오류 사례",
         "normal_replay_candidate": "정상 재생 후보"}
_VERDICTS = {"VALID": "충돌 없음", "INVALID": "충돌", "INCOMPLETE": "검사 미완료"}


def _number(value: float, digits: int) -> str:
    text = f"{value:.{digits}f}"
    return text[1:] if text.startswith("-") and float(text) == 0 else text


# Display digits: specs/003-windows-integration/research.md R10.
def format_length(metres: float) -> str:
    return f"{_number(metres * M_TO_MM, 2)} mm"


def format_angle(radians: float) -> str:
    return f"{_number(radians * RAD_TO_DEG, 2)} °"


def format_input(value: float) -> str:
    """Text of an input field, whose unit is in its caption."""
    return _number(value, 2)


def format_time(seconds: float) -> str:
    return f"{_number(seconds, 3)} s"


@dataclass(frozen=True)
class ScreenView:
    """Every text on the screen, taken from one connection state and one snapshot."""

    connection: str
    reason: str
    address: str
    retry: str
    last_state: str
    current: bool
    controls_enabled: bool
    stale_text: str
    model_id: str
    scene_title: str
    scene_id: str
    edited: str
    joints: tuple[tuple[str, str], ...]
    tcp_position: tuple[str, ...]
    tcp_rpy: tuple[str, ...]
    sim_time: str
    verdict: str
    pairs: tuple[str, ...]
    min_distance: str
    timestep: str


def present(state: ConnectionState, reason: Reason | None, *, address: str, auto_retry: bool, welcome: dict | None,
            scene: dict | None, snapshot: dict | None) -> ScreenView:
    live = state is ConnectionState.LIVE
    captured = EMPTY if snapshot is None else (
        datetime.fromisoformat(snapshot["captured_at"]).astimezone().strftime("%Y-%m-%d %H:%M:%S"))
    stale = "" if live else f"현재 상태 아님 — {_STATES[state]}"
    if stale and snapshot is not None:
        stale += f" (마지막 정상 상태 {captured})"
    view = dict(
        connection=_STATES[state], reason=_reason(reason), address=address,
        retry=_retry(state, auto_retry),
        last_state=captured, current=live, controls_enabled=live, stale_text=stale,
        model_id=EMPTY if welcome is None else welcome["model_id"],
        timestep=EMPTY if welcome is None else f"{_number(welcome['timestep_s'] * 1000, 3)} ms",
        scene_title=EMPTY, scene_id=EMPTY, edited="", joints=(), tcp_position=(EMPTY,) * 3, tcp_rpy=(EMPTY,) * 3,
        sim_time=EMPTY, verdict=EMPTY, pairs=(), min_distance=EMPTY,
    )
    if scene is not None:
        view.update(scene_title=_scene_title(welcome, scene["scene_key"]), scene_id=scene["scene_id"],
                    edited="편집됨" if scene["edited"] else "")
    if snapshot is not None:
        view.update(_state_values(snapshot, welcome["joint_names"]))
    return ScreenView(**view)


def _retry(state: ConnectionState, auto_retry: bool) -> str:
    if not auto_retry:
        return "자동 재시도 멈춤"
    if state in (ConnectionState.REJECTED, ConnectionState.MISMATCH):
        return "자동 재시도 안 함 — [지금 연결]로 다시 시도"
    return "끊기면 자동 재시도" if state is ConnectionState.LIVE else "자동 재시도 중"


def _reason(reason: Reason | None) -> str:
    if reason is None:
        return ""
    text = f"{_REASONS.get(reason.code, '오류')} [{reason.code}] {reason.message}"
    if reason.expected is not None or reason.actual is not None:
        text += f" (기대: {reason.expected}, 실제: {reason.actual})"
    return text


def _scene_title(welcome: dict, key: str) -> str:
    return next((scene["title"] for scene in welcome["catalog"]["scenes"] if scene.get("key") == key), key)


def _pair(pair: dict) -> str:
    return f"{pair['geom1']} ↔ {pair['geom2']}"


def _state_values(snapshot: dict, joint_names: list[str]) -> dict:
    check = snapshot["check"]
    verdict = _VERDICTS[check["verdict"]]
    if check["incomplete_reason"]:
        verdict += f" ({check['incomplete_reason']})"
    nearest = check["min_distance"]
    return dict(
        joints=tuple((name.removesuffix("_joint"), format_angle(value))
                     for name, value in zip(joint_names, snapshot["positions"], strict=True)),
        tcp_position=tuple(map(format_length, snapshot["tcp"]["position"])),
        tcp_rpy=tuple(map(format_angle, snapshot["tcp"]["rpy"])),
        sim_time=format_time(snapshot["sim_time_s"]), verdict=verdict,
        pairs=tuple(f"{_pair(pair)} ({pair['category']}) {format_length(pair['distance'])}"
                    for pair in check["violations"]),
        min_distance=EMPTY if nearest is None else f"{format_length(nearest['distance'])} ({_pair(nearest)})",
    )


class UpdateMeter:
    """Average rate of newly drawn states while an execution runs (contracts/viewer.md §화면 갱신 횟수 측정)."""

    def __init__(self) -> None:
        self.updates = 0
        self.elapsed_s = 0.0
        self._run_id: str | None = None
        self._last: tuple[int, bool, float] | None = None  # seq, running, drawn at

    @property
    def average_hz(self) -> float | None:
        return self.updates / self.elapsed_s if self.elapsed_s > 0 else None

    def painted(self, snapshot: dict, now: float) -> None:
        execution = snapshot["execution"]
        running = execution is not None and execution["status"] == "RUNNING"
        if self._last is not None:
            seq, was_running, drawn_at = self._last
            if seq == snapshot["seq"]:
                return  # the same state drawn again, for example after a camera change
            if was_running:
                self.updates += 1
                self.elapsed_s += now - drawn_at
        if running and execution["run_id"] != self._run_id:
            self._run_id = execution["run_id"]
            self.updates, self.elapsed_s = 0, 0.0
        self._last = snapshot["seq"], running, now


@dataclass(frozen=True)
class SceneOption:
    """One entry of the scene list."""

    key: str
    label: str
    usable: bool
    error: str = ""
    comparison: str = ""
    reason: str = ""
    uses: str = ""
    start: list[float] | None = None  # rad, as sent by Core
    goal: list[float] | None = None


def scene_options(welcome: dict) -> tuple[SceneOption, ...]:
    return tuple(map(_scene_option, welcome["catalog"]["scenes"]))


def _scene_option(entry: dict) -> SceneOption:
    source = "Benchmark" if entry["source"] == "benchmark" else "장면"
    error, benchmark = entry["error"], entry["benchmark"]
    option = dict(key=entry["key"], label=f"[{source}] {entry['title']}", usable=error is None,
                  error="" if error is None else f"사용할 수 없음 [{error['code']}] {error['message']}")
    if benchmark is not None:
        comparison = benchmark["comparison"]
        code = benchmark["reason_code"]
        option.update(
            comparison=f"{_COMPARISONS.get(comparison, '알 수 없음')} ({comparison})",
            reason=" ".join(filter(None, (f"[{code}]" if code else None, benchmark["reason"]))),
            uses=", ".join(f"{_USES.get(use, '기타')} ({use})" for use in benchmark["uses"]),
            start=benchmark["q_start"], goal=benchmark["q_goal"])
    return SceneOption(**option)


_JOINTS = "joints"
_OBSTACLE_FIELDS = ("position", "orientation_rpy", "size")
_Changes = dict[tuple[str, int], float]  # (field, index) -> value in Core units


@dataclass
class _Sent:
    id: int
    sent_at: float
    target: str | None  # None for select_scene; otherwise joints or "obstacle/<name>"
    changes: _Changes
    applied_seq: int | None = None


def _merge(original: dict, *changes: _Changes) -> dict:
    """Replace only what the user changed, so untouched values stay exactly Core's."""
    merged = {field: list(values) for field, values in original.items()}
    for change in changes:
        for (field, index), value in change.items():
            merged[field][index] = value
    return merged


class Commands:
    """Turns user input into commands, one at a time.

    The next command waits until the state with the previous result has arrived, so it always builds on what Core
    holds. Waiting input keeps only its latest values, separately for the joints and for each obstacle.
    """

    def __init__(self, connection: ViewerConnection, clock: Callable[[], float] = time.perf_counter) -> None:
        self._connection = connection
        self._clock = clock
        self._attempt: int | None = None
        self.last_reflect_s: float | None = None
        self._forget()

    def _forget(self) -> None:
        self._sent: _Sent | None = None
        self._edits: dict[str, _Changes] = {}
        self._selected: str | None = None
        self._undrawn: list[tuple[int, float]] = []  # (seq, sent at) of applied commands
        self._rejected_at: float | None = None
        self.result = ""
        self.obstacle_error = ""

    # User input, in display units

    def select_scene(self, key: str) -> None:
        if self._live():
            self._edits.clear()
            self._selected = key
            self.pump()

    def set_joint(self, index: int, degrees: float) -> None:
        self._edit(_JOINTS, {("positions", index): degrees * DEG_TO_RAD})

    def show_pose(self, positions: list[float]) -> None:
        """Apply six joint angles that Core sent, in rad."""
        self._edit(_JOINTS, {("positions", index): value for index, value in enumerate(positions)})

    def edit_obstacle(self, name: str, field: str, index: int, value: float) -> None:
        obstacle = self._obstacle(name)
        if obstacle is None:
            return
        if field == "position":
            value /= M_TO_MM
        elif field == "orientation_rpy":
            value *= DEG_TO_RAD
        else:
            size = list(to_display_size(obstacle["shape"], obstacle["size"]))
            size[index] = value
            value = from_display_size(obstacle["shape"], size)[index]
        self._edit(f"obstacle/{name}", {(field, index): value})

    def refuse_input(self, text: str, *, obstacle: bool = False) -> None:
        """Report input that is not a number and so cannot be sent."""
        self.result = f"거절: 입력 오류: 숫자가 아님 ({text!r})"
        if obstacle:
            self.obstacle_error = self.result

    def _edit(self, target: str, changes: _Changes) -> None:
        # Until a selected scene arrives, the screen still shows the old one.
        selecting = self._selected is not None or (self._sent is not None and self._sent.target is None)
        if self._live() and not selecting:
            self._edits.setdefault(target, {}).update(changes)
            self.pump()

    def _live(self) -> bool:
        return self._connection.state is ConnectionState.LIVE and self._connection.attempt == self._attempt

    # Values for the input fields: Core's, with input that has no result yet on top

    def joint_values(self) -> tuple[float, ...]:
        positions = self._shown(_JOINTS, dict(positions=self._connection.snapshot["positions"]))["positions"]
        return tuple(value * RAD_TO_DEG for value in positions)

    def obstacle_values(self, name: str) -> dict[str, tuple[float, ...]]:
        obstacle = self._obstacle(name)
        values = self._shown(f"obstacle/{name}", {field: obstacle[field] for field in _OBSTACLE_FIELDS})
        return dict(position=tuple(value * M_TO_MM for value in values["position"]),
                    orientation_rpy=tuple(value * RAD_TO_DEG for value in values["orientation_rpy"]),
                    size=to_display_size(obstacle["shape"], values["size"]))

    def _shown(self, target: str, original: dict) -> dict:
        sent = self._sent.changes if self._sent is not None and self._sent.target == target else {}
        return _merge(original, sent, self._edits.get(target, {}))

    def _obstacle(self, name: str) -> dict | None:
        scene = self._connection.scene
        obstacles = () if scene is None else scene["definition"]["obstacles"]
        return next((obstacle for obstacle in obstacles if obstacle["name"] == name), None)

    # Connection changes

    def pump(self) -> None:
        """Use new responses and states, then send what waits. Call after every connection change."""
        connection = self._connection
        if not self._live():
            self._forget()
            self._attempt = connection.attempt
            if not self._live():
                return
        responses = connection.responses[:]
        connection.responses.clear()
        for response in responses:
            if self._sent is not None and response["id"] == self._sent.id:
                self._answered(response)
        sent = self._sent
        if sent is not None and sent.applied_seq is not None and connection.snapshot["seq"] >= sent.applied_seq:
            self._sent = None
        while self._sent is None and (self._selected is not None or self._edits):
            self._send_next()

    def _answered(self, response: dict) -> None:
        sent = self._sent
        is_obstacle = sent.target not in (None, _JOINTS)
        if response["status"] == "applied":
            sent.applied_seq = response["seq"]
            self._undrawn.append((response["seq"], sent.sent_at))
            self.result = "적용됨"
            if is_obstacle or sent.target is None:
                self.obstacle_error = ""
            return
        code, field = response["code"], response["field"]
        self.result = (f"거절: {_REJECTIONS.get(code, '오류')} [{code}] "
                       f"{f'{field}: ' if field else ''}{response['message']}")
        if is_obstacle:
            self.obstacle_error = self.result
        self._rejected_at = sent.sent_at
        self._sent = None

    def _send_next(self) -> None:
        connection = self._connection
        if self._selected is not None:
            target, changes, name, args = None, {}, "select_scene", dict(key=self._selected)
            self._selected = None
        else:
            target = next(iter(self._edits))
            changes = self._edits.pop(target)
            args = dict(scene_id=connection.command_scene_id)
            if target == _JOINTS:
                name = "set_joints"
                args.update(_merge(dict(positions=connection.snapshot["positions"]), changes))
            else:
                name = "edit_obstacle"
                obstacle = self._obstacle(target.removeprefix("obstacle/"))
                args.update(_merge({field: obstacle[field] for field in _OBSTACLE_FIELDS}, changes),
                            name=obstacle["name"])
        sent_at = self._clock()
        self._sent = _Sent(connection.send_command(name, args), sent_at, target, changes)

    # Time until the result is on the screen (contracts/protocol.md §상태 전송)

    @property
    def rejection_waiting(self) -> bool:
        return self._rejected_at is not None

    def rejection_shown(self) -> None:
        self.last_reflect_s = self._clock() - self._rejected_at
        self._rejected_at = None

    def painted(self, seq: int) -> None:
        drawn = [sent_at for applied_seq, sent_at in self._undrawn if applied_seq <= seq]
        if drawn:
            self._undrawn = [item for item in self._undrawn if item[0] > seq]
            self.last_reflect_s = self._clock() - drawn[-1]
