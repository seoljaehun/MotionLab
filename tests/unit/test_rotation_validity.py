"""E06 회전 유효성 시험. 판정은 계약의 독립 allclose·det 식에서 얻는다."""

import math

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from motionlab_core import Simulation, load_scene
from motionlab_core import kinematics, transforms
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.validation import QUAT_NORM_TOL

TOL = QUAT_NORM_TOL
ROTATION_MESSAGE = "not a proper rotation matrix"


def reference_valid(matrix):
    return np.allclose(matrix.T @ matrix, np.eye(3), rtol=0, atol=TOL) and not (
        abs(np.linalg.det(matrix) - 1) > TOL
    )


def assert_error(matrix, code, message):
    for check in (lambda: transforms._check_rotation(matrix, "R"),
                  lambda: transforms.matrix_to_quat(matrix)):
        with pytest.raises(CoreError) as exc:
            check()
        assert (exc.value.code, exc.value.field, exc.value.message) == (code, "R", message)


def assert_reference_decision(matrix):
    with np.errstate(over="ignore", invalid="ignore"):
        if reference_valid(matrix):
            checked = transforms._check_rotation(matrix, "R")
            np.testing.assert_array_equal(checked, matrix)
            assert not np.shares_memory(checked, matrix)
            assert transforms.matrix_to_quat(matrix)[0] >= 0
        else:
            assert_error(matrix, ErrorCode.INVALID_INPUT, ROTATION_MESSAGE)


def test_valid_rotations_and_canonical_quaternion(tolerances):
    rotations = [Rotation.identity(), Rotation.from_euler("xyz", [0.4, -0.7, 1.2])]
    for axis in np.eye(3):
        for angle in (math.pi / 2, math.pi, 3 * math.pi / 2):
            rotations.append(Rotation.from_rotvec(axis * angle))
    rotations.extend(Rotation.random(200, random_state=np.random.default_rng(20261218)))
    for rotation in rotations:
        matrix = rotation.as_matrix()
        assert reference_valid(matrix)
        assert_reference_decision(matrix)
        expected = rotation.as_quat(scalar_first=True, canonical=True)
        actual = transforms.matrix_to_quat(matrix)
        assert actual[0] >= 0
        np.testing.assert_allclose(actual, expected, rtol=0, atol=tolerances.roundtrip_abs)


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("error,valid", [
    (np.nextafter(TOL, 0), True),
    (TOL, True),
    (np.nextafter(TOL, np.inf), False),
])
def test_orthogonality_boundary(sign, error, valid):
    matrix = np.eye(3)
    matrix[0, 1] = sign * error
    # Off-diagonal error is exactly representable, determinant is exactly one.
    assert np.max(np.abs(matrix.T @ matrix - np.eye(3))) == error
    assert np.linalg.det(matrix) == 1
    assert reference_valid(matrix) == valid
    assert_reference_decision(matrix)


@pytest.mark.parametrize("sign", [-1, 1])
def test_determinant_boundary(sign):
    # Spread the scaling over three axes to keep orthogonality within tolerance.
    # Bracket the determinant threshold by neighboring representable scale values.
    scale = 1 + sign * TOL / 3
    other = (1 + sign * TOL) / (scale * scale)
    matrix = np.diag([scale, scale, other])

    def determinant_valid():
        return abs(np.linalg.det(matrix) - 1) <= TOL

    if determinant_valid():
        direction = np.inf if sign > 0 else -np.inf
    else:
        direction = -np.inf if sign > 0 else np.inf
    initial = determinant_valid()
    for _ in range(16):
        assert np.allclose(matrix.T @ matrix, np.eye(3), rtol=0, atol=TOL)
        assert_reference_decision(matrix)
        if determinant_valid() != initial:
            break
        matrix[2, 2] = np.nextafter(matrix[2, 2], direction)
    else:
        pytest.fail("determinant threshold was not bracketed")


@pytest.mark.parametrize("matrix", [
    np.diag([1., 1., -1.]),
    np.zeros((3, 3)),
    np.diag([2., 1., 1.]),
    np.array([[1., 0.1, 0.], [0., 1., 0.], [0., 0., 1.]]),
    np.eye(3) * 1e200,
    np.array([[1e200, 1e200, 0.], [1e200, -1e200, 0.], [0., 0., 1.]]),
])
def test_finite_invalid_rotations(matrix):
    with np.errstate(over="ignore", invalid="ignore"):
        assert not reference_valid(matrix)
        assert_reference_decision(matrix)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_precedes_orthogonality(value):
    matrix = 2 * np.eye(3)
    matrix[0, 0] = value
    assert_error(matrix, ErrorCode.NON_FINITE, "matrix contains NaN or infinity")


def test_shape_precedes_finiteness():
    assert_error(np.full((4, 4), np.nan), ErrorCode.DIMENSION_MISMATCH,
                 "expected shape (3, 3), got (4, 4)")


@pytest.mark.parametrize("value", ["bad", [[1j, 0, 0], [0, 1, 0], [0, 0, 1]]])
def test_real_conversion_error(value):
    # The conversion exception text is supplied by NumPy.
    with pytest.raises((TypeError, ValueError)) as exc:
        np.array(value, dtype=np.float64, copy=True)
    assert_error(value, ErrorCode.INVALID_INPUT, f"expected a real matrix: {exc.value}")


def test_actual_fk_rotations(monkeypatch, default_scene_path, tolerances):
    matrices = []

    def check(matrix):
        assert reference_valid(matrix)
        matrices.append(matrix.copy())
        return transforms.matrix_to_quat(matrix)

    monkeypatch.setattr(kinematics, "matrix_to_quat", check)
    states = np.random.default_rng(20261218).uniform(-3, 3, size=(5, 6))
    with Simulation(load_scene(default_scene_path)) as sim:
        for state in states:
            for pose in (sim.kinematics.tcp_pose(state),
                         sim.kinematics.link_pose("wrist_3_link", state)):
                assert pose.quaternion[0] >= 0
            # Both FK conversions passed the independent predicate above.
    assert len(matrices) == 2 * len(states)
    for matrix in matrices:
        expected = Rotation.from_matrix(matrix).as_quat(scalar_first=True, canonical=True)
        np.testing.assert_allclose(transforms.matrix_to_quat(matrix), expected,
                                   rtol=0, atol=tolerances.roundtrip_abs)


def test_identity_constant_read_only():
    np.testing.assert_array_equal(transforms._EYE3, np.eye(3))
    assert not transforms._EYE3.flags.writeable
    with pytest.raises(ValueError, match="read-only"):
        transforms._EYE3[0, 0] = 2


def test_input_and_previous_results_independent():
    matrix = Rotation.from_euler("xyz", [0.3, 0.6, -0.2]).as_matrix()
    original = matrix.copy()
    first = transforms.matrix_to_quat(matrix)
    previous = first.copy()
    transforms.matrix_to_quat(np.eye(3))
    np.testing.assert_array_equal(matrix, original)
    np.testing.assert_array_equal(first, previous)
    assert first.dtype == np.float64
    assert not first.flags.writeable
    assert not np.shares_memory(first, matrix)
    matrix[:] = np.eye(3)
    np.testing.assert_array_equal(first, previous)
