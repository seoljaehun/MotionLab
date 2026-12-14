"""시뮬레이션 수명주기와 상태 (docs/architecture.md C01·C07, research R7, data-model §시뮬레이션 상태).

- 상태는 ``PAUSED``(로드·reset 직후 포함)와 ``RUNNING`` 두 가지다.
- ``run()``은 백그라운드 스레드에서 step을 반복하고 ``pause()``는 그 스레드를 멈추고 기다린다.
- MjData를 만지는 모든 변경과 조회는 lock 안에서 하며, 조회 결과는 복사본이다.
- ``step``·``reset``·관절 상태 적용·snapshot 복원·장면 전환은 ``PAUSED``에서만 허용한다(그 밖은 INVALID_STATE).
- 장면 전환은 새 장면을 끝까지 합성한 뒤에 모델·데이터·기구학을 한꺼번에 바꾼다. 합성이 실패하면 기존 장면과
  상태가 그대로 남는다.
"""

from __future__ import annotations

import math
import threading
import time as _wallclock
from typing import Any

import mujoco
import numpy as np

from .collision import CollisionChecker
from .config import load_collision_policy
from .contracts import JOINT_COUNT, JointState, SceneDefinition, SimulationSnapshot, SimulationStatus
from .errors import CoreError, ErrorCode
from .kinematics import Kinematics
from .scene import ComposedScene, Scene, compose_scene
from .validation import check_finite, check_ids, check_joint_positions, check_vector

__all__ = ["Simulation"]

# research R7: snapshot은 전체 적분 상태(구동 입력·외력·warmstart 포함)
_STATE_SPEC = mujoco.mjtState.mjSTATE_INTEGRATION


class Simulation:
    """원본 UR5e + 장면의 시뮬레이션. 컨텍스트 매니저로 쓰면 종료 시 ``close()``한다."""

    def __init__(self, scene: SceneDefinition) -> None:
        _require_definition(scene)
        composed = compose_scene(scene)
        self._collision_policy = load_collision_policy()  # 정책 값은 설정 한 곳(collision-policy §설정 값)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._status = SimulationStatus.PAUSED
        with self._lock:
            self._install_locked(composed)

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def scene(self) -> Scene:
        return self._scene

    @property
    def status(self) -> SimulationStatus:
        return self._status

    @property
    def timestep(self) -> float:
        return self._info.timestep

    @property
    def kinematics(self) -> Kinematics:
        """진단 계산: 링크·TCP Pose와 Jacobian. 시뮬레이션 상태를 바꾸지 않는다(research R8)."""
        return self._kinematics

    @property
    def collision(self) -> CollisionChecker:
        """충돌·유효 판정. 판정 전용 데이터를 쓰므로 시뮬레이션 상태를 바꾸지 않는다(collision-policy)."""
        return self._collision

    # ------------------------------------------------------------------
    # 수명주기
    # ------------------------------------------------------------------

    def step(self, n: int = 1) -> None:
        if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1:
            raise CoreError(ErrorCode.INVALID_INPUT, f"n must be an integer ≥ 1, got {n!r}", field="n")
        with self._lock:
            self._require_paused("step")
            for _ in range(int(n)):
                mujoco.mj_step(self._model, self._data)

    def run(self, realtime_factor: float | None = None) -> None:
        """백그라운드 연속 실행. ``realtime_factor``가 None이면 최대 속도, 아니면 벽시계 대비 배속."""
        if realtime_factor is not None:
            if isinstance(realtime_factor, bool) or not isinstance(realtime_factor, (int, float)):
                raise CoreError(ErrorCode.INVALID_INPUT, "realtime_factor must be a number", field="realtime_factor")
            if not math.isfinite(realtime_factor) or realtime_factor <= 0:
                raise CoreError(
                    ErrorCode.INVALID_INPUT,
                    f"realtime_factor must be finite and > 0, got {realtime_factor!r}",
                    field="realtime_factor",
                )
        with self._lock:
            self._require_paused("run")
            self._stop.clear()
            self._status = SimulationStatus.RUNNING
            self._thread = threading.Thread(
                target=self._run_loop,
                args=(None if realtime_factor is None else float(realtime_factor),),
                name="motionlab-sim-run",
                daemon=True,
            )
            self._thread.start()

    def pause(self) -> None:
        """실행 스레드를 멈추고 끝날 때까지 기다린다. ``PAUSED``에서는 아무 일도 하지 않는다."""
        thread = self._thread
        if thread is None:
            return
        self._stop.set()
        thread.join()  # 스레드가 lock을 잡아야 끝나므로 lock 밖에서 기다린다
        with self._lock:
            if self._thread is thread:
                self._thread = None
                self._status = SimulationStatus.PAUSED

    def reset(self) -> None:
        """장면 초기 상태로 되돌린다(data-model §SimulationSnapshot의 reset 결과)."""
        with self._lock:
            self._require_paused("reset")
            self._reset_locked()

    def switch_scene(self, scene: SceneDefinition) -> None:
        """다른 장면으로 바꾸고 그 장면의 초기 상태로 reset한다(core-api). ``PAUSED``에서만."""
        _require_definition(scene)
        with self._lock:
            self._require_paused("switch_scene")
            composed = compose_scene(scene)  # 실패하면 아무것도 바꾸지 않는다
            self._install_locked(composed)

    def close(self) -> None:
        """실행 스레드를 멈춘다. 여러 번 불러도 된다."""
        self.pause()

    def __enter__(self) -> Simulation:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # 상태
    # ------------------------------------------------------------------

    def time(self) -> float:
        with self._lock:
            return float(self._data.time)

    def joint_state(self) -> JointState:
        with self._lock:
            d = self._data
            return JointState(
                model_id=self._scene.model_id,
                scene_id=self._scene.scene_id,
                positions=d.qpos[self._qpos_adr],
                velocities=d.qvel[self._dof_adr],
                accelerations=d.qacc[self._dof_adr],
                sim_time=float(d.time),
            )

    def set_joint_state(self, state: JointState) -> None:
        """관절 위치·속도를 적용한다(속도가 없으면 0). 시간은 바꾸지 않고 파생값을 갱신한다."""
        if not isinstance(state, JointState):
            raise CoreError(ErrorCode.INVALID_INPUT, f"expected JointState, got {type(state).__name__}")
        with self._lock:
            self._require_paused("set_joint_state")
            check_ids(
                state.model_id,
                state.scene_id,
                expected_model_id=self._scene.model_id,
                expected_scene_id=self._scene.scene_id,
            )
            q = check_joint_positions(state.positions, self._info.joint_ranges, name="positions")
            if state.velocities is None:
                qd = np.zeros(JOINT_COUNT)
            else:
                qd = check_vector(state.velocities, JOINT_COUNT, name="velocities")
            self._data.qpos[self._qpos_adr] = q
            self._data.qvel[self._dof_adr] = qd
            mujoco.mj_forward(self._model, self._data)

    def snapshot(self) -> SimulationSnapshot:
        with self._lock:
            state = np.empty(self._state_size)
            mujoco.mj_getState(self._model, self._data, state, _STATE_SPEC)
            return SimulationSnapshot(
                model_id=self._scene.model_id,
                scene_id=self._scene.scene_id,
                sim_time=float(self._data.time),
                physics_state=state,
            )

    def restore(self, snap: SimulationSnapshot) -> None:
        if not isinstance(snap, SimulationSnapshot):
            raise CoreError(ErrorCode.INVALID_INPUT, f"expected SimulationSnapshot, got {type(snap).__name__}")
        with self._lock:
            self._require_paused("restore")
            check_ids(
                snap.model_id,
                snap.scene_id,
                expected_model_id=self._scene.model_id,
                expected_scene_id=self._scene.scene_id,
            )
            if snap.physics_state.shape != (self._state_size,):
                raise CoreError(
                    ErrorCode.DIMENSION_MISMATCH,
                    f"expected physics_state length {self._state_size}, got {snap.physics_state.shape}",
                    field="physics_state",
                )
            check_finite(snap.physics_state, name="physics_state")
            mujoco.mj_setState(self._model, self._data, np.array(snap.physics_state), _STATE_SPEC)
            mujoco.mj_forward(self._model, self._data)

    # ------------------------------------------------------------------
    # 내부
    # ------------------------------------------------------------------

    def _copy_qpos(self) -> np.ndarray:
        """진단 계산용 현재 qpos 복사본."""
        with self._lock:
            return self._data.qpos.copy()

    def _require_paused(self, action: str) -> None:
        if self._status is not SimulationStatus.PAUSED:
            raise CoreError(ErrorCode.INVALID_STATE, f"{action}() is not allowed while {self._status.value}")

    def _install_locked(self, composed: ComposedScene) -> None:
        """합성한 장면으로 모델·데이터·기구학을 바꾸고 reset한다. 실행 스레드가 없을 때 lock 안에서 부른다.

        이전 ``Kinematics``·``CollisionChecker`` 객체는 이전 모델을 계속 참조하므로 전환 뒤에는 ``kinematics``·
        ``collision``을 다시 얻어야 한다.
        """
        self._model = composed.model
        self._info = composed.info
        self._data = mujoco.MjData(self._model)
        self._scene = composed.scene
        self._qpos_adr = np.array(self._info.joint_qpos_adr, dtype=np.intp)
        self._dof_adr = np.array(self._info.joint_dof_adr, dtype=np.intp)
        self._state_size = mujoco.mj_stateSize(self._model, _STATE_SPEC)
        self._kinematics = Kinematics(self._model, self._info, self._copy_qpos)
        self._collision = CollisionChecker(composed, policy=self._collision_policy, current_qpos=self._copy_qpos)
        self._reset_locked()

    def _reset_locked(self) -> None:
        """qpos = 초기 관절 상태, qvel = 0, ctrl = 초기 관절 상태, 외력 = 0, time = 0, 파생값 갱신."""
        m, d = self._model, self._data
        mujoco.mj_resetData(m, d)  # qvel·외력·warmstart·time = 0
        initial = self._scene.initial_joint_positions
        d.qpos[self._qpos_adr] = initial
        d.ctrl[:JOINT_COUNT] = initial
        mujoco.mj_forward(m, d)

    def _run_loop(self, realtime_factor: float | None) -> None:
        wall_start = _wallclock.monotonic()
        with self._lock:
            sim_start = float(self._data.time)
        while not self._stop.is_set():
            with self._lock:
                mujoco.mj_step(self._model, self._data)
                elapsed_sim = float(self._data.time) - sim_start
            if realtime_factor is not None:
                delay = wall_start + elapsed_sim / realtime_factor - _wallclock.monotonic()
                if delay > 0 and self._stop.wait(delay):
                    break


def _require_definition(scene: object) -> None:
    if not isinstance(scene, SceneDefinition):
        raise CoreError(ErrorCode.INVALID_INPUT, f"expected SceneDefinition, got {type(scene).__name__}")
