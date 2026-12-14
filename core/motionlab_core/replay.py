"""경로 실행(재생) (specs/002-benchmark-path-execution/contracts/replay-api.md §경로 실행).

``PathExecution``은 ``Simulation.new_execution(...)``으로만 만든다. tick은 기구학 표본 하나 또는 물리 step 하나다.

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

물리 실행(research R7·R9)은 매 step에 관절 목표와 실제 상태를 같은 경로 시각에서 비교한다.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

import numpy as np

from .collision import ALLOWED_CONTACT_CATEGORY
from .contracts import (
    JOINT_COUNT,
    Acceptance,
    AcceptanceReason,
    ExecutionStatus,
    ForbiddenContact,
    IncompleteReason,
    IntervalCheckPolicy,
    JointPath,
    KinematicFirstInvalid,
    KinematicReplayResult,
    KinematicSample,
    PathPurpose,
    PhysicsExecutionResult,
    PhysicsSample,
    PhysicsSettings,
    ReplayMode,
    SegmentSummary,
    StateCheckPolicy,
    StopReason,
    Timetable,
    TrackingSummary,
    Verdict,
)
from .errors import CoreError, ErrorCode
from .paths import reference_at
from .transforms import pose_error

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
        physics: PhysicsSettings | None = None,
        on_tick: Callable[[int], None] | None = None,
    ) -> None:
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
        self._result: KinematicReplayResult | PhysicsExecutionResult | None = None

        checker = sim.collision
        cfg = checker.policy
        self._state_policy = StateCheckPolicy(margin_m=cfg.margin_m)
        self._physics = physics if mode is ReplayMode.PHYSICS else None
        if mode is ReplayMode.PHYSICS:
            if self._physics is None:
                raise CoreError(ErrorCode.INVALID_CONFIG, "PHYSICS requires settings", field="physics")
            self._timestep = sim.timestep
            steps = (timetable.duration_s + self._physics.settle_s) / self._timestep
            if not math.isfinite(steps):
                raise CoreError(ErrorCode.INVALID_CONFIG, "physics step count must be finite", field="physics")
            self._total_ticks = math.ceil(steps)
            self._physics_samples: list[PhysicsSample] = []
            self._last_physics_sample: PhysicsSample | None = None
            self._forbidden_contact: ForbiddenContact | None = None
            self._sim_time_end = 0.0
            self._max_joint_error = np.zeros(JOINT_COUNT)
            self._joint_error_squares = np.zeros(JOINT_COUNT)
            self._max_tcp_position_error = 0.0
            self._max_tcp_rotation_error = 0.0
        else:
            self._sample_policy = IntervalCheckPolicy(
                max_joint_step_rad=cfg.max_joint_step_rad, max_samples=cfg.max_samples, margin_m=cfg.margin_m
            )
            self._segments, self._plan = _plan_samples(path.waypoints, cfg.max_joint_step_rad, cfg.max_samples)
            self._samples: list[KinematicSample] = []
            self._total_ticks = len(self._plan)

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
                for _ in range(min(int(n), self._total_ticks - self._ticks)):
                    if self._physics is None:
                        self._tick()
                        self._tick_completed()
                    else:
                        self._physics_tick(self._physics)
                    if self._status is ExecutionStatus.STOPPED:
                        return self._status
            except CoreError as exc:
                self._finish_stopped(StopReason.ERROR, exc.message, exc.code)
                raise
            except Exception as exc:
                self._finish_stopped(StopReason.ERROR, f"{type(exc).__name__}: {exc}", None)
                raise
            if self._ticks >= self._total_ticks:
                self._status = ExecutionStatus.COMPLETED
            else:
                self._status = ExecutionStatus.PAUSED
            return self._status

    def progress(self) -> tuple[int, int]:
        """(진행한 tick, 전체 tick)."""
        return self._ticks, self._total_ticks

    def result(self) -> KinematicReplayResult | PhysicsExecutionResult:
        """``COMPLETED``·``STOPPED``에서만. 그 밖은 ``INVALID_STATE``."""
        with self._lock:
            if self._status not in (ExecutionStatus.COMPLETED, ExecutionStatus.STOPPED):
                raise CoreError(ErrorCode.INVALID_STATE, f"result() is not available while {self._status.value}")
            if self._result is None:
                self._result = (
                    self._build_result() if self._physics is None else self._build_physics_result(self._physics)
                )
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
        if self._physics is not None:
            self._sim_time_end = self._sim.time()
        self._started = True

    def _tick_completed(self) -> None:
        self._ticks += 1
        if self._on_tick is not None:
            self._on_tick(self._ticks)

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

    def _physics_tick(self, physics: PhysicsSettings) -> None:
        step = self._ticks + 1
        ref = reference_at(self._path, self._timetable, step * self._timestep)
        sim_time, numerical_error = self._sim._executor_step(ref)
        if math.isfinite(sim_time):
            self._sim_time_end = sim_time
        if numerical_error:
            self._ticks += 1
            self._finish_stopped(StopReason.NUMERICAL_ERROR, "MuJoCo reported a numerical error", None)
            return

        self._tick_completed()
        state = self._sim.joint_state()
        if not all(np.isfinite(value).all() for value in (state.positions, state.velocities, state.accelerations, state.sim_time)):
            self._finish_stopped(StopReason.NUMERICAL_ERROR, "non-finite physics state", None)
            return

        contact = next((c for c in self._sim.contacts() if c.category != ALLOWED_CONTACT_CATEGORY), None)
        ref_tcp = self._sim.kinematics.tcp_pose(ref)
        tcp = self._sim.kinematics.tcp_pose()
        position_error, rotation_error = pose_error(ref_tcp, tcp)
        joint_error = state.positions - ref
        sample = PhysicsSample(
            step=step,
            sim_time_s=self._sim_time_end,
            ref_positions=ref,
            positions=state.positions,
            velocities=state.velocities,
            joint_error=joint_error,
            ref_tcp=ref_tcp,
            tcp=tcp,
            tcp_position_error_m=position_error,
            tcp_rotation_error_rad=rotation_error,
        )
        self._last_physics_sample = sample
        np.maximum(self._max_joint_error, np.abs(joint_error), out=self._max_joint_error)
        self._joint_error_squares += joint_error**2
        self._max_tcp_position_error = max(self._max_tcp_position_error, position_error)
        self._max_tcp_rotation_error = max(self._max_tcp_rotation_error, rotation_error)
        if step % physics.record_every_steps == 0:
            self._physics_samples.append(sample)
        if contact is not None:
            self._forbidden_contact = ForbiddenContact(sample.sim_time_s, step, contact)
            self._finish_stopped(StopReason.FORBIDDEN_CONTACT, f"{contact.geom1} / {contact.geom2}", None)

    def _build_physics_result(self, physics: PhysicsSettings) -> PhysicsExecutionResult:
        samples = tuple(self._physics_samples)
        last_sample = self._last_physics_sample
        # 비유한 상태로 중단하면 마지막 유한 상태(없으면 시작 자세)까지 결과를 남긴다.
        final_positions = self._path.waypoints[0]
        summary = None
        if last_sample is not None:
            final_positions = last_sample.positions
            if not samples or samples[-1].step != last_sample.step:
                samples += (last_sample,)
            summary = TrackingSummary(
                max_abs_joint_error=self._max_joint_error,
                rms_joint_error=np.sqrt(self._joint_error_squares / last_sample.step),
                max_tcp_position_error_m=self._max_tcp_position_error,
                max_tcp_rotation_error_rad=self._max_tcp_rotation_error,
            )

        final_error = final_positions - self._path.waypoints[-1]
        reasons: list[AcceptanceReason] = []
        acceptance = Acceptance.NOT_EVALUATED
        if self._path.purpose is PathPurpose.NORMAL:
            if self._status is not ExecutionStatus.COMPLETED:
                reasons.append(AcceptanceReason.NOT_COMPLETED)
            if self._forbidden_contact is not None:
                reasons.append(AcceptanceReason.FORBIDDEN_CONTACT)
            if np.max(np.abs(final_error)) > physics.final_reach_tolerance_rad:
                reasons.append(AcceptanceReason.FINAL_REACH_EXCEEDED)
            acceptance = Acceptance.FAIL if reasons else Acceptance.PASS

        return PhysicsExecutionResult(
            path_id=self._path.path_id,
            model_id=self._path.model_id,
            scene_id=self._path.scene_id,
            timetable=self._timetable,
            status=self._status,
            policy=self._state_policy,
            samples=samples,
            steps_completed=self._ticks,
            sim_time_end_s=self._sim_time_end,
            settle_s=physics.settle_s,
            forbidden_contacts=() if self._forbidden_contact is None else (self._forbidden_contact,),
            tracking_summary=summary,
            final_error=final_error,
            final_reach_tolerance_rad=physics.final_reach_tolerance_rad,
            acceptance=acceptance,
            acceptance_reasons=tuple(reasons),
            stop_reason=self._stop_reason,
            stop_message=self._stop_message,
            error_code=self._error_code,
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
