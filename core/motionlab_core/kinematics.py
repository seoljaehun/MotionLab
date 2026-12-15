"""링크·TCP Pose와 Jacobian (docs/architecture.md C05, spec FR-012, research R8·R9).

- 진단 계산은 시뮬레이션과 별도인 ``MjData``에서 한다(R8). 실행 중인 상태와 시간은 바꾸지 않는다.
- ``joint_positions``를 주지 않으면 현재 시뮬레이션 관절 상태의 복사본으로 계산한다.
- Pose는 World 프레임 XYZ[m]와 Quaternion ``(w, x, y, z)``(``w ≥ 0``)다.
- Jacobian은 ``6 × 6``, 위 3행 선속도[m/rad]·아래 3행 각속도[1], World 기준, 선속도 기준점은 대상 site·body 원점(R9).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import mujoco
import numpy as np

from .contracts import Jacobian, Pose
from .errors import CoreError, ErrorCode
from .model import RobotModelInfo
from .transforms import matrix_to_quat
from .validation import check_joint_positions

__all__ = ["TCP_TARGET", "Kinematics"]

TCP_TARGET = "tcp"


class Kinematics:
    """``Simulation.kinematics``로 얻는다. 여러 스레드에서 호출해도 된다."""

    def __init__(
        self,
        model: mujoco.MjModel,
        info: RobotModelInfo,
        current_qpos: Callable[[], np.ndarray],
    ) -> None:
        """
        Args:
            model: 컴파일된 장면 모델(읽기만 한다).
            info: 관절 주소·한계와 TCP site 이름.
            current_qpos: 현재 시뮬레이션 ``qpos`` 전체의 복사본을 돌려주는 함수(호출자가 lock을 잡는다).
        """
        self._model = model
        self._data = mujoco.MjData(model)  # 진단 전용
        self._qpos_adr = np.array(info.joint_qpos_adr, dtype=np.intp)
        self._dof_adr = np.array(info.joint_dof_adr, dtype=np.intp)
        self._joint_ranges = info.joint_ranges
        self._tcp_site_id = model.site(info.tcp_site).id
        self._current_qpos = current_qpos
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 공개 API
    # ------------------------------------------------------------------

    def link_pose(self, body: str, joint_positions: Any = None) -> Pose:
        body_id = self._body_id(body)
        with self._lock:
            self._load(joint_positions)
            return _pose(self._data.xpos[body_id], self._data.xmat[body_id])

    def tcp_pose(self, joint_positions: Any = None) -> Pose:
        """TCP site(``attachment_site``)의 Pose."""
        with self._lock:
            self._load(joint_positions)
            return _pose(self._data.site_xpos[self._tcp_site_id], self._data.site_xmat[self._tcp_site_id])

    def observed_tcp_pose(self, joint_positions: Any) -> Pose:
        """시뮬레이션이 만든 관절 상태의 TCP Pose. 물리는 관절 한계를 조금 넘을 수 있어 한계를 검사하지 않는다."""
        with self._lock:
            self._load(joint_positions, limits=False)
            return _pose(self._data.site_xpos[self._tcp_site_id], self._data.site_xmat[self._tcp_site_id])

    def jacobian(self, target: str = TCP_TARGET, joint_positions: Any = None) -> Jacobian:
        """``"tcp"`` 또는 body 이름에 대한 World 기준 Jacobian."""
        body_id = None if target == TCP_TARGET else self._body_id(target)
        nv = self._model.nv
        jacp = np.zeros((3, nv))
        jacr = np.zeros((3, nv))
        with self._lock:
            self._load(joint_positions, com=True)
            if body_id is None:
                mujoco.mj_jacSite(self._model, self._data, jacp, jacr, self._tcp_site_id)
            else:
                mujoco.mj_jacBody(self._model, self._data, jacp, jacr, body_id)
        matrix = np.vstack([jacp[:, self._dof_adr], jacr[:, self._dof_adr]])
        return Jacobian(matrix=matrix, target=target)

    # ------------------------------------------------------------------
    # 내부
    # ------------------------------------------------------------------

    def _body_id(self, name: Any) -> int:
        if not isinstance(name, str):
            raise CoreError(ErrorCode.INVALID_INPUT, f"body name must be str, got {type(name).__name__}")
        try:
            return self._model.body(name).id
        except KeyError:
            raise CoreError(ErrorCode.INVALID_INPUT, f"unknown body {name!r}") from None

    def _load(self, joint_positions: Any, *, com: bool = False, limits: bool = True) -> None:
        """진단 ``MjData``에 관절 상태를 넣고 위치 기구학을 계산한다. lock 안에서 부른다."""
        if joint_positions is None:
            self._data.qpos[:] = self._current_qpos()
        else:
            q = check_joint_positions(joint_positions, self._joint_ranges) if limits else joint_positions
            self._data.qpos[:] = self._model.qpos0
            self._data.qpos[self._qpos_adr] = q
        mujoco.mj_kinematics(self._model, self._data)
        if com:
            mujoco.mj_comPos(self._model, self._data)  # Jacobian에 필요한 cdof


def _pose(xpos: np.ndarray, xmat: np.ndarray) -> Pose:
    return Pose(position=xpos.copy(), quaternion=matrix_to_quat(xmat.reshape(3, 3)))
