"""현재 장면과 로봇 상태의 소유자 (specs/003-windows-integration/data-model.md §SessionState, §StateSnapshot)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from motionlab_protocol.messages import ProtocolCode

from ..config import load_collision_policy, load_tolerances
from ..contracts import ExecutionStatus, JointState, Obstacle, ReplayMode, StateCheckResult
from ..errors import CoreError, ErrorCode
from ..replay_run import _read_input
from ..scene import parse_scene_definition
from ..simulation import Simulation
from ..transforms import quat_to_rpy, rpy_to_quat
from .catalog import Catalog, RequestError
from .config import ServiceConfig
from .runs import Run, RunSettings, pair_message


class Session:
    """Owns the only ``Simulation``.

    ``lock`` keeps every message consistent with one scene. The server also holds it while it queues the messages of a
    command, so no state of the new scene can be sent before them.

    The records of an ended run are written without the lock. Commands that need the run to be over wait for them while
    holding it, so nothing on that side may take the lock before the records are complete.
    """

    def __init__(self, config: ServiceConfig, catalog: Catalog) -> None:
        self.catalog = catalog
        self.tolerances = load_tolerances(config.tolerances)
        if self.tolerances.windows_tcp_position_m is None:  # optional for headless runs, but the app needs it
            raise CoreError(ErrorCode.INVALID_CONFIG, f"{config.tolerances} has no windows group", field="windows")
        entry = catalog.scene(config.initial_scene)
        self.lock = threading.RLock()
        self._seq = 0
        self._scene_key = entry.key
        self._edited = False
        policy = _read_input(config.collision_policy, ErrorCode.INVALID_CONFIG)
        self._run: Run | None = None  # the active or the last one
        self._settings = RunSettings(config, self.tolerances, policy)
        self.last_result: dict[str, Any] | None = None
        self.on_result: Callable[[], None] = lambda: None  # called with the lock held when ``last_result`` is new
        self.simulation = Simulation(
            entry.definition, collision_policy=load_collision_policy(config.collision_policy, content=policy))

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        """Stop and record an active run, then release the simulation."""
        with self.lock:
            self.simulation.close()
            run = self._run
        if run is not None:
            run.join()

    @property
    def running(self) -> bool:
        run = self._run
        return run is not None and run.execution.status is ExecutionStatus.RUNNING

    def execution_status(self) -> str | None:
        run = self._run
        return None if run is None else run.execution.status.value

    @property
    def next_seq(self) -> int:
        """``seq`` of the next state."""
        return self._seq + 1

    def apply(self, name: str, args: dict[str, Any]) -> bool:
        """Apply one command whole, or raise ``CoreError``/``RequestError`` and change nothing.

        Returns whether the scene message changed.
        """
        with self.lock:
            match name:
                case "select_scene":
                    self._select_scene(args["key"])
                case "edit_obstacle":
                    self._require_scene(args["scene_id"])
                    self._edit_obstacle(args)
                case "set_joints":
                    self._require_scene(args["scene_id"])
                    self._set_joints(args["positions"])
                    return False
                case "start":
                    self._start(args["path_id"], ReplayMode(args["mode"]))
                    return False
                case "pause":
                    self._require_run("pause").pause("USER")
                    return False
                case "resume":
                    self._require_run("resume").resume()
                    return False
                case "stop":
                    self._require_run("stop").stop()
                    return False
                case "reset":
                    self.simulation.reset()
                    return False
                case _:
                    raise RequestError(ProtocolCode.UNKNOWN_COMMAND, f"unknown command {name!r}", "name")
            return True

    def disconnected(self, reason: str) -> None:
        """The app is gone: pause an active run. Nothing else changes."""
        with self.lock:
            if self._run is not None and self._run.active:
                self._run.disconnected(reason)

    def reconnected(self) -> None:
        """An app is ready for commands. A paused run stays paused."""
        with self.lock:
            if self._run is not None:
                self._run.reconnected()

    def _require_scene(self, scene_id: str) -> None:
        current = str(self.simulation.scene.scene_id)
        if scene_id != current:
            raise RequestError(ErrorCode.MODEL_SCENE_MISMATCH,
                               f"the command is for scene {scene_id!r}, but the current scene is {current!r}",
                               "scene_id")

    # Execution

    def _start(self, path_id: str, mode: ReplayMode) -> None:
        self._require_no_active_run("start")
        self._settle()
        entry = self.catalog.path(path_id)
        simulation = self.simulation
        before = simulation.snapshot()
        try:
            if mode is ReplayMode.PHYSICS:
                simulation.reset()  # a headless run also starts at time 0 (research R6)
            run = Run(self._settings, simulation, entry, mode)
        except BaseException:
            simulation.restore(before)
            raise
        self._run = run
        run.start(self._publish)

    def _require_run(self, action: str) -> Run:
        if self._run is None:
            raise CoreError(ErrorCode.INVALID_STATE, f"{action} needs an execution, and there is none")
        return self._run

    def _require_no_active_run(self, action: str) -> None:
        if self._run is not None and self._run.active:
            raise CoreError(ErrorCode.INVALID_STATE,
                            f"{action} is not allowed while the execution is {self.execution_status()}")

    def _settle(self) -> None:
        """Wait until the ended run is recorded, and report its result before anything replaces it."""
        if self._run is not None:
            self._run.wait_recorded()
            self._publish(self._run)

    def _publish(self, run: Run) -> None:
        with self.lock:
            if run.published:
                return
            run.published = True
            if run.result is not None:
                self.last_result = run.result
                self.on_result()

    def _forget_run(self) -> None:
        self._run = self.last_result = None

    # Scene and joints

    def _select_scene(self, key: str) -> None:
        entry = self.catalog.scene(key)
        self._require_no_active_run("select_scene")
        self._settle()
        self.simulation.switch_scene(entry.definition)
        self._scene_key, self._edited = entry.key, False
        self._forget_run()

    def _edit_obstacle(self, args: dict[str, Any]) -> None:
        """Switch to the edited definition, then put the same joints back (research R9)."""
        self._require_no_active_run("edit_obstacle")
        simulation = self.simulation
        definition = simulation.scene.definition
        if all(obstacle.name != args["name"] for obstacle in definition.obstacles):
            raise RequestError(ProtocolCode.NOT_FOUND, f"the scene has no editable obstacle {args['name']!r}", "name")
        initial = definition.initial_joint_positions
        edited = parse_scene_definition(dict(
            name=definition.name, base_proxy=definition.base_proxy,
            initial_joint_positions=None if initial is None else initial.tolist(),
            obstacles=[_definition(obstacle, args if obstacle.name == args["name"] else None)
                       for obstacle in definition.obstacles],
        ))
        positions = simulation.joint_state().positions
        # Checks the joint limits before anything changes: physics may leave a joint slightly past its limit.
        simulation.kinematics.tcp_pose(positions)
        self._settle()
        simulation.switch_scene(edited)
        # Editing back to the listed values gives the listed scene again.
        self._edited = str(simulation.scene.scene_id) != self.catalog.scene(self._scene_key).scene_id
        self._forget_run()
        self._set_joints(positions)

    def _set_joints(self, positions: Any) -> None:
        scene = self.simulation.scene
        self.simulation.set_joint_state(JointState(scene.model_id, scene.scene_id, positions))

    def scene_message(self) -> dict[str, Any]:
        with self.lock:
            scene = self.simulation.scene
            initial = scene.definition.initial_joint_positions
            entry = self.catalog.scene(self._scene_key)
            return dict(
                type="scene", scene_key=self._scene_key, scene_id=str(scene.scene_id), edited=self._edited,
                definition=dict(
                    name=scene.definition.name, base_proxy=scene.definition.base_proxy,
                    obstacles=[_obstacle(obstacle) for obstacle in scene.definition.obstacles],
                    initial_joint_positions=None if initial is None else initial.tolist(),
                ),
                # specs/005-benchmark-case-generation/contracts/catalog-protocol.md §scene 메시지
                case=entry.case, appearance=dict(entry.appearance or {}),
            )

    def snapshot(self) -> dict[str, Any]:
        """Build the next state message. Every value derives from one copied joint state."""
        with self.lock:
            run, scene = self._run, self.simulation.scene
            # The status first: an ended execution then always comes with its last tick.
            status = None if run is None else run.execution.status
            seen = None if run is None else run.execution.observation()
            if run is not None and run.active and seen is not None:
                state = seen
                sim_time, check = seen.sim_time_s, seen.check
            else:
                state = self.simulation.joint_state()
                sim_time, check = state.sim_time, None
            tcp = self.simulation.kinematics.observed_tcp_pose(state.positions)
            if check is None:
                check = self.simulation.collision.check_observed_state(state.positions)
            self._seq += 1
            return dict(
                type="snapshot", seq=self._seq, captured_at=datetime.now(timezone.utc).isoformat(),
                model_id=str(scene.model_id), scene_id=str(scene.scene_id), sim_time_s=sim_time,
                positions=state.positions.tolist(), velocities=state.velocities.tolist(),
                tcp=dict(position=tcp.position.tolist(), quaternion=tcp.quaternion.tolist(),
                         rpy=list(quat_to_rpy(tcp.quaternion))),
                check=_check(check), execution=None if run is None else run.info(status, seen),
            )


def _definition(obstacle: Obstacle, edit: dict[str, Any] | None) -> dict[str, Any]:
    data = dict(name=obstacle.name, shape=obstacle.shape.value, position=obstacle.position.tolist(),
                orientation=obstacle.orientation.tolist(), size=obstacle.size.tolist())
    if edit is not None:
        data.update(position=edit["position"], size=edit["size"])
        # An untouched orientation keeps its quaternion instead of a rounded round trip.
        if edit["orientation_rpy"] != list(quat_to_rpy(obstacle.orientation)):
            data["orientation"] = rpy_to_quat(*edit["orientation_rpy"]).tolist()
    return data


def _obstacle(obstacle: Obstacle) -> dict[str, Any]:
    return dict(name=obstacle.name, shape=obstacle.shape.value, position=obstacle.position.tolist(),
                orientation=obstacle.orientation.tolist(), orientation_rpy=list(quat_to_rpy(obstacle.orientation)),
                size=obstacle.size.tolist())


def _check(check: StateCheckResult) -> dict[str, Any]:
    return dict(
        verdict=check.verdict.value, violations=[pair_message(pair) for pair in check.violations],
        min_distance=None if check.min_distance is None else pair_message(check.min_distance),
        incomplete_reason=None if check.incomplete_reason is None else check.incomplete_reason.value,
    )
