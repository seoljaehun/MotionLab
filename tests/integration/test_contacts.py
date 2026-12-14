"""T044: 물리 접촉과 접촉력 (spec US5, FR-022, data-model §계산 결과 `Contact`, research R14).

장면: `tests/fixtures/scenes/contact_block_in_reach.yaml`. Home에서는 닿지 않고, shoulder_pan 목표를 Home + 0.5 rad로 주고
진행하면 wrist_2_link 충돌 형상이 상자 `block`을 민다(fixture README).

기대값 출처
- 부호와 방향: data-model §`Contact` — `normal`은 geom1 → geom2 단위 벡터, `force_world`는 geom1이 geom2에 가하는 힘,
  `force_world · normal > 0`(밀어내는 힘, 엄격 부등호, 평형 상태는 요구하지 않음).
- 관절 공간 일관성: 보고된 접촉마다 접촉점에서 geom2 쪽에 `+force_world`, geom1 쪽에 `−force_world`가 작용한다.
  `Σ (J_geom2(p) − J_geom1(p))ᵀ f`(접촉점 선속도 Jacobian, World 기준 고정 body는 0)가 같은 현재 상태에서 물리 엔진이
  푼 접촉 제약 힘(MuJoCo `efc_J`·`efc_force`의 접촉 행)과 관절마다 `contact.consistency_nm` 1e-6 N·m 이내로 같아야 한다.
  "현재 상태"는 마지막 step의 적분 결과다(Jacobian도 그 자세에서 구하므로, 적분 전 자세의 접촉을 보고하면 어긋난다).
  Jacobian은 공개 API `Simulation.kinematics`(body 원점 기준)에서 `v_p = v_o + ω × (p − o)`로 접촉점에 옮긴다.

이름과 범주(이 시험이 정한다)
- `geom1`·`geom2`는 충돌 판정 보고와 같은 이름(`motionlab_core.collision.geom_labels`): 장애물은 그 이름, 원본 로봇 형상은
  `"<body>/<그 body 안 순번>"`.
- `category`는 그 형상쌍의 판정 범주 문자열(`self`·`base`·`floor`·`obstacle`), 허용 접촉 쌍이면 `"allowed"`.
"""

from __future__ import annotations

import mujoco
import numpy as np
import pytest

from motionlab_core import Simulation, load_scene
from motionlab_core.collision import geom_labels
from motionlab_core.contracts import ActuatorTargets, Contact, StateCheckResult, Verdict

# 출처: ur5e.xml keyframe home
HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
PUSH_RAD = 0.5  # fixture README: Home + 0.5 rad로 돌리면 wrist_2_link가 상자에 닿는다
PUSH_STEPS = 1000  # 2.0 s. 처음 닿는 시점보다 충분히 뒤
CONTACT_CONSTRAINTS = {
    int(mujoco.mjtConstraint.mjCNSTR_CONTACT_FRICTIONLESS),
    int(mujoco.mjtConstraint.mjCNSTR_CONTACT_PYRAMIDAL),
    int(mujoco.mjtConstraint.mjCNSTR_CONTACT_ELLIPTIC),
}


@pytest.fixture
def contact_scene_path(fixtures_dir):
    return fixtures_dir / "scenes" / "contact_block_in_reach.yaml"


@pytest.fixture
def sim(contact_scene_path):
    with Simulation(load_scene(contact_scene_path)) as s:
        yield s


@pytest.fixture
def pushed(sim):
    target = HOME.copy()
    target[0] += PUSH_RAD
    sim.set_actuator_targets(ActuatorTargets(positions=target))
    sim.step(PUSH_STEPS)
    return sim


def _label_to_body(sim: Simulation) -> dict[str, str]:
    geoms = sim.scene.collision_geoms
    labels = geom_labels(geoms)
    return {labels[g.geom_id]: g.body for g in geoms}


def _point_jacobian(sim: Simulation, body: str, point: np.ndarray) -> np.ndarray:
    """body에 붙은 World 점의 선속도 Jacobian(3 × 6). World body는 움직이지 않으므로 0."""
    if body == "world":
        return np.zeros((3, 6))
    J = sim.kinematics.jacobian(body).matrix  # 기준점 = body 원점
    origin = sim.kinematics.link_pose(body).position
    r = point - origin
    skew = np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])
    return J[:3] - skew @ J[3:]


def _engine_contact_joint_force(sim: Simulation) -> np.ndarray:
    """현재 상태에서 물리 엔진이 푼 접촉 제약 힘(관절 공간, 로봇 6관절). 관절 한계 등 다른 제약 행은 뺀다.

    `mj_step` 뒤 `sim._data`의 제약 힘은 적분 전 자세의 값이므로, 현재 적분 상태(snapshot)를 새 `MjData`에 넣고
    `mj_forward`로 다시 푼다.
    """
    m = sim._model
    d = mujoco.MjData(m)
    mujoco.mj_setState(m, d, np.array(sim.snapshot().physics_state), mujoco.mjtState.mjSTATE_INTEGRATION)
    mujoco.mj_forward(m, d)
    if d.nefc == 0:
        return np.zeros(6)
    J = d.efc_J.reshape(d.nefc, m.nv)
    rows = np.array([int(t) in CONTACT_CONSTRAINTS for t in d.efc_type])
    dof = np.array(sim._info.joint_dof_adr, dtype=np.intp)
    return (J[rows].T @ d.efc_force[rows])[dof]


# --- 접촉 없음 ---------------------------------------------------------------


def test_no_contacts_at_home(sim):
    assert sim.contacts() == ()


def test_no_contacts_in_default_scene(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as s:
        s.step(50)
        assert s.contacts() == ()


# --- 접촉 보고 ---------------------------------------------------------------


def test_driving_into_block_reports_contact(pushed):
    contacts = pushed.contacts()
    assert len(contacts) >= 1
    assert all(isinstance(c, Contact) for c in contacts)
    pairs = {frozenset((c.geom1, c.geom2)) for c in contacts}
    labels = _label_to_body(pushed)
    assert any("block" in p and any(labels[n] == "wrist_2_link" for n in p if n != "block") for p in pairs)
    for c in contacts:
        assert c.category == "obstacle"


def test_contact_geometry_and_force_direction(pushed):
    for c in pushed.contacts():
        assert abs(np.linalg.norm(c.normal) - 1.0) < 1e-12
        assert c.force_world @ c.normal > 0.0  # 밀어내는 힘
        assert np.isfinite(c.distance)
        assert c.distance < 0.0  # 맞대고 미는 중이라 침투가 남아 있다
        assert np.all(np.isfinite(c.position))


def test_normal_points_from_geom1_to_geom2(pushed):
    """normal은 geom1 → geom2: 장애물 쪽이 geom2면 normal은 로봇에서 상자 중심 쪽, geom1이면 반대."""
    block_center = np.array([-0.339, 0.339, 0.55])  # fixture 값
    for c in pushed.contacts():
        toward_block = block_center - c.position
        sign = 1.0 if c.geom2 == "block" else -1.0
        assert sign * (c.normal @ toward_block) > 0.0


def test_contact_force_matches_engine_constraint_force(pushed, tolerances):
    """research R14: 보고된 World 접촉력의 관절 공간 합 = 물리 엔진 접촉 제약 힘(관절별 1e-6 N·m)."""
    contacts = pushed.contacts()
    assert contacts
    bodies = _label_to_body(pushed)
    tau = np.zeros(6)
    for c in contacts:
        J2 = _point_jacobian(pushed, bodies[c.geom2], c.position)
        J1 = _point_jacobian(pushed, bodies[c.geom1], c.position)
        tau += (J2 - J1).T @ c.force_world
    engine = _engine_contact_joint_force(pushed)
    assert np.max(np.abs(engine)) > 1.0  # 실제로 미는 상태(비교가 0 대 0이 아님)
    assert np.max(np.abs(tau - engine)) <= tolerances.contact_consistency_nm


def test_contacts_follow_simulation_state(pushed):
    """접촉은 현재 물리 상태에서 읽는다. reset하면 Home으로 돌아가 접촉이 없다."""
    assert pushed.contacts()
    pushed.reset()
    assert pushed.contacts() == ()


def test_contacts_do_not_change_state(pushed):
    before = pushed.snapshot().physics_state.copy()
    pushed.contacts()
    np.testing.assert_array_equal(pushed.snapshot().physics_state, before)


def test_contact_arrays_are_read_only(pushed):
    c = pushed.contacts()[0]
    for arr in (c.position, c.normal, c.force_world):
        assert not arr.flags.writeable


# --- 기하 판정과 구분 (FR-022) -----------------------------------------------


def test_contacts_are_separate_from_geometric_verdict(pushed):
    """같은 상태에서 기하 판정은 StateCheckResult(무효, 위반 쌍), 물리 접촉은 Contact 목록으로 따로 나온다."""
    verdict = pushed.collision.check_state(pushed.joint_state().positions)
    contacts = pushed.contacts()
    assert isinstance(verdict, StateCheckResult)
    assert verdict.verdict is Verdict.INVALID
    assert isinstance(contacts, tuple) and all(isinstance(c, Contact) for c in contacts)
    violated = {frozenset((v.geom1, v.geom2)) for v in verdict.violations}
    assert {frozenset((c.geom1, c.geom2)) for c in contacts} <= violated  # 이름 규칙이 같다


def test_margin_violation_without_physical_contact(fixtures_dir):
    """margin 이내 근접(1 mm)은 기하 판정으로는 무효지만 물리 접촉은 없다."""
    with Simulation(load_scene(fixtures_dir / "scenes" / "collision_obstacle_near.yaml")) as s:
        assert s.collision.check_state(s.joint_state().positions).verdict is Verdict.INVALID
        assert s.contacts() == ()
