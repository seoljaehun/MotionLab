"""장면 정의와 합성 (docs/architecture.md C03, research R2·R4, contracts/scene-schema.md).

합성: 원본 scene.xml(바닥 + UR5e)의 MjSpec 사본에 베이스 원통(`BASE_PROXY`)을 `base` body에 붙이고
`base`–`shoulder_link` 접촉을 제외한 뒤 컴파일한다. 원본 파일은 바꾸지 않는다.

장애물(data-model §장면 Obstacle)은 World body에 직접 붙인 정적 충돌 geom이다(body·joint를 더하지 않는다).
겹침(로봇·장애물·베이스 원통)은 합성 오류가 아니다. 판정은 상태 검사(US4)가 한다.

검증 위반은 모두 ``CoreError(INVALID_SCENE)``이고 ``field``는 문제 필드 경로(예: ``obstacles[1].size``)다.
관절 한계는 모델이 있어야 알 수 있으므로 ``compose_scene``에서 확인한다.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

from .contracts import (
    BASE_PROXY,
    JOINT_COUNT,
    OBSTACLE_SIZE_LENGTH,
    GeomCategory,
    ModelId,
    Obstacle,
    ObstacleShape,
    SceneDefinition,
    SceneId,
)
from .errors import CoreError, ErrorCode
from .model import RobotModelInfo, compute_model_id, load_original_spec, read_model_info
from .validation import check_joint_positions, check_quaternion, check_vector
from .yaml_io import check_keys, expect_type, join_path, load_yaml

__all__ = ["CollisionGeom", "ComposedScene", "Scene", "compose_scene", "compute_scene_id", "load_scene"]

_CODE = ErrorCode.INVALID_SCENE
_SCENE_KEYS = ("name", "base_proxy", "obstacles", "initial_joint_positions")
_OBSTACLE_KEYS = ("name", "shape", "position", "orientation", "size")
_NAME_RE = re.compile(r"[a-z0-9_-]{1,64}")

# 베이스 원통은 합성기가 정확히 하나 붙인다. 장애물이 이 종류·이름을 쓰면 개수 위반(data-model §장면)
_RESERVED_SHAPE = "base_proxy"

# 원본 scene.xml의 바닥 geom 이름
_FLOOR_GEOM = "floor"
_WORLD_BODY_ID = 0

_MJ_GEOM_TYPE = {
    ObstacleShape.BOX: mujoco.mjtGeom.mjGEOM_BOX,
    ObstacleShape.CYLINDER: mujoco.mjtGeom.mjGEOM_CYLINDER,
    ObstacleShape.SPHERE: mujoco.mjtGeom.mjGEOM_SPHERE,
}

# research R4: base가 world에 고정돼 parent 필터가 적용되지 않는 인접 쌍
_EXCLUDED_BODY_PAIRS = (("base", "shoulder_link"),)


@dataclass(frozen=True)
class CollisionGeom:
    """불러온 장면의 충돌 형상 하나(contype 또는 conaffinity ≠ 0인 geom)."""

    geom_id: int  # 컴파일된 모델의 geom 번호
    name: str | None  # geom 이름. 원본 로봇의 충돌 형상은 이름이 없다
    body: str  # 소속 body 이름. World는 "world"
    category: GeomCategory


@dataclass(frozen=True, eq=False)
class Scene:
    """불러온 장면 (data-model §Scene)."""

    scene_id: SceneId
    model_id: ModelId
    definition: SceneDefinition
    initial_joint_positions: np.ndarray  # (6,) rad, 지정 값 또는 Home. 읽기 전용
    collision_geoms: tuple[CollisionGeom, ...]  # geom 번호 순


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
    return parse_scene_definition(load_yaml(path, error_code=_CODE))


def parse_scene_definition(data: Any) -> SceneDefinition:
    """메모리의 장면 설정에 YAML 파일과 같은 형식 검증을 적용한다."""
    data = check_keys(data, allowed=_SCENE_KEYS, required=("name", "base_proxy"), error_code=_CODE)
    name = expect_type(data["name"], str, path="name", error_code=_CODE)
    base_proxy = expect_type(data["base_proxy"], str, path="base_proxy", error_code=_CODE)
    raw_obstacles = data.get("obstacles")
    if raw_obstacles is None:  # 키 생략과 null만 "장애물 없음". false·{}·"" 같은 잘못된 타입은 아래에서 거절
        raw_obstacles = []
    expect_type(raw_obstacles, list, path="obstacles", error_code=_CODE)
    obstacles = tuple(_parse_obstacle(raw, i) for i, raw in enumerate(raw_obstacles))
    initial = data.get("initial_joint_positions")
    if initial is not None:
        expect_type(initial, list, path="initial_joint_positions", error_code=_CODE)
        initial = check_vector(initial, JOINT_COUNT, name="initial_joint_positions", code=_CODE)
    _check_name(name, "name")
    definition = SceneDefinition(
        name=name, base_proxy=base_proxy, obstacles=obstacles, initial_joint_positions=initial
    )
    _check_definition(definition)
    return definition


def _parse_obstacle(raw: Any, index: int) -> Obstacle:
    """YAML 장애물 항목 하나를 키·타입 확인 후 ``Obstacle``로 바꾼다."""
    path = join_path("obstacles", index)
    raw = check_keys(raw, allowed=_OBSTACLE_KEYS, required=_OBSTACLE_KEYS, path=path, error_code=_CODE)
    name = expect_type(raw["name"], str, path=join_path(path, "name"), error_code=_CODE)
    shape = expect_type(raw["shape"], str, path=join_path(path, "shape"), error_code=_CODE)
    arrays = {
        key: expect_type(raw[key], list, path=join_path(path, key), error_code=_CODE)
        for key in ("position", "orientation", "size")
    }
    return _make_obstacle(path, name, shape, **arrays)


def _make_obstacle(
    path: str, name: object, shape: object, position: object, orientation: object, size: object
) -> Obstacle:
    """장애물 값 규칙(data-model §Obstacle)을 확인하고 ``Obstacle``을 만든다."""
    _check_name(name, join_path(path, "name"))
    if name == BASE_PROXY.name:
        raise CoreError(
            _CODE,
            f"obstacle name {name!r} is reserved for the base proxy (exactly one, added by the composer)",
            field=join_path(path, "name"),
        )
    shape_field = join_path(path, "shape")
    if shape == _RESERVED_SHAPE:
        raise CoreError(
            _CODE, "shape 'base_proxy' is not an obstacle; the base proxy is added by the composer", field=shape_field
        )
    try:
        kind = ObstacleShape(shape)
    except ValueError:
        allowed = [s.value for s in ObstacleShape]
        raise CoreError(_CODE, f"unknown shape {shape!r}; allowed: {allowed}", field=shape_field) from None
    pos = check_vector(position, 3, name=join_path(path, "position"), code=_CODE)
    quat = check_quaternion(orientation, name=join_path(path, "orientation"), code=_CODE)
    size_field = join_path(path, "size")
    sz = check_vector(size, OBSTACLE_SIZE_LENGTH[kind], name=size_field, code=_CODE)
    if np.any(sz <= 0.0):
        raise CoreError(_CODE, f"size values must be > 0, got {_floats(sz)}", field=size_field)
    return Obstacle(name=str(name), shape=kind, position=pos, orientation=quat, size=sz)


def _check_name(name: object, field: str) -> None:
    if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
        raise CoreError(_CODE, f"name must match {_NAME_RE.pattern}, got {name!r}", field=field)


def _check_definition(definition: SceneDefinition) -> None:
    """모델 없이 확인할 수 있는 장면 정의 규칙."""
    _check_name(definition.name, "name")
    if definition.base_proxy != BASE_PROXY.name:
        raise CoreError(
            _CODE, f"base_proxy must be {BASE_PROXY.name!r}, got {definition.base_proxy!r}", field="base_proxy"
        )
    seen: set[str] = set()
    for i, ob in enumerate(definition.obstacles):
        path = join_path("obstacles", i)
        _make_obstacle(path, ob.name, ob.shape, ob.position, ob.orientation, ob.size)
        if ob.name in seen:
            raise CoreError(_CODE, f"duplicate obstacle name {ob.name!r}", field=join_path(path, "name"))
        seen.add(ob.name)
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


def _add_obstacles(spec: mujoco.MjSpec, obstacles: tuple[Obstacle, ...]) -> None:
    """장애물을 World body의 정적 충돌 geom으로 붙인다. MuJoCo size 3칸 중 남는 칸은 0이다.

    원본 모델의 geom 이름(예: ``floor``)과 겹치는 장애물 이름은 ``INVALID_SCENE``이다.
    """
    taken = {g.name for g in spec.geoms if g.name}
    for i, ob in enumerate(obstacles):
        if ob.name in taken:
            raise CoreError(
                _CODE, f"obstacle name {ob.name!r} is already a geom of the original model", field=f"obstacles[{i}].name"
            )
        size = np.zeros(3)
        size[: ob.size.shape[0]] = ob.size
        spec.worldbody.add_geom(
            name=ob.name,
            type=_MJ_GEOM_TYPE[ob.shape],
            size=size.tolist(),
            pos=_floats(ob.position),
            quat=_floats(ob.orientation),
            contype=1,
            conaffinity=1,
        )


def _collision_geoms(model: mujoco.MjModel, obstacle_names: set[str]) -> tuple[CollisionGeom, ...]:
    """충돌 geom마다 범주를 정한다(data-model §Scene)."""
    result = []
    for g in range(model.ngeom):
        if not (model.geom_contype[g] or model.geom_conaffinity[g]):
            continue
        name = model.geom(g).name or None
        body_id = int(model.geom_bodyid[g])
        if name == BASE_PROXY.name:
            category = GeomCategory.BASE_PROXY
        elif name in obstacle_names:
            category = GeomCategory.OBSTACLE
        elif name == _FLOOR_GEOM and body_id == _WORLD_BODY_ID:
            category = GeomCategory.FLOOR
        elif body_id != _WORLD_BODY_ID:
            category = GeomCategory.ROBOT_LINK
        else:  # 원본 scene.xml에 바닥 말고 다른 World 충돌 형상이 생긴 경우
            raise RuntimeError(f"uncategorized world collision geom {g} ({name!r})")
        result.append(CollisionGeom(geom_id=g, name=name, body=model.body(body_id).name, category=category))
    return tuple(result)


def compose_scene(definition: SceneDefinition) -> ComposedScene:
    """원본 모델에 장면을 합성해 컴파일하고 초기 관절 상태를 정한다."""
    if not isinstance(definition, SceneDefinition):
        raise CoreError(ErrorCode.INVALID_INPUT, f"expected SceneDefinition, got {type(definition).__name__}")
    _check_definition(definition)

    spec = load_original_spec()
    _add_base_proxy(spec)
    _add_obstacles(spec, definition.obstacles)
    for body1, body2 in _EXCLUDED_BODY_PAIRS:
        spec.add_exclude(bodyname1=body1, bodyname2=body2)
    try:
        model = spec.compile()
    except ValueError as exc:  # 원본은 그대로 컴파일되므로 실패는 추가한 형상 때문이다(예: 원본 geom 이름 "floor"와 중복)
        raise CoreError(_CODE, f"scene does not compile with the original model: {exc}", field="obstacles") from exc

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
        collision_geoms=_collision_geoms(model, {ob.name for ob in definition.obstacles}),
    )
    return ComposedScene(model=model, scene=scene, info=info)
