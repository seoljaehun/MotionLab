"""연결 상태와 Core 상태를 화면 값으로 바꾼다 (specs/003-windows-integration/contracts/viewer.md).

Qt에 의존하지 않는다. 단위 변환은 ``motionlab_protocol.units``의 계수로 여기서만 한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from motionlab_protocol.units import M_TO_MM, RAD_TO_DEG

from .connection import ConnectionState, Reason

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
_VERDICTS = {"VALID": "충돌 없음", "INVALID": "충돌", "INCOMPLETE": "검사 미완료"}


def _number(value: float, digits: int) -> str:
    text = f"{value:.{digits}f}"
    return text[1:] if text.startswith("-") and float(text) == 0 else text


# Display digits: specs/003-windows-integration/research.md R10.
def format_length(metres: float) -> str:
    return f"{_number(metres * M_TO_MM, 2)} mm"


def format_angle(radians: float) -> str:
    return f"{_number(radians * RAD_TO_DEG, 2)} °"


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
