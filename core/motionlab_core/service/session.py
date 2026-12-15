"""현재 장면과 로봇 상태의 소유자 (specs/003-windows-integration/data-model.md §SessionState, §StateSnapshot)."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from motionlab_protocol.messages import ProtocolCode

from ..config import load_collision_policy, load_tolerances
from ..contracts import JointState, Obstacle, PairDistance, StateCheckResult
from ..errors import ErrorCode
from ..scene import parse_scene_definition
from ..simulation import Simulation
from ..transforms import quat_to_rpy, rpy_to_quat
from .catalog import Catalog, RequestError
from .config import ServiceConfig


class Session:
    """Owns the only ``Simulation``.

    ``lock`` keeps every message consistent with one scene. The server also holds it while it queues the messages of a
    command, so no state of the new scene can be sent before them.
    """

    def __init__(self, config: ServiceConfig, catalog: Catalog) -> None:
        self.catalog = catalog
        self.tolerances = load_tolerances(config.tolerances)
        entry = catalog.scene(config.initial_scene)
        self.lock = threading.RLock()
        self._seq = 0
        self._scene_key = entry.key
        self._edited = False
        self.simulation = Simulation(entry.definition, collision_policy=load_collision_policy(config.collision_policy))

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        with self.lock:
            self.simulation.close()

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
                case _:
                    raise RequestError(ProtocolCode.UNKNOWN_COMMAND, f"unknown command {name!r}", "name")
            return True

    def _require_scene(self, scene_id: str) -> None:
        current = str(self.simulation.scene.scene_id)
        if scene_id != current:
            raise RequestError(ErrorCode.MODEL_SCENE_MISMATCH,
                               f"the command is for scene {scene_id!r}, but the current scene is {current!r}",
                               "scene_id")

    def _select_scene(self, key: str) -> None:
        entry = self.catalog.scene(key)
        self.simulation.switch_scene(entry.definition)
        self._scene_key, self._edited = entry.key, False

    def _edit_obstacle(self, args: dict[str, Any]) -> None:
        """Switch to the edited definition, then put the same joints back (research R9)."""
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
        simulation.switch_scene(edited)
        self._edited = True
        self._set_joints(positions)

    def _set_joints(self, positions: Any) -> None:
        scene = self.simulation.scene
        self.simulation.set_joint_state(JointState(scene.model_id, scene.scene_id, positions))

    def scene_message(self) -> dict[str, Any]:
        with self.lock:
            scene = self.simulation.scene
            initial = scene.definition.initial_joint_positions
            return dict(
                type="scene", scene_key=self._scene_key, scene_id=str(scene.scene_id), edited=self._edited,
                definition=dict(
                    name=scene.definition.name, base_proxy=scene.definition.base_proxy,
                    obstacles=[_obstacle(obstacle) for obstacle in scene.definition.obstacles],
                    initial_joint_positions=None if initial is None else initial.tolist(),
                ),
            )

    def snapshot(self) -> dict[str, Any]:
        """Build the next state message. Every value derives from one copied joint state."""
        with self.lock:
            state = self.simulation.joint_state()
            tcp = self.simulation.kinematics.tcp_pose(state.positions)
            check = self.simulation.collision.check_state(state.positions)
            self._seq += 1
            return dict(
                type="snapshot", seq=self._seq, captured_at=datetime.now(timezone.utc).isoformat(),
                model_id=str(state.model_id), scene_id=str(state.scene_id), sim_time_s=state.sim_time,
                positions=state.positions.tolist(), velocities=state.velocities.tolist(),
                tcp=dict(position=tcp.position.tolist(), quaternion=tcp.quaternion.tolist(),
                         rpy=list(quat_to_rpy(tcp.quaternion))),
                check=_check(check), execution=None,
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


def _pair(pair: PairDistance) -> dict[str, Any]:
    return dict(geom1=pair.geom1, geom2=pair.geom2, category=pair.category.value, distance=pair.distance)


def _check(check: StateCheckResult) -> dict[str, Any]:
    return dict(
        verdict=check.verdict.value, violations=[_pair(pair) for pair in check.violations],
        min_distance=None if check.min_distance is None else _pair(check.min_distance),
        incomplete_reason=None if check.incomplete_reason is None else check.incomplete_reason.value,
    )
