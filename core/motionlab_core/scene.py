"""장면 정의와 합성 (docs/architecture.md C03, research R2·R4, contracts/scene-schema.md).

합성: 원본 scene.xml(바닥 + UR5e)의 MjSpec 사본에 베이스 원통(`BASE_PROXY`)을 `base` body에 붙이고
`base`–`shoulder_link` 접촉을 제외한 뒤 컴파일한다. 원본 파일은 바꾸지 않는다.

현재 범위(T020): 기본 장면(장애물 없음). `load_scene`은 최상위 키·기본 타입만 검사한다.
장애물 schema 전체 검증은 T029, 장애물 합성과 형상 범주 표는 T030에서 더한다.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

from .contracts import BASE_PROXY, JOINT_COUNT, ModelId, SceneDefinition, SceneId
from .errors import CoreError, ErrorCode
from .model import RobotModelInfo, compute_model_id, load_original_spec, read_model_info
from .validation import check_joint_positions, check_vector
from .yaml_io import check_keys, expect_type, load_yaml

__all__ = ["ComposedScene", "Scene", "compose_scene", "compute_scene_id", "load_scene"]

_CODE = ErrorCode.INVALID_SCENE
_SCENE_KEYS = ("name", "base_proxy", "obstacles", "initial_joint_positions")
_NAME_RE = re.compile(r"[a-z0-9_-]{1,64}")

# research R4: base가 world에 고정돼 parent 필터가 적용되지 않는 인접 쌍
_EXCLUDED_BODY_PAIRS = (("base", "shoulder_link"),)


@dataclass(frozen=True, eq=False)
class Scene:
    """불러온 장면 (data-model §Scene)."""

    scene_id: SceneId
    model_id: ModelId
    definition: SceneDefinition
    initial_joint_positions: np.ndarray  # (6,) rad, 지정 값 또는 Home. 읽기 전용


@dataclass(frozen=True, eq=False)
class ComposedScene:
    """합성 결과: 컴파일한 모델, 장면, 로봇 정보."""

    model: mujoco.MjModel
    scene: Scene
    info: RobotModelInfo


# ---------------------------------------------------------------------------
# 장면 ID (contracts/scene-schema.md §장면 ID 정규화)
# ---------------------------------------------------------------------------


def _floats(arr: np.ndarray) -> list[float]:
    return [float(x) for x in arr]


def compute_scene_id(definition: SceneDefinition, model_id: ModelId) -> SceneId:
    """정규화 JSON(키 정렬, 공백 없음, 실수는 Python repr)의 sha256 앞 12자."""
    canonical = {
        "model_id": str(model_id),
        "name": definition.name,
        "base_proxy": definition.base_proxy,
        "initial_joint_positions": (
            None if definition.initial_joint_positions is None else _floats(definition.initial_joint_positions)
        ),
        "obstacles": [
            {
                "name": ob.name,
                "shape": ob.shape.value,
                "position": _floats(ob.position),
                "orientation": _floats(ob.orientation),
                "size": _floats(ob.size),
            }
            for ob in definition.obstacles  # 파일 순서 유지
        ],
    }
    text = json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return SceneId(f"{definition.name}@sha256:{digest}")


# ---------------------------------------------------------------------------
# 장면 파일 읽기
# ---------------------------------------------------------------------------


def load_scene(path: str | Path) -> SceneDefinition:
    """YAML 장면 정의를 읽고 검증한다. 위반은 모두 ``CoreError(INVALID_SCENE)``."""
    data = load_yaml(path, error_code=_CODE)
    check_keys(data, allowed=_SCENE_KEYS, required=("name", "base_proxy"), error_code=_CODE)
    name = expect_type(data["name"], str, path="name", error_code=_CODE)
    base_proxy = expect_type(data["base_proxy"], str, path="base_proxy", error_code=_CODE)
    obstacles = data.get("obstacles") or []
    expect_type(obstacles, list, path="obstacles", error_code=_CODE)
    if obstacles:
        # TODO(T029): 장애물 schema 검증과 Obstacle 변환
        raise CoreError(_CODE, "obstacles are not supported yet", field="obstacles")
    initial = data.get("initial_joint_positions")
    if initial is not None:
        expect_type(initial, list, path="initial_joint_positions", error_code=_CODE)
        initial = check_vector(initial, JOINT_COUNT, name="initial_joint_positions", code=_CODE)
    definition = SceneDefinition(name=name, base_proxy=base_proxy, initial_joint_positions=initial)
    _check_definition(definition)
    return definition


def _check_definition(definition: SceneDefinition) -> None:
    """모델 없이 확인할 수 있는 장면 정의 규칙."""
    if not isinstance(definition.name, str) or not _NAME_RE.fullmatch(definition.name):
        raise CoreError(_CODE, f"name must match {_NAME_RE.pattern}, got {definition.name!r}", field="name")
    if definition.base_proxy != BASE_PROXY.name:
        raise CoreError(
            _CODE, f"base_proxy must be {BASE_PROXY.name!r}, got {definition.base_proxy!r}", field="base_proxy"
        )
    if definition.initial_joint_positions is not None:
        check_vector(definition.initial_joint_positions, JOINT_COUNT, name="initial_joint_positions", code=_CODE)


# ---------------------------------------------------------------------------
# 합성
# ---------------------------------------------------------------------------


def _add_base_proxy(spec: mujoco.MjSpec) -> None:
    """베이스 원통을 base body에 붙인다(docs/architecture.md §구성요소 간 약속 — 베이스 충돌 형상).

    base의 childclass(`ur5e`)를 물려받아 contype·conaffinity = 1인 충돌 형상이 된다.
    """
    spec.body("base").add_geom(
        name=BASE_PROXY.name,
        type=mujoco.mjtGeom.mjGEOM_CYLINDER,
        size=[BASE_PROXY.radius, BASE_PROXY.half_height, 0.0],
        pos=list(BASE_PROXY.local_center),
        quat=list(BASE_PROXY.local_quaternion),
        contype=1,
        conaffinity=1,
    )


def compose_scene(definition: SceneDefinition) -> ComposedScene:
    """원본 모델에 장면을 합성해 컴파일하고 초기 관절 상태를 정한다."""
    _check_definition(definition)
    if definition.obstacles:
        # TODO(T030): 장애물을 정적 world geom으로 합성
        raise CoreError(_CODE, "obstacles are not supported yet", field="obstacles")

    spec = load_original_spec()
    _add_base_proxy(spec)
    for body1, body2 in _EXCLUDED_BODY_PAIRS:
        spec.add_exclude(bodyname1=body1, bodyname2=body2)
    model = spec.compile()

    model_id = compute_model_id()
    info = read_model_info(model, model_id)
    if definition.initial_joint_positions is None:
        initial = info.home_qpos
    else:
        initial = check_joint_positions(
            definition.initial_joint_positions, info.joint_ranges, name="initial_joint_positions", code=_CODE
        )
    scene = Scene(
        scene_id=compute_scene_id(definition, model_id),
        model_id=model_id,
        definition=definition,
        initial_joint_positions=initial,
    )
    return ComposedScene(model=model, scene=scene, info=info)
