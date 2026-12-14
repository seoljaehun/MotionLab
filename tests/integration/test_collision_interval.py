"""T037: 관절 구간 판정 (contracts/collision-policy.md §관절 구간 판정, data-model §IntervalCheckResult).

- 보간 ``q(s) = q0 + s (q1 − q0)``, 표본 수 ``n = max(1, ceil(max_j |Δq_j| / max_joint_step))``, ``s_k = k / n``, ``k = 0..n``.
- ``k = 0``부터 검사하고 처음 ``INVALID``인 표본에서 멈춘다. 길이 0인 구간은 표본 1개(단일 상태 판정과 같은 결과).
- ``n + 1 > max_samples``면 검사하지 않고 ``INCOMPLETE``(``SAMPLE_LIMIT_EXCEEDED``).
- 얇은 판(collision_thin_wall)은 양 끝 자세(Home에서 shoulder_pan ∓ 0.6 rad)와 떨어져 있고 구간 중간에서만 팔과 겹친다.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

from motionlab_core import CoreError, Simulation, load_scene
from motionlab_core import collision as collision_module
from motionlab_core.collision import CollisionChecker
from motionlab_core.config import load_collision_policy
from motionlab_core.contracts import (
    COLLISION_POLICY_VERSION,
    IncompleteReason,
    IntervalCheckPolicy,
    PairCategory,
    Verdict,
)
from motionlab_core.errors import ErrorCode

from ._collision_cases import FLOOR_Q, HOME, SELF_Q, compose

POLICY = load_collision_policy()
STEP = POLICY.max_joint_step_rad

PAN = np.array([1.0, 0, 0, 0, 0, 0])
Q0 = HOME - 0.6 * PAN
Q1 = HOME + 0.6 * PAN


def _checker(name: str, **policy_changes) -> CollisionChecker:
    policy = dataclasses.replace(POLICY, **policy_changes) if policy_changes else None
    return CollisionChecker(compose(name), policy=policy)


@pytest.fixture(scope="module")
def wall():
    return _checker("collision_thin_wall")


def _n(q0, q1) -> int:
    """계약의 표본 간격 수."""
    return max(1, math.ceil(float(np.max(np.abs(np.asarray(q1) - np.asarray(q0)))) / STEP))


# ---------------------------------------------------------------------------
# 끝점 유효·중간 충돌
# ---------------------------------------------------------------------------


def test_premise_endpoints_valid_and_middle_invalid(wall):
    assert wall.check_state(Q0).verdict is Verdict.VALID
    assert wall.check_state(Q1).verdict is Verdict.VALID
    assert wall.check_state(HOME).verdict is Verdict.INVALID


@pytest.mark.parametrize(("start", "end"), [(Q0, Q1), (Q1, Q0)], ids=["forward", "backward"])
def test_mid_interval_obstacle_is_invalid_with_first_sample(wall, start, end):
    n = _n(start, end)
    # 기대: 단일 상태 판정으로 표본을 차례로 보아 처음 무효인 k
    first_k = next(k for k in range(n + 1) if wall.check_state(start + (k / n) * (end - start)).verdict is Verdict.INVALID)
    assert 0 < first_k < n  # 끝점이 아닌 내부 표본

    result = wall.check_interval(start, end)
    assert result.verdict is Verdict.INVALID
    assert result.incomplete_reason is None
    assert result.sample_count == n + 1
    assert result.checked_count == first_k + 1  # 첫 무효에서 멈춤
    fi = result.first_invalid
    assert fi.index == first_k
    assert fi.s == first_k / n
    assert fi.result == wall.check_state(start + fi.s * (end - start))
    assert fi.result.verdict is Verdict.INVALID
    assert any("wall" in (v.geom1, v.geom2) and v.category is PairCategory.OBSTACLE for v in fi.result.violations)


def test_same_interval_without_wall_is_valid():
    result = _checker("default").check_interval(Q0, Q1)
    assert result.verdict is Verdict.VALID


# ---------------------------------------------------------------------------
# 길이 0, 끝점 무효
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("q", [Q0, HOME], ids=["valid", "invalid"])
def test_zero_length_interval_equals_state_check(wall, q):
    state = wall.check_state(q)
    result = wall.check_interval(q, q.copy())
    assert result.verdict is state.verdict
    assert result.sample_count == 1
    assert result.checked_count == 1
    if state.verdict is Verdict.INVALID:
        assert result.first_invalid.index == 0
        assert result.first_invalid.s == 0.0
        assert result.first_invalid.result == state
    else:
        assert result.first_invalid is None


def test_invalid_start_makes_interval_invalid_at_first_sample(wall):
    result = wall.check_interval(HOME, Q1)
    assert result.verdict is Verdict.INVALID
    assert result.first_invalid.index == 0
    assert result.first_invalid.s == 0.0
    assert result.checked_count == 1


def test_invalid_end_makes_interval_invalid():
    checker = _checker("default")
    assert checker.check_state(HOME).verdict is Verdict.VALID
    assert checker.check_state(FLOOR_Q).verdict is Verdict.INVALID
    result = checker.check_interval(HOME, FLOOR_Q)
    assert result.verdict is Verdict.INVALID
    assert 0 < result.first_invalid.index <= result.sample_count - 1
    assert result.checked_count == result.first_invalid.index + 1


# ---------------------------------------------------------------------------
# 표본 수와 한도
# ---------------------------------------------------------------------------

WRIST_3 = np.array([0, 0, 0, 0, 0, 1.0])  # Home에서 wrist_3 = 0.0이므로 Δq가 정확히 표현된다
ELBOW = np.array([0, 0, 1.0, 0, 0, 0])


@pytest.mark.parametrize(
    ("delta", "n"),
    [
        (0.0001 * WRIST_3, 1),
        (0.005 * WRIST_3, 1),  # 정확히 한 걸음
        (0.0051 * WRIST_3, 2),
        (0.01 * WRIST_3, 2),
        (0.0123 * WRIST_3, 3),
        (-0.0123 * WRIST_3, 3),  # 절댓값
        (-0.0123 * WRIST_3 + 0.003 * ELBOW, 3),  # 가장 많이 움직인 관절 기준
    ],
)
def test_sample_count_formula(delta, n):
    checker = _checker("default")
    result = checker.check_interval(HOME, HOME + delta)
    assert result.verdict is Verdict.VALID
    assert result.sample_count == n + 1
    assert result.checked_count == n + 1


def test_sample_limit_exceeded_gives_incomplete_without_checking():
    n = _n(Q0, Q1)
    result = _checker("collision_thin_wall", max_samples=n).check_interval(Q0, Q1)  # n + 1 > max_samples
    assert result.verdict is Verdict.INCOMPLETE
    assert result.incomplete_reason is IncompleteReason.SAMPLE_LIMIT_EXCEEDED
    assert result.sample_count == n + 1
    assert result.checked_count == 0
    assert result.first_invalid is None


def test_sample_limit_exceeded_even_if_start_is_invalid():
    n = _n(HOME, Q1)
    result = _checker("collision_thin_wall", max_samples=n).check_interval(HOME, Q1)
    assert result.verdict is Verdict.INCOMPLETE
    assert result.incomplete_reason is IncompleteReason.SAMPLE_LIMIT_EXCEEDED


def test_sample_limit_equal_is_checked():
    n = _n(Q0, Q1)
    result = _checker("collision_thin_wall", max_samples=n + 1).check_interval(Q0, Q1)
    assert result.verdict is Verdict.INVALID


def test_default_limit_covers_full_joint_range():
    # 기본 한도 10000 × 0.005 rad ≈ 50 rad > 관절 범위 폭 4π. 한계 끝에서 끝까지도 미완료가 아니다
    checker = _checker("default")
    lo = np.array([-6.2831, -6.2831, -3.1415, -6.2831, -6.2831, -6.2831])
    result = checker.check_interval(np.where(PAN == 1, lo, HOME), np.where(PAN == 1, -lo, HOME))
    assert result.verdict is not Verdict.INCOMPLETE


def test_non_finite_distance_in_interval_gives_incomplete(monkeypatch, wall):
    monkeypatch.setattr(collision_module, "_geom_distance", lambda *args: math.nan)
    result = wall.check_interval(Q0, Q1)
    assert result.verdict is Verdict.INCOMPLETE
    assert result.incomplete_reason is IncompleteReason.NON_FINITE_DISTANCE
    assert result.checked_count == 1  # 첫 표본에서 멈춤
    assert result.first_invalid is None


# ---------------------------------------------------------------------------
# 유효 결과의 기록
# ---------------------------------------------------------------------------


def test_valid_result_records_policy_and_counts():
    checker = _checker("default")
    result = checker.check_interval(Q0, Q1)
    n = _n(Q0, Q1)
    assert result.verdict is Verdict.VALID
    assert result.policy == IntervalCheckPolicy(
        max_joint_step_rad=STEP,
        max_samples=POLICY.max_samples,
        margin_m=POLICY.margin_m,
        interpolation="joint_linear",
        rule_version=COLLISION_POLICY_VERSION,
    )
    assert result.sample_count == n + 1
    assert result.checked_count == n + 1
    assert result.first_invalid is None
    assert result.incomplete_reason is None
    np.testing.assert_array_equal(result.start, Q0)
    np.testing.assert_array_equal(result.end, Q1)


def test_interval_policy_follows_injected_values():
    result = _checker("default", margin_m=0.0, max_joint_step_rad=0.01, max_samples=500).check_interval(Q0, Q1)
    assert result.policy.margin_m == 0.0
    assert result.policy.max_joint_step_rad == 0.01
    assert result.policy.max_samples == 500
    n = max(1, math.ceil(float(np.max(np.abs(Q1 - Q0))) / 0.01))
    assert result.sample_count == n + 1


def test_same_interval_gives_same_result(wall):
    assert wall.check_interval(Q0, Q1) == wall.check_interval(Q0, Q1)


# ---------------------------------------------------------------------------
# 입력 검증·Simulation 연결
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("bad", "code"),
    [
        (np.zeros(5), ErrorCode.DIMENSION_MISMATCH),
        (np.array([0.0, np.inf, 0.0, 0.0, 0.0, 0.0]), ErrorCode.NON_FINITE),
        (np.array([0.0, 0.0, 3.2, 0.0, 0.0, 0.0]), ErrorCode.OUT_OF_RANGE),
    ],
)
def test_invalid_endpoint_input_is_error(wall, bad, code):
    for args in ((bad, Q1), (Q0, bad)):
        with pytest.raises(CoreError) as exc:
            wall.check_interval(*args)
        assert exc.value.code is code


def test_simulation_collision_interval(default_scene_path):
    with Simulation(load_scene(default_scene_path)) as sim:
        assert sim.collision.check_interval(HOME, SELF_Q) == _checker("default").check_interval(HOME, SELF_Q)
