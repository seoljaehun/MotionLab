"""MuJoCo로 로봇과 장면을 그린다 (specs/003-windows-integration/research.md R4, R7).

기본 모델은 Core가 보낸 MJB이고, 장애물은 장면 정의로 매번 덧그린다. 그리기와 자원 해제는 OpenGL 컨텍스트 안에서 부른다.
"""

from __future__ import annotations

import math

import mujoco
import numpy as np

from .connection import ModelLoadError
from .presenter import is_active

_OBSTACLE_TYPES = {
    "box": mujoco.mjtGeom.mjGEOM_BOX,
    "cylinder": mujoco.mjtGeom.mjGEOM_CYLINDER,
    "sphere": mujoco.mjtGeom.mjGEOM_SPHERE,
}
_OBSTACLE_RGBA = np.array([0.95, 0.55, 0.15, 1.0], dtype=np.float32)
_REFERENCE_RGBA = np.array([0.1, 0.75, 0.3, 0.8], dtype=np.float32)
_REFERENCE_RADIUS_M = 0.02
# 목표 TCP 마커: 그림에만 있고 모델·물리 형상에는 없다. 참조 TCP 표식(구)과 다른 모양(정육면체, 목표 방향으로 회전)과 색이다.
# 값: specs/005-benchmark-case-generation/data-model.md §팔레트
_GOAL_RGBA = np.array([0.85, 0.25, 0.75, 1.0], dtype=np.float32)
_GOAL_HALF_M = 0.018
_MAX_GEOMS = 2000
_MODEL_FILE = "base.mjb"


class Renderer:
    def __init__(self, *, shadows: bool, reflections: bool) -> None:
        self._flags = {mujoco.mjtRndFlag.mjRND_SHADOW: shadows, mujoco.mjtRndFlag.mjRND_REFLECTION: reflections}
        self.model: mujoco.MjModel | None = None
        self.data: mujoco.MjData | None = None  # the drawn pose
        self.scene: mujoco.MjvScene | None = None
        self._check_data: mujoco.MjData | None = None  # the TCP check must not move the drawn robot
        self._options = mujoco.MjvOption()
        self._context: mujoco.MjrContext | None = None
        self._context_model: mujoco.MjModel | None = None
        self._qpos: list[int] = []
        self._obstacles: list[dict] = []
        self._first_obstacle = 0
        self._reference_tcp: list[float] | None = None
        self._marker: int | None = None  # shape number in the last drawn frame
        self._goal: dict | None = None  # goal TCP pose of a Benchmark case
        self._goal_marker: int | None = None
        self._appearance: dict[str, list[float]] = {}
        self._has_pose = False

    # Display protocol of ViewerConnection

    def load_model(self, blob: bytes, welcome: dict) -> None:
        try:
            model = mujoco.MjModel.from_binary_path(_MODEL_FILE, {_MODEL_FILE: blob})
            qpos = [int(model.joint(name).qposadr[0]) for name in welcome["joint_names"]]
        except Exception as exc:  # MuJoCo reports unreadable bytes with several exception types
            raise ModelLoadError(f"MuJoCo cannot read the base model: {exc}") from exc
        if model.nsite != 1:
            raise ModelLoadError(f"the base model must have only the TCP site, found {model.nsite} sites")
        self.model, self._qpos = model, qpos
        self.data, self._check_data = mujoco.MjData(model), mujoco.MjData(model)
        self.scene = mujoco.MjvScene(model, maxgeom=_MAX_GEOMS)
        for flag, enabled in self._flags.items():
            self.scene.flags[flag] = enabled
        self._has_pose = False

    def tcp_error(self, positions: list[float], tcp: dict) -> tuple[float, float]:
        """Distance [m] and angle [rad] between the displayed model's TCP and Core's TCP."""
        data = self._check_data
        data.qpos[self._qpos] = positions
        mujoco.mj_kinematics(self.model, data)
        shown, inverse, difference = np.empty(4), np.empty(4), np.empty(4)
        mujoco.mju_mat2Quat(shown, data.site_xmat[0])
        mujoco.mju_negQuat(inverse, np.array(tcp["quaternion"], dtype=np.float64))
        mujoco.mju_mulQuat(difference, inverse, shown)
        angle = 2 * math.atan2(float(np.linalg.norm(difference[1:])), abs(float(difference[0])))
        return float(np.linalg.norm(data.site_xpos[0] - tcp["position"])), angle

    # Drawing

    def show(self, scene: dict, snapshot: dict) -> None:
        """Take the pose and the obstacles of one consistent state."""
        self.data.qpos[self._qpos] = snapshot["positions"]
        mujoco.mj_forward(self.model, self.data)
        self._obstacles = scene["definition"]["obstacles"]
        case = scene.get("case")
        self._goal = None if case is None else case["goal_tcp_pose"]
        self._appearance = scene.get("appearance") or {}
        # After the end the joints may be moved, so the reference only belongs to an active execution.
        self._reference_tcp = snapshot["execution"].get("ref_tcp_position") if is_active(snapshot) else None
        self._has_pose = True

    def draw(self, width: int, height: int, camera: mujoco.MjvCamera) -> bool:
        """Draw into the window buffer. False means there is nothing to show yet."""
        if not self._has_pose:
            return False
        if self._context_model is not self.model:
            self.release()
            self._context = mujoco.MjrContext(self.model, mujoco.mjtFontScale.mjFONTSCALE_100)
            self._context_model = self.model
        mujoco.mjv_updateScene(self.model, self.data, self._options, None, camera, mujoco.mjtCatBit.mjCAT_ALL,
                               self.scene)
        self._first_obstacle = self.scene.ngeom
        for obstacle in self._obstacles:
            self._add_obstacle(obstacle)
        self._goal_marker = self._marker = None
        if self._goal is not None:
            self._goal_marker = self.scene.ngeom
            rotation = np.empty(9)
            mujoco.mju_quat2Mat(rotation, np.array(self._goal["quaternion"], dtype=np.float64))
            self._add_shape(mujoco.mjtGeom.mjGEOM_BOX, np.full(3, _GOAL_HALF_M), self._goal["position"], rotation,
                            _GOAL_RGBA)
        if self._reference_tcp is not None:
            self._marker = self.scene.ngeom
            self._add_shape(mujoco.mjtGeom.mjGEOM_SPHERE, np.full(3, _REFERENCE_RADIUS_M), self._reference_tcp,
                            np.eye(3).flatten(), _REFERENCE_RGBA)
        mujoco.mjr_setBuffer(mujoco.mjtFramebuffer.mjFB_WINDOW, self._context)
        mujoco.mjr_render(mujoco.MjrRect(0, 0, width, height), self.scene, self._context)
        return True

    def draw_banner(self, height: int, banner: np.ndarray) -> None:
        """Copy an RGB image to the top of a drawn frame. The caller turns the depth test off."""
        rows, columns, _ = banner.shape
        mujoco.mjr_drawPixels(np.flipud(banner).flatten(), None, mujoco.MjrRect(0, height - rows, columns, rows),
                              self._context)

    def drawn_obstacles(self) -> list[mujoco.MjvGeom]:
        """Obstacle shapes of the last drawn frame, in scene order."""
        markers = [index for index in (self._goal_marker, self._marker) if index is not None]
        end = min(markers) if markers else self.scene.ngeom
        return [self.scene.geoms[index] for index in range(self._first_obstacle, end)]

    def drawn_goal(self) -> mujoco.MjvGeom | None:
        """Marker of the goal TCP pose in the last drawn frame."""
        return None if self._goal_marker is None else self.scene.geoms[self._goal_marker]

    def drawn_reference(self) -> mujoco.MjvGeom | None:
        """Marker of the reference TCP in the last drawn frame."""
        return None if self._marker is None else self.scene.geoms[self._marker]

    def move_camera(self, camera: mujoco.MjvCamera, action: mujoco.mjtMouse, dx: float, dy: float) -> None:
        if self.model is not None:
            mujoco.mjv_moveCamera(self.model, action, dx, dy, camera)

    def release(self) -> None:
        if self._context is not None:
            self._context.free()
            self._context = self._context_model = None

    def _add_obstacle(self, obstacle: dict) -> None:
        size, rotation = np.zeros(3), np.empty(9)
        size[:len(obstacle["size"])] = obstacle["size"]
        mujoco.mju_quat2Mat(rotation, np.array(obstacle["orientation"], dtype=np.float64))
        colour = self._appearance.get(obstacle["name"])
        rgba = _OBSTACLE_RGBA if colour is None else np.array(colour, dtype=np.float32)
        self._add_shape(_OBSTACLE_TYPES[obstacle["shape"]], size, obstacle["position"], rotation, rgba)

    def _add_shape(self, kind: mujoco.mjtGeom, size: np.ndarray, position: list[float], rotation: np.ndarray,
                   rgba: np.ndarray) -> None:
        if self.scene.ngeom >= self.scene.maxgeom:
            raise RuntimeError("too many shapes to draw")
        mujoco.mjv_initGeom(self.scene.geoms[self.scene.ngeom], kind, size, np.array(position, dtype=np.float64),
                            rotation, rgba)
        self.scene.ngeom += 1
