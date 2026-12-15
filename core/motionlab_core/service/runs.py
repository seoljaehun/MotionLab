"""화면에서 시작한 경로 실행 하나와 그 기록 (specs/003-windows-integration/contracts/service.md §실행 기록)."""

from __future__ import annotations

import csv
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

import numpy as np
import yaml

from ..config import Tolerances
from ..contracts import (
    ExecutionObservation,
    ExecutionStatus,
    KinematicReplayResult,
    PairDistance,
    PhysicsExecutionResult,
    PhysicsSettings,
    ReplayMode,
)
from ..errors import CoreError, ErrorCode
from ..paths import load_path
from ..recording import _RSS_SAMPLE_EVERY, ResourceMeter, _cell, utc_now
from ..replay_run import ReplayConfig, ReplayRecording, _read_input
from ..simulation import Simulation
from .catalog import CatalogPath
from .config import ServiceConfig

REALTIME_FACTOR = 1.0  # spec FR-021
ACTIVE = (ExecutionStatus.READY, ExecutionStatus.RUNNING, ExecutionStatus.PAUSED)
_EVENT_COLUMNS = ("at_utc", "event", "reason", "tick", "sim_time_s", "path_time_s")
_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunSettings:
    """What every run of one session shares."""

    config: ServiceConfig
    tolerances: Tolerances
    policy_bytes: bytes  # the collision policy that the simulation uses


class Run:
    """An execution in real time, recorded by its own thread once it has ended."""

    def __init__(self, settings: RunSettings, simulation: Simulation, entry: CatalogPath, mode: ReplayMode) -> None:
        """Prepare everything. On an error nothing is left active and the caller restores the simulation."""
        path_bytes = _read_input(entry.file, ErrorCode.INVALID_PATH)
        path = load_path(entry.file, content=path_bytes)
        if path.path_id != entry.path_id:
            raise CoreError(ErrorCode.INVALID_PATH, f"{entry.file} now defines {path.path_id!r}", field="path_id")
        replay = _replay_config(settings, entry.file, mode)
        meter = ResourceMeter()

        def on_tick(tick: int) -> None:
            if tick % _RSS_SAMPLE_EVERY == 0:
                meter.sample()

        self.mode = mode
        self.pause_cause: str | None = None
        self.result: dict[str, Any] | None = None  # ExecutionResult, once recorded
        self.published = False
        self._simulation = simulation
        self._start_time_s = simulation.time()
        self._event_error: CoreError | None = None
        self._recorded = threading.Event()
        self._thread: threading.Thread | None = None
        self.execution = simulation.new_execution(
            path, mode, timetable_rule=replay.timetable, physics=replay.physics, on_tick=on_tick,
            realtime_factor=REALTIME_FACTOR)
        try:
            self._recording = ReplayRecording.begin(
                replay, simulation, self.execution, path_bytes=path_bytes, policy_bytes=settings.policy_bytes,
                meter=meter)
            try:
                self._events = _open_events(self._recording.recorder.run_dir / "events.csv")
                try:
                    self._write_event("START")
                except BaseException:
                    self._events.close()
                    raise
            except BaseException:
                self._recording.recorder.close()
                raise
        except BaseException:
            self.execution.stop()
            raise

    @property
    def run_id(self) -> str:
        return self._recording.recorder.run_id

    @property
    def active(self) -> bool:
        return self.execution.status in ACTIVE

    def start(self, on_recorded: Callable[[Run], None]) -> None:
        """Run in the background. ``on_recorded`` is called from another thread after the records are written."""

        def record() -> None:
            self.execution._wait_finished()
            try:
                self._record()
            except Exception:
                _LOG.exception("cannot summarize run %s", self.run_id)
            finally:
                self._recorded.set()
            on_recorded(self)

        self._thread = threading.Thread(target=record, name="motionlab-service-run", daemon=True)
        self.execution.start()
        self._thread.start()

    def wait_recorded(self) -> None:
        self._recorded.wait()

    def join(self) -> None:
        if self._thread is not None:
            self._thread.join()

    # Control (specs/002-benchmark-path-execution/contracts/replay-api.md)

    def pause(self, cause: str) -> None:
        was_running = self.execution.status is ExecutionStatus.RUNNING
        self.execution.pause()
        if was_running and self.execution.status is ExecutionStatus.PAUSED:
            self.pause_cause = cause
            self.log_event("PAUSE", cause)

    def resume(self) -> None:
        self.execution.resume()
        self.pause_cause = None
        self.log_event("RESUME")

    def stop(self) -> None:
        self.execution.stop()

    def disconnected(self, reason: str) -> None:
        """Hold the run until a user resumes or stops it (spec FR-026). A run that has just ended stays untouched."""
        was_running = self.execution.status is ExecutionStatus.RUNNING
        try:
            self.execution.pause()
        except CoreError:
            return  # ended meanwhile
        # Only a paused run cannot end now, and so close its event file.
        if self.execution.status is not ExecutionStatus.PAUSED:
            return
        self.log_event("DISCONNECTED", reason)
        if was_running:
            self.pause_cause = "CONNECTION_LOST"
            self.log_event("PAUSE", self.pause_cause)

    def reconnected(self) -> None:
        if self.execution.status is ExecutionStatus.PAUSED:
            self.log_event("RECONNECTED")

    # Messages

    def info(self, status: ExecutionStatus, seen: ExecutionObservation | None) -> dict[str, Any]:
        """ExecutionInfo (data-model.md) of one observed tick."""
        stop_reason = self.execution._stop_reason
        paused = status is ExecutionStatus.PAUSED
        info = dict(
            run_id=self.run_id, path_id=self.execution.path.path_id, mode=self.mode.value, status=status.value,
            stop_reason=None if stop_reason is None else stop_reason.value,
            pause_cause=self.pause_cause if paused else None,
            tick=0 if seen is None else seen.tick, total_ticks=self.execution.progress()[1],
            path_time_s=0.0 if seen is None else seen.path_time_s, duration_s=self.execution.timetable.duration_s,
        )
        if self.mode is ReplayMode.PHYSICS:
            info.update(
                ref_positions=None if seen is None else seen.ref_positions.tolist(),
                joint_error=None if seen is None else seen.joint_error.tolist(),
                ref_tcp_position=None if seen is None else seen.ref_tcp.position.tolist(),
                tcp_position_error_m=None if seen is None else seen.tcp_position_error_m,
            )
        return info

    # Records

    def log_event(self, event: str, reason: str = "") -> None:
        """Keep running when the event cannot be written; the result then reports the failure."""
        try:
            self._write_event(event, reason)
        except CoreError as exc:
            self._event_error = self._event_error or exc

    def _write_event(self, event: str, reason: str = "") -> None:
        seen = self.execution.observation()
        values = (0, self._start_time_s, 0.0) if seen is None else (seen.tick, seen.sim_time_s, seen.path_time_s)
        try:
            csv.writer(self._events).writerow((utc_now(), event, reason, *map(_cell, values)))
            self._events.flush()
        except (OSError, ValueError) as exc:  # ValueError: the file is already closed
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot write events.csv: {exc}") from exc

    def _record(self) -> None:
        result = self.execution.result()
        ratio = self.execution._realtime_ratio()
        parts = [result.status.value]
        if result.stop_reason is not None:
            parts.append(result.stop_reason.value)
        if ratio is not None:
            parts.append(f"realtime_ratio={ratio:.6f}")
        self.log_event("END", ";".join(parts))
        error: BaseException | None = None
        try:
            self._events.close()
            self._recording.finish(resources_released=True)  # the execution thread has ended
            error = self._recording.failure
        except (OSError, CoreError) as exc:
            error = exc
        error = self._event_error or error
        self.result = _result_message(self.run_id, result, str(self._recording.recorder.run_dir), error)


def _open_events(file: Path) -> IO[str]:
    try:
        stream = file.open("w", newline="", encoding="utf-8")
        csv.writer(stream).writerow(_EVENT_COLUMNS)
        return stream
    except OSError as exc:
        raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot open events.csv: {exc}") from exc


def _replay_config(settings: RunSettings, path: Path, mode: ReplayMode) -> ReplayConfig:
    """Headless settings of the same run. Their text becomes ``config.yaml``, so that file repeats the run."""
    config, tolerances = settings.config, settings.tolerances
    rule = config.timetable
    physics = PhysicsSettings(tolerances.replay_settle_s, tolerances.replay_final_reach_tolerance_rad)
    text = yaml.safe_dump(dict(
        path=str(path), mode=mode.value.lower(), collision_policy=str(config.collision_policy),
        tolerances=str(config.tolerances), output_dir=str(config.output_dir),
        timetable=dict(rule=rule.rule, max_joint_speed_rad_s=rule.max_joint_speed_rad_s,
                       min_segment_s=rule.min_segment_s),
        settle_s=physics.settle_s, final_reach_tolerance_rad=physics.final_reach_tolerance_rad,
        record_every_steps=physics.record_every_steps,
    ), sort_keys=False, allow_unicode=True)
    return ReplayConfig(
        path=path, mode=mode, collision_policy=config.collision_policy, tolerances=config.tolerances,
        output_dir=config.output_dir, timetable=rule, physics=physics, samples=True, timeseries=True, seed=0,
        source=Path("config.yaml"), _source_bytes=text.encode("utf-8"),
    )


def pair_message(pair: PairDistance) -> dict[str, Any]:
    return dict(geom1=pair.geom1, geom2=pair.geom2, category=pair.category.value, distance=pair.distance)


def _result_message(run_id: str, result: KinematicReplayResult | PhysicsExecutionResult, record_dir: str,
                    error: BaseException | None) -> dict[str, Any]:
    """ExecutionResult (data-model.md), including the outcome that the screen shows."""
    kinematic = isinstance(result, KinematicReplayResult)
    if error is not None:
        outcome = "RECORD_FAILED"
    elif result.status is ExecutionStatus.STOPPED:
        outcome = "STOPPED"
    else:
        outcome = (result.verdict if kinematic else result.acceptance).value
    message = dict(
        type="result", run_id=run_id, path_id=result.path_id, scene_id=str(result.scene_id),
        mode=(ReplayMode.KINEMATIC if kinematic else ReplayMode.PHYSICS).value, status=result.status.value,
        stop_reason=None if result.stop_reason is None else result.stop_reason.value,
        stop_message=result.stop_message, error_code=None if result.error_code is None else result.error_code.value,
        record_dir=record_dir, outcome=outcome, record_error=None if error is None else dict(
            code=error.code.value if isinstance(error, CoreError) else ErrorCode.RECORD_WRITE_FAILED.value,
            message=error.message if isinstance(error, CoreError) else f"{type(error).__name__}: {error}"),
    )
    if kinematic:
        first = result.first_invalid
        message.update(
            verdict=result.verdict.value, sample_count=len(result.samples), invalid_count=len(result.invalid_indices),
            first_invalid=None if first is None else dict(
                index=first.index, segment=first.segment, s=first.s, path_time_s=first.path_time_s,
                violations=[pair_message(pair) for pair in first.violations]),
        )
    else:
        tracking = result.tracking_summary
        contact = next(iter(result.forbidden_contacts), None)
        message.update(
            acceptance=result.acceptance.value, acceptance_reasons=[reason.value for reason in result.acceptance_reasons],
            final_error_max_rad=float(np.max(np.abs(result.final_error))),
            final_reach_tolerance_rad=result.final_reach_tolerance_rad,
            forbidden_contact=None if contact is None else dict(
                geom1=contact.contact.geom1, geom2=contact.contact.geom2, sim_time_s=contact.sim_time_s),
            max_joint_error_rad=None if tracking is None else float(np.max(tracking.max_abs_joint_error)),
        )
    return message
