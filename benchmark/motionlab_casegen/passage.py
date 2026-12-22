"""통로 치수와 통로를 이루는 장애물까지의 링크 여유 (data-model §BenchmarkType ``narrow-passage``, spec FR-033).

후보 파일의 ``passage``가 통로를 이루는 장애물을 정한다.

- ``width``: 통로 양옆 장애물 두 개. 두 형상 사이의 최소 거리가 통로 폭이다.
- ``height``(선택): 통로 아래·위 장애물 두 개. 두 형상 사이의 최소 거리가 통로 높이다.
- ``length``(선택): 통로 길이를 정하는 상자와 그 상자의 축(``x``·``y``·``z``). 그 축의 전체 길이(반변 × 2)가 통로 길이다.

링크 여유는 최종 경로의 조밀 표본 전체에서 잰 최솟값이다. 합격 판정은 ``clearance.min_distance_m``이 하고, 여기 값은 기록용이다.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

import mujoco
import numpy as np

from motionlab_core.contracts import SceneDefinition
from motionlab_core.scene import compose_scene

from .context import CaseContext

__all__ = ["PASSAGE_AXES", "check_passage", "passage_record"]

PASSAGE_AXES = ("x", "y", "z")


def check_passage(passage: Mapping[str, Any], scene: SceneDefinition) -> None:
    """통로 정의가 장면의 장애물을 가리키는지 본다. 틀리면 ``ValueError``."""
    shapes = {ob.name: ob.shape for ob in scene.obstacles}
    for name in _members(passage):
        if name not in shapes:
            raise ValueError(f"passage names an obstacle that is not in the scene: {name!r}")
    length = passage.get("length")
    if length is not None:
        if length["obstacle"] not in shapes:
            raise ValueError(f"passage names an obstacle that is not in the scene: {length['obstacle']!r}")
        if shapes[length["obstacle"]] != "box":
            raise ValueError("passage.length needs a box")


def passage_record(ctx: CaseContext, passage: Mapping[str, Any], configurations: Iterable[Any]) -> dict[str, Any]:
    check_passage(passage, ctx.scene_definition)
    boxes = {ob.name: ob for ob in ctx.scene_definition.obstacles}
    length = passage.get("length")
    members = _members(passage)
    links: dict[str, dict[str, Any]] = {}
    sides: dict[str, dict[str, Any]] = {name: {"distance_m": None, "link": None} for name in members}
    for q in configurations:
        for pair in ctx.pair_distances(q):
            wall = next((g for g in (pair.geom1, pair.geom2) if g in sides), None)
            if wall is None:
                continue
            geom = pair.geom2 if wall == pair.geom1 else pair.geom1
            link, distance = geom.split("/")[0], float(pair.distance)
            if link not in links or distance < links[link]["distance_m"]:
                links[link] = {"distance_m": distance, "obstacle": wall}
            if sides[wall]["distance_m"] is None or distance < sides[wall]["distance_m"]:
                sides[wall] = {"distance_m": distance, "link": link}
    return {
        "definition": {key: dict(value) if isinstance(value, Mapping) else list(value) for key, value in passage.items()},
        "width_m": _gap(ctx, *passage["width"]),
        "height_m": _gap(ctx, *passage["height"]) if passage.get("height") else None,
        "length_m": None if length is None
        else 2.0 * float(boxes[length["obstacle"]].size[PASSAGE_AXES.index(length["axis"])]),
        "link_clearance_m": dict(sorted(links.items(), key=lambda item: item[1]["distance_m"])),
        "obstacle_clearance_m": sides,
    }


def _members(passage: Mapping[str, Any]) -> list[str]:
    return [*passage["width"], *(passage.get("height") or ())]


def _gap(ctx: CaseContext, first: str, second: str) -> float:
    """고정된 장애물 두 개 사이의 최소 거리. 로봇 자세와 무관하다."""
    model = compose_scene(ctx.scene_definition).model
    data = mujoco.MjData(model)
    mujoco.mj_kinematics(model, data)
    ids = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, name) for name in (first, second)]
    if min(ids) < 0:
        raise ValueError(f"passage geoms not found: {first!r}, {second!r}")
    return float(mujoco.mj_geomDistance(model, data, ids[0], ids[1], 10.0, np.zeros(6)))
