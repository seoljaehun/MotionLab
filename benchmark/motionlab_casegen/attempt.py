"""탐색 시도 실행·감시·분류와 사례 하나의 탐색 순서 (research R5, spec FR-008–FR-010).

- 순서: RRT-Connect seed 101 → 202 → 303(각 30 s) → PRM seed 404 → 505(각 120 s). 시도는 순차로, 시도마다 새 프로세스
  (``python -m motionlab_casegen.planning``)다. 첫 **검증 통과** 정확해에서 멈춘다(PRM은 그 전에 통과한 해가 없을 때만 돈다).
- 예산: planner ``solve`` 시간 한계의 합(330 s). 프로세스 시작·로드·종료는 넣지 않고 시도별 벽시계 시간으로 따로 남긴다.
- 감시: 부모가 ``시간 한계 + 30 s``를 넘긴 시도를 종료하고 ``TIMEOUT``(watchdog)으로 남긴다.
- 분류: ``EXACT`` · ``APPROXIMATE`` · ``NO_SOLUTION`` · ``TIMEOUT``(planner 시간 한계 또는 watchdog) · ``ERROR``(0 아닌 종료 코드,
  신호, 출력 없음, 읽을 수 없는 출력). 채택은 ``EXACT``이고 시작·끝 waypoint가 입력과 비트 단위로 같을 때만이다.
- 시도 폴더에 요청(``request.json``), 표준 출력(``stdout.json``), stderr(``stderr.txt``, OMPL·nanobind 로그 포함)를 남긴다.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from motionlab_core.config import REPO_ROOT

__all__ = [
    "DEFAULT_RANGE_RAD",
    "DEFAULT_SCHEDULE",
    "GRACE_S",
    "AttemptResult",
    "AttemptSpec",
    "SearchResult",
    "budget_s",
    "child_command",
    "run_attempt",
    "run_search",
]

GRACE_S = 30.0
DEFAULT_RANGE_RAD = 0.5  # RRT-Connect 확장 거리(planning 모듈 설명)


@dataclass(frozen=True)
class AttemptSpec:
    method: str
    seed: int
    time_limit_s: float


DEFAULT_SCHEDULE: tuple[AttemptSpec, ...] = (
    AttemptSpec("rrt_connect", 101, 30.0),
    AttemptSpec("rrt_connect", 202, 30.0),
    AttemptSpec("rrt_connect", 303, 30.0),
    AttemptSpec("prm", 404, 120.0),
    AttemptSpec("prm", 505, 120.0),
)


def budget_s(schedule: Sequence[AttemptSpec]) -> float:
    return float(sum(s.time_limit_s for s in schedule))


def child_command() -> list[str]:
    return [sys.executable, "-m", "motionlab_casegen.planning"]


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    paths = [str(REPO_ROOT / "core"), str(REPO_ROOT / "benchmark")]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    return env


@dataclass
class AttemptResult:
    index: int
    method: str
    seed: int
    time_limit_s: float
    result: str
    accepted: bool
    reason: str
    wall_time_s: float
    folder: Path
    exit_code: int | None = None
    signal: str | None = None
    planner_status: str | None = None
    waypoints: list[list[float]] | None = None
    callbacks: dict[str, int] = field(default_factory=dict)
    verification: str | None = None  # 채택 전 검증 결과(검증했을 때만)

    def record(self) -> dict[str, Any]:
        return {
            "index": self.index, "method": self.method, "seed": self.seed, "time_limit_s": self.time_limit_s,
            "result": self.result, "accepted": self.accepted, "reason": self.reason,
            "wall_time_s": self.wall_time_s, "exit_code": self.exit_code, "signal": self.signal,
            "planner_status": self.planner_status,
            "waypoint_count": None if self.waypoints is None else len(self.waypoints),
            "callbacks": dict(self.callbacks), "verification": self.verification, "folder": str(self.folder),
        }


def run_attempt(
    index: int,
    spec: AttemptSpec,
    request: dict[str, Any],
    folder: Path,
    *,
    command: Sequence[str] | None = None,
    grace_s: float = GRACE_S,
) -> AttemptResult:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    full = {**request, "method": spec.method, "seed": spec.seed, "time_limit_s": spec.time_limit_s}
    payload = json.dumps(full, indent=2)
    (folder / "request.json").write_text(payload + "\n", encoding="utf-8")
    cmd = list(child_command() if command is None else command)

    def done(result: str, reason: str, **extra: Any) -> AttemptResult:
        return AttemptResult(index, spec.method, spec.seed, spec.time_limit_s, result, False, reason,
                             time.perf_counter() - t0, folder, **extra)

    t0 = time.perf_counter()
    with open(folder / "stderr.txt", "wb") as stderr:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr, cwd=REPO_ROOT,
                                env=_child_env())
        try:
            out, _ = proc.communicate(payload.encode("utf-8"), timeout=spec.time_limit_s + grace_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            return done("TIMEOUT", f"watchdog: no result within time limit {spec.time_limit_s} s + {grace_s} s",
                        exit_code=proc.returncode)
    (folder / "stdout.json").write_bytes(out)
    code = proc.returncode
    if code < 0:
        name = signal.Signals(-code).name
        return done("ERROR", f"terminated by signal {name}", exit_code=code, signal=name)
    if code != 0:
        return done("ERROR", f"exit code {code}", exit_code=code)
    text = out.decode("utf-8", errors="replace").strip()
    if not text:
        return done("ERROR", "no output", exit_code=code)
    try:
        data = json.loads(text.splitlines()[-1])
        status = str(data["planner_status"])
        exact, approximate = bool(data["exact"]), bool(data["approximate"])
        waypoints = data["waypoints"]
        callbacks = {k: int(v) for k, v in data.get("callbacks", {}).items()}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return done("ERROR", f"unreadable output: {exc}", exit_code=code)

    extra = {"exit_code": code, "planner_status": status, "callbacks": callbacks, "waypoints": waypoints}
    if exact:
        try:
            first, last = waypoints[0], waypoints[-1]
            same = (len(waypoints) >= 2 and [float(v) for v in first] == list(request["start_q"])
                    and [float(v) for v in last] == list(request["goal_q"]))
        except (TypeError, IndexError):
            return done("ERROR", "unreadable output: exact solution without waypoints", **extra)
        result = done("EXACT", "exact solution" if same else "endpoint differs from the request (rejected)", **extra)
        result.accepted = same
        return result
    if approximate:
        return done("APPROXIMATE", "approximate solution (rejected)", **extra)
    if "timeout" in status.lower():
        return done("TIMEOUT", f"planner time limit {spec.time_limit_s} s reached without a solution", **extra)
    return done("NO_SOLUTION", f"planner status {status!r}", **extra)


@dataclass
class SearchResult:
    status: str  # FOUND · UNRESOLVED
    attempts: list[AttemptResult]
    adopted: int | None  # 채택한 시도 번호(1부터)
    waypoints: list[list[float]] | None
    budget_s: float
    schedule: tuple[AttemptSpec, ...]


def run_search(
    request: dict[str, Any],
    folder: Path,
    *,
    verify: Callable[[list[list[float]]], tuple[bool, str]],
    schedule: Sequence[AttemptSpec] = DEFAULT_SCHEDULE,
    command: Sequence[str] | Callable[[AttemptSpec], Sequence[str]] | None = None,
    grace_s: float = GRACE_S,
) -> SearchResult:
    """시도를 순서대로 돌려 처음 검증을 통과한 정확해를 채택한다. 못 찾으면 ``UNRESOLVED``."""
    attempts: list[AttemptResult] = []
    for i, spec in enumerate(schedule, start=1):
        cmd = command(spec) if callable(command) else command
        result = run_attempt(i, spec, request, Path(folder) / f"attempt-{i}-{spec.method}-{spec.seed}",
                             command=cmd, grace_s=grace_s)
        attempts.append(result)
        if result.accepted and result.waypoints is not None:
            ok, detail = verify(result.waypoints)
            result.verification = detail
            if ok:
                return SearchResult("FOUND", attempts, i, result.waypoints, budget_s(schedule), tuple(schedule))
            result.accepted = False
    return SearchResult("UNRESOLVED", attempts, None, None, budget_s(schedule), tuple(schedule))
