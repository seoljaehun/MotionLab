"""T022: 오프라인 탐색 시도·분류·예산 (005 research R2, R5, spec FR-008–FR-010).

- 탐색 시도 하나 = 새 프로세스 하나. 부모가 ``시간 한계 + 여유``로 감시하고 넘으면 ``TIMEOUT``이다.
- 결과 분류: ``EXACT``·``APPROXIMATE``·``NO_SOLUTION``·``TIMEOUT``·``ERROR``. 정확해라도 끝점이 입력과 비트 단위로 다르면 채택하지 않는다.
- 비정상 종료(0 아닌 코드·신호·출력 없음·깨진 출력)는 ``ERROR``이고 다음 시도로 넘어간다.
- 예산은 planner ``solve`` 시간 한계의 합(30 × 3 + 120 × 2 = 330 s, spec FR-009)이다.
- 상태·edge 판정은 Core 공개 검사(``CollisionChecker.check_state``·``check_interval``)를 부른다.

가짜 시도 프로그램은 실제 planner 대신 정해진 출력을 내는 작은 Python 스크립트다(분류 규칙 시험용).
"""

from __future__ import annotations

import json
import sys
import textwrap
import time

import numpy as np
import pytest

from motionlab_casegen.attempt import DEFAULT_SCHEDULE, AttemptSpec, budget_s, run_attempt, run_search
from motionlab_casegen.context import CaseContext
from motionlab_casegen.planning import StateGate
from motionlab_core.collision import CollisionChecker
from tests._casegen_fixture import HOME, PAN, SCENES

START = HOME
GOAL = HOME + 1.2 * PAN


def _request(scene="blocking-box.yaml"):
    return {
        "scene": str(SCENES / scene),
        "start_q": [float(x) for x in START],
        "goal_q": [float(x) for x in GOAL],
        "min_clearance_m": 0.02,
        "range_rad": 0.5,
    }


def _fake(tmp_path, name, body):
    """stdin으로 요청(JSON)을 받는 가짜 시도 프로그램."""
    script = tmp_path / f"{name}.py"
    script.write_text("import json, os, signal, sys, time\nreq = json.load(sys.stdin)\n" + textwrap.dedent(body),
                      encoding="utf-8")
    return [sys.executable, str(script)]


EXACT_BODY = """
print(json.dumps({"planner_status": "Exact solution", "exact": True, "approximate": False,
                  "waypoints": [req["start_q"], [0.0, -1.0, 1.0, -1.0, -1.0, 0.0], req["goal_q"]],
                  "callbacks": {"state": 1, "motion": 1}}))
"""


def test_default_schedule_and_budget():
    assert [(s.method, s.seed, s.time_limit_s) for s in DEFAULT_SCHEDULE] == [
        ("rrt_connect", 101, 30.0), ("rrt_connect", 202, 30.0), ("rrt_connect", 303, 30.0),
        ("prm", 404, 120.0), ("prm", 505, 120.0),
    ]
    assert budget_s(DEFAULT_SCHEDULE) == 330.0
    assert budget_s([AttemptSpec("rrt_connect", 1, 2.5), AttemptSpec("prm", 2, 4.0)]) == 6.5


def test_real_rrt_connect_finds_exact_solution_around_box(tmp_path):
    spec = AttemptSpec("rrt_connect", 101, 30.0)
    result = run_attempt(1, spec, _request(), tmp_path / "attempt")
    assert result.result == "EXACT", result.reason
    assert result.accepted
    wps = np.array(result.waypoints)
    assert np.array_equal(wps[0], START) and np.array_equal(wps[-1], GOAL)  # 비트 단위
    assert result.exit_code == 0
    assert result.callbacks["state"] > 0 and result.callbacks["motion"] > 0
    assert (tmp_path / "attempt" / "stderr.txt").exists()
    assert (tmp_path / "attempt" / "request.json").exists()
    request = json.loads((tmp_path / "attempt" / "request.json").read_text(encoding="utf-8"))
    assert (request["method"], request["seed"], request["time_limit_s"]) == ("rrt_connect", 101, 30.0)


def test_same_seed_gives_same_path(tmp_path):
    spec = AttemptSpec("rrt_connect", 202, 30.0)
    a = run_attempt(1, spec, _request(), tmp_path / "a")
    b = run_attempt(1, spec, _request(), tmp_path / "b")
    assert a.result == b.result == "EXACT"
    assert np.array_equal(np.array(a.waypoints), np.array(b.waypoints))


def test_approximate_solution_is_rejected(tmp_path):
    cmd = _fake(tmp_path, "approx", """
    print(json.dumps({"planner_status": "Approximate solution", "exact": False, "approximate": True,
                      "waypoints": [req["start_q"], req["start_q"]], "callbacks": {"state": 1, "motion": 1}}))
    """)
    result = run_attempt(1, AttemptSpec("rrt_connect", 101, 5.0), _request(), tmp_path / "a", command=cmd)
    assert result.result == "APPROXIMATE"
    assert not result.accepted


def test_exact_solution_with_moved_endpoint_is_rejected(tmp_path):
    cmd = _fake(tmp_path, "moved", """
    goal = list(req["goal_q"]); goal[0] = goal[0] + 1e-12
    print(json.dumps({"planner_status": "Exact solution", "exact": True, "approximate": False,
                      "waypoints": [req["start_q"], goal], "callbacks": {"state": 1, "motion": 1}}))
    """)
    result = run_attempt(1, AttemptSpec("rrt_connect", 101, 5.0), _request(), tmp_path / "a", command=cmd)
    assert result.result == "EXACT"
    assert not result.accepted
    assert "endpoint" in result.reason


def test_no_solution_and_planner_timeout(tmp_path):
    cmd = _fake(tmp_path, "none", """
    print(json.dumps({"planner_status": "Timeout", "exact": False, "approximate": False, "waypoints": None,
                      "callbacks": {"state": 5, "motion": 5}}))
    """)
    result = run_attempt(1, AttemptSpec("prm", 404, 5.0), _request(), tmp_path / "a", command=cmd)
    assert result.result == "TIMEOUT" and not result.accepted
    cmd = _fake(tmp_path, "infeasible", """
    print(json.dumps({"planner_status": "Infeasible", "exact": False, "approximate": False, "waypoints": None,
                      "callbacks": {"state": 5, "motion": 5}}))
    """)
    result = run_attempt(1, AttemptSpec("prm", 404, 5.0), _request(), tmp_path / "b", command=cmd)
    assert result.result == "NO_SOLUTION" and not result.accepted


def test_watchdog_kills_overrunning_attempt(tmp_path):
    cmd = _fake(tmp_path, "sleep", "time.sleep(60)\n")
    t0 = time.perf_counter()
    result = run_attempt(1, AttemptSpec("rrt_connect", 101, 0.5), _request(), tmp_path / "a", command=cmd, grace_s=0.5)
    assert time.perf_counter() - t0 < 10.0
    assert result.result == "TIMEOUT"
    assert "watchdog" in result.reason
    assert not result.accepted


@pytest.mark.parametrize(
    ("name", "body", "expect"),
    [
        ("exit3", "sys.stderr.write('boom'); sys.exit(3)\n", "exit code 3"),
        ("killed", "os.kill(os.getpid(), signal.SIGKILL)\n", "signal"),
        ("silent", "pass\n", "no output"),
        ("garbage", "print('not json {')\n", "unreadable output"),
    ],
)
def test_abnormal_exit_is_error(tmp_path, name, body, expect):
    cmd = _fake(tmp_path, name, body)
    result = run_attempt(1, AttemptSpec("rrt_connect", 101, 5.0), _request(), tmp_path / "a", command=cmd)
    assert result.result == "ERROR"
    assert expect in result.reason
    assert not result.accepted
    if name == "exit3":
        assert result.exit_code == 3
        assert "boom" in (tmp_path / "a" / "stderr.txt").read_text(encoding="utf-8")
    if name == "killed":
        assert result.signal == "SIGKILL"


def test_search_moves_on_after_error_and_records_schedule(tmp_path):
    crash = _fake(tmp_path, "crash", "sys.exit(1)\n")
    good = _fake(tmp_path, "good", EXACT_BODY)
    schedule = [AttemptSpec("rrt_connect", 101, 3.0), AttemptSpec("rrt_connect", 202, 3.0),
                AttemptSpec("prm", 404, 4.0)]
    commands = iter([crash, good])
    result = run_search(_request(), tmp_path / "search", schedule=schedule, verify=lambda wps: (True, "ok"),
                        command=lambda spec: next(commands))
    assert result.status == "FOUND"
    assert [a.result for a in result.attempts] == ["ERROR", "EXACT"]
    assert result.adopted == 2
    assert [(a.method, a.seed, a.time_limit_s) for a in result.attempts] == [("rrt_connect", 101, 3.0),
                                                                             ("rrt_connect", 202, 3.0)]
    assert result.budget_s == 10.0
    assert result.waypoints[1] == [0.0, -1.0, 1.0, -1.0, -1.0, 0.0]


def test_search_rejects_unverified_solution_and_exhausts_budget(tmp_path):
    good = _fake(tmp_path, "good", EXACT_BODY)
    schedule = [AttemptSpec("rrt_connect", 101, 3.0), AttemptSpec("prm", 404, 4.0)]
    result = run_search(_request(), tmp_path / "search", schedule=schedule,
                        verify=lambda wps: (False, "dense violation"), command=lambda spec: good)
    assert result.status == "UNRESOLVED"
    assert result.adopted is None
    assert [a.verification for a in result.attempts] == ["dense violation", "dense violation"]


def test_state_and_edge_gates_call_core_public_checks(monkeypatch):
    calls = {"state": 0, "interval": 0}
    state, interval = CollisionChecker.check_state, CollisionChecker.check_interval

    def spy_state(self, q):
        calls["state"] += 1
        return state(self, q)

    def spy_interval(self, a, b):
        calls["interval"] += 1
        return interval(self, a, b)

    with CaseContext.from_file(SCENES / "blocking-box.yaml") as ctx:
        gate = StateGate(ctx, min_clearance_m=0.02)
        monkeypatch.setattr(CollisionChecker, "check_state", spy_state)
        monkeypatch.setattr(CollisionChecker, "check_interval", spy_interval)
        assert gate.state_valid(HOME)
        assert not gate.state_valid(HOME + 0.6 * PAN)  # TCP가 상자 중심
        assert calls["state"] >= 2
        assert not gate.motion_valid(HOME, HOME + 1.2 * PAN)  # 상자를 지나는 edge
        assert gate.motion_valid(HOME, HOME - 0.3 * PAN)
        assert calls["interval"] == 2


def test_state_gate_requires_clearance():
    with CaseContext.from_file(SCENES / "empty.yaml") as ctx:
        criterion = ctx.clearance(HOME).criterion.distance
        assert StateGate(ctx, min_clearance_m=criterion).state_valid(HOME)  # 경계값 포함
        assert not StateGate(ctx, min_clearance_m=np.nextafter(criterion, 1.0)).state_valid(HOME)
