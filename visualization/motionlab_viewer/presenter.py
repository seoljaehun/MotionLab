"""연결 상태와 Core 상태를 화면 값으로 바꾼다 (specs/003-windows-integration/contracts/viewer.md).

Benchmark 유형·사례 선택은 specs/005-benchmark-case-generation/contracts/catalog-protocol.md §화면이다.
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
    "INVALID_START_STATE": "경로의 시작 자세가 유효하지 않음",
    "INVALID_PATH": "입력 오류: 잘못된 경로",
    "RECORD_WRITE_FAILED": "기록을 시작할 수 없음",
}
_APPROVALS = {"approved": "승인됨", "pending": "승인 대기", "approved_kinematic_only": "기구학 전용"}
_LIMITED = "기구학 전용: 물리 기반 실행은 합격하지 못했으나 예외 승인됨"
_DIRECT = {"VALID": "직접 연결해도 충돌 없음", "BLOCKED": "직접 연결하면 충돌함(회피 필요)"}
_PATH_ROLES = {"ref": "참조 경로", "direct": "직접 연결"}
SCENES_GROUP = "scenes"  # 준비된 장면
ERRORS_GROUP = "errors"  # 유형을 알 수 없는 Benchmark 목록 오류
_GROUP_TITLES = {SCENES_GROUP: "준비된 장면", ERRORS_GROUP: "Benchmark 목록 오류"}
CASE_BLOCK = "실행을 끝내야 사례를 바꿀 수 있음"
_PURPOSES = {"normal": "정상", "expected_collision": "기대 충돌", "test": "시험"}
MODES = {"KINEMATIC": "기구학적 재생", "PHYSICS": "물리 기반 실행"}
_STATUSES = {"READY": "준비됨", "RUNNING": "실행 중", "PAUSED": "일시정지", "COMPLETED": "끝까지 실행함", "STOPPED": "중단됨"}
_ACTIVE = ("READY", "RUNNING", "PAUSED")
_PAUSE_CAUSES = {"USER": "사용자가 멈춤", "CONNECTION_LOST": "통신이 끊겨 멈춤"}
_OUTCOMES = {
    "VALID": "성공: 경로 전체에 충돌 없음",
    "PASS": "성공: 합격 조건을 모두 만족함",
    "INVALID": "실패: 경로에 충돌이 있음",
    "FAIL": "실패: 합격 조건을 만족하지 못함",
    "INCOMPLETE": "판정 안 됨: 검사 미완료",
    "NOT_EVALUATED": "판정 안 됨: 합격 판정 대상이 아닌 경로",
    "STOPPED": "중단됨: 끝까지 실행하지 않음",
    "RECORD_FAILED": "기록 실패: 결과를 저장하지 못함",
}
_SUCCESSES = ("VALID", "PASS")
NO_EXECUTION = "실행 없음"
EDIT_BLOCK = "실행을 끝내야 편집할 수 있음"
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
    execution: str  # mode and status, always on the screen (spec FR-012)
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
        scene_title=EMPTY, scene_id=EMPTY, edited="", execution=EMPTY, joints=(), tcp_position=(EMPTY,) * 3,
        tcp_rpy=(EMPTY,) * 3, sim_time=EMPTY, verdict=EMPTY, pairs=(), min_distance=EMPTY,
    )
    if scene is not None:
        view.update(scene_title=_scene_title(welcome, scene["scene_key"]), scene_id=scene["scene_id"],
                    edited="편집됨" if scene["edited"] else "")
    if snapshot is not None:
        view.update(_state_values(snapshot, welcome["joint_names"]))
        view["execution"] = _execution_summary(snapshot["execution"]) + ("" if live else " (현재 상태 아님)")
    return ScreenView(**view)


def _execution_summary(execution: dict | None) -> str:
    return NO_EXECUTION if execution is None else f"{MODES[execution['mode']]} — {_status(execution)}"


def _status(execution: dict) -> str:
    return _STATUSES[execution["status"]] + (f" ({execution['stop_reason']})" if execution["stop_reason"] else "")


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


@dataclass(frozen=True)
class ExecutionView:
    """Texts of the execution, tracking and result areas, taken from one snapshot and its result."""

    active: bool = False
    can_pause: bool = False
    can_resume: bool = False
    can_stop: bool = False
    edit_block: str = ""
    path: str = EMPTY
    status: str = NO_EXECUTION
    progress: str = EMPTY
    pause_cause: str = EMPTY
    physics_step: str = EMPTY
    tracking: tuple[tuple[str, str, str, str], ...] = ()  # joint, reference, actual, error
    tcp_error: str = EMPTY
    outcome: str = EMPTY
    succeeded: bool = False
    details: str = EMPTY
    record_dir: str = EMPTY


def is_active(snapshot: dict | None) -> bool:
    execution = None if snapshot is None else snapshot["execution"]
    return execution is not None and execution["status"] in _ACTIVE


def present_execution(snapshot: dict | None, result: dict | None, joint_names: list[str]) -> ExecutionView:
    execution = None if snapshot is None else snapshot["execution"]
    if execution is None:
        return ExecutionView()
    status, active = execution["status"], is_active(snapshot)
    steps = f"{execution['tick']} / {execution['total_ticks']}"
    view = dict(
        active=active, can_pause=status == "RUNNING", can_resume=status == "PAUSED", can_stop=active,
        edit_block=EDIT_BLOCK if active else "", path=f"{execution['path_id']} — {MODES[execution['mode']]}",
        status=_status(execution),
        progress=f"{format_time(execution['path_time_s'])} / {format_time(execution['duration_s'])} ({steps})",
        pause_cause=_PAUSE_CAUSES.get(execution["pause_cause"], EMPTY),
    )
    if execution["mode"] == "PHYSICS":
        view["physics_step"] = steps
        if execution["ref_positions"] is not None:
            # error = actual − reference, all from the last tick. The joints may have been moved since it ended.
            view.update(tcp_error=format_length(execution["tcp_position_error_m"]), tracking=tuple(
                (name.removesuffix("_joint"), format_angle(reference), format_angle(reference + error),
                 format_angle(error))
                for name, reference, error in zip(joint_names, execution["ref_positions"], execution["joint_error"],
                                                  strict=True)))
    if result is not None and result["run_id"] == execution["run_id"]:
        outcome = result["outcome"]
        view.update(outcome=f"{_OUTCOMES[outcome]} ({outcome})", succeeded=outcome in _SUCCESSES,
                    details="\n".join(_result_details(result)), record_dir=result["record_dir"] or EMPTY)
    return ExecutionView(**view)


def _result_details(result: dict) -> list[str]:
    lines = []
    if error := result["record_error"]:
        lines.append(f"기록 오류: [{error['code']}] {error['message']}")
    if result["stop_reason"]:
        code = f" [{result['error_code']}]" if result["error_code"] else ""
        message = f": {result['stop_message']}" if result["stop_message"] else ""
        lines.append(f"중단 사유: {result['stop_reason']}{code}{message}")
    if result["mode"] == "KINEMATIC":
        lines.append(f"경로 판정: {_VERDICTS[result['verdict']]} ({result['verdict']})")
        lines.append(f"검사한 표본: {result['sample_count']}개, 충돌 표본: {result['invalid_count']}개")
        if first := result["first_invalid"]:
            pairs = ", ".join(map(_pair, first["violations"]))
            lines.append(f"첫 충돌: 구간 {first['segment'] + 1}, 경로 시간 {format_time(first['path_time_s'])}, {pairs}")
        return lines
    reasons = f": {', '.join(result['acceptance_reasons'])}" if result["acceptance_reasons"] else ""
    lines.append(f"합격 판정: {result['acceptance']}{reasons}")
    if result["final_error_max_rad"] is not None:
        lines.append(f"최종 관절 오차: {format_angle(result['final_error_max_rad'])} "
                     f"(허용 {format_angle(result['final_reach_tolerance_rad'])})")
    if result["max_joint_error_rad"] is not None:
        lines.append(f"최대 추종 오차: {format_angle(result['max_joint_error_rad'])}")
    if contact := result["forbidden_contact"]:
        lines.append(f"금지 접촉: {_pair(contact)}, 시뮬레이션 시간 {format_time(contact['sim_time_s'])}")
    return lines


@dataclass(frozen=True)
class PathOption:
    """One path of the current scene."""

    path_id: str
    usable: bool
    purpose: str
    approved: str
    error: str = ""


def path_options(welcome: dict, scene: dict) -> tuple[tuple[PathOption, ...], str]:
    """Paths made for exactly the current scene, and a notice: why there are none, and paths that Core cannot read.

    The scene of an unreadable path is unknown, so it is reported in every scene.
    """
    listed = next((entry for entry in welcome["catalog"]["scenes"] if entry.get("key") == scene["scene_key"]), None)
    if listed is not None and listed.get("source") == "benchmark":
        # A case owns its paths. Other cases may share the scene, so the scene ID is not enough.
        own = set(listed.get("path_ids") or ()) if not scene["edited"] else set()
        offered = [entry for entry in welcome["catalog"]["paths"] if entry["path_id"] in own]
    else:
        offered = [entry for entry in welcome["catalog"]["paths"]
                   if entry["scene_id"] == scene["scene_id"] and entry.get("kind") != "benchmark_generated"]
    options = tuple(
        PathOption(entry["path_id"], entry["error"] is None, _purpose(entry),
                   "승인됨" if entry["approved"] else "승인 기록 없음",
                   "" if entry["error"] is None else
                   f"사용할 수 없음 [{entry['error']['code']}] {entry['error']['message']}")
        for entry in offered)
    notices = []
    if not options:
        notices.append("현재 장면에 맞는 경로가 없음" + (
            ". 장면을 편집했으므로 원래 장면을 다시 적용하면 경로를 쓸 수 있음" if scene["edited"] else ""))
    notices += [f"읽을 수 없는 경로 {entry['path_id']}: [{entry['error']['code']}] {entry['error']['message']}"
                for entry in welcome["catalog"]["paths"] if entry["error"] is not None and entry["scene_id"] is None]
    return options, "\n".join(notices)


def _purpose(entry: dict) -> str:
    text = f"{_PURPOSES.get(entry['purpose'], '기타')} ({entry['purpose']})"
    if entry.get("kind") == "benchmark_generated":
        role = _PATH_ROLES.get(entry["path_id"].rsplit("_", 1)[-1])
        if role:
            text = f"{role} · {text}"
    return text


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
    """One entry of the case list: a prepared scene or a Benchmark case."""

    key: str
    label: str
    usable: bool
    error: str = ""
    status: str = ""  # approval and limits of a case
    description: str = ""
    intent: str = ""
    expected: str = ""  # expected verdict of the direct connection
    start: list[float] | None = None  # rad, as sent by Core
    goal: list[float] | None = None


@dataclass(frozen=True)
class SceneGroup:
    """One entry of the type list."""

    group: str  # SCENES_GROUP, a type ID or ERRORS_GROUP
    label: str
    keys: tuple[str, ...]


def scene_groups(welcome: dict) -> tuple[SceneGroup, ...]:
    """Prepared scenes first, then the Benchmark types in order, then cases whose type is unknown."""
    catalog = welcome["catalog"]
    scenes = [entry for entry in catalog["scenes"] if entry["source"] != "benchmark"]
    groups = [SceneGroup(SCENES_GROUP, _GROUP_TITLES[SCENES_GROUP], tuple(entry["key"] for entry in scenes))]
    typed: set[str] = set()
    for item in catalog.get("benchmark", {}).get("types", []):
        keys = tuple(item["case_keys"])
        typed.update(keys)
        groups.append(SceneGroup(item["type_id"], f"{item['order']:02d} {item['title']} ({len(keys)})", keys))
    loose = tuple(entry["key"] for entry in catalog["scenes"]
                  if entry["source"] == "benchmark" and entry["key"] not in typed)
    if loose:
        groups.append(SceneGroup(ERRORS_GROUP, f"{_GROUP_TITLES[ERRORS_GROUP]} ({len(loose)})", loose))
    return tuple(groups)


def group_of(welcome: dict, key: str | None) -> str | None:
    return next((group.group for group in scene_groups(welcome) if key in group.keys), None)


def scene_options(welcome: dict, group: str | None = None) -> tuple[SceneOption, ...]:
    """Entries of one group in its order, or of every group."""
    by_key = {entry["key"]: entry for entry in welcome["catalog"]["scenes"]}
    keys = [key for item in scene_groups(welcome) if group in (None, item.group) for key in item.keys]
    return tuple(_scene_option(by_key[key]) for key in keys if key in by_key)


def _scene_option(entry: dict) -> SceneOption:
    error, case = entry["error"], entry["benchmark"]
    option = dict(key=entry["key"], label=entry["title"], usable=error is None,
                  error="" if error is None else f"사용할 수 없음 [{error['code']}] {error['message']}")
    if case is not None:
        status = case.get("approval_status")
        marks = [_APPROVALS[status]] if status in ("pending", "approved_kinematic_only") else []
        if error is not None:
            marks.append(f"오류 [{error['code']}]")
        option.update(
            label=" — ".join([entry["title"], *marks]),
            status=_LIMITED if case.get("physics_limited") else _APPROVALS.get(status, status or ""),
            description=case.get("description") or "", intent=case.get("motion_intent") or "",
            expected=(f"{_DIRECT[case['expected_direct']]} ({case['expected_direct']})"
                      if case.get("expected_direct") in _DIRECT else ""),
            start=case.get("start_q"), goal=case.get("reference_goal_q"))
    return SceneOption(**option)


class SceneChoice:
    """What the type and case lists show (contracts/catalog-protocol.md §화면).

    Changing the type empties the case choice. The choice follows the scene that Core holds, except while a selection of
    the user waits for its scene: then it stays on the user's last choice, so a late scene of an earlier choice does
    not move it.
    """

    def __init__(self) -> None:
        self.welcome: dict | None = None
        self.group: str | None = None
        self.key: str | None = None
        self._followed: str | None = None

    def set_welcome(self, welcome: dict) -> None:
        self.welcome, self._followed = welcome, None
        if group_of(welcome, self.key) is None:
            self.group = self.key = None

    @property
    def groups(self) -> tuple[SceneGroup, ...]:
        return () if self.welcome is None else scene_groups(self.welcome)

    @property
    def options(self) -> tuple[SceneOption, ...]:
        return () if self.welcome is None or self.group is None else scene_options(self.welcome, self.group)

    @property
    def option(self) -> SceneOption | None:
        return next((option for option in self.options if option.key == self.key), None)

    def choose_group(self, group: str | None) -> None:
        if group != self.group:
            self.group, self.key = group, None

    def choose(self, key: str | None) -> None:
        self.key = key

    def follow(self, applied: str | None, requested: str | None) -> bool:
        """Show Core's scene, or the user's waiting selection. True if the choice moved."""
        target = requested or applied
        if target == self._followed or self.welcome is None:
            return False
        self._followed = target
        self.group, self.key = group_of(self.welcome, target), target
        return True


_JOINTS = "joints"
_EXECUTION = "execution"
_OBSTACLE_FIELDS = ("position", "orientation_rpy", "size")
_Changes = dict[tuple[str, int], float]  # (field, index) -> value in Core units


@dataclass
class _Sent:
    id: int
    sent_at: float
    name: str
    target: str | None  # None for select_scene; otherwise joints, execution or "obstacle/<name>"
    changes: _Changes
    applied_seq: int | None = None
    key: str | None = None  # the scene of select_scene


def _merge(original: dict, *changes: _Changes) -> dict:
    """Replace only what the user changed, so untouched values stay exactly Core's."""
    merged = {field: list(values) for field, values in original.items()}
    for change in changes:
        for (field, index), value in change.items():
            merged[field][index] = value
    return merged


_UNCONFIRMED = "결과 미확인: 응답을 받기 전에 연결이 끊김. 다시 보내지 않으며, 연결된 뒤의 상태가 결과임"


def closing_notice(state: ConnectionState, snapshot: dict | None) -> str:
    """What closing the app would do to Core now, or nothing."""
    execution = None if snapshot is None else snapshot["execution"]
    if state is not ConnectionState.LIVE or execution is None or execution["status"] != "RUNNING":
        return ""
    return "경로를 실행하고 있습니다. 앱을 닫으면 Core가 실행을 일시정지하고, 다시 연결해 재개하거나 정지할 때까지 기다립니다."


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
        self.result = ""
        self._sent: _Sent | None = None
        self._forget()

    def _forget(self) -> None:
        if self._sent is not None and self._sent.applied_seq is None:
            self.result = _UNCONFIRMED
        elif self.result != _UNCONFIRMED:  # that stays until the next command
            self.result = ""
        self._sent = None
        self._edits: dict[str, _Changes] = {}
        self._selected: str | None = None
        self.requested_scene: str | None = None  # the user's last selection until its scene arrives or is refused
        self._controls: list[tuple[str, dict]] = []  # execution commands, sent in order after the edits
        self._undrawn: list[tuple[int, float]] = []  # (seq, sent at) of applied commands
        self._rejected_at: float | None = None
        self.obstacle_error = ""

    # User input, in display units

    def select_scene(self, key: str) -> None:
        if not self._live() or not self._editable(CASE_BLOCK):
            return
        if key == self.requested_scene:
            return  # the same choice again before its scene arrived asks for nothing new
        self._edits.clear()
        self._controls.clear()
        self.requested_scene = key
        in_flight = self._sent is not None and self._sent.target is None and self._sent.key == key
        self._selected = None if in_flight else key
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

    def start(self, path_id: str, mode: str) -> None:
        self._control("start", dict(path_id=path_id, mode=mode))

    def control(self, name: str) -> None:
        """``pause``, ``resume``, ``stop`` or ``reset``."""
        self._control(name, {})

    def _control(self, name: str, args: dict) -> None:
        if not self._live():
            return
        last = self._controls[-1][0] if self._controls else self._sent and self._sent.name
        if name != last:  # a second click before the answer asks for nothing new
            self._controls.append((name, args))
        self.pump()

    def _editable(self, block: str = EDIT_BLOCK) -> bool:
        if is_active(self._connection.snapshot):
            self.result = f"거절: {block}"
            return False
        return True

    def refuse_input(self, text: str, *, obstacle: bool = False) -> None:
        """Report input that is not a number and so cannot be sent."""
        self.result = f"거절: 입력 오류: 숫자가 아님 ({text!r})"
        if obstacle:
            self.obstacle_error = self.result

    def _edit(self, target: str, changes: _Changes) -> None:
        # Until a selected scene arrives, the screen still shows the old one.
        selecting = self._selected is not None or (self._sent is not None and self._sent.target is None)
        if self._live() and not selecting and self._editable():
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
        if connection.attempt == self._attempt:
            self._use_responses()  # also those that came just before the connection ended
        if not self._live():
            self._forget()
            self._attempt = connection.attempt
            if not self._live():
                return
        sent = self._sent
        if sent is not None and sent.applied_seq is not None and connection.snapshot["seq"] >= sent.applied_seq:
            self._sent = None
        scene = connection.scene
        if (self.requested_scene is not None and self._selected is None and self._sent is None
                and scene is not None and scene["scene_key"] == self.requested_scene):
            self.requested_scene = None  # its scene is on the screen
        while self._sent is None and (self._selected is not None or self._edits or self._controls):
            self._send_next()

    def _use_responses(self) -> None:
        responses = self._connection.responses[:]
        self._connection.responses.clear()
        for response in responses:
            if self._sent is not None and response["id"] == self._sent.id:
                self._answered(response)

    def _answered(self, response: dict) -> None:
        sent = self._sent
        is_obstacle = sent.target not in (None, _JOINTS, _EXECUTION)
        if sent.target is None and sent.key != self.requested_scene:
            # A later selection follows, and its result is the one to show.
            if response["status"] == "applied":
                sent.applied_seq = response["seq"]
            else:
                self._sent = None
            return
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
        if sent.target is None:
            self.requested_scene = None  # the list goes back to Core's scene
        self._rejected_at = sent.sent_at
        self._sent = None

    def _send_next(self) -> None:
        connection = self._connection
        if self._selected is not None:
            target, changes, name, args = None, {}, "select_scene", dict(key=self._selected)
            self._selected = None
        elif not self._edits:
            target, changes = _EXECUTION, {}
            name, args = self._controls.pop(0)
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
        key = args["key"] if name == "select_scene" else None
        self._sent = _Sent(connection.send_command(name, args), sent_at, name, target, changes, key=key)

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
