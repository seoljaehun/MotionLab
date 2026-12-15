"""시뮬레이션 수명주기와 상태 (docs/architecture.md C01·C07, research R7, data-model §시뮬레이션 상태).

- 상태는 ``PAUSED``(로드·reset 직후 포함), ``RUNNING``, ``CLOSED``다.
- ``run()``은 백그라운드 스레드에서 step을 반복하고 ``pause()``는 그 스레드를 멈추고 기다린다.
- MjData를 만지는 모든 변경과 조회는 lock 안에서 하며, 조회 결과는 복사본이다.
- ``step``·``reset``·관절 상태 적용·snapshot 복원·장면 전환은 ``PAUSED``에서만 허용한다(그 밖은 INVALID_STATE).
- 장면 전환은 새 장면을 끝까지 합성한 뒤에 모델·데이터·기구학을 한꺼번에 바꾼다. 합성이 실패하면 기존 장면과
  상태가 그대로 남는다.
- 구동 입력(위치 액추에이터 목표)과 외력 설정은 ``RUNNING``에서도 허용한다(data-model §SimulationStatus).
  구동 입력은 원본 ``ctrlrange``, 외력은 로봇 링크 body만 받고 잘라내지 않는다(spec FR-016).
- 외력은 World 프레임 wrench를 body COM에 건다(MuJoCo ``xfrc_applied``). 같은 body에 다시 적용하면 더해진다.
- 물리 접촉(``contacts``)은 기하 판정(``collision``)과 별개 결과다(spec FR-022).
- ``close()``는 실행 스레드를 멈추고 MuJoCo 모델·데이터와 그것을 쥔 진단 객체 참조를 놓는다(spec SC-009). 그 뒤
  상태는 ``CLOSED``이고, ``status``와 ``close()`` 말고는 모두 INVALID_STATE다.
- 경로 실행(002 contracts/replay-api.md): ``new_execution``은 ``PAUSED``이고 진행 중(READY·RUNNING·PAUSED) 실행이 없을 때만
  만든다. 진행 중 실행이 있으면 상태 변경 API(``set_joint_state``, ``restore``, ``switch_scene``, ``step``, ``run``)는 INVALID_STATE다.
  실행기는 ``_executor_*`` 내부 메서드로 상태를 바꾼다(시뮬레이션 상태는 ``PAUSED`` 그대로, research R10).
"""

from __future__ import annotations

import math
import threading
import time as _wallclock
from collections.abc import Callable
from typing import Any

import mujoco
import numpy as np

from .collision import ALLOWED_CONTACT_CATEGORY, CollisionChecker, geom_labels
from .config import CollisionPolicyConfig, load_collision_policy, load_tolerances
from .contracts import (
    JOINT_COUNT,
    ActuatorTargets,
    Contact,
    ExternalForce,
    JointPath,
    JointState,
    PhysicsSettings,
    ReplayMode,
    SceneDefinition,
    SimulationSnapshot,
    SimulationStatus,
    StopReason,
    TimetableRule,
    Verdict,
    _to_enum,
)
from .dynamics import Dynamics
from .errors import CoreError, ErrorCode
from .kinematics import Kinematics
from .paths import build_timetable, validate_path
from .replay import PathExecution
from .scene import ComposedScene, Scene, compose_scene
from .validation import check_finite, check_ids, check_joint_positions, check_range, check_vector

__all__ = ["Simulation"]

# research R7: snapshot은 전체 적분 상태(구동 입력·외력·warmstart 포함)
_STATE_SPEC = mujoco.mjtState.mjSTATE_INTEGRATION
_NUMERICAL_STEP_WARNINGS = (
    mujoco.mjtWarning.mjWARN_BADQPOS,
    mujoco.mjtWarning.mjWARN_BADQVEL,
    mujoco.mjtWarning.mjWARN_BADQACC,
    mujoco.mjtWarning.mjWARN_BADCTRL,
)


class Simulation:
    """원본 UR5e + 장면의 시뮬레이션. 컨텍스트 매니저로 쓰면 종료 시 ``close()``한다."""

    def __init__(self, scene: SceneDefinition, *, collision_policy: CollisionPolicyConfig | None = None) -> None:
        """``collision_policy``가 None이면 기본 정책 파일을 읽는다(collision-policy §설정 값)."""
        _require_definition(scene)
        if collision_policy is not None and not isinstance(collision_policy, CollisionPolicyConfig):
            raise CoreError(
                ErrorCode.INVALID_INPUT,
                f"expected CollisionPolicyConfig, got {type(collision_policy).__name__}",
                field="collision_policy",
            )
        composed = compose_scene(scene)
        self._collision_policy = load_collision_policy() if collision_policy is None else collision_policy
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._status = SimulationStatus.PAUSED
        self._execution: PathExecution | None = None
        with self._lock:
            self._install_locked(composed)

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def scene(self) -> Scene:
        self._require_open()
        return self._scene

    @property
    def status(self) -> SimulationStatus:
        return self._status

    @property
    def timestep(self) -> float:
        self._require_open()
        return self._info.timestep

    @property
    def dynamics(self) -> Dynamics:
        """진단 계산: 질량 행렬·bias·순·역동역학. 시뮬레이션 상태를 바꾸지 않는다(research R8)."""
        self._require_open()
        return self._dynamics

    @property
    def kinematics(self) -> Kinematics:
        """진단 계산: 링크·TCP Pose와 Jacobian. 시뮬레이션 상태를 바꾸지 않는다(research R8)."""
        self._require_open()
        return self._kinematics

    @property
    def collision(self) -> CollisionChecker:
        """충돌·유효 판정. 판정 전용 데이터를 쓰므로 시뮬레이션 상태를 바꾸지 않는다(collision-policy)."""
        self._require_open()
        return self._collision

    # ------------------------------------------------------------------
    # 수명주기
    # ------------------------------------------------------------------

    def step(self, n: int = 1) -> None:
        if isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1:
            raise CoreError(ErrorCode.INVALID_INPUT, f"n must be an integer ≥ 1, got {n!r}", field="n")
        with self._lock:
            self._require_paused("step")
            self._require_no_execution("step")
            for _ in range(int(n)):
                mujoco.mj_step(self._model, self._data)

    def run(self, realtime_factor: float | None = None) -> None:
        """백그라운드 연속 실행. ``realtime_factor``가 None이면 최대 속도, 아니면 벽시계 대비 배속."""
        _require_realtime_factor(realtime_factor)
        with self._lock:
            self._require_paused("run")
            self._require_no_execution("run")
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
        self._require_open()
        self._stop_thread()

    def _stop_thread(self) -> None:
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
        while True:
            with self._lock:
                self._require_paused("reset")
                execution = self._execution
            if execution is not None:
                execution._terminate(StopReason.RESET)
            with self._lock:
                self._require_paused("reset")
                if self._execution is execution:
                    self._reset_locked()
                    return

    def switch_scene(self, scene: SceneDefinition) -> None:
        """다른 장면으로 바꾸고 그 장면의 초기 상태로 reset한다(core-api). ``PAUSED``에서만."""
        _require_definition(scene)
        with self._lock:
            self._require_paused("switch_scene")
            self._require_no_execution("switch_scene")
            composed = compose_scene(scene)  # 실패하면 아무것도 바꾸지 않는다
            self._install_locked(composed)

    def close(self) -> None:
        """실행 스레드를 멈추고 MuJoCo 모델·데이터 참조를 놓는다. 여러 번 불러도 된다(spec SC-009)."""
        while True:
            with self._lock:
                if self._status is SimulationStatus.CLOSED:
                    return
                execution = self._execution
            if execution is not None:
                execution._terminate(StopReason.CLOSED)
            self._stop_thread()
            with self._lock:
                if self._status is SimulationStatus.CLOSED:
                    return
                # 스레드를 기다리는 동안 다른 실행이 시작됐으면 그 실행도 정리한다.
                if self._thread is None and self._execution is execution:
                    self._status = SimulationStatus.CLOSED
                    self._release_locked()
                    return

    def __enter__(self) -> Simulation:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # 상태
    # ------------------------------------------------------------------

    def time(self) -> float:
        with self._lock:
            self._require_open()
            return float(self._data.time)

    def joint_state(self) -> JointState:
        """현재 관절 상태. ``accelerations``는 MuJoCo ``qacc``로, ``step`` 뒤에는 그 step 직전 상태에서 계산한 값이다
        (위치·속도보다 한 step 늦음, data-model §JointState)."""
        with self._lock:
            self._require_open()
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
            self._require_no_execution("set_joint_state")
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

    # ------------------------------------------------------------------
    # 경로 실행 (002 contracts/replay-api.md)
    # ------------------------------------------------------------------

    def new_execution(
        self,
        path: JointPath,
        mode: ReplayMode,
        *,
        timetable_rule: TimetableRule | None = None,
        physics: PhysicsSettings | None = None,
        on_tick: Callable[[int], None] | None = None,
        realtime_factor: float | None = None,
    ) -> PathExecution:
        """경로 실행을 만든다(``READY``). 경로 검증과 시간표 생성은 여기서 한다(실행 전에 오류).

        ``PAUSED``이고 진행 중 실행이 없을 때만 허용한다(아니면 INVALID_STATE, spec FR-025). 장면·모델 불일치는
        MODEL_SCENE_MISMATCH, 관절 한계 밖은 OUT_OF_RANGE, 시간 정보와 규칙이 모두 없으면 INVALID_CONFIG다.
        PHYSICS는 시작점이 VALID일 때만 허용하고, physics 생략 시 프로젝트 재생 설정을 쓴다.
        ``on_tick(k)``는 k번째 tick 직후 호출된다(시험용 주입 지점).
        ``realtime_factor``가 None이면 최대 속도, 아니면 실제 시간 대비 배속이다. 결과는 이 값과 무관하다.
        """
        if not isinstance(path, JointPath):
            raise CoreError(ErrorCode.INVALID_INPUT, f"expected JointPath, got {type(path).__name__}", field="path")
        mode = _to_enum(ReplayMode, mode, "mode")
        if physics is not None and not isinstance(physics, PhysicsSettings):
            raise CoreError(ErrorCode.INVALID_CONFIG, f"expected PhysicsSettings, got {type(physics).__name__}", field="physics")
        if on_tick is not None and not callable(on_tick):
            raise CoreError(ErrorCode.INVALID_INPUT, "on_tick must be callable", field="on_tick")
        _require_realtime_factor(realtime_factor)
        with self._lock:
            self._require_paused("new_execution")
            self._require_no_execution("new_execution")
            validate_path(path, self._scene)
            timetable = build_timetable(path, timetable_rule)
            if mode is ReplayMode.PHYSICS:
                if self._collision.check_state(path.waypoints[0]).verdict is not Verdict.VALID:
                    raise CoreError(ErrorCode.INVALID_START_STATE, "first waypoint must be VALID", field="waypoints[0]")
                if physics is None:
                    tolerances = load_tolerances()
                    physics = PhysicsSettings(tolerances.replay_settle_s, tolerances.replay_final_reach_tolerance_rad)
            execution = PathExecution(
                self,
                path,
                mode,
                timetable,
                initial_positions=self._data.qpos[self._qpos_adr],
                initial_time_s=float(self._data.time),
                physics=physics,
                on_tick=on_tick,
                realtime_factor=realtime_factor,
            )
            self._execution = execution
            return execution

    def active_execution(self) -> PathExecution | None:
        """진행 중(READY·RUNNING·PAUSED) 실행. 없으면 None."""
        execution = self._execution
        return execution if execution is not None and execution._active else None

    # ------------------------------------------------------------------
    # 구동과 외력
    # ------------------------------------------------------------------

    def set_actuator_targets(self, targets: ActuatorTargets) -> None:
        """위치 액추에이터 목표 관절각 [rad]. 원본 ``ctrlrange`` 밖이면 OUT_OF_RANGE, 기존 목표는 그대로 둔다."""
        if not isinstance(targets, ActuatorTargets):
            raise CoreError(ErrorCode.INVALID_INPUT, f"expected ActuatorTargets, got {type(targets).__name__}")
        ctrl = check_vector(targets.positions, JOINT_COUNT, name="positions")
        with self._lock:
            self._require_open()
            lim = self._info.ctrl_ranges
            check_range(ctrl, lim[:, 0], lim[:, 1], name="positions")
            self._data.ctrl[:JOINT_COUNT] = ctrl

    def actuator_targets(self) -> ActuatorTargets:
        """목표(참조) 값. 실제 관절 상태는 ``joint_state()``."""
        with self._lock:
            self._require_open()
            return ActuatorTargets(positions=self._data.ctrl[:JOINT_COUNT])

    def apply_external_force(self, force: ExternalForce) -> None:
        """로봇 링크 body COM에 World wrench ``[Fx, Fy, Fz, Tx, Ty, Tz]``를 더한다."""
        if not isinstance(force, ExternalForce):
            raise CoreError(ErrorCode.INVALID_INPUT, f"expected ExternalForce, got {type(force).__name__}")
        wrench = check_vector(force.wrench, 6, name="wrench")
        with self._lock:
            self._require_open()
            body_id = self._robot_body_id(force.body)
            self._data.xfrc_applied[body_id] += wrench

    def clear_external_forces(self) -> None:
        with self._lock:
            self._require_open()
            self._data.xfrc_applied[:] = 0.0

    # ------------------------------------------------------------------
    # 물리 접촉
    # ------------------------------------------------------------------

    def contacts(self) -> tuple[Contact, ...]:
        """현재 물리 상태의 접촉과 접촉력(World). 순서와 geom1·geom2 순서는 MuJoCo 접촉 순서를 따른다.

        ``mj_step`` 뒤 시뮬레이션 ``MjData``의 접촉·제약 힘은 적분 전 자세의 값이다. 그래서 현재 적분 상태(구동 입력·
        외력·warmstart 포함)를 접촉 전용 ``MjData``에 복사해 ``mj_forward``로 계산한다. 다음 step이 이 상태에서 쓸
        접촉력과 같고, 시뮬레이션 상태는 바꾸지 않는다.
        """
        out: list[Contact] = []
        force = np.zeros(6)
        with self._lock:
            self._require_open()
            state = np.empty(self._state_size)
            m, d = self._model, self._contact_data
            mujoco.mj_getState(m, self._data, state, _STATE_SPEC)
            mujoco.mj_setState(m, d, state, _STATE_SPEC)
            mujoco.mj_forward(m, d)
            for i in range(d.ncon):
                c = d.contact[i]
                g1, g2 = int(c.geom1), int(c.geom2)
                mujoco.mj_contactForce(m, d, i, force)  # 접촉 프레임, 0번 축 = 법선(geom1 → geom2)
                frame = c.frame.reshape(3, 3)
                out.append(
                    Contact(
                        geom1=self._contact_labels[g1],
                        geom2=self._contact_labels[g2],
                        category=self._contact_categories.get(frozenset((g1, g2)), ALLOWED_CONTACT_CATEGORY),
                        position=c.pos,
                        normal=frame[0],
                        force_world=frame.T @ force[:3],  # geom1이 geom2에 가하는 힘
                        distance=float(c.dist),
                    )
                )
        return tuple(out)

    def snapshot(self) -> SimulationSnapshot:
        with self._lock:
            self._require_open()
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
            self._require_no_execution("restore")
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
            self._require_open()
            return self._data.qpos.copy()

    def _copy_state(self) -> tuple[np.ndarray, np.ndarray]:
        """진단 계산용 현재 ``(qpos, qvel)`` 복사본."""
        with self._lock:
            self._require_open()
            return self._data.qpos.copy(), self._data.qvel.copy()

    def _robot_body_id(self, name: Any) -> int:
        """로봇 링크 body 번호. World·없는 이름·문자열이 아니면 INVALID_INPUT. lock 안에서 부른다."""
        if not isinstance(name, str):
            raise CoreError(ErrorCode.INVALID_INPUT, f"body name must be str, got {type(name).__name__}", field="body")
        try:
            body_id = self._model.body(name).id
        except KeyError:
            raise CoreError(ErrorCode.INVALID_INPUT, f"unknown robot link {name!r}", field="body") from None
        if body_id == 0:  # World(장애물·바닥이 붙은 곳)는 로봇 링크가 아니다
            raise CoreError(ErrorCode.INVALID_INPUT, f"{name!r} is not a robot link", field="body")
        return body_id

    def _require_open(self) -> None:
        if self._status is SimulationStatus.CLOSED:
            raise CoreError(ErrorCode.INVALID_STATE, "Simulation is closed")

    def _release_locked(self) -> None:
        """MuJoCo 모델·데이터와 그것을 쥔 객체의 참조를 놓는다. 실행 스레드가 없을 때 lock 안에서 부른다.

        밖에서 얻어 둔 ``kinematics``·``dynamics``·``collision`` 객체가 남아 있으면 그 객체가 모델을 계속 쥔다.
        """
        self._model = self._data = self._contact_data = None  # type: ignore[assignment]
        self._kinematics = self._dynamics = self._collision = None  # type: ignore[assignment]
        self._info = self._scene = None  # type: ignore[assignment]
        self._contact_labels, self._contact_categories = (), {}

    def _require_paused(self, action: str) -> None:
        if self._status is not SimulationStatus.PAUSED:
            raise CoreError(ErrorCode.INVALID_STATE, f"{action}() is not allowed while {self._status.value}")

    def _require_no_execution(self, action: str) -> None:
        execution = self._execution
        if execution is not None and execution._active:
            raise CoreError(
                ErrorCode.INVALID_STATE, f"{action}() is not allowed while a path execution is {execution.status.value}"
            )

    def _executor_apply(self, positions: np.ndarray, *, actuator_targets: np.ndarray | None = None) -> None:
        """실행기 전용: 관절 위치를 속도 0으로 적용하고(시간 불변) 필요하면 액추에이터 목표도 둔다.

        경로는 ``new_execution``에서 관절 한계를 검증했으므로 다시 검사하지 않는다.
        """
        with self._lock:
            self._require_paused("path execution")
            self._data.qpos[self._qpos_adr] = positions
            self._data.qvel[self._dof_adr] = 0.0
            if actuator_targets is not None:
                self._data.ctrl[:JOINT_COUNT] = actuator_targets
            mujoco.mj_forward(self._model, self._data)

    def _executor_step(self, actuator_targets: np.ndarray) -> tuple[float, bool]:
        """실행기 전용: 목표 적용과 한 step을 함께 수행하고 시각과 수치 오류를 반환한다."""
        with self._lock:
            self._require_paused("path execution")
            data = self._data
            warnings_before = tuple(data.warning[kind].number for kind in _NUMERICAL_STEP_WARNINGS)
            data.ctrl[:JOINT_COUNT] = actuator_targets
            mujoco.mj_step(self._model, data)
            # MuJoCo가 잘못된 상태를 자동 초기화한 경우에도 수치 중단으로 보고한다.
            numerical_error = any(
                data.warning[kind].number != before for kind, before in zip(_NUMERICAL_STEP_WARNINGS, warnings_before)
            )
            return float(data.time), numerical_error

    def _install_locked(self, composed: ComposedScene) -> None:
        """합성한 장면으로 모델·데이터·기구학을 바꾸고 reset한다. 실행 스레드가 없을 때 lock 안에서 부른다.

        이전 ``Kinematics``·``Dynamics``·``CollisionChecker`` 객체는 이전 모델을 계속 참조하므로 전환 뒤에는
        ``kinematics``·``dynamics``·``collision``을 다시 얻어야 한다.
        """
        self._model = composed.model
        self._info = composed.info
        self._data = mujoco.MjData(self._model)
        self._scene = composed.scene
        self._qpos_adr = np.array(self._info.joint_qpos_adr, dtype=np.intp)
        self._dof_adr = np.array(self._info.joint_dof_adr, dtype=np.intp)
        self._state_size = mujoco.mj_stateSize(self._model, _STATE_SPEC)
        self._kinematics = Kinematics(self._model, self._info, self._copy_qpos)
        self._dynamics = Dynamics(self._model, self._info, self._copy_state)
        self._contact_data = mujoco.MjData(self._model)  # contacts() 전용
        self._collision = CollisionChecker(composed, policy=self._collision_policy, current_qpos=self._copy_qpos)
        # 접촉 보고: 이름은 판정 보고와 같은 규칙, 범주는 판정 대상 쌍의 범주(허용 접촉 쌍은 ALLOWED_CONTACT_CATEGORY)
        self._contact_labels = geom_labels(composed.scene.collision_geoms)
        self._contact_categories = {
            frozenset((p.geom1_id, p.geom2_id)): p.category.value for p in self._collision.pairs.checked
        }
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


def _require_realtime_factor(value: object) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CoreError(ErrorCode.INVALID_INPUT, "realtime_factor must be a number", field="realtime_factor")
    if not math.isfinite(value) or value <= 0:
        raise CoreError(ErrorCode.INVALID_INPUT, f"realtime_factor must be finite and > 0, got {value!r}",
                        field="realtime_factor")


def _require_definition(scene: object) -> None:
    if not isinstance(scene, SceneDefinition):
        raise CoreError(ErrorCode.INVALID_INPUT, f"expected SceneDefinition, got {type(scene).__name__}")
