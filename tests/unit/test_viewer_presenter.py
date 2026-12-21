"""T016·T027: 상태의 화면 값과 갱신 횟수 (specs/003-windows-integration/contracts/viewer.md §표시 규칙)."""

import math

import pytest

from motionlab_viewer.connection import ConnectionState as S
from motionlab_viewer.connection import Reason
from motionlab_viewer.presenter import (
    Commands,
    UpdateMeter,
    closing_notice,
    path_options,
    present,
    present_execution,
    SceneChoice,
    group_of,
    scene_groups,
    scene_options,
)

PAIR = dict(geom1="forearm_link", geom2="table", category="obstacle", distance=-0.0012345)
WELCOME = dict(
    model_id="model", timestep_s=0.002, joint_names=["a_joint", "b_joint", "c_joint", "d_joint", "e_joint", "f_joint"],
    catalog=dict(scenes=[dict(key="scene/a", title="작업대")], paths=[]))
SCENE = dict(scene_key="scene/a", scene_id="a@sha256:1", edited=False)


def snapshot(verdict="VALID", **check):
    return dict(
        seq=3, captured_at="2026-12-15T12:02:03.456789+00:00", model_id="model", scene_id="a@sha256:1",
        sim_time_s=1.23456, positions=[math.pi / 2, -math.pi, 0.0, -1e-9, 0.5, 1.0], velocities=[0.0] * 6,
        tcp=dict(position=[0.123456, -0.5, 0.0], quaternion=[1, 0, 0, 0], rpy=[math.pi, -math.pi / 4, 0.0]),
        check={**dict(verdict=verdict, violations=[], min_distance={**PAIR, "distance": 0.0123456},
                      incomplete_reason=None), **check}, execution=None)


def view(state=S.LIVE, reason=None, data=None, auto_retry=True, scene=SCENE, welcome=WELCOME):
    return present(state, reason, address="127.0.0.1:47581", auto_retry=auto_retry, welcome=welcome, scene=scene,
                   snapshot=data)


def test_values_have_display_units_and_digits():
    v = view(data=snapshot())
    assert v.joints == (("a", "90.00 °"), ("b", "-180.00 °"), ("c", "0.00 °"), ("d", "0.00 °"), ("e", "28.65 °"),
                        ("f", "57.30 °"))
    assert v.tcp_position == ("123.46 mm", "-500.00 mm", "0.00 mm")
    assert v.tcp_rpy == ("180.00 °", "-45.00 °", "0.00 °")
    assert v.sim_time == "1.235 s"
    assert v.min_distance == "12.35 mm (forearm_link ↔ table)"
    assert (v.model_id, v.scene_title, v.scene_id) == ("model", "작업대", "a@sha256:1")
    assert v.timestep == "2.000 ms"


def test_verdicts_are_worded_differently():
    valid = view(data=snapshot())
    invalid = view(data=snapshot("INVALID", violations=[PAIR]))
    incomplete = view(data=snapshot("INCOMPLETE", min_distance=None, incomplete_reason="NON_FINITE_DISTANCE"))
    assert valid.verdict == "충돌 없음" and valid.pairs == ()
    assert invalid.verdict == "충돌" and invalid.pairs == ("forearm_link ↔ table (obstacle) -1.23 mm",)
    assert incomplete.verdict.startswith("검사 미완료") and "NON_FINITE_DISTANCE" in incomplete.verdict
    assert incomplete.min_distance == "—"


def test_only_live_is_current_and_operable():
    live = view(data=snapshot())
    assert live.current and live.controls_enabled and live.stale_text == ""
    for state in set(S) - {S.LIVE}:
        v = view(state, data=snapshot())
        assert not v.current and not v.controls_enabled and "현재 상태 아님" in v.stale_text
        assert v.joints == live.joints  # the last values stay visible
        assert "2026-12-15" in v.last_state


def test_connection_states_and_reasons_are_distinct():
    assert len({view(state).connection for state in S}) == len(S)
    codes = ("TIMEOUT", "CONNECT_FAILED", "CORE_SHUTDOWN", "BUSY", "PROTOCOL_MISMATCH", "MODEL_MISMATCH",
             "SCENE_MISMATCH", "MODEL_LOAD_FAILED", "MALFORMED_MESSAGE")
    texts = [view(S.LOST, Reason(code, "detail")).reason for code in codes]
    assert len(set(texts)) == len(codes) and all(code in text and "detail" in text for code, text in zip(codes, texts))
    v = view(S.REJECTED, Reason("PROTOCOL_MISMATCH", "versions differ", expected=1, actual=2))
    assert "1" in v.reason and "2" in v.reason


def test_retry_state_is_visible():
    assert view(S.LOST).retry == "자동 재시도 중"
    for state in S:
        assert view(state, auto_retry=False).retry == "자동 재시도 멈춤"
    assert "안 함" in view(S.REJECTED).retry  # spec FR-028
    assert view(S.LIVE).retry == "끊기면 자동 재시도"


def test_no_state_yet():
    v = view(S.CONNECTING, scene=None, welcome=None)
    assert v.joints == () and v.verdict == "—" and v.sim_time == "—" and v.last_state == "—"


def test_edited_scene_is_marked():
    assert view(data=snapshot()).edited == ""
    assert view(data=snapshot(), scene={**SCENE, "edited": True}).edited


def painted(meter, seq, status, now):
    execution = None if status is None else dict(status=status, run_id="run")
    meter.painted(dict(seq=seq, execution=execution), now)


def test_meter_counts_new_states_between_running_and_end():
    meter = UpdateMeter()
    painted(meter, 1, None, 0.0)
    assert meter.average_hz is None
    for index in range(11):
        painted(meter, 2 + index, "RUNNING", 10.0 + 0.1 * index)
        painted(meter, 2 + index, "RUNNING", 10.0 + 0.1 * index + 0.05)  # camera redraw
    painted(meter, 13, "COMPLETED", 11.1)
    assert meter.average_hz == pytest.approx(11 / 1.1)
    painted(meter, 14, None, 50.0)
    assert meter.average_hz == pytest.approx(11 / 1.1)


def test_meter_excludes_paused_time():
    meter = UpdateMeter()
    painted(meter, 1, "RUNNING", 0.0)
    painted(meter, 2, "RUNNING", 0.1)
    painted(meter, 3, "PAUSED", 0.2)
    painted(meter, 4, "PAUSED", 5.0)
    painted(meter, 5, "RUNNING", 9.0)
    painted(meter, 6, "RUNNING", 9.1)
    painted(meter, 7, "STOPPED", 9.2)
    assert meter.average_hz == pytest.approx(4 / 0.4)


# T032: user input (contracts/viewer.md §조작 규칙)

BOX = dict(name="table", shape="box", position=[0.5, 0.1, 0.2], orientation=[1, 0, 0, 0],
           orientation_rpy=[0.1, 0.2, 0.3], size=[0.2, 0.3, 0.123456789])
POST = dict(name="post", shape="cylinder", position=[-0.4, 0.3, 0.3], orientation=[1, 0, 0, 0],
            orientation_rpy=[0.0, 0.0, 0.0], size=[0.04, 0.3])
POSITIONS = [0.123456789, -1.0, 1.0, -0.5, 0.25, 0.75]


class FakeConnection:
    """The connection as ``Commands`` sees it, with Core scripted by each test."""

    def __init__(self):
        self.state, self.attempt, self.responses, self.sent = S.LIVE, 1, [], []
        self.scene = self._scene("s1", [BOX, POST])
        self.snapshot = dict(seq=1, positions=list(POSITIONS), execution=None)
        self.command_scene_id = "s1"

    @staticmethod
    def _scene(scene_id, obstacles):
        return dict(scene_key="scene/a", scene_id=scene_id, definition=dict(obstacles=obstacles))

    def send_command(self, name, args):
        self.sent.append((name, args))
        return len(self.sent)

    def reject(self, code="OUT_OF_RANGE", field="positions"):
        self.responses.append(dict(id=len(self.sent), status="rejected", code=code, field=field, message="detail"))

    def apply(self, seq):
        self.responses.append(dict(id=len(self.sent), status="applied", seq=seq))

    def new_state(self, seq, positions=None, scene=None):
        self.snapshot = dict(seq=seq, positions=positions or self.snapshot["positions"], execution=None)
        if scene:
            self.scene, self.command_scene_id = scene, scene["scene_id"]


@pytest.fixture
def core():
    return FakeConnection()


@pytest.fixture
def commands(core):
    commands = Commands(core, clock=lambda: commands_clock[0])
    commands.pump()
    return commands


commands_clock = [0.0]


def test_joint_input_is_sent_in_radians_with_untouched_originals(core, commands):
    commands.set_joint(1, 90.0)
    (name, args), = core.sent
    assert name == "set_joints" and args["scene_id"] == "s1"
    assert args["positions"][1] == pytest.approx(math.pi / 2, abs=1e-15)
    assert args["positions"][:1] + args["positions"][2:] == POSITIONS[:1] + POSITIONS[2:]


@pytest.mark.parametrize(("field", "index", "value", "expected"), [
    ("position", 2, 250.0, dict(position=[0.5, 0.1, 0.25])),
    ("orientation_rpy", 0, 180.0, dict(orientation_rpy=[math.pi, 0.2, 0.3])),
    ("size", 0, 500.0, dict(size=[0.25, 0.3, 0.123456789])),  # full length on screen, half length in Core
])
def test_obstacle_input_is_sent_in_core_units(core, commands, field, index, value, expected):
    commands.edit_obstacle("table", field, index, value)
    (name, args), = core.sent
    original = {key: BOX[key] for key in ("position", "orientation_rpy", "size")}
    assert name == "edit_obstacle" and args == {**original, **expected, "name": "table", "scene_id": "s1"}


def test_cylinder_radius_and_height(core, commands):
    commands.edit_obstacle("post", "size", 0, 50.0)
    assert core.sent[-1][1]["size"] == [0.05, 0.3]
    core.reject()
    commands.pump()
    commands.edit_obstacle("post", "size", 1, 800.0)
    assert core.sent[-1][1]["size"] == [0.04, 0.4]
    assert commands.obstacle_values("post")["size"] == pytest.approx((40.0, 800.0))


def test_only_the_latest_value_waits_and_it_is_always_sent(core, commands):
    for degrees in range(1, 11):
        commands.set_joint(0, float(degrees))
    assert len(core.sent) == 1
    assert commands.joint_values()[0] == pytest.approx(10.0)  # the input shows what the user chose
    core.apply(seq=2)
    commands.pump()
    assert len(core.sent) == 1  # the applied state has not arrived yet
    core.new_state(2, [math.radians(1), *POSITIONS[1:]])
    commands.pump()
    assert len(core.sent) == 2
    assert core.sent[-1][1]["positions"][0] == pytest.approx(math.radians(10), abs=1e-15)
    core.apply(seq=3)
    core.new_state(3, [math.radians(10), *POSITIONS[1:]])
    commands.pump()
    assert len(core.sent) == 2


def test_waiting_values_of_different_targets_are_all_sent_for_the_current_scene(core, commands):
    commands.edit_obstacle("table", "position", 0, 1.0)
    for value in (10.0, 20.0):
        commands.edit_obstacle("table", "position", 0, value)
        commands.edit_obstacle("post", "position", 1, value)
        commands.edit_obstacle("table", "position", 2, value)
        commands.set_joint(0, value)
    moved = {**BOX, "position": [0.001, 0.1, 0.2]}
    for seq in (2, 3, 4):
        core.apply(seq)
        core.new_state(seq, scene=core._scene(f"s{seq}", [moved, POST]))
        commands.pump()
    _, table, post, joints = core.sent
    assert table == ("edit_obstacle", dict(scene_id="s2", name="table", position=[0.02, 0.1, 0.02],
                                           orientation_rpy=BOX["orientation_rpy"], size=BOX["size"]))
    assert post[1]["scene_id"] == "s3" and post[1]["position"] == [-0.4, 0.02, 0.3]
    assert joints[0] == "set_joints" and joints[1]["scene_id"] == "s4"


def test_rejection_restores_core_values_and_keeps_the_reason(core, commands):
    commands.set_joint(2, 999.0)
    assert commands.joint_values()[2] == pytest.approx(999.0)
    core.reject()
    commands.pump()
    assert commands.joint_values() == pytest.approx([math.degrees(value) for value in POSITIONS])
    assert all(part in commands.result for part in ("거절", "입력 오류", "OUT_OF_RANGE", "positions", "detail"))
    assert commands.obstacle_error == ""
    commands.edit_obstacle("table", "size", 0, -1.0)
    core.reject("INVALID_SCENE", "obstacles[0].size")
    commands.pump()
    assert "INVALID_SCENE" in commands.obstacle_error
    commands.edit_obstacle("table", "size", 0, 100.0)
    core.apply(5)
    commands.pump()
    assert commands.obstacle_error == "" and "거절" not in commands.result


def test_rejections_of_different_kinds_are_worded_differently(core, commands):
    texts = set()
    for code in ("OUT_OF_RANGE", "INVALID_SCENE", "MODEL_SCENE_MISMATCH", "INVALID_STATE", "NOT_FOUND"):
        commands.set_joint(0, 1.0)
        core.reject(code)
        commands.pump()
        texts.add(commands.result.split("[")[0])
    assert len(texts) == 5


def test_selecting_a_scene_drops_edits_of_the_old_one(core, commands):
    commands.set_joint(0, 1.0)
    commands.edit_obstacle("table", "position", 0, 1.0)
    commands.select_scene("scene/b")
    commands.set_joint(0, 2.0)  # the old scene is still on the screen
    core.reject()
    commands.pump()
    assert core.sent[-1] == ("select_scene", dict(key="scene/b")) and len(core.sent) == 2
    core.apply(7)
    core.new_state(7, [0.0] * 6, core._scene("b", []))
    commands.pump()
    assert len(core.sent) == 2
    commands.set_joint(0, 3.0)
    assert core.sent[-1][1]["positions"][1:] == [0.0] * 5 and core.sent[-1][1]["scene_id"] == "b"


def test_pose_is_sent_unchanged(core, commands):
    pose = [-2.448097907050987, -1.7869892553456062, 2.107097056844177, -0.6139154655052614, -1.96, 0.23]
    commands.show_pose(pose)
    assert core.sent == [("set_joints", dict(scene_id="s1", positions=pose))]


def test_lost_connection_forgets_every_command(core, commands):
    commands.set_joint(0, 1.0)
    commands.set_joint(0, 2.0)
    core.state = S.LOST
    commands.pump()
    commands.set_joint(0, 3.0)  # refused while not live
    core.state, core.attempt = S.LIVE, 2
    commands.pump()
    assert len(core.sent) == 1
    assert commands.joint_values() == pytest.approx([math.degrees(value) for value in POSITIONS])


def test_reconnecting_between_two_updates_also_forgets_commands(core, commands):
    commands.set_joint(0, 1.0)
    commands.set_joint(0, 2.0)
    core.attempt = 2
    commands.pump()
    assert len(core.sent) == 1


def test_reflection_time_ends_when_the_result_is_drawn(core, commands):
    commands_clock[0] = 10.0
    commands.set_joint(0, 1.0)
    core.apply(5)
    core.new_state(5)
    commands.pump()
    commands_clock[0] = 10.1
    commands.painted(4)
    assert commands.last_reflect_s is None
    commands_clock[0] = 10.2
    commands.painted(6)  # a later state also contains the result
    assert commands.last_reflect_s == pytest.approx(0.2)
    commands.set_joint(0, 1.0)
    core.reject()
    commands.pump()
    assert commands.rejection_waiting
    commands_clock[0] = 10.5
    commands.rejection_shown()
    assert commands.last_reflect_s == pytest.approx(0.3) and not commands.rejection_waiting


# 005 T015: Benchmark 유형·사례 선택 (specs/005-benchmark-case-generation/contracts/catalog-protocol.md §화면)

def _case(key, title, status="approved", error=None, limited=False, expected="BLOCKED"):
    type_id, case_id = key.split("/")[1:]
    return dict(key=key, title=title, source="benchmark", error=error, path_ids=[f"{type_id}_{case_id}_ref"],
                benchmark=dict(type_id=type_id, case_id=case_id, display_name=title, description=f"{title} 설명",
                               motion_intent=f"{title} 의도", approval_status=status, representative=True,
                               expected_direct=expected, physics_limited=limited, start_q=[0.0] * 6,
                               reference_goal_q=[0.5] * 6))


CATALOG = dict(
    scenes=[
        dict(key="scene/a", title="a", source="scenes", error=None, benchmark=None),
        _case("case/open-space/short", "짧은 이동", expected="VALID"),
        _case("case/single-obstacle/box", "상자 우회"),
        _case("case/single-obstacle/limited", "제한 사례", status="approved_kinematic_only", limited=True),
        _case("case/single-obstacle/new", "새 후보", status="pending"),
        _case("case/single-obstacle/broken", "깨진 사례", error=dict(code="MODEL_SCENE_MISMATCH", message="sha256")),
        dict(key="file/catalog.yaml", title="file/catalog.yaml", source="benchmark", benchmark=dict(
            type_id=None, case_id=None, display_name=None, description=None, motion_intent=None, approval_status=None,
            representative=None, expected_direct=None, physics_limited=False, start_q=None, reference_goal_q=None),
             error=dict(code="INVALID_CONFIG", message="format")),
    ],
    paths=[],
    benchmark=dict(show_review=True, types=[
        dict(order=1, type_id="open-space", title="Open Space", case_keys=["case/open-space/short"]),
        dict(order=2, type_id="single-obstacle", title="Single Obstacle", case_keys=[
            "case/single-obstacle/box", "case/single-obstacle/limited", "case/single-obstacle/broken",
            "case/single-obstacle/new"]),
        dict(order=3, type_id="barrier", title="Barrier", case_keys=[]),
    ]),
)
CASE_WELCOME = dict(catalog=CATALOG)


def test_type_list_has_prepared_scenes_types_and_list_errors():
    groups = scene_groups(CASE_WELCOME)
    assert [g.group for g in groups] == ["scenes", "open-space", "single-obstacle", "barrier", "errors"]
    assert [g.label for g in groups][1:4] == ["01 Open Space (1)", "02 Single Obstacle (4)", "03 Barrier (0)"]
    assert groups[0].keys == ("scene/a",) and groups[-1].keys == ("file/catalog.yaml",)
    assert group_of(CASE_WELCOME, "case/single-obstacle/new") == "single-obstacle"
    assert group_of(CASE_WELCOME, "scene/a") == "scenes" and group_of(CASE_WELCOME, "nothing") is None


def test_case_list_marks_review_limited_and_error_cases():
    box, limited, broken, new = scene_options(CASE_WELCOME, "single-obstacle")  # case_keys order
    assert box.label == "상자 우회" and box.usable and box.status == "승인됨"
    assert "승인 대기" in new.label and new.status == "승인 대기" and new.usable
    assert "기구학 전용" in limited.label and "예외 승인" in limited.status
    assert not broken.usable and "MODEL_SCENE_MISMATCH" in broken.label and "sha256" in broken.error
    assert box.description == "상자 우회 설명" and box.intent == "상자 우회 의도"
    assert "BLOCKED" in box.expected and "충돌함" in box.expected
    short, = scene_options(CASE_WELCOME, "open-space")
    assert "VALID" in short.expected and "충돌 없음" in short.expected
    assert (box.start, box.goal) == ([0.0] * 6, [0.5] * 6)
    plain, = scene_options(CASE_WELCOME, "scenes")
    assert (plain.label, plain.status, plain.description, plain.start) == ("a", "", "", None)
    assert scene_options(CASE_WELCOME, "barrier") == ()
    file_error, = scene_options(CASE_WELCOME, "errors")
    assert not file_error.usable and "INVALID_CONFIG" in file_error.error


def test_scene_options_of_a_plain_scene_and_an_error():
    broken = dict(key="scene/x", title="x", source="scenes", benchmark=None,
                  error=dict(code="INVALID_SCENE", message="bad size"))
    welcome = dict(catalog=dict(scenes=[CATALOG["scenes"][0], broken], paths=[]))
    plain, error = scene_options(welcome)
    assert plain.usable and not error.usable
    assert "INVALID_SCENE" in error.error and "bad size" in error.error


def test_changing_the_type_empties_the_case_choice():
    choice = SceneChoice()
    choice.set_welcome(CASE_WELCOME)
    assert choice.follow("scene/a", None)
    assert (choice.group, choice.key) == ("scenes", "scene/a")
    choice.choose_group("single-obstacle")
    assert choice.key is None and choice.option is None
    assert [o.key for o in choice.options][:1] == ["case/single-obstacle/box"]
    choice.choose("case/single-obstacle/box")
    assert choice.option.description == "상자 우회 설명"
    choice.choose_group("single-obstacle")  # the same type keeps the choice
    assert choice.key == "case/single-obstacle/box"
    choice.choose_group("open-space")
    assert choice.key is None and [o.key for o in choice.options] == ["case/open-space/short"]
    assert not choice.follow("scene/a", None)  # Core's scene did not change: the user keeps browsing


def test_choice_stays_on_the_latest_selection_while_an_earlier_scene_arrives():
    choice = SceneChoice()
    choice.set_welcome(CASE_WELCOME)
    choice.follow("scene/a", None)
    choice.follow("scene/a", "case/single-obstacle/new")  # the user chose B (waiting)
    assert choice.key == "case/single-obstacle/new"
    assert not choice.follow("case/open-space/short", "case/single-obstacle/new")  # late scene of A
    assert (choice.group, choice.key) == ("single-obstacle", "case/single-obstacle/new")
    assert not choice.follow("case/single-obstacle/new", None)  # B arrived
    assert choice.follow("scene/a", None)  # Core changed the scene: follow it


def _scene_of(key, scene_id):
    return dict(scene_key=key, scene_id=scene_id, definition=dict(obstacles=[]))


def test_quick_case_selections_end_on_the_last_one(core, commands):
    commands.select_scene("case/a")
    commands.select_scene("case/b")
    assert core.sent == [("select_scene", dict(key="case/a"))] and commands.requested_scene == "case/b"
    core.apply(2)
    core.new_state(2, scene=_scene_of("case/a", "a1"))  # A arrives late
    commands.pump()
    assert commands.result != "적용됨"  # A's answer is not the user's choice
    assert core.sent[-1] == ("select_scene", dict(key="case/b")) and commands.requested_scene == "case/b"
    core.apply(3)
    core.new_state(3, scene=_scene_of("case/b", "b1"))
    commands.pump()
    assert commands.result == "적용됨" and commands.requested_scene is None and len(core.sent) == 2


def test_late_rejection_of_an_earlier_case_is_not_shown(core, commands):
    commands.select_scene("case/a")
    commands.select_scene("case/b")
    core.reject("NOT_FOUND", "key")
    commands.pump()
    assert "거절" not in commands.result and core.sent[-1] == ("select_scene", dict(key="case/b"))
    core.reject("MODEL_SCENE_MISMATCH", "key")
    commands.pump()
    assert "MODEL_SCENE_MISMATCH" in commands.result and commands.requested_scene is None


def test_the_same_case_twice_sends_one_command(core, commands):
    for _ in range(3):
        commands.select_scene("case/a")
    assert core.sent == [("select_scene", dict(key="case/a"))]
    commands.select_scene("case/b")
    commands.select_scene("case/a")  # back to the one in flight: nothing more to send
    core.apply(2)
    core.new_state(2, scene=_scene_of("case/a", "a1"))
    commands.pump()
    assert core.sent == [("select_scene", dict(key="case/a"))] and commands.requested_scene is None
    assert commands.result == "적용됨"
    commands.select_scene("case/a")  # once it is on the screen, choosing it again applies it again
    assert len(core.sent) == 2


def test_changing_the_case_is_locked_while_running(core, commands):
    core.snapshot["execution"] = execution("RUNNING")
    commands.select_scene("case/a")
    assert core.sent == [] and "사례를 바꿀 수 있음" in commands.result and commands.requested_scene is None


# T040: execution (contracts/viewer.md §화면 영역 실행·추종·결과, data-model.md §ExecutionResult)

NAMES = WELCOME["joint_names"]


def execution(status="RUNNING", mode="PHYSICS", **changes):
    info = dict(run_id="r1", path_id="p1", mode=mode, status=status, stop_reason=None, pause_cause=None, tick=50,
                total_ticks=200, path_time_s=0.1, duration_s=0.4)
    if mode == "PHYSICS":
        info.update(ref_positions=[math.pi / 2, 0, 0, 0, 0, 0], joint_error=[math.radians(-1.5), 0, 0, 0, 0, 0],
                    ref_tcp_position=[0.1, 0.2, 0.3], tcp_position_error_m=0.0015)
    return {**info, **changes}


def run_result(outcome, mode="KINEMATIC", status="COMPLETED", **changes):
    result = dict(run_id="r1", path_id="p1", scene_id="a@sha256:1", mode=mode, status=status, stop_reason=None,
                  stop_message=None, error_code=None, record_dir="/runs/r1", record_error=None, outcome=outcome)
    if mode == "KINEMATIC":
        result.update(verdict="VALID", sample_count=41, invalid_count=0, first_invalid=None)
    else:
        result.update(acceptance="PASS", acceptance_reasons=[], final_error_max_rad=math.radians(0.5),
                      final_reach_tolerance_rad=math.radians(1.0), forbidden_contact=None,
                      max_joint_error_rad=math.radians(2.0))
    return {**result, **changes}


def shown(info=None, result=None, positions=None):
    state = None if info is None and positions is None else dict(positions=positions or POSITIONS, execution=info)
    return present_execution(state, result, NAMES)


OUTCOMES = {
    "VALID": run_result("VALID"),
    "INVALID": run_result("INVALID", verdict="INVALID", invalid_count=3, first_invalid=dict(
        index=12, segment=1, s=0.5, path_time_s=1.25, violations=[PAIR])),
    "INCOMPLETE": run_result("INCOMPLETE", verdict="INCOMPLETE"),
    "PASS": run_result("PASS", "PHYSICS"),
    "FAIL": run_result("FAIL", "PHYSICS", acceptance="FAIL", acceptance_reasons=["FINAL_REACH_EXCEEDED"]),
    "NOT_EVALUATED": run_result("NOT_EVALUATED", "PHYSICS", acceptance="NOT_EVALUATED"),
    "STOPPED": run_result("STOPPED", "PHYSICS", "STOPPED", stop_reason="FORBIDDEN_CONTACT", acceptance="FAIL",
                          forbidden_contact=dict(geom1="wrist", geom2="box", sim_time_s=2.5)),
    "RECORD_FAILED": run_result("RECORD_FAILED", record_error=dict(code="RECORD_WRITE_FAILED", message="disk full")),
}


def test_every_outcome_is_worded_differently_and_only_two_are_successes():
    views = {name: shown(execution("COMPLETED"), result) for name, result in OUTCOMES.items()}
    assert len({view.outcome for view in views.values()}) == len(OUTCOMES)
    assert {name for name, view in views.items() if view.succeeded} == {"VALID", "PASS"}
    for name, view in views.items():
        assert name in view.outcome and view.record_dir == "/runs/r1"
        assert ("성공" in view.outcome) == view.succeeded


def test_result_shows_its_evidence():
    details = {name: shown(execution("COMPLETED"), result).details for name, result in OUTCOMES.items()}
    assert all(part in details["INVALID"] for part in ("41", "3", "1.250 s", "forearm_link ↔ table"))
    assert "FINAL_REACH_EXCEEDED" in details["FAIL"]
    assert "0.50 °" in details["PASS"] and "1.00 °" in details["PASS"] and "2.00 °" in details["PASS"]
    assert all(part in details["STOPPED"] for part in ("FORBIDDEN_CONTACT", "wrist ↔ box", "2.500 s", "FAIL"))
    assert "RECORD_WRITE_FAILED" in details["RECORD_FAILED"] and "disk full" in details["RECORD_FAILED"]


def test_result_of_another_run_is_not_shown():
    assert shown(execution("RUNNING", run_id="r2"), OUTCOMES["PASS"]).outcome == "—"
    assert shown(None, OUTCOMES["PASS"]).outcome == "—"
    assert shown(execution("COMPLETED"), None).outcome == "—"


def test_tracking_separates_reference_actual_and_error():
    view = shown(execution(), positions=[math.radians(88.5), 0, 0, 0, 0, 0])
    assert view.tracking[0] == ("a", "90.00 °", "88.50 °", "-1.50 °")
    assert len(view.tracking) == 6 and view.tcp_error == "1.50 mm"
    assert view.physics_step == "50 / 200"
    waiting = shown(execution(ref_positions=None, joint_error=None, ref_tcp_position=None, tcp_position_error_m=None))
    for nothing in (waiting, shown(execution(mode="KINEMATIC")), shown()):
        assert nothing.tracking == () and nothing.tcp_error == "—"
    assert shown(execution(mode="KINEMATIC")).physics_step == "—"


def test_execution_state_and_available_controls():
    running, paused = shown(execution()), shown(execution("PAUSED", pause_cause="USER"))
    lost = shown(execution("PAUSED", pause_cause="CONNECTION_LOST"))
    ended = shown(execution("STOPPED", stop_reason="USER_STOP"))
    assert len({view.status for view in (running, paused, ended, shown(execution("COMPLETED")))}) == 4
    assert "USER_STOP" in ended.status
    assert "0.100 s / 0.400 s" in running.progress
    assert paused.pause_cause != lost.pause_cause and running.pause_cause == "—"
    assert [(view.active, view.can_pause, view.can_resume, view.can_stop) for view in (running, paused, ended, shown())] == [
        (True, True, False, True), (True, False, True, True), (False,) * 4, (False,) * 4]
    assert running.edit_block == paused.edit_block and "끝내야" in running.edit_block and ended.edit_block == ""


def test_mode_and_status_are_marked_when_not_current():
    def summary(state, info):
        return view(state, data={**snapshot(), "execution": info}).execution

    infos = (None, execution(), execution("PAUSED"), execution(mode="KINEMATIC"),
             execution("STOPPED", stop_reason="USER_STOP"))
    live = [summary(S.LIVE, info) for info in infos]
    assert live == ["실행 없음", "물리 기반 실행 — 실행 중", "물리 기반 실행 — 일시정지", "기구학적 재생 — 실행 중",
                    "물리 기반 실행 — 중단됨 (USER_STOP)"]
    for state in set(S) - {S.LIVE}:
        assert [summary(state, info) for info in infos] == [f"{text} (현재 상태 아님)" for text in live]
        assert view(state).execution == "—"  # no state was ever received


PATHS = [
    dict(path_id="p1", scene_id="a@sha256:1", purpose="normal", kind="benchmark_direct", approved=True,
         source_case="C1", waypoint_count=2, error=None),
    dict(path_id="p2", scene_id="a@sha256:1", purpose="expected_collision", kind="benchmark_direct", approved=False,
         source_case="C2", waypoint_count=2, error=None),
    dict(path_id="bad", scene_id="a@sha256:1", purpose="test", kind="test_fixture", approved=False, source_case=None,
         waypoint_count=2, error=dict(code="INVALID_PATH", message="twice")),
    dict(path_id="other", scene_id="b@sha256:2", purpose="normal", kind="benchmark_direct", approved=True,
         source_case="C3", waypoint_count=2, error=None),
]


def test_paths_of_the_current_scene_are_offered():
    options, block = path_options(dict(catalog=dict(scenes=[], paths=PATHS)), SCENE)
    assert [(option.path_id, option.usable) for option in options] == [("p1", True), ("p2", True), ("bad", False)]
    assert block == ""
    assert "정상" in options[0].purpose and "기대 충돌" in options[1].purpose
    assert options[0].approved != options[1].approved and "INVALID_PATH" in options[2].error


def test_case_offers_only_its_own_paths():
    shared = "s@sha256:1"
    paths = [
        dict(path_id=f"open-space_{case}_{role}", scene_id=shared, purpose=purpose, kind="benchmark_generated",
             approved=True, source_case=f"open-space/{case}", waypoint_count=2, error=None)
        for case in ("a", "b") for role, purpose in (("ref", "normal"), ("direct", "normal"))
    ] + [dict(path_id="plain", scene_id=shared, purpose="test", kind="test_fixture", approved=False,
              source_case=None, waypoint_count=2, error=None)]
    scenes = [dict(key="case/open-space/a", title="A", source="benchmark", error=None, benchmark={},
                   path_ids=["open-space_a_ref", "open-space_a_direct"]),
              dict(key="scene/s", title="s", source="scenes", error=None, benchmark=None)]
    welcome = dict(catalog=dict(scenes=scenes, paths=paths))
    options, notice = path_options(welcome, dict(scene_key="case/open-space/a", scene_id=shared, edited=False))
    assert [o.path_id for o in options] == ["open-space_a_ref", "open-space_a_direct"] and notice == ""
    assert options[0].purpose.startswith("참조 경로") and options[1].purpose.startswith("직접 연결")
    plain, _ = path_options(welcome, dict(scene_key="scene/s", scene_id=shared, edited=False))
    assert [o.path_id for o in plain] == ["plain"]  # case paths belong to their case only
    edited, block = path_options(welcome, dict(scene_key="case/open-space/a", scene_id="x@sha256:2", edited=True))
    assert edited == () and "다시 적용" in block


def test_unreadable_paths_are_reported_in_every_scene():
    """Their scene is unknown, so the missing path may be the one that the user looks for."""
    unreadable = dict(path_id="file/x.yaml", scene_id=None, purpose=None, kind=None, approved=False, source_case=None,
                      waypoint_count=None, error=dict(code="INVALID_PATH", message="times: wrong length"))
    welcome = dict(catalog=dict(scenes=[], paths=[*PATHS, unreadable]))
    options, notice = path_options(welcome, SCENE)
    assert [option.path_id for option in options] == ["p1", "p2", "bad"]
    none, block = path_options(welcome, {**SCENE, "scene_id": "c@sha256:3"})
    assert none == () and "경로가 없음" in block and "경로가 없음" not in notice
    for text in (notice, block):
        assert all(part in text for part in ("file/x.yaml", "INVALID_PATH", "times: wrong length"))


def test_start_is_blocked_without_a_path():
    welcome = dict(catalog=dict(scenes=[], paths=PATHS))
    options, block = path_options(welcome, {**SCENE, "scene_id": "c@sha256:3"})
    assert options == () and "경로가 없음" in block and "다시 적용" not in block
    options, edited = path_options(welcome, {**SCENE, "scene_id": "c@sha256:3", "edited": True})
    assert options == () and "원래 장면을 다시 적용" in edited


def test_controls_are_sent_in_order_after_waiting_edits(core, commands):
    commands.set_joint(0, 1.0)
    commands.set_joint(0, 2.0)
    commands.start("p1", "PHYSICS")
    assert len(core.sent) == 1
    for seq in (2, 3):
        core.apply(seq)
        core.new_state(seq)
        commands.pump()
    assert [name for name, _ in core.sent] == ["set_joints", "set_joints", "start"]
    assert core.sent[-1][1] == dict(path_id="p1", mode="PHYSICS")
    commands.control("pause")
    commands.control("pause")  # clicked twice before the first answer
    commands.control("stop")
    for seq in (4, 5, 6):
        core.apply(seq)
        core.new_state(seq)
        commands.pump()
    assert [name for name, _ in core.sent[3:]] == ["pause", "stop"]
    assert core.sent[-1][1] == {}


def test_editing_is_blocked_while_a_run_is_active(core, commands):
    for status in ("READY", "RUNNING", "PAUSED"):
        core.snapshot["execution"] = execution(status)
        commands.set_joint(0, 1.0)
        commands.show_pose(POSITIONS)
        commands.edit_obstacle("table", "position", 0, 1.0)
        commands.select_scene("scene/b")
        assert core.sent == [] and "끝내야" in commands.result
    core.snapshot["execution"] = execution("STOPPED")
    commands.set_joint(0, 1.0)
    assert len(core.sent) == 1


def test_rejected_start_is_reported(core, commands):
    commands.start("p1", "PHYSICS")
    core.reject("RECORD_WRITE_FAILED", None)
    commands.pump()
    assert "RECORD_WRITE_FAILED" in commands.result and commands.obstacle_error == ""
    commands.control("pause")
    assert core.sent[-1] == ("pause", {})


# T051: lost commands and closing (contracts/protocol.md §단절, contracts/viewer.md §조작 규칙)

def lose(core, commands):
    core.state = S.LOST
    commands.pump()


def reconnect(core, commands):
    core.state, core.attempt, core.responses = S.LIVE, core.attempt + 1, []
    commands.pump()


@pytest.mark.parametrize("send", [
    lambda commands: commands.set_joint(0, 1.0), lambda commands: commands.start("p", "PHYSICS"),
    lambda commands: commands.select_scene("scene/a"),
], ids=["edit", "start", "scene"])
def test_unanswered_command_is_reported_until_the_next_one(core, commands, send):
    send(commands)
    lose(core, commands)
    assert "결과 미확인" in commands.result
    reconnect(core, commands)
    commands.pump()
    assert "결과 미확인" in commands.result and len(core.sent) == 1  # reported, never sent again
    commands.set_joint(1, 5.0)
    core.apply(9)
    commands.pump()
    assert commands.result == "적용됨"


def test_unanswered_command_is_reported_after_reconnecting_between_two_updates(core, commands):
    commands.set_joint(0, 1.0)
    reconnect(core, commands)
    assert "결과 미확인" in commands.result and len(core.sent) == 1


@pytest.mark.parametrize("answered_late", [False, True])
def test_answered_command_is_not_reported_as_unconfirmed(core, commands, answered_late):
    commands.set_joint(0, 1.0)
    core.apply(2)
    if not answered_late:
        commands.pump()
    lose(core, commands)  # the answer may arrive together with the end of the connection
    assert "결과 미확인" not in commands.result


def test_nothing_is_unconfirmed_without_a_command(core, commands):
    lose(core, commands)
    assert commands.result == ""


@pytest.mark.parametrize(("state", "status", "asks"), [
    (S.LIVE, "RUNNING", True), (S.LIVE, "PAUSED", False), (S.LIVE, "COMPLETED", False), (S.LIVE, None, False),
    (S.LOST, "RUNNING", False),
])
def test_closing_is_announced_only_while_it_pauses_a_run(state, status, asks):
    snapshot = dict(execution=None if status is None else execution(status))
    assert ("일시정지" in closing_notice(state, snapshot)) is asks
    assert closing_notice(state, None) == ""
