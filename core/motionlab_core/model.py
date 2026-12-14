"""원본 UR5e 모델 읽기 (docs/architecture.md C02, research R2).

원본 MJCF(`third_party/menagerie/universal_robots_ur5e/`)는 읽기만 하고 고치지 않는다(헌법 II).
관절·액추에이터·Home·TCP 정보는 하드코딩하지 않고 컴파일한 MjModel에서 읽는다(spec FR-002).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

from .contracts import JOINT_COUNT, JOINT_NAMES, MENAGERIE_COMMIT, ModelId

__all__ = [
    "HOME_KEY",
    "ORIGINAL_ROBOT_XML",
    "ORIGINAL_SCENE_XML",
    "RobotModelInfo",
    "TCP_SITE",
    "compute_model_id",
    "load_original_spec",
    "load_robot_model",
    "read_model_info",
]

_REPO_ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_DIR = _REPO_ROOT / "third_party" / "menagerie" / "universal_robots_ur5e"
ORIGINAL_SCENE_XML = ORIGINAL_DIR / "scene.xml"
ORIGINAL_ROBOT_XML = ORIGINAL_DIR / "ur5e.xml"

HOME_KEY = "home"  # 원본 keyframe 이름
TCP_SITE = "attachment_site"  # 원본 TCP site (docs/architecture.md §구성요소 간 약속)


def compute_model_id() -> ModelId:
    """``menagerie/universal_robots_ur5e@<커밋>+sha256:<ur5e.xml 해시 12자>`` (data-model §식별자)."""
    digest = hashlib.sha256(ORIGINAL_ROBOT_XML.read_bytes()).hexdigest()[:12]
    return ModelId(f"menagerie/universal_robots_ur5e@{MENAGERIE_COMMIT}+sha256:{digest}")


def load_original_spec() -> mujoco.MjSpec:
    """원본 scene.xml(바닥 + UR5e)을 MjSpec으로 읽는다. 합성은 이 spec 사본 위에서 한다."""
    return mujoco.MjSpec.from_file(str(ORIGINAL_SCENE_XML))


def _ro(arr: np.ndarray) -> np.ndarray:
    out = np.array(arr, dtype=np.float64, copy=True)
    out.flags.writeable = False
    return out


@dataclass(frozen=True, eq=False)
class RobotModelInfo:
    """컴파일한 모델에서 읽은 로봇 정보. 배열은 읽기 전용 사본, 순서는 원본 J1→J6."""

    model_id: ModelId
    joint_names: tuple[str, ...]  # MJCF 관절 이름(`<이름>_joint`)
    joint_ranges: np.ndarray  # (6, 2) rad
    actuator_names: tuple[str, ...]  # = JOINT_NAMES
    actuator_joint_names: tuple[str, ...]
    ctrl_ranges: np.ndarray  # (6, 2) rad
    home_qpos: np.ndarray  # (6,) rad
    home_ctrl: np.ndarray  # (6,) rad
    tcp_site: str
    timestep: float  # s
    joint_qpos_adr: tuple[int, ...]
    joint_dof_adr: tuple[int, ...]


def read_model_info(model: mujoco.MjModel, model_id: ModelId) -> RobotModelInfo:
    """모델에서 관절·액추에이터·Home·TCP 정보를 읽는다. 원본 구성과 다르면 RuntimeError(자산 손상)."""
    actuator_names = tuple(model.actuator(i).name for i in range(model.nu))
    if actuator_names != JOINT_NAMES:
        raise RuntimeError(f"unexpected actuators {actuator_names}; expected {JOINT_NAMES}")
    joint_ids = []
    for i in range(model.nu):
        if model.actuator_trntype[i] != mujoco.mjtTrn.mjTRN_JOINT:
            raise RuntimeError(f"actuator {actuator_names[i]!r} is not joint-driven")
        joint_ids.append(int(model.actuator_trnid[i, 0]))
    joint_names = tuple(model.joint(j).name for j in joint_ids)
    expected_joints = tuple(f"{n}_joint" for n in JOINT_NAMES)
    if joint_names != expected_joints:
        raise RuntimeError(f"unexpected actuator joints {joint_names}; expected {expected_joints}")
    for j in joint_ids:
        if model.jnt_type[j] != mujoco.mjtJoint.mjJNT_HINGE:
            raise RuntimeError(f"joint {model.joint(j).name!r} is not a hinge")

    key = model.key(HOME_KEY)
    qpos_adr = tuple(int(model.jnt_qposadr[j]) for j in joint_ids)
    dof_adr = tuple(int(model.jnt_dofadr[j]) for j in joint_ids)
    model.site(TCP_SITE)  # 없으면 KeyError
    return RobotModelInfo(
        model_id=model_id,
        joint_names=joint_names,
        joint_ranges=_ro(model.jnt_range[joint_ids]),
        actuator_names=actuator_names,
        actuator_joint_names=joint_names,
        ctrl_ranges=_ro(model.actuator_ctrlrange[:JOINT_COUNT]),
        home_qpos=_ro(key.qpos[list(qpos_adr)]),
        home_ctrl=_ro(key.ctrl[:JOINT_COUNT]),
        tcp_site=TCP_SITE,
        timestep=float(model.opt.timestep),
        joint_qpos_adr=qpos_adr,
        joint_dof_adr=dof_adr,
    )


def load_robot_model() -> RobotModelInfo:
    """원본 모델을 그대로 컴파일해 로봇 정보를 읽는다."""
    return read_model_info(load_original_spec().compile(), compute_model_id())
