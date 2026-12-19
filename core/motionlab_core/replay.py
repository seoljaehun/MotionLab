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

실시간 진행(specs/003-windows-integration/research.md R6): ``realtime_factor``가 있으면 tick을 마친 뒤 목표 시각까지 기다린다.
tick의 순서와 계산은 같다. 늦으면 기다리지 않고 따라잡으며, 실행 중이 아닌 시간은 세지 않는다.

물리 실행(research R7·R9)은 매 step에 관절 목표와 실제 상태를 같은 경로 시각에서 비교한다.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

import numpy as np

from .collision import ALLOWED_CONTACT_CATEGORY
from .contracts import (
    JOINT_COUNT,
    Acceptance,
    AcceptanceReason,
    ExecutionObservation,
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
from .transforms import _pose_error_poses
from .wakeup import Wakeup

if TYPE_CHECKING:
    from .simulation import Simulation

__all__ = ["PathExecution"]

_MAX_WAIT_S = 60.0  # 한 번의 poll 제한. 더 길면 나눠 기다린다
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
        initial_positions: np.ndarray,
        initial_time_s: float,
        physics: PhysicsSettings | None = None,
        on_tick: Callable[[int], None] | None = None,
        realtime_factor: float | None = None,
    ) -> None:
        self._sim = sim
        self._path = path
        self._mode = mode
        self._timetable = timetable
        self._on_tick = on_tick
        self._realtime_factor = realtime_factor
        self._running_s = 0.0  # 지금까지 진행에 쓴 실제 시간. 일시정지 시간은 빠진다
        self._wakeup: Wakeup | None = None  # 실시간으로 진행하는 동안만. 기다리는 실행 스레드를 깨운다
        self._observation: ExecutionObservation | None = None
        self._initial_time_s = initial_time_s
        self._condition = threading.Condition()
        self._worker: threading.Thread | None = None
        self._driver: threading.Thread | None = None
        self._pause_requested = False
        self._stop_requested: StopReason | None = None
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
            self._sim_time_end = initial_time_s
            self._physics_start_positions = initial_positions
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

    def start(self) -> None:
        """READY 실행을 백그라운드에서 시작한다."""
        with self._condition:
            self._require_status("start", ExecutionStatus.READY)
            self._run_in_background()

    def advance(self, n: int = 1) -> ExecutionStatus:
        """동기로 tick ``n``개를 진행한다. ``READY``·``PAUSED``에서만. 끝까지 가면 ``COMPLETED``, 아니면 ``PAUSED``."""
        if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1:
            raise CoreError(ErrorCode.INVALID_INPUT, f"n must be an integer ≥ 1, got {n!r}", field="n")
        with self._condition:
            self._require_status("advance", ExecutionStatus.READY, ExecutionStatus.PAUSED)
            self._driver = threading.current_thread()
            self._status = ExecutionStatus.RUNNING
        return self._drive(int(n))

    def pause(self) -> None:
        """현재 tick이 있으면 끝난 뒤 일시정지한다."""
        with self._condition:
            self._require_status("pause", *_ACTIVE)
            if self._driver is None:
                self._status = ExecutionStatus.PAUSED
                self._condition.notify_all()
            else:
                self._pause_requested = True
                self._wake()
                if self._driver is not threading.current_thread():
                    self._condition.wait_for(lambda: not self._pause_requested)

    def resume(self) -> None:
        """PAUSED 실행을 현재 위치에서 백그라운드로 이어간다."""
        with self._condition:
            self._require_status("resume", ExecutionStatus.PAUSED)
            self._run_in_background()

    def stop(self) -> None:
        """현재 tick까지의 결과를 남기고 USER_STOP으로 끝낸다."""
        self._terminate(StopReason.USER_STOP)

    def wait(self, timeout: float | None = None) -> ExecutionStatus:
        """일시정지, 종료 또는 타임아웃 시 현재 상태를 반환한다."""
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            if self._driver is threading.current_thread():
                return self._status
            self._condition.wait_for(lambda: self._status is not ExecutionStatus.RUNNING, timeout)
            status = self._status
            worker = self._worker if not self._active else None
        if worker is not None:
            worker.join(None if deadline is None else max(0.0, deadline - time.monotonic()))
        return status

    def progress(self) -> tuple[int, int]:
        """(진행한 tick, 전체 tick)."""
        with self._condition:
            return self._ticks, self._total_ticks

    def observation(self) -> ExecutionObservation | None:
        """마지막으로 끝난 tick의 값 묶음. 첫 tick 전에는 None이다."""
        return self._observation

    def result(self) -> KinematicReplayResult | PhysicsExecutionResult:
        """``COMPLETED``·``STOPPED``에서만. 그 밖은 ``INVALID_STATE``."""
        with self._condition:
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

    def _require_status(self, action: str, *allowed: ExecutionStatus) -> None:
        if self._status not in allowed:
            raise CoreError(ErrorCode.INVALID_STATE, f"{action}() is not allowed while {self._status.value}")

    def _run_in_background(self) -> None:
        if self._worker is None:
            worker = threading.Thread(target=self._worker_loop, name="motionlab-path-execution", daemon=True)
            worker.start()
            self._worker = worker
        self._status = ExecutionStatus.RUNNING
        self._condition.notify_all()

    def _worker_loop(self) -> None:
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: not self._active or (self._status is ExecutionStatus.RUNNING and self._driver is None)
                )
                if not self._active:
                    return
                self._driver = threading.current_thread()
            try:
                self._drive(None)
            except BaseException:
                # _drive가 결과에 오류를 기록한다. 호출자는 wait() 뒤 result()로 확인한다.
                return

    def _drive(self, remaining: int | None) -> ExecutionStatus:
        """호출 스레드가 tick을 독점하고, 제어 요청은 tick 경계에서 처리한다."""
        started = time.monotonic() - self._running_s
        while True:
            try:
                stopped = None
                if self._realtime_factor is not None and self._wakeup is None:
                    self._open_wakeup()
                if not self._started:
                    self._start()
                if self._ticks < self._total_ticks:
                    if self._physics is None:
                        self._tick()
                        self._tick_completed()
                    else:
                        stopped = self._physics_tick(self._physics)
                    if stopped is None and self._wakeup is not None:
                        self._wait_for_target(started, self._wakeup)
            except BaseException as exc:
                with self._condition:
                    self._running_s = time.monotonic() - started
                    message = exc.message if isinstance(exc, CoreError) else f"{type(exc).__name__}: {exc}"
                    code = exc.code if isinstance(exc, CoreError) else None
                    self._finish_stopped(StopReason.ERROR, message, code)
                    self._release_driver()
                raise

            if remaining is not None:
                remaining -= 1
            with self._condition:
                if stopped is not None:
                    self._finish_stopped(*stopped)
                elif self._stop_requested is not None:
                    self._finish_stopped(self._stop_requested)
                elif self._ticks >= self._total_ticks:
                    self._status = ExecutionStatus.COMPLETED
                elif self._pause_requested or remaining == 0:
                    self._status = ExecutionStatus.PAUSED
                else:
                    continue
                self._running_s = time.monotonic() - started
                self._release_driver()
                return self._status

    def _open_wakeup(self) -> None:
        wakeup = Wakeup()
        with self._condition:
            self._wakeup = wakeup
            if self._pause_requested or self._stop_requested is not None:
                wakeup.set()

    def _wake(self) -> None:
        if self._wakeup is not None:
            self._wakeup.set()

    def _wait_for_target(self, started: float, wakeup: Wakeup) -> None:
        """진행한 시뮬레이션 시간에 맞는 실제 시각까지 기다린다. 제어 요청이 오면 바로 끝난다."""
        assert self._realtime_factor is not None
        deadline = started + self._simulated_s() / self._realtime_factor
        while (remaining := deadline - time.monotonic()) > 0:
            if wakeup.wait(min(remaining, _MAX_WAIT_S)):
                return

    def _simulated_s(self) -> float:
        """끝난 tick까지 진행한 시뮬레이션(물리) 또는 경로(기구학) 시간."""
        if self._physics is not None:
            return self._ticks * self._timestep
        return self._observation.path_time_s if self._observation is not None else 0.0

    def _realtime_ratio(self) -> float | None:
        """실제 배율: 진행한 시간 / 그동안 실행 중이었던 실제 시간."""
        return self._simulated_s() / self._running_s if self._running_s > 0 else None

    def _wait_finished(self) -> None:
        """일시정지를 지나 실행이 끝나고 작업 스레드가 없어질 때까지 기다린다."""
        with self._condition:
            self._condition.wait_for(lambda: not self._active)
            worker = self._worker
        if worker is not None:
            worker.join()

    def _release_driver(self) -> None:
        if self._wakeup is not None:
            self._wakeup.close()
            self._wakeup = None
        self._driver = None
        self._pause_requested = False
        self._stop_requested = None
        self._condition.notify_all()

    def _terminate(self, reason: StopReason) -> None:
        """실행을 끝내고 호출 스레드가 tick 밖에 있으면 작업 스레드도 기다린다."""
        with self._condition:
            from_tick = self._driver is threading.current_thread()
            if from_tick and reason is not StopReason.USER_STOP:
                raise CoreError(ErrorCode.INVALID_STATE, "cannot reset or close the simulation from its replay tick")
            if self._active:
                if self._driver is None:
                    self._finish_stopped(reason)
                    self._condition.notify_all()
                elif self._stop_requested is None:
                    self._stop_requested = reason
                    self._wake()
                if from_tick:
                    return
                self._condition.wait_for(lambda: not self._active)
            worker = self._worker
        if worker is not None:
            worker.join()

    def _finish_stopped(self, reason: StopReason, message: str | None = None, code: ErrorCode | None = None) -> None:
        self._stop_reason, self._stop_message, self._error_code = reason, message, code
        self._status = ExecutionStatus.STOPPED

    def _start(self) -> None:
        """첫 tick 전: 첫 waypoint를 속도 0으로 적용하고 액추에이터 목표도 첫 waypoint로 둔다(spec FR-021)."""
        q0 = self._path.waypoints[0]
        self._sim._executor_apply(q0, actuator_targets=q0)
        if self._physics is not None:
            self._sim_time_end = self._sim.time()
            self._physics_start_positions = q0
        self._started = True

    def _tick_completed(self) -> None:
        with self._condition:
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
        self._observation = ExecutionObservation(
            tick=index + 1, total_ticks=self._total_ticks, path_time_s=path_time, sim_time_s=self._initial_time_s,
            positions=q, velocities=np.zeros(JOINT_COUNT), check=check,
        )

    def _physics_tick(self, physics: PhysicsSettings) -> tuple[StopReason, str] | None:
        step = self._ticks + 1
        ref = reference_at(self._path, self._timetable, step * self._timestep)
        sim_time, numerical_error = self._sim._executor_step(ref)
        if math.isfinite(sim_time):
            self._sim_time_end = sim_time
        if numerical_error:
            with self._condition:
                self._ticks += 1
            return StopReason.NUMERICAL_ERROR, "MuJoCo reported a numerical error"

        self._tick_completed()
        state = self._sim.joint_state()
        if not all(np.isfinite(value).all() for value in (state.positions, state.velocities, state.accelerations, state.sim_time)):
            return StopReason.NUMERICAL_ERROR, "non-finite physics state"

        contact = next((c for c in self._sim.contacts() if c.category != ALLOWED_CONTACT_CATEGORY), None)
        ref_tcp = self._sim.kinematics.tcp_pose(ref)
        tcp = self._sim.kinematics.tcp_pose()
        position_error, rotation_error = _pose_error_poses(ref_tcp, tcp)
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
        self._observation = ExecutionObservation(
            tick=step, total_ticks=self._total_ticks,
            path_time_s=min(step * self._timestep, self._timetable.duration_s), sim_time_s=sample.sim_time_s,
            positions=sample.positions, velocities=sample.velocities, ref_positions=ref, joint_error=joint_error,
            ref_tcp=ref_tcp, tcp_position_error_m=position_error, tcp_rotation_error_rad=rotation_error,
        )
        np.maximum(self._max_joint_error, np.abs(joint_error), out=self._max_joint_error)
        self._joint_error_squares += joint_error**2
        self._max_tcp_position_error = max(self._max_tcp_position_error, position_error)
        self._max_tcp_rotation_error = max(self._max_tcp_rotation_error, rotation_error)
        if step % physics.record_every_steps == 0:
            self._physics_samples.append(sample)
        if contact is not None:
            self._forbidden_contact = ForbiddenContact(sample.sim_time_s, step, contact)
            return StopReason.FORBIDDEN_CONTACT, f"{contact.geom1} / {contact.geom2}"
        return None

    def _build_physics_result(self, physics: PhysicsSettings) -> PhysicsExecutionResult:
        samples = tuple(self._physics_samples)
        last_sample = self._last_physics_sample
        # 표본 없이 중단하면 첫 tick 전의 실제 자세를 사용한다.
        final_positions = self._physics_start_positions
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
        if self._path.purpose is PathPurpose.NORMAL and not self._path.provenance.awaiting_approval:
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
