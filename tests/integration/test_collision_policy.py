"""T035: 판정 대상 형상쌍 분류 (contracts/collision-policy.md §판정 대상 형상쌍, spec FR-021).

- 허용 접촉 = 인접 링크 쌍(base–shoulder … wrist_2–wrist_3, 베이스 원통–shoulder_link 포함) + 베이스 원통·base–바닥.
- 그 밖의 로봇 링크 쌍은 모두 ``self`` · ``base`` · ``floor`` · ``obstacle`` 중 하나로 판정 대상이다.
- 로봇 링크가 끼지 않는 쌍(장애물–장애물, 장애물–베이스 원통, 장애물–바닥)은 판정 대상이 아니다.
- 같은 링크 안의 두 충돌 형상은 한 강체라 쌍이 아니다(계약: "다른 로봇 링크의 충돌 형상").

기대 집합은 ``Scene.collision_geoms``(범주·소속 body)와 계약의 인접 목록에서 따로 만든다.
"""

from __future__ import annotations

import itertools

import pytest

from motionlab_core import Simulation, load_scene
from motionlab_core.collision import CollisionChecker, classify_pairs, geom_labels
from motionlab_core.config import load_collision_policy
from motionlab_core.contracts import BASE_PROXY, GeomCategory, PairCategory

from ._collision_cases import ADJACENT_BODIES, ROBOT_GEOM_LABELS, SCENES_DIR, compose

ROBOT = GeomCategory.ROBOT_LINK
OTHER_TO_PAIR = {
    GeomCategory.ROBOT_LINK: PairCategory.SELF,
    GeomCategory.BASE_PROXY: PairCategory.BASE,
    GeomCategory.FLOOR: PairCategory.FLOOR,
    GeomCategory.OBSTACLE: PairCategory.OBSTACLE,
}


@pytest.fixture(scope="module", params=["default", "valid_three_shapes"])
def composed(request):
    return compose(request.param)


def _ids(pairs) -> set[frozenset[int]]:
    return {frozenset((p.geom1_id, p.geom2_id)) for p in pairs}


def _expected(composed):
    """계약대로 만든 (허용 쌍, {판정 대상 쌍: 범주})."""
    allowed: set[frozenset[int]] = set()
    checked: dict[frozenset[int], PairCategory] = {}
    for a, b in itertools.combinations(composed.scene.collision_geoms, 2):
        key = frozenset((a.geom_id, b.geom_id))
        cats = {a.category, b.category}
        if cats == {GeomCategory.BASE_PROXY, GeomCategory.FLOOR}:
            allowed.add(key)  # 허용 접촉 3: 베이스 원통–바닥
            continue
        if ROBOT not in cats or a.body == b.body:
            continue
        if frozenset((a.body, b.body)) in ADJACENT_BODIES:
            allowed.add(key)  # 허용 접촉 1(베이스 원통–shoulder_link 포함)
            continue
        other = b if a.category is ROBOT else a
        checked[key] = OTHER_TO_PAIR[other.category]
    return allowed, checked


def test_allowed_pairs_are_exactly_adjacent_links_and_base_floor(composed):
    allowed, _ = _expected(composed)
    table = classify_pairs(composed)
    assert _ids(table.allowed) == allowed
    assert all(p.category is None for p in table.allowed)
    by_id = {g.geom_id: g for g in composed.scene.collision_geoms}
    bodies = {frozenset((by_id[p.geom1_id].body, by_id[p.geom2_id].body)) for p in table.allowed}
    # 원본 base 링크에는 충돌 형상이 없으므로 base 쪽은 베이스 원통이 대신한다
    assert ADJACENT_BODIES <= bodies | {frozenset(("base", "shoulder_link"))}
    assert frozenset(("base", "world")) in bodies  # 베이스 원통–바닥


def test_every_other_robot_link_pair_is_checked_with_its_category(composed):
    _, checked = _expected(composed)
    table = classify_pairs(composed)
    assert {frozenset((p.geom1_id, p.geom2_id)): p.category for p in table.checked} == checked
    assert len(table.checked) == len(checked)  # 중복 없음
    assert not _ids(table.checked) & _ids(table.allowed)


def test_pairs_without_robot_link_are_not_checked(composed):
    by_id = {g.geom_id: g for g in composed.scene.collision_geoms}
    for p in classify_pairs(composed).checked:
        assert ROBOT in {by_id[p.geom1_id].category, by_id[p.geom2_id].category}


def test_geoms_of_one_link_are_not_paired(composed):
    table = classify_pairs(composed)
    by_id = {g.geom_id: g for g in composed.scene.collision_geoms}
    for p in table.checked + table.allowed:
        assert by_id[p.geom1_id].body != by_id[p.geom2_id].body or by_id[p.geom1_id].category is not ROBOT


def test_default_scene_categories():
    table = classify_pairs(compose("default"))
    cats = {p.category for p in table.checked}
    assert cats == {PairCategory.SELF, PairCategory.BASE, PairCategory.FLOOR}
    # 로봇 충돌 형상 9개: 바닥 9쌍, 베이스 원통은 shoulder_link를 뺀 8쌍
    assert sum(p.category is PairCategory.FLOOR for p in table.checked) == 9
    assert sum(p.category is PairCategory.BASE for p in table.checked) == 8


def test_obstacle_pairs_are_every_robot_geom_times_every_obstacle():
    composed = compose("valid_three_shapes")
    table = classify_pairs(composed)
    obstacle_pairs = [p for p in table.checked if p.category is PairCategory.OBSTACLE]
    assert len(obstacle_pairs) == len(ROBOT_GEOM_LABELS) * len(composed.scene.definition.obstacles)
    names = {o.name for o in composed.scene.definition.obstacles}
    for p in obstacle_pairs:
        assert len({p.geom1, p.geom2} & names) == 1
        assert len({p.geom1, p.geom2} & ROBOT_GEOM_LABELS) == 1


def test_geom_labels(composed):
    labels = geom_labels(composed.scene.collision_geoms)
    assert set(labels) == {g.geom_id for g in composed.scene.collision_geoms}
    assert len(set(labels.values())) == len(labels)  # 유일
    robot = {labels[g.geom_id] for g in composed.scene.collision_geoms if g.category is ROBOT}
    assert robot == ROBOT_GEOM_LABELS
    for g in composed.scene.collision_geoms:
        if g.name is not None:
            assert labels[g.geom_id] == g.name
    assert BASE_PROXY.name in labels.values() and "floor" in labels.values()
    table = classify_pairs(composed)
    for p in table.checked + table.allowed:
        assert (p.geom1, p.geom2) == (labels[p.geom1_id], labels[p.geom2_id])
        assert p.geom1_id < p.geom2_id  # geom 번호 순


def test_checker_exposes_pairs_and_configured_policy(composed):
    checker = CollisionChecker(composed)
    assert checker.pairs == classify_pairs(composed)
    assert checker.policy == load_collision_policy()


def test_simulation_collision_follows_scene_switch(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as sim:
        assert sim.collision.pairs == classify_pairs(compose("default"))
        sim.switch_scene(load_scene(SCENES_DIR / "valid_three_shapes.yaml"))
        assert sim.collision.pairs == classify_pairs(compose("valid_three_shapes"))
