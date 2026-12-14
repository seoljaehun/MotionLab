"""경로 실행(재생) (specs/002-benchmark-path-execution/contracts/replay-api.md §경로 실행, research R8·R10).

``PathExecution``은 ``Simulation.new_execution(...)``으로만 만든다. 진행 단위(tick)는 ``KINEMATIC``에서 표본 1개다.

기구학적 재생(research R8):

- 구간마다 001 ``collision-policy/1`` §관절 구간 판정의 표본 규칙을 쓴다: 길이 0이면 ``n = 0``(표본 1개), 아니면
  ``n = max(1, ceil(max_j |Δq_j| / max_joint_step))``, ``s_k = k / n``(양 끝점 포함). ``n + 1 > max_samples``인 구간은 검사하지 않고
  ``INCOMPLETE``(``SAMPLE_LIMIT_EXCEEDED``)다.
- 앞 구간의 끝 표본과 다음 구간의 시작 표본은 같은 상태라 한 번만 검사한다. 그 표본은 두 구간의 판정에 모두 들어간다.
  앞 구간을 검사하지 않았으면 다음 구간의 시작 표본을 따로 검사한다.
- 표본 관절 상태는 ``q_i + s · (q_{i+1} − q_i)``이고, ``s = 1``이면 waypoint ``q_{i+1}`` 그대로다(``paths.reference_at``과 같은 규칙).
- 표본마다 관절 상태를 속도 0으로 직접 적용하고 TCP Pose와 단일 상태 판정을 기록한다. 시뮬레이션 시간은 바뀌지 않는다.
  첫 무효에서 멈추지 않고 끝까지 검사한다(1단계 ``check_interval``은 첫 무효에서 멈추므로 쓰지 않는다).
- 판정 합치기: 표본 → 구간 → 경로. ``INVALID``가 하나라도 있으면 ``INVALID``, 아니면 ``INCOMPLETE``가 있으면 ``INCOMPLETE``,
  아니면 ``VALID``. ``STOPPED``면 경로 판정은 ``INCOMPLETE``다.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

import numpy as np

from .contracts import (
    ExecutionStatus,
    IncompleteReason,
    IntervalCheckPolicy,
    JointPath,
    KinematicFirstInvalid,
    KinematicReplayResult,
    KinematicSample,
    ReplayMode,
    SegmentSummary,
    StateCheckPolicy,
    StopReason,
    Timetable,
    Verdict,
)
from .errors import CoreError, ErrorCode

if TYPE_CHECKING:
    from .simulation import Simulation

__all__ = ["PathExecution"]

_ACTIVE = (ExecutionStatus.READY, ExecutionStatus.RUNNING, ExecutionStatus.PAUSED)


def _combine(verdicts: Iterable[Verdict]) -> Verdict:
    """research R8 판정 합치기. 빈 입력은 ``VALID``가 아니라 호출하는 쪽이 정한다."""
    seen = set(verdicts)
    if Verdict.INVALID in seen:
        return Verdict.INVALID
    if Verdict.INCOMPLETE in seen:
        return Verdict.INCOMPLETE
    return Verdict.VALID


class _Segment:
    """구간 하나의 표본 계획."""

    __slots__ = ("index", "n", "skipped", "members")

    def __init__(self, index: int, n: int, skipped: bool) -> None:
        self.index = index
        self.n = n  # 표본 수 = n + 1
        self.skipped = skipped  # n + 1 > max_samples
        self.members: list[int] = []  # 이 구간 판정에 들어가는 경로 표본 번호(공유 시작 표본 포함)


class PathExecution:
    """경로 실행 하나. ``Simulation.new_execution(...)``으로만 만든다(직접 생성하지 않는다)."""

    def __init__(
        self,
        sim: Simulation,
        path: JointPath,
        mode: ReplayMode,
        timetable: Timetable,
        *,
        on_tick: Callable[[int], None] | None = None,
    ) -> None:
        if mode is not ReplayMode.KINEMATIC:
            raise NotImplementedError(f"{mode.value} execution is not implemented yet")
        self._sim = sim
        self._path = path
        self._mode = mode
        self._timetable = timetable
        self._on_tick = on_tick
        self._lock = threading.Lock()  # 상태 전이와 tick 진행
        self._status = ExecutionStatus.READY
        self._ticks = 0
        self._started = False
        self._stop_reason: StopReason | None = None
        self._stop_message: str | None = None
        self._error_code: ErrorCode | None = None
        self._result: KinematicReplayResult | None = None

        checker = sim.collision
        cfg = checker.policy
        self._state_policy = StateCheckPolicy(margin_m=cfg.margin_m)
        self._sample_policy = IntervalCheckPolicy(
            max_joint_step_rad=cfg.max_joint_step_rad, max_samples=cfg.max_samples, margin_m=cfg.margin_m
        )
        self._segments, self._plan = _plan_samples(path.waypoints, cfg.max_joint_step_rad, cfg.max_samples)
        self._samples: list[KinematicSample] = []

    # ------------------------------------------------------------------
    # 공개 API
    # ------------------------------------------------------------------

    @property
    def mode(self) -> ReplayMode:
        return self._mode

    @property
    def status(self) -> ExecutionStatus:
        return self._status

    @property
    def path(self) -> JointPath:
        return self._path

    @property
    def timetable(self) -> Timetable:
        return self._timetable

    def advance(self, n: int = 1) -> ExecutionStatus:
        """동기로 tick ``n``개를 진행한다. ``READY``·``PAUSED``에서만. 끝까지 가면 ``COMPLETED``, 아니면 ``PAUSED``."""
        if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1:
            raise CoreError(ErrorCode.INVALID_INPUT, f"n must be an integer ≥ 1, got {n!r}", field="n")
        with self._lock:
            if self._status not in (ExecutionStatus.READY, ExecutionStatus.PAUSED):
                raise CoreError(ErrorCode.INVALID_STATE, f"advance() is not allowed while {self._status.value}")
            self._status = ExecutionStatus.RUNNING
            try:
                if not self._started:
                    self._start()
                for _ in range(min(int(n), len(self._plan) - self._ticks)):
                    self._tick()
                    self._ticks += 1
                    if self._on_tick is not None:
                        self._on_tick(self._ticks)
            except CoreError as exc:
                self._finish_stopped(StopReason.ERROR, exc.message, exc.code)
                raise
            except Exception as exc:
                self._finish_stopped(StopReason.ERROR, f"{type(exc).__name__}: {exc}", None)
                raise
            if self._ticks >= len(self._plan):
                self._status = ExecutionStatus.COMPLETED
            else:
                self._status = ExecutionStatus.PAUSED
            return self._status

    def progress(self) -> tuple[int, int]:
        """(진행한 tick, 전체 tick)."""
        return self._ticks, len(self._plan)

    def result(self) -> KinematicReplayResult:
        """``COMPLETED``·``STOPPED``에서만. 그 밖은 ``INVALID_STATE``."""
        with self._lock:
            if self._status not in (ExecutionStatus.COMPLETED, ExecutionStatus.STOPPED):
                raise CoreError(ErrorCode.INVALID_STATE, f"result() is not available while {self._status.value}")
            if self._result is None:
                self._result = self._build_result()
            return self._result

    # ------------------------------------------------------------------
    # 내부
    # ------------------------------------------------------------------

    @property
    def _active(self) -> bool:
        return self._status in _ACTIVE

    def _finish_stopped(self, reason: StopReason, message: str | None, code: ErrorCode | None) -> None:
        """실행을 ``STOPPED``로 끝낸다. 이미 끝났으면 아무 일도 하지 않는다. ``self._lock`` 안에서 부른다."""
        if not self._active:
            return
        self._status = ExecutionStatus.STOPPED
        self._stop_reason, self._stop_message, self._error_code = reason, message, code

    def _start(self) -> None:
        """첫 tick 전: 첫 waypoint를 속도 0으로 적용하고 액추에이터 목표도 첫 waypoint로 둔다(spec FR-021)."""
        q0 = self._path.waypoints[0]
        self._sim._executor_apply(q0, actuator_targets=q0)
        self._started = True

    def _tick(self) -> None:
        index = self._ticks
        segment, s = self._plan[index]
        wp = self._path.waypoints
        q = wp[segment + 1] if s == 1.0 else wp[segment] + s * (wp[segment + 1] - wp[segment])
        times = self._timetable.times
        path_time = times[segment] + s * (times[segment + 1] - times[segment])
        self._sim._executor_apply(q)
        tcp = self._sim.kinematics.tcp_pose(q)
        check = self._sim.collision.check_state(q)
        self._samples.append(
            KinematicSample(
                index=index,
                segment=segment,
                s=s,
                path_time_s=path_time,
                joint_positions=q,
                tcp_pose=tcp,
                check=check,
            )
        )

    def _build_result(self) -> KinematicReplayResult:
        samples = tuple(self._samples)
        checked = len(samples)
        summaries: list[SegmentSummary] = []
        for seg in self._segments:
            if seg.skipped:
                summaries.append(
                    SegmentSummary(seg.index, Verdict.INCOMPLETE, seg.n + 1, 0, IncompleteReason.SAMPLE_LIMIT_EXCEEDED)
                )
                continue
            done = [samples[i] for i in seg.members if i < checked]
            verdict = _combine(sp.check.verdict for sp in done)
            reason = None
            if verdict is Verdict.INCOMPLETE:
                reason = IncompleteReason.NON_FINITE_DISTANCE
            if len(done) < len(seg.members) and verdict is not Verdict.INVALID:
                verdict = Verdict.INCOMPLETE  # 중단으로 검사하지 못한 표본이 있다
            summaries.append(SegmentSummary(seg.index, verdict, seg.n + 1, len(done), reason))

        invalid = tuple(sp.index for sp in samples if sp.check.verdict is Verdict.INVALID)
        first_invalid = None
        if invalid:
            sp = samples[invalid[0]]
            first_invalid = KinematicFirstInvalid(
                index=sp.index, segment=sp.segment, s=sp.s, path_time_s=sp.path_time_s, violations=sp.check.violations
            )
        verdict = _combine(seg.verdict for seg in summaries)
        if self._status is ExecutionStatus.STOPPED:
            verdict = Verdict.INCOMPLETE  # 중단은 유효가 아니다(data-model §KinematicReplayResult)
        return KinematicReplayResult(
            path_id=self._path.path_id,
            model_id=self._path.model_id,
            scene_id=self._path.scene_id,
            timetable=self._timetable,
            status=self._status,
            policy=self._state_policy,
            verdict=verdict,
            segments=tuple(summaries),
            samples=samples,
            sample_policy=self._sample_policy,
            first_invalid=first_invalid,
            invalid_indices=invalid,
            stop_reason=self._stop_reason,
            stop_message=self._stop_message,
            error_code=self._error_code,
        )


def _plan_samples(
    waypoints: np.ndarray, max_joint_step: float, max_samples: int
) -> tuple[list[_Segment], list[tuple[int, float]]]:
    """구간별 표본 계획과 경로 전체 표본 순서 ``[(segment, s), ...]``를 만든다(research R8)."""
    segments: list[_Segment] = []
    plan: list[tuple[int, float]] = []
    covered = False  # 직전 구간의 끝 표본(= 이 구간의 시작 표본)을 이미 검사하는지
    for i in range(len(waypoints) - 1):
        delta = float(np.max(np.abs(waypoints[i + 1] - waypoints[i])))
        n = 0 if delta == 0.0 else max(1, math.ceil(delta / max_joint_step))
        seg = _Segment(i, n, skipped=n + 1 > max_samples)
        segments.append(seg)
        if seg.skipped:
            covered = False
            continue
        if covered:
            seg.members.append(len(plan) - 1)
        for k in range(1 if covered else 0, n + 1):
            seg.members.append(len(plan))
            plan.append((i, k / n if n else 0.0))
        covered = True
    return segments, plan
