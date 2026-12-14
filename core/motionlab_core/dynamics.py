"""동역학 진단 계산 (docs/architecture.md C02, research R8, data-model §계산 결과).

강체 운동 방정식 ``M(q) q̈ + bias(q, q̇) = τ``만 다룬다. 구동기 힘·외력·접촉·관절 한계 제약·passive 힘은 넣지 않는다.

- ``terms``: 질량 행렬(armature 포함), bias(Coriolis·원심력 + 중력), 중력 항(속도 0의 bias, 정지 유지 토크 부호).
- ``inverse``: ``τ = M q̈ + bias``.
- ``forward``: ``q̈ = M⁻¹ (τ − bias)``. ``mj_forward``를 쓰지 않는다. 원본 affine 위치 액추에이터는 ctrl = 0이어도 힘을 내고
  접촉·한계 제약도 섞여 ``inverse``와 왕복이 성립하지 않기 때문이다.

진단 전용 ``MjData``에서 계산하므로 시뮬레이션 상태를 바꾸지 않는다. 계산 순서는 MuJoCo 파이프라인의 해당 부분만
부른다: ``mj_kinematics`` → ``mj_comPos`` → ``mj_makeM`` → ``mj_factorM``(위치), ``mj_comVel`` → ``mj_rne``(속도).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import mujoco
import numpy as np

from .contracts import JOINT_COUNT, DynamicsTerms, ForwardDynamicsResult, InverseDynamicsResult
from .model import RobotModelInfo
from .validation import check_joint_positions, check_vector

__all__ = ["Dynamics"]


class Dynamics:
    """``Simulation.dynamics``로 얻는다. 여러 스레드에서 호출해도 된다."""

    def __init__(
        self,
        model: mujoco.MjModel,
        info: RobotModelInfo,
        current_state: Callable[[], tuple[np.ndarray, np.ndarray]],
    ) -> None:
        """
        Args:
            model: 컴파일된 장면 모델(읽기만 한다).
            info: 관절 주소·한계.
            current_state: 현재 시뮬레이션 ``(qpos, qvel)`` 전체의 복사본을 돌려주는 함수(호출자가 lock을 잡는다).
        """
        self._model = model
        self._data = mujoco.MjData(model)  # 진단 전용
        self._qpos_adr = np.array(info.joint_qpos_adr, dtype=np.intp)
        self._dof_adr = np.array(info.joint_dof_adr, dtype=np.intp)
        self._joint_ranges = info.joint_ranges
        self._current_state = current_state
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 공개 API
    # ------------------------------------------------------------------

    def terms(self, joint_positions: Any = None, joint_velocities: Any = None) -> DynamicsTerms:
        """질량 행렬·bias·중력 항. 인수가 ``None``이면 그 값은 현재 시뮬레이션 상태를 쓴다."""
        q, qd = self._inputs(joint_positions, joint_velocities, allow_current=True)
        with self._lock:
            self._load(q, qd)
            nv = self._model.nv
            full = np.zeros((nv, nv))
            mujoco.mj_fullM(self._model, self._data, full)
            bias = self._bias()
            self._data.qvel[:] = 0.0
            gravity = self._bias()
        ix = np.ix_(self._dof_adr, self._dof_adr)
        return DynamicsTerms(
            mass_matrix=full[ix],
            bias_force=bias[self._dof_adr],
            gravity_force=gravity[self._dof_adr],
        )

    def inverse(self, q: Any, qd: Any, qdd: Any) -> InverseDynamicsResult:
        """``τ = M q̈ + bias`` [N·m]."""
        q, qd = self._inputs(q, qd, allow_current=False)
        qdd = check_vector(qdd, JOINT_COUNT, name="joint_accelerations")
        with self._lock:
            self._load(q, qd)
            acc = np.zeros(self._model.nv)
            acc[self._dof_adr] = qdd
            tau = np.zeros(self._model.nv)
            mujoco.mj_mulM(self._model, self._data, tau, acc)
            tau += self._bias()
        return InverseDynamicsResult(joint_forces=tau[self._dof_adr])

    def forward(self, q: Any, qd: Any, tau: Any) -> ForwardDynamicsResult:
        """``q̈ = M⁻¹ (τ − bias)`` [rad/s²]."""
        q, qd = self._inputs(q, qd, allow_current=False)
        tau = check_vector(tau, JOINT_COUNT, name="joint_forces")
        with self._lock:
            self._load(q, qd)
            rhs = -self._bias()
            rhs[self._dof_adr] += tau
            acc = np.zeros((1, self._model.nv))
            mujoco.mj_solveM(self._model, self._data, acc, rhs.reshape(1, -1))
        return ForwardDynamicsResult(joint_accelerations=acc[0, self._dof_adr])

    # ------------------------------------------------------------------
    # 내부
    # ------------------------------------------------------------------

    def _inputs(self, q: Any, qd: Any, *, allow_current: bool) -> tuple[np.ndarray | None, np.ndarray | None]:
        """입력 확인. ``allow_current``가 아니면 ``None``도 ``INVALID_INPUT``(check_vector)."""
        if q is not None or not allow_current:
            q = check_joint_positions(q, self._joint_ranges, name="joint_positions")
        if qd is not None or not allow_current:
            qd = check_vector(qd, JOINT_COUNT, name="joint_velocities")
        return q, qd

    def _load(self, q: np.ndarray | None, qd: np.ndarray | None) -> None:
        """진단 ``MjData``에 상태를 넣고 위치 의존 항(질량 행렬과 분해)을 계산한다. lock 안에서 부른다."""
        m, d = self._model, self._data
        cur_q, cur_qd = self._current_state() if (q is None or qd is None) else (None, None)
        if q is None:
            d.qpos[:] = cur_q
        else:
            d.qpos[:] = m.qpos0
            d.qpos[self._qpos_adr] = q
        if qd is None:
            d.qvel[:] = cur_qd
        else:
            d.qvel[:] = 0.0
            d.qvel[self._dof_adr] = qd
        mujoco.mj_kinematics(m, d)
        mujoco.mj_comPos(m, d)
        mujoco.mj_makeM(m, d)
        mujoco.mj_factorM(m, d)

    def _bias(self) -> np.ndarray:
        """현재 진단 ``qvel``에서 ``bias = C(q, q̇) q̇ + g(q)``(전체 dof). lock 안에서 부른다."""
        mujoco.mj_comVel(self._model, self._data)
        out = np.zeros(self._model.nv)
        mujoco.mj_rne(self._model, self._data, 0, out)
        return out
