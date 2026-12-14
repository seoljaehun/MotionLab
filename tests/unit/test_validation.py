"""T009: 입력 검증 시험 (spec FR-016·FR-024, data-model.md §오류)."""

import math

import numpy as np
import pytest

from motionlab_core.contracts import MENAGERIE_COMMIT, ModelId, SceneId
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.validation import (
    QUAT_NORM_TOL,
    check_ids,
    check_joint_positions,
    check_quaternion,
    check_vector,
)

# 시험용 관절 한계 [rad]. 값 출처: third_party/menagerie/universal_robots_ur5e/ur5e.xml
# (class size3·size1 range ±6.28319, elbow class size3_limited range ±3.1415). 본 코드는 MJCF에서 직접 읽는다(spec FR-002).
LIMITS = np.array([[-6.28319, 6.28319]] * 2 + [[-3.1415, 3.1415]] + [[-6.28319, 6.28319]] * 3)
HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]


def _code(fn, *args, **kwargs):
    with pytest.raises(CoreError) as ei:
        fn(*args, **kwargs)
    return ei.value


# --- 정상 -------------------------------------------------------------------


def test_valid_joint_positions_returned_read_only():
    q = check_joint_positions(HOME, LIMITS)
    assert q.dtype == np.float64 and q.shape == (6,)
    assert not q.flags.writeable
    np.testing.assert_array_equal(q, HOME)


def test_input_not_aliased():
    src = np.array(HOME)
    q = check_joint_positions(src, LIMITS)
    src[0] = 0.0
    assert q[0] == HOME[0]


# --- 오류 code 구분 ---------------------------------------------------------


@pytest.mark.parametrize("value", [HOME[:5], HOME + [0.0], [HOME], []])
def test_dimension_mismatch(value):
    assert _code(check_joint_positions, value, LIMITS).code is ErrorCode.DIMENSION_MISMATCH


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_non_finite(bad):
    q = list(HOME)
    q[3] = bad
    err = _code(check_joint_positions, q, LIMITS)
    assert err.code is ErrorCode.NON_FINITE
    assert "index 3" in err.message


@pytest.mark.parametrize(("joint", "value"), [(2, 3.2), (2, -3.2), (0, 7.0), (5, -6.3)])
def test_out_of_range(joint, value):
    q = list(HOME)
    q[joint] = value
    err = _code(check_joint_positions, q, LIMITS)
    assert err.code is ErrorCode.OUT_OF_RANGE
    assert f"index {joint}" in err.message


@pytest.mark.parametrize("value", ["abc", [0, 0, 0, 0, 0, "x"], [True] * 6, None])
def test_invalid_input(value):
    assert _code(check_joint_positions, value, LIMITS).code is ErrorCode.INVALID_INPUT


def test_dimension_checked_before_finiteness_and_limits():
    assert _code(check_joint_positions, [math.nan, 99.0], LIMITS).code is ErrorCode.DIMENSION_MISMATCH


def test_finiteness_checked_before_limits():
    assert _code(check_joint_positions, [math.nan, 99.0, 0, 0, 0, 0], LIMITS).code is ErrorCode.NON_FINITE


def test_model_scene_mismatch():
    m1 = ModelId(f"menagerie/universal_robots_ur5e@{MENAGERIE_COMMIT}+sha256:aaaaaaaaaaaa")
    m2 = ModelId(f"menagerie/universal_robots_ur5e@{MENAGERIE_COMMIT}+sha256:bbbbbbbbbbbb")
    s1 = SceneId("default@sha256:111111111111")
    s2 = SceneId("other@sha256:222222222222")
    check_ids(m1, s1, expected_model_id=m1, expected_scene_id=s1)
    assert _code(check_ids, m2, s1, expected_model_id=m1, expected_scene_id=s1).code is ErrorCode.MODEL_SCENE_MISMATCH
    assert _code(check_ids, m1, s2, expected_model_id=m1, expected_scene_id=s1).code is ErrorCode.MODEL_SCENE_MISMATCH


def test_code_override_for_scene_context():
    # 장면 정의 안의 형식 오류는 모두 INVALID_SCENE이다(data-model.md §오류).
    for q in (HOME[:5], [math.nan] * 6, [9.0] * 6, "x"):
        err = _code(check_joint_positions, q, LIMITS, name="initial_joint_positions", code=ErrorCode.INVALID_SCENE)
        assert err.code is ErrorCode.INVALID_SCENE
        assert err.field == "initial_joint_positions"


# --- 관절 한계 경계 (경계 포함) ---------------------------------------------


@pytest.mark.parametrize("joint", range(6))
@pytest.mark.parametrize("side", [0, 1])
def test_exactly_at_joint_limit_is_valid(joint, side):
    q = list(HOME)
    q[joint] = LIMITS[joint, side]
    check_joint_positions(q, LIMITS)


@pytest.mark.parametrize("joint", range(6))
@pytest.mark.parametrize("side", [0, 1])
def test_one_ulp_beyond_joint_limit_is_out_of_range(joint, side):
    q = list(HOME)
    limit = LIMITS[joint, side]
    q[joint] = np.nextafter(limit, -np.inf if side == 0 else np.inf)
    assert _code(check_joint_positions, q, LIMITS).code is ErrorCode.OUT_OF_RANGE


# --- Quaternion 노름 --------------------------------------------------------


def test_unit_quaternion_accepted():
    check_quaternion([1.0, 0.0, 0.0, 0.0])
    h = math.sqrt(0.5)
    check_quaternion([h, 0.0, 0.0, h])


@pytest.mark.parametrize("scale", [1.0 + 0.5 * QUAT_NORM_TOL, 1.0 - 0.5 * QUAT_NORM_TOL])
def test_quaternion_norm_inside_tolerance(scale):
    check_quaternion([scale, 0.0, 0.0, 0.0])


@pytest.mark.parametrize("q", [[1.0 + 2 * QUAT_NORM_TOL, 0, 0, 0], [0.0, 0.0, 0.0, 0.0], [1.0, 1.0, 0.0, 0.0]])
def test_non_unit_quaternion_rejected(q):
    assert _code(check_quaternion, q).code is ErrorCode.INVALID_INPUT


def test_quaternion_dimension_and_finiteness():
    assert _code(check_quaternion, [1.0, 0.0, 0.0]).code is ErrorCode.DIMENSION_MISMATCH
    assert _code(check_quaternion, [math.nan, 0.0, 0.0, 0.0]).code is ErrorCode.NON_FINITE


def test_quaternion_code_override():
    err = _code(check_quaternion, [2.0, 0, 0, 0], name="obstacles[0].orientation", code=ErrorCode.INVALID_SCENE)
    assert err.code is ErrorCode.INVALID_SCENE and err.field == "obstacles[0].orientation"


def test_check_vector_generic_length():
    v = check_vector([1, 2, 3], 3, name="position")
    assert v.dtype == np.float64 and not v.flags.writeable
