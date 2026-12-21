"""OMPL 탐색 시도 하나 (research R2, R5, spec FR-008). 이 패키지에서 ``ompl``을 import하는 유일한 모듈이다.

새 프로세스로 실행한다::

    python -m motionlab_casegen.planning < request.json > result.json

요청(JSON): ``scene``(장면 파일), ``start_q``, ``goal_q``, ``min_clearance_m``, ``range_rad``, ``method``(``rrt_connect``·``prm``),
``seed``, ``time_limit_s``. 출력(JSON 한 줄): ``planner_status``, ``exact``, ``approximate``, ``waypoints``(float64 그대로),
``callbacks``(상태·motion 판정 호출 수), ``elapsed_s``. OMPL·nanobind 로그는 stderr로 간다(부모가 파일로 남긴다).

- 프로세스 시작 직후, RNG를 쓰기 전에 ``RNG.setSeed(seed)``를 부른다(R2: 그 뒤의 호출은 효과가 없다).
- 상태 공간: 6차원 ``RealVectorStateSpace``, 경계는 Core가 원본 MJCF에서 읽은 관절 한계.
- 상태 판정: 공식 정책 Core 단일 상태 검사가 ``VALID``이고 최소 여유 거리(고정 쌍 2개 제외)가 ``min_clearance_m`` 이상(R14-1).
- edge 판정: Core 구간 검사(공식 정책, 같은 ``max_joint_step_rad``)가 ``VALID``이고, 같은 간격으로 나눈 표본의 최소 여유 거리가
  ``min_clearance_m`` 이상. OMPL 상대 해상도 검사는 쓰지 않는다.
- RRT-Connect의 한 번 확장 거리 ``range_rad``는 요청 값이다(기본 0.2 × 공간 대각선 ≈ 5.8 rad는 edge 하나에 구간 표본 1,000개가
  넘어 시간 예산 안에서 탐색이 거의 진행되지 않는다). PRM은 OMPL 기본값을 쓴다.
- OMPL 내부 경로 정리(``simplifySolution``)는 난수를 쓰므로 쓰지 않는다(R5).
"""

from __future__ import annotations

import json
import math
import sys
import time
from typing import Any

import numpy as np
from ompl import base as ob
from ompl import geometric as og
from ompl import util as ou

from .context import CaseContext
from .gates import edge_valid, state_valid

__all__ = ["METHODS", "StateGate", "env_probe", "main", "run_request"]

METHODS = ("rrt_connect", "prm")


class StateGate:
    """OMPL 콜백이 부르는 판정(``gates``). OMPL 객체 없이도 쓸 수 있다(시험)."""

    def __init__(self, ctx: CaseContext, *, min_clearance_m: float) -> None:
        self.ctx = ctx
        self.min_clearance_m = float(min_clearance_m)
        self.state_calls = 0
        self.motion_calls = 0

    def state_valid(self, q: Any) -> bool:
        self.state_calls += 1
        return state_valid(self.ctx, q, self.min_clearance_m)

    def motion_valid(self, a: Any, b: Any) -> bool:
        self.motion_calls += 1
        return edge_valid(self.ctx, a, b, self.min_clearance_m)


def _values(state: Any, n: int = 6) -> np.ndarray:
    return np.array([state[i] for i in range(n)], dtype=np.float64)


class _MotionValidator(ob.MotionValidator):
    def __init__(self, si: Any, gate: StateGate) -> None:
        super().__init__(si)
        self._gate = gate

    def checkMotion(self, s1: Any, s2: Any, *args: Any) -> bool:  # noqa: N802 - OMPL 이름
        return self._gate.motion_valid(_values(s1), _values(s2))


def run_request(request: dict[str, Any]) -> dict[str, Any]:
    method = request["method"]
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    ou.RNG.setSeed(int(request["seed"]))  # RNG를 처음 쓰기 전에(R2)
    t0 = time.perf_counter()
    with CaseContext.from_file(request["scene"]) as ctx:
        gate = StateGate(ctx, min_clearance_m=request["min_clearance_m"])
        space = ob.RealVectorStateSpace(6)
        bounds = ob.RealVectorBounds(6)
        for j, (lo, hi) in enumerate(ctx.joint_ranges):
            bounds.setLow(j, float(lo))
            bounds.setHigh(j, float(hi))
        space.setBounds(bounds)
        si = ob.SpaceInformation(space)
        si.setStateValidityChecker(lambda s: gate.state_valid(_values(s)))
        validator = _MotionValidator(si, gate)
        si.setMotionValidator(validator)
        si.setup()
        start, goal = space.allocState(), space.allocState()
        for j in range(6):
            start[j] = float(request["start_q"][j])
            goal[j] = float(request["goal_q"][j])
        pdef = ob.ProblemDefinition(si)
        pdef.setStartAndGoalStates(start, goal)
        if method == "rrt_connect":
            planner = og.RRTConnect(si)
            planner.setRange(float(request["range_rad"]))
        else:
            planner = og.PRM(si)
        planner.setProblemDefinition(pdef)
        planner.setup()
        status = planner.solve(float(request["time_limit_s"]))
        exact = bool(pdef.hasExactSolution())
        approximate = bool(pdef.hasApproximateSolution())
        waypoints = None
        if exact or approximate:
            path = pdef.getSolutionPath()
            waypoints = [_values(path.getState(i)).tolist() for i in range(path.getStateCount())]
        return {
            "planner_status": str(status),
            "exact": exact,
            "approximate": approximate,
            "waypoints": waypoints,
            "callbacks": {"state": gate.state_calls, "motion": gate.motion_calls},
            "range_rad": float(planner.getRange()) if method == "rrt_connect" else None,
            "elapsed_s": time.perf_counter() - t0,
        }


def env_probe(method: str, seed: int) -> dict[str, Any]:
    """착수 환경 확인(spec FR-012): 2차원 막힌 상자 문제에서 정확해·끝점·콜백을 본다(R2와 같은 문제)."""
    ou.RNG.setSeed(int(seed))
    calls = {"state": 0, "motion": 0}

    def free(x: float, y: float) -> bool:
        return not (abs(x) < 0.2 and y > -0.8)

    def valid(s: Any) -> bool:
        calls["state"] += 1
        return free(s[0], s[1])

    class Validator(ob.MotionValidator):
        def checkMotion(self, a: Any, b: Any, *args: Any) -> bool:  # noqa: N802
            calls["motion"] += 1
            for t in np.linspace(0.0, 1.0, 101):
                if not free(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])):
                    return False
            return True

    space = ob.RealVectorStateSpace(2)
    bounds = ob.RealVectorBounds(2)
    bounds.setLow(-1.0)
    bounds.setHigh(1.0)
    space.setBounds(bounds)
    si = ob.SpaceInformation(space)
    si.setStateValidityChecker(valid)
    validator = Validator(si)
    si.setMotionValidator(validator)
    si.setup()
    start, goal = space.allocState(), space.allocState()
    start[0], start[1], goal[0], goal[1] = -0.5, 0.5, 0.5, 0.5
    pdef = ob.ProblemDefinition(si)
    pdef.setStartAndGoalStates(start, goal)
    planner = og.RRTConnect(si) if method == "rrt_connect" else og.PRM(si)
    if method == "rrt_connect":
        planner.setRange(0.3)
    planner.setProblemDefinition(pdef)
    planner.setup()
    status = planner.solve(10.0)
    path = pdef.getSolutionPath() if pdef.hasExactSolution() else None
    wps = None if path is None else [[path.getState(i)[0], path.getState(i)[1]] for i in range(path.getStateCount())]
    return {
        "planner_status": str(status),
        "exact": bool(pdef.hasExactSolution()),
        "endpoints_match": wps is not None and wps[0] == [-0.5, 0.5] and wps[-1] == [0.5, 0.5],
        "waypoints": wps,
        "callbacks": calls,
    }


def main() -> int:
    request = json.load(sys.stdin)
    if request.get("env_probe"):
        result = env_probe(request["method"], request["seed"])
    else:
        result = run_request(request)
    for wp in result.get("waypoints") or []:
        if not all(math.isfinite(v) for v in wp):
            raise ValueError("planner returned a non-finite waypoint")
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
