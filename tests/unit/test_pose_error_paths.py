"""E08-A 공유 Pose 오차 계산의 독립 기준 및 경로 동등성 시험."""

import math
import struct
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from motionlab_core import Pose, Simulation, load_scene, transforms
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.validation import QUAT_NORM_TOL


def assert_same_values(a, b):
    public = transforms.pose_error(a, b)
    internal = transforms._pose_error_poses(a, b)
    for result in (public, internal):
        assert type(result) is tuple
        assert len(result) == 2
        assert all(type(value) is float for value in result)
    assert struct.pack("<dd", *public) == struct.pack("<dd", *internal)
    return public


def assert_same_error(a, b, code, field):
    errors = []
    for function in (transforms.pose_error, transforms._pose_error_poses):
        with pytest.raises(CoreError) as exc:
            function(a, b)
        assert exc.value.code is code
        assert exc.value.field == field
        errors.append((type(exc.value), exc.value.code, exc.value.field, exc.value.message))
    assert errors[0] == errors[1]


def test_hamilton_product(tolerances):
    a = np.array([1., 2., 3., 4.])
    b = np.array([5., 6., 7., 8.])
    actual = transforms.quat_multiply(a, b)
    np.testing.assert_array_equal(actual, [-60., 12., 30., 24.])
    assert actual.dtype == np.float64 and not actual.flags.writeable
    np.testing.assert_array_equal(a, [1., 2., 3., 4.])
    np.testing.assert_array_equal(b, [5., 6., 7., 8.])
    h = math.sqrt(0.5)
    np.testing.assert_allclose(
        transforms.quat_multiply([h, 0, h, 0], [h, h, 0, 0]),
        [0.5, 0.5, 0.5, -0.5], rtol=0, atol=tolerances.roundtrip_abs,
    )


@pytest.mark.parametrize("axis", np.eye(3))
@pytest.mark.parametrize("angle", [0., 1e-10, math.pi / 2, math.pi - 1e-10, math.pi, math.pi + 1e-10])
def test_analytic_pose_error(axis, angle, tolerances):
    a = Pose([0, 0, 0], [1, 0, 0, 0])
    q = np.r_[math.cos(angle / 2), axis * math.sin(angle / 2)]
    expected = (5., min(angle, 2 * math.pi - angle))
    for sign in (1, -1):
        b = Pose([3, 4, 0], sign * q)
        actual = assert_same_values(a, b)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=tolerances.roundtrip_abs)
        np.testing.assert_allclose(assert_same_values(b, b), (0., 0.), rtol=0,
                                   atol=tolerances.roundtrip_abs)


def test_seeded_pose_pairs(tolerances):
    rng = np.random.default_rng(20261218)
    for _ in range(200):
        r1, r2 = Rotation.random(2, random_state=rng)
        a = Pose(rng.normal(size=3), r1.as_quat(scalar_first=True))
        b = Pose(rng.normal(size=3), r2.as_quat(scalar_first=True))
        before = [array.copy() for pose in (a, b) for array in (pose.position, pose.quaternion)]
        actual = assert_same_values(a, b)
        expected = (math.dist(a.position, b.position), (r1.inv() * r2).magnitude())
        np.testing.assert_allclose(actual, expected, rtol=0, atol=tolerances.roundtrip_abs)
        for array, original in zip(
            (a.position, a.quaternion, b.position, b.quaternion), before, strict=True
        ):
            np.testing.assert_array_equal(array, original)
            assert not array.flags.writeable


def test_actual_tcp_poses(default_scene_path, tolerances):
    states = np.random.default_rng(20261218).uniform(-3, 3, size=(6, 6))
    with Simulation(load_scene(default_scene_path)) as sim:
        poses = [sim.kinematics.tcp_pose(state) for state in states]
    for a, b in zip(poses[:-1], poses[1:], strict=True):
        r1 = Rotation.from_quat(a.quaternion, scalar_first=True)
        r2 = Rotation.from_quat(b.quaternion, scalar_first=True)
        np.testing.assert_allclose(
            assert_same_values(a, b),
            (math.dist(a.position, b.position), (r1.inv() * r2).magnitude()),
            rtol=0, atol=tolerances.roundtrip_abs,
        )


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("field", ["position", "quaternion"])
@pytest.mark.parametrize("side", ["a", "b"])
def test_nonfinite_values(value, field, side):
    pose = Pose([0, 0, 0], [1, 0, 0, 0])
    bad = Pose([value, 0, 0] if field == "position" else pose.position,
               [value, 0, 0, 0] if field == "quaternion" else pose.quaternion)
    args = (bad, pose) if side == "a" else (pose, bad)
    assert_same_error(*args, ErrorCode.NON_FINITE, f"{side}.{field}")


@pytest.mark.parametrize("side", ["a", "b"])
def test_quaternion_norm_boundary(side):
    pose = Pose([0, 0, 0], [1, 0, 0, 0])
    for sign in (-1, 1):
        # The decimal threshold may lie between two representable float64 values.
        threshold = 1 + sign * QUAT_NORM_TOL
        values = (1 + sign * QUAT_NORM_TOL / 2, np.nextafter(threshold, 1.),
                  threshold, np.nextafter(threshold, 0. if sign < 0 else np.inf), 0., 2.)
        for value in values:
            other = Pose([0, 0, 0], [value, 0, 0, 0])
            args = (other, pose) if side == "a" else (pose, other)
            if abs(value - 1) <= QUAT_NORM_TOL:
                assert assert_same_values(*args) == (0., 0.)
            else:
                assert_same_error(*args, ErrorCode.INVALID_INPUT, f"{side}.quaternion")


def test_error_order():
    a = Pose([0, 0, 0], [0, 0, 0, 0])
    b = Pose([np.nan, 0, 0], [np.nan, 0, 0, 0])
    assert_same_error(a, b, ErrorCode.NON_FINITE, "b.position")
    b = Pose([0, 0, 0], [np.nan, 0, 0, 0])
    assert_same_error(a, b, ErrorCode.INVALID_INPUT, "a.quaternion")


def test_nonexact_pose_inputs():
    class DerivedPose(Pose):
        pass

    pose = Pose([0, 0, 0], [1, 0, 0, 0])
    for other in (DerivedPose([0, 0, 0], [1, 0, 0, 0]),
                  SimpleNamespace(position=[3, 4, 0], quaternion=[1, 0, 0, 0])):
        assert_same_values(pose, other)
        assert_same_values(other, pose)
    assert_same_error(pose, DerivedPose([0, 0, 0], [0, 0, 0, 0]),
                      ErrorCode.INVALID_INPUT, "b.quaternion")
    assert_same_error(SimpleNamespace(position=[0, 0], quaternion=[1, 0, 0, 0]), pose,
                      ErrorCode.DIMENSION_MISMATCH, "a.position")
    errors = []
    for function in (transforms.pose_error, transforms._pose_error_poses):
        with pytest.raises(AttributeError) as exc:
            function(None, pose)
        errors.append((type(exc.value), str(exc.value)))
    assert errors[0] == errors[1]
