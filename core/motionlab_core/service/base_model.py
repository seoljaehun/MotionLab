"""Windows에 한 번 보내는 장애물 없는 기본 모델 (specs/003-windows-integration/research.md R4)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import mujoco
import numpy as np

from ..contracts import BASE_PROXY, SceneDefinition
from ..model import RobotModelInfo
from ..scene import compose_scene


@dataclass(frozen=True, eq=False)
class BaseModel:
    data: bytes  # compiled MJB
    sha256: str
    info: RobotModelInfo


def build_base_model() -> BaseModel:
    composed = compose_scene(SceneDefinition(name="base-model", base_proxy=BASE_PROXY.name))
    buffer = np.zeros(mujoco.mj_sizeModel(composed.model), dtype=np.uint8)
    mujoco.mj_saveModel(composed.model, None, buffer)
    data = buffer.tobytes()
    return BaseModel(data, hashlib.sha256(data).hexdigest(), composed.info)
