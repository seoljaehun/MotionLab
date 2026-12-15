"""현재 장면과 로봇 상태의 소유자 (specs/003-windows-integration/data-model.md §SessionState, §StateSnapshot)."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from ..config import load_collision_policy, load_tolerances
from ..contracts import Obstacle, PairDistance, StateCheckResult
from ..simulation import Simulation
from ..transforms import quat_to_rpy
from .catalog import Catalog
from .config import ServiceConfig


class Session:
    """Owns the only ``Simulation``. The lock keeps every message consistent with one scene."""

    def __init__(self, config: ServiceConfig, catalog: Catalog) -> None:
        self.catalog = catalog
        self.tolerances = load_tolerances(config.tolerances)
        entry = catalog.scene(config.initial_scene)
        self._lock = threading.RLock()
        self._seq = 0
        self._scene_key = entry.key
        self._edited = False
        self.simulation = Simulation(entry.definition, collision_policy=load_collision_policy(config.collision_policy))

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        with self._lock:
            self.simulation.close()

    def scene_message(self) -> dict[str, Any]:
        with self._lock:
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
        with self._lock:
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
