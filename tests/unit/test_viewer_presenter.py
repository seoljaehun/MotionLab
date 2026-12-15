"""T016·T027: 상태의 화면 값과 갱신 횟수 (specs/003-windows-integration/contracts/viewer.md §표시 규칙)."""

import math

import pytest

from motionlab_viewer.connection import ConnectionState as S
from motionlab_viewer.connection import Reason
from motionlab_viewer.presenter import UpdateMeter, present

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
