"""US4 충돌 시험이 함께 쓰는 관절 상태와 도우미 (T035–T037).

관절 상태는 기본 장면(바닥 + 베이스 원통)에서 찾아 고정한 값이다. 각 금지 사례는 해당 범주의 쌍만 margin 이내이고
(침투 ≥ 2 mm), 나머지 판정 대상 쌍은 모두 margin보다 멀다. shoulder_link–바닥은 어느 자세에서나 3.0 mm다
(shoulder_link는 수직축으로만 돈다).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from motionlab_core import load_scene
from motionlab_core.scene import ComposedScene, compose_scene

SCENES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "scenes"

HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
SELF_Q = np.array([-1.57, -0.49, -0.56, 1.12, -2.7, 0.0])  # forearm–wrist_2·wrist_3 겹침
BASE_Q = np.array([-1.57, -0.5, 2.81, -3.76, 1.23, 0.0])  # 베이스 원통–forearm·wrist_1 겹침
FLOOR_Q = np.array([-1.5708, -0.65, 1.5708, -1.5708, -1.5708, 0.0])  # 손목이 바닥 아래로

# 계약(collision-policy.md §판정 대상 형상쌍)의 인접 링크 쌍. 베이스 원통은 base body에 붙어 있다.
ADJACENT_BODIES = {
    frozenset(p)
    for p in (
        ("base", "shoulder_link"),
        ("shoulder_link", "upper_arm_link"),
        ("upper_arm_link", "forearm_link"),
        ("forearm_link", "wrist_1_link"),
        ("wrist_1_link", "wrist_2_link"),
        ("wrist_2_link", "wrist_3_link"),
    )
}

# 원본 로봇 충돌 형상의 라벨: 이름이 없으므로 "<body>/<그 body 안 충돌 형상 순번>"
ROBOT_GEOM_LABELS = {
    "shoulder_link/0",
    "upper_arm_link/0",
    "upper_arm_link/1",
    "forearm_link/0",
    "forearm_link/1",
    "wrist_1_link/0",
    "wrist_2_link/0",
    "wrist_2_link/1",
    "wrist_3_link/0",
}


def compose(name: str) -> ComposedScene:
    """``tests/fixtures/scenes/<name>.yaml`` 또는 ``"default"``(configs/scenes/default.yaml)를 합성한다."""
    if name == "default":
        path = Path(__file__).resolve().parents[2] / "configs" / "scenes" / "default.yaml"
    else:
        path = SCENES_DIR / f"{name}.yaml"
    return compose_scene(load_scene(path))


def pair_key(a: str, b: str) -> frozenset[str]:
    return frozenset((a, b))


def labels_of(pairs) -> set[frozenset[str]]:
    """PairDistance·GeomPair 목록 → 라벨 쌍 집합(순서 무관)."""
    return {pair_key(p.geom1, p.geom2) for p in pairs}
