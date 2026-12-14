"""T036: 단일 상태 판정과 형상 거리 (contracts/collision-policy.md §단일 상태 판정, data-model §검증 결과).

- 범주(``self`` · ``base`` · ``floor`` · ``obstacle``)마다 금지 접촉은 ``INVALID``이고 그 쌍을 보고한다.
- 허용 접촉만 있는 Home은 ``VALID``이고 허용 쌍은 보고하지 않는다. 판정 대상 중 최소 거리 쌍은 바닥–shoulder_link다
  (shoulder_link 캡슐 아래 끝이 바닥 위 3.0 mm. 베이스 원통–upper_arm_link 3.899 mm보다 가깝다).
- 접촉 없이 ``d < margin``이면 ``INVALID``, ``margin_m: 0``이면 ``VALID``. ``d = margin``은 ``INVALID``.
- 거리는 해석해(tests/reference/ref_geometry.py)와 거리 허용차 안에서 같다.
- 비유한 거리가 하나라도 나오면 ``INCOMPLETE``(``NON_FINITE_DISTANCE``).
"""

from __future__ import annotations

import dataclasses
import math

import mujoco
import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, load_scene
from motionlab_core import collision as collision_module
from motionlab_core.collision import CollisionChecker, geom_labels
from motionlab_core.config import load_collision_policy
from motionlab_core.contracts import (
    COLLISION_POLICY_VERSION,
    IncompleteReason,
    JointState,
    PairCategory,
    PairDistance,
    StateCheckPolicy,
    Verdict,
)
from motionlab_core.errors import ErrorCode
from tests.reference import ref_geometry as rg

from ._collision_cases import BASE_Q, FLOOR_Q, HOME, SCENES_DIR, SELF_Q, compose, labels_of, pair_key

POLICY = load_collision_policy()
MARGIN = POLICY.margin_m
UP = np.array([0.0, 0.0, 1.0])


@pytest.fixture(scope="module")
def default_checker():
    return CollisionChecker(compose("default"))


def _checker(name: str, **policy_changes) -> CollisionChecker:
    policy = dataclasses.replace(POLICY, **policy_changes) if policy_changes else None
    return CollisionChecker(compose(name), policy=policy)


def _geom_pose(composed, label: str, q: np.ndarray):
    """판정과 별도인 MjData에서 형상의 World 위치·회전·size를 얻는다(FK는 US2에서 독립 검증)."""
    by_label = {v: k for k, v in geom_labels(composed.scene.collision_geoms).items()}
    gid = by_label[label]
    m = composed.model
    d = mujoco.MjData(m)
    d.qpos[np.array(composed.info.joint_qpos_adr)] = q
    mujoco.mj_kinematics(m, d)
    return d.geom_xpos[gid].copy(), d.geom_xmat[gid].reshape(3, 3).copy(), m.geom_size[gid].copy()


def _ordered_points(pd: PairDistance, first: str) -> np.ndarray:
    """``first`` 형상 쪽 점이 앞에 오도록 최근접점을 돌려준다."""
    if pd.geom1 == first:
        return np.asarray(pd.points)
    assert pd.geom2 == first
    return np.asarray(pd.points)[::-1]


# ---------------------------------------------------------------------------
# 금지 접촉: 범주마다 INVALID, 쌍 보고
# ---------------------------------------------------------------------------

FORBIDDEN = [
    # (범주, 장면, 관절 상태, 반드시 보고할 쌍)
    (PairCategory.SELF, "default", SELF_Q, ("forearm_link/1", "wrist_3_link/0")),
    (PairCategory.BASE, "default", BASE_Q, ("pose_base_proxy", "wrist_1_link/0")),
    (PairCategory.FLOOR, "default", FLOOR_Q, ("floor", "wrist_3_link/0")),
    (PairCategory.OBSTACLE, "collision_obstacle_contact", HOME, ("probe", "forearm_link/1")),
]


@pytest.mark.parametrize(("category", "scene", "q", "pair"), FORBIDDEN, ids=[c.value for c, *_ in FORBIDDEN])
def test_forbidden_contact_is_invalid_and_reported(category, scene, q, pair):
    result = _checker(scene).check_state(q)
    assert result.verdict is Verdict.INVALID
    assert result.incomplete_reason is None
    assert pair_key(*pair) in labels_of(result.violations)
    assert {v.category for v in result.violations} == {category}  # 사례마다 그 범주만 위반
    for v in result.violations:
        assert v.distance <= MARGIN
    # 접촉(침투)이다: 최소 거리 쌍은 보고된 위반 중 하나이고 음수
    assert result.min_distance is not None
    assert result.min_distance.distance < 0.0
    assert result.min_distance.distance == min(v.distance for v in result.violations)
    assert pair_key(result.min_distance.geom1, result.min_distance.geom2) in labels_of(result.violations)


# ---------------------------------------------------------------------------
# 허용 접촉만 있는 Home
# ---------------------------------------------------------------------------


def test_home_allowed_contacts_overlap_but_are_not_reported(default_checker):
    composed = compose("default")
    m = composed.model
    d = mujoco.MjData(m)
    d.qpos[np.array(composed.info.joint_qpos_adr)] = HOME
    mujoco.mj_kinematics(m, d)
    fromto = np.zeros(6)
    by_id = {g.geom_id: g for g in composed.scene.collision_geoms}

    # 전제: Home에서 허용 쌍이 실제로 겹치거나 닿는다(self·base·floor 각각)
    touching = set()
    for p in default_checker.pairs.allowed:
        if mujoco.mj_geomDistance(m, d, p.geom1_id, p.geom2_id, 1.0, fromto) <= 0.0:
            touching.add(frozenset((by_id[p.geom1_id].category.value, by_id[p.geom2_id].category.value)))
    assert frozenset(("robot_link",)) in touching  # 인접 링크(self 쪽 허용)
    assert frozenset(("base_proxy", "robot_link")) in touching  # 베이스 원통–shoulder_link(base 쪽 허용)
    assert frozenset(("base_proxy", "floor")) in touching  # 베이스 원통–바닥(floor 쪽 허용)

    result = default_checker.check_state(HOME)
    assert result.verdict is Verdict.VALID
    assert result.violations == ()
    assert result.incomplete_reason is None
    allowed = labels_of(default_checker.pairs.allowed)
    assert pair_key(result.min_distance.geom1, result.min_distance.geom2) not in allowed
    # 최소 거리 쌍(수치 기대값은 두지 않는다. 거리 정확도는 해석해 비교가 본다)
    assert pair_key(result.min_distance.geom1, result.min_distance.geom2) == pair_key("floor", "shoulder_link/0")
    assert result.min_distance.category is PairCategory.FLOOR
    assert result.min_distance.distance > MARGIN


def test_clear_obstacle_is_valid():
    result = _checker("collision_obstacle_clear").check_state(HOME)
    assert result.verdict is Verdict.VALID
    assert result.violations == ()


def test_overlapping_obstacle_scene_is_invalid_at_initial_state():
    # T028 fixture: 로드는 되지만 초기 상태(Home)에서 구 blocker가 로봇과 겹친다
    with Simulation(load_scene(SCENES_DIR / "valid_obstacle_overlaps_robot.yaml")) as sim:
        result = sim.collision.check_state(sim.scene.initial_joint_positions)
    assert result.verdict is Verdict.INVALID
    assert any("blocker" in (v.geom1, v.geom2) and v.category is PairCategory.OBSTACLE for v in result.violations)


# ---------------------------------------------------------------------------
# margin 경계
# ---------------------------------------------------------------------------


def test_near_without_contact_is_invalid_within_margin():
    result = _checker("collision_obstacle_near").check_state(HOME)
    assert result.verdict is Verdict.INVALID
    assert labels_of(result.violations) == {pair_key("probe", "forearm_link/1")}
    (v,) = result.violations
    assert 0.0 < v.distance < MARGIN  # 접촉은 없다
    assert v.category is PairCategory.OBSTACLE


def test_near_is_valid_with_zero_margin():
    near = _checker("collision_obstacle_near").check_state(HOME)
    result = _checker("collision_obstacle_near", margin_m=0.0).check_state(HOME)
    assert result.verdict is Verdict.VALID
    assert result.violations == ()
    assert result.policy.margin_m == 0.0
    assert result.min_distance == near.min_distance  # 거리는 margin과 무관


def test_zero_margin_still_rejects_contact():
    result = _checker("collision_obstacle_contact", margin_m=0.0).check_state(HOME)
    assert result.verdict is Verdict.INVALID


def test_distance_equal_to_margin_is_invalid():
    d = _checker("collision_obstacle_near").check_state(HOME).min_distance.distance
    at = _checker("collision_obstacle_near", margin_m=d).check_state(HOME)
    assert at.verdict is Verdict.INVALID
    assert labels_of(at.violations) == {pair_key("probe", "forearm_link/1")}
    below = _checker("collision_obstacle_near", margin_m=math.nextafter(d, 0.0)).check_state(HOME)
    assert below.verdict is Verdict.VALID


# ---------------------------------------------------------------------------
# 거리 정확도: 해석해 비교
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("scene", ["collision_obstacle_clear", "collision_obstacle_near", "collision_obstacle_contact"])
def test_capsule_sphere_distance_matches_analytic(scene, tolerances):
    composed = compose(scene)
    checker = CollisionChecker(composed)
    (probe,) = composed.scene.definition.obstacles
    center, rot, size = _geom_pose(composed, "forearm_link/1", HOME)
    expected, (p_cap, p_sph) = rg.capsule_sphere(center, rot, size[0], size[1], probe.position, probe.size[0])

    pd = checker.distance("forearm_link/1", "probe", HOME)
    assert pd.category is PairCategory.OBSTACLE
    assert pd.distance == pytest.approx(expected, abs=tolerances.distance_m)
    pts = _ordered_points(pd, "forearm_link/1")
    np.testing.assert_allclose(pts[0], p_cap, atol=tolerances.distance_m)
    np.testing.assert_allclose(pts[1], p_sph, atol=tolerances.distance_m)


@pytest.mark.parametrize(("label", "q"), [("forearm_link/1", HOME), ("wrist_2_link/1", FLOOR_Q)], ids=["clear", "penetrating"])
def test_capsule_floor_distance_matches_analytic(label, q, tolerances):
    composed = compose("default")
    center, rot, size = _geom_pose(composed, label, q)
    expected, (p_cap, p_floor) = rg.capsule_plane(center, rot, size[0], size[1], np.zeros(3), UP)

    pd = CollisionChecker(composed).distance(label, "floor", q)
    assert pd.category is PairCategory.FLOOR
    assert pd.distance == pytest.approx(expected, abs=tolerances.distance_m)
    pts = _ordered_points(pd, label)
    np.testing.assert_allclose(pts[0], p_cap, atol=tolerances.distance_m)
    np.testing.assert_allclose(pts[1], p_floor, atol=tolerances.distance_m)


def test_state_check_distances_equal_distance_query():
    checker = _checker("collision_obstacle_contact")
    result = checker.check_state(HOME)
    for v in result.violations:
        assert checker.distance(v.geom1, v.geom2, HOME) == v


# 장애물이 될 수 있는 형상(구·상자)과 바닥의 거리: 판정이 쓰는 거리 함수를 단독 모델에서 해석해와 비교한다.
_PRIMITIVES_XML = """
<mujoco><worldbody>
  <geom name="plane" type="plane" size="0 0 0.05"/>
  <body pos="0.1 0.2 0.5"><geom name="s1" type="sphere" size="0.05"/></body>
  <body pos="0.25 0.3 0.6"><geom name="s2" type="sphere" size="0.07"/></body>
  <body pos="-0.3 0.1 0.4" quat="0.9238795325112867 0.2 0.3826834323650898 0.1">
    <geom name="box" type="box" size="0.1 0.05 0.08"/>
  </body>
  <body pos="-0.32 0.12 0.45"><geom name="inside" type="sphere" size="0.02"/></body>
</worldbody></mujoco>
"""


def test_geom_distance_function_matches_analytic_for_obstacle_shapes(tolerances):
    m = mujoco.MjModel.from_xml_string(_PRIMITIVES_XML)
    d = mujoco.MjData(m)
    mujoco.mj_kinematics(m, d)

    def pose(name):
        gid = m.geom(name).id
        return d.geom_xpos[gid].copy(), d.geom_xmat[gid].reshape(3, 3).copy(), m.geom_size[gid].copy()

    s1, s2, box, inside = pose("s1"), pose("s2"), pose("box"), pose("inside")
    cases = [
        ("s1", "s2", rg.sphere_sphere(s1[0], s1[2][0], s2[0], s2[2][0])),
        ("s1", "plane", rg.sphere_plane(s1[0], s1[2][0], np.zeros(3), UP)),
        ("box", "plane", rg.box_plane(box[0], box[1], box[2], np.zeros(3), UP)),
        ("box", "s1", rg.box_sphere(box[0], box[1], box[2], s1[0], s1[2][0])),
        ("box", "inside", rg.box_sphere(box[0], box[1], box[2], inside[0], inside[2][0])),  # 구 중심이 상자 안
    ]
    for a, b, (expected, points) in cases:
        fromto = np.zeros(6)
        dist = collision_module._geom_distance(m, d, m.geom(a).id, m.geom(b).id, 1.0, fromto)
        assert dist == pytest.approx(expected, abs=tolerances.distance_m), (a, b)
        np.testing.assert_allclose(fromto.reshape(2, 3), np.array(points), atol=tolerances.distance_m, err_msg=f"{a}-{b}")


def test_distance_is_truncated_at_report_max():
    checker = _checker("collision_obstacle_clear", distance_report_max_m=0.01)
    pd = checker.distance("forearm_link/1", "probe", HOME)  # 실제 약 50 mm
    assert pd.distance == pytest.approx(0.01)
    assert checker.check_state(HOME).verdict is Verdict.VALID


# ---------------------------------------------------------------------------
# 검사 미완료
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("q", [HOME, SELF_Q], ids=["valid-state", "invalid-state"])
def test_non_finite_distance_gives_incomplete(monkeypatch, default_checker, q):
    real = collision_module._geom_distance
    first = default_checker.pairs.checked[0]
    target = {first.geom1_id, first.geom2_id}

    def fake(m, d, g1, g2, distmax, fromto):
        value = real(m, d, g1, g2, distmax, fromto)
        return math.nan if {g1, g2} == target else value

    monkeypatch.setattr(collision_module, "_geom_distance", fake)
    result = default_checker.check_state(q)
    # 비유한 거리 확인이 margin 판정보다 먼저다(계약 §단일 상태 판정 3 → 4)
    assert result.verdict is Verdict.INCOMPLETE
    assert result.incomplete_reason is IncompleteReason.NON_FINITE_DISTANCE
    assert result.policy == StateCheckPolicy(margin_m=MARGIN)


# ---------------------------------------------------------------------------
# 결과 내용·입력 검증·재현
# ---------------------------------------------------------------------------


def test_result_records_inputs_and_policy(default_checker):
    result = default_checker.check_state(SELF_Q)
    np.testing.assert_array_equal(result.joint_positions, SELF_Q)
    assert result.policy == StateCheckPolicy(margin_m=MARGIN, rule_version=COLLISION_POLICY_VERSION)
    assert result.policy.rule_version == "collision-policy/1"
    assert all(isinstance(v, PairDistance) for v in result.violations)


def test_same_input_gives_same_result(default_checker):
    assert default_checker.check_state(BASE_Q) == default_checker.check_state(BASE_Q)
    assert CollisionChecker(compose("default")).check_state(BASE_Q) == default_checker.check_state(BASE_Q)


@pytest.mark.parametrize(
    ("q", "code"),
    [
        (np.zeros(5), ErrorCode.DIMENSION_MISMATCH),
        (np.array([0.0, np.nan, 0.0, 0.0, 0.0, 0.0]), ErrorCode.NON_FINITE),
        (np.array([0.0, 0.0, 3.2, 0.0, 0.0, 0.0]), ErrorCode.OUT_OF_RANGE),
    ],
)
def test_invalid_joint_input_is_error_not_verdict(default_checker, q, code):
    with pytest.raises(CoreError) as exc:
        default_checker.check_state(q)
    assert exc.value.code is code
    with pytest.raises(CoreError) as exc:
        default_checker.distance("floor", "wrist_3_link/0", q)
    assert exc.value.code is code


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("floor", "no_such_geom"),
        ("pose_base_proxy", "shoulder_link/0"),  # 허용 접촉: 판정 대상 아님
        ("upper_arm_link/0", "upper_arm_link/1"),  # 같은 링크
        ("floor", "pose_base_proxy"),  # 로봇 링크 없음
    ],
)
def test_distance_rejects_pairs_outside_policy(default_checker, a, b):
    with pytest.raises(CoreError) as exc:
        default_checker.distance(a, b, HOME)
    assert exc.value.code is ErrorCode.INVALID_INPUT


def test_distance_pair_order_does_not_matter(default_checker):
    assert default_checker.distance("wrist_3_link/0", "floor", FLOOR_Q) == default_checker.distance(
        "floor", "wrist_3_link/0", FLOOR_Q
    )


def test_simulation_collision_uses_current_state(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as sim:
        checker = sim.collision
        assert checker.check_state(HOME) == CollisionChecker(compose("default")).check_state(HOME)
        scene = sim.scene
        sim.set_joint_state(JointState(model_id=scene.model_id, scene_id=scene.scene_id, positions=FLOOR_Q))
        assert checker.distance("floor", "wrist_3_link/0") == checker.distance("floor", "wrist_3_link/0", FLOOR_Q)
        assert sim.time() == 0.0  # 판정은 시뮬레이션 상태를 바꾸지 않는다
        np.testing.assert_array_equal(sim.joint_state().positions, FLOOR_Q)
