"""T009: E05 결과 집계의 독립 판정 및 자료 소유권 검증."""

from __future__ import annotations

import math

import numpy as np
import pytest

from motionlab_core import collision as collision_module
from motionlab_core.collision import CollisionChecker
from motionlab_core.contracts import IncompleteReason, PairDistance, Verdict
from motionlab_core.errors import CoreError, ErrorCode
from tests.reference.ref_geometry import capsule_plane

from ._collision_cases import HOME, compose
from .test_collision_state import _geom_pose, _ordered_points


@pytest.fixture
def checker():
    return CollisionChecker(compose("default"))


def _pair_ids(pair):
    return pair.geom1_id, pair.geom2_id


def _labels(pair):
    return pair.geom1, pair.geom2


def _script_distances(monkeypatch, checker, distances, *, bad_points=()):
    """각 표본의 쌍 순서에 따라 명시한 거리와 최근접점을 공급한다."""
    pairs = checker._pairs.checked
    indices = {_pair_ids(pair): i for i, pair in enumerate(pairs)}
    calls = []
    buffers = []

    def measure(model, data, g1, g2, report_max, fromto):
        index = indices[g1, g2]
        sample = len(calls) // len(pairs)
        calls.append((g1, g2))
        buffers.append(fromto)
        fromto[:] = np.arange(6) + index
        if index in bad_points:
            fromto[5] = math.inf
        return distances(sample, index)

    monkeypatch.setattr(collision_module, "_geom_distance", measure)
    return calls, buffers


def test_real_distance_calls_and_analytic_minimum(monkeypatch, checker, tolerances):
    real = collision_module._geom_distance
    calls = []

    def measure(model, data, g1, g2, report_max, fromto):
        calls.append((g1, g2))
        return real(model, data, g1, g2, report_max, fromto)

    monkeypatch.setattr(collision_module, "_geom_distance", measure)
    result = checker.check_state(HOME)
    assert calls == [_pair_ids(pair) for pair in checker._pairs.checked]
    assert result.verdict is Verdict.VALID
    assert result.violations == ()
    # Home의 최소 쌍은 승인된 기준 장면의 shoulder capsule–floor.
    label = "shoulder_link/0"
    center, rotation, size = _geom_pose(compose("default"), label, HOME)
    distance, points = capsule_plane(center, rotation, size[0], size[1], np.zeros(3), [0, 0, 1])
    assert set(_labels(result.min_distance)) == {label, "floor"}
    assert result.min_distance.distance == pytest.approx(distance, abs=tolerances.distance_m)
    np.testing.assert_allclose(_ordered_points(result.min_distance, label), points,
                               atol=tolerances.distance_m, rtol=0)


@pytest.mark.parametrize("case", ["valid", "single", "multiple", "incomplete"])
def test_only_returned_pairs_are_constructed(monkeypatch, checker, case):
    margin = checker.policy.margin_m
    below = math.nextafter(margin, -math.inf)
    above = math.nextafter(margin, math.inf)
    distances, expected_hits, expected_min = {
        "valid": ([above, above], [], 0),
        "single": ([above, margin], [1], 1),
        "multiple": ([margin, below, below, above], [0, 1, 2], 1),
        "incomplete": ([margin, below, math.nan], [], 1),
    }[case]
    calls, _ = _script_distances(
        monkeypatch, checker, lambda sample, i: distances[i] if i < len(distances) else 0.5,
    )
    constructed = []
    original = collision_module.PairDistance

    def construct(*args, **kwargs):
        result = original(*args, **kwargs)
        constructed.append(result)
        return result

    monkeypatch.setattr(collision_module, "PairDistance", construct)
    result = checker.check_state(HOME)
    pairs = checker._pairs.checked
    assert calls == [_pair_ids(pair) for pair in pairs]
    expected_verdict = Verdict.INCOMPLETE if case == "incomplete" else (
        Verdict.INVALID if expected_hits else Verdict.VALID
    )
    assert result.verdict is expected_verdict
    assert result.incomplete_reason is (
        IncompleteReason.NON_FINITE_DISTANCE if case == "incomplete" else None
    )
    assert _labels(result.min_distance) == _labels(pairs[expected_min])
    assert result.min_distance.distance == distances[expected_min]
    assert [_labels(p) for p in result.violations] == [_labels(pairs[i]) for i in expected_hits]
    assert [p.distance for p in result.violations] == [distances[i] for i in expected_hits]
    if expected_min in expected_hits:
        assert result.min_distance is result.violations[expected_hits.index(expected_min)]
    returned = {id(result.min_distance), *(id(p) for p in result.violations)}
    assert len(constructed) == len(returned)
    assert {id(p) for p in constructed} == returned


@pytest.mark.parametrize("bad_kind", ["nan_distance", "inf_distance", "inf_point", "all_nonfinite"])
def test_nonfinite_excluded_pairs_still_make_check_incomplete(monkeypatch, checker, bad_kind):
    margin = checker.policy.margin_m
    last = len(checker._pairs.checked) - 1

    def distance(sample, index):
        if bad_kind == "all_nonfinite":
            return math.nan
        if index == last and bad_kind != "inf_point":
            return math.nan if bad_kind == "nan_distance" else math.inf
        return margin if index == 0 else 0.5

    calls, _ = _script_distances(
        monkeypatch, checker, distance, bad_points=(last,) if bad_kind == "inf_point" else (),
    )
    result = checker.check_state(HOME)
    assert calls == [_pair_ids(p) for p in checker._pairs.checked]
    assert result.verdict is Verdict.INCOMPLETE
    assert result.incomplete_reason is IncompleteReason.NON_FINITE_DISTANCE
    assert result.violations == ()
    if bad_kind == "all_nonfinite":
        assert result.min_distance is None
    else:
        assert _labels(result.min_distance) == _labels(checker._pairs.checked[0])
        assert result.min_distance.distance == margin


def test_excluded_pair_invalid_distance_preserves_constructor_error(monkeypatch, checker):
    # bool은 math.isfinite을 통과하지만 PairDistance의 실수 계약에서 거부된다.
    last = len(checker._pairs.checked) - 1
    _script_distances(monkeypatch, checker, lambda sample, i: True if i == last else 0.5)
    with pytest.raises(CoreError) as exc:
        checker.check_state(HOME)
    assert type(exc.value) is CoreError
    assert exc.value.code is ErrorCode.INVALID_INPUT
    assert exc.value.field == "distance"
    assert exc.value.message == "expected a real number, got bool"


@pytest.mark.parametrize("verdict", [Verdict.VALID, Verdict.INVALID, Verdict.INCOMPLETE])
def test_interval_sampling_and_early_stop(monkeypatch, checker, verdict):
    margin = checker.policy.margin_m
    step = checker.policy.max_joint_step_rad
    start = HOME.copy()
    end = start.copy()
    end[-1] += 2 * step
    expected_checked = 3 if verdict is Verdict.VALID else 2

    def distance(sample, index):
        if sample == 1 and index == 0:
            if verdict is Verdict.INVALID:
                return margin
            if verdict is Verdict.INCOMPLETE:
                return math.nan
        return 0.5

    calls, _ = _script_distances(monkeypatch, checker, distance)
    result = checker.check_interval(start, end)
    assert result.verdict is verdict
    assert result.sample_count == 3
    assert result.checked_count == expected_checked
    assert calls == [_pair_ids(p) for p in checker._pairs.checked] * expected_checked
    if verdict is Verdict.INVALID:
        assert result.first_invalid.index == 1
        assert result.first_invalid.s == 0.5
        np.testing.assert_array_equal(result.first_invalid.result.joint_positions, (start + end) / 2)
        assert result.incomplete_reason is None
    else:
        assert result.first_invalid is None
        assert result.incomplete_reason is (
            IncompleteReason.NON_FINITE_DISTANCE if verdict is Verdict.INCOMPLETE else None
        )
    np.testing.assert_array_equal(start, HOME)
    expected_end = HOME.copy()
    expected_end[-1] += 2 * step
    np.testing.assert_array_equal(end, expected_end)


def test_returned_arrays_are_independent_and_readonly(monkeypatch, checker):
    margin = checker.policy.margin_m
    q = HOME.copy()
    _, buffers = _script_distances(
        monkeypatch, checker, lambda sample, i: margin - i * 0.001 if i < 2 else 0.5,
    )
    first = checker.check_state(q)
    assert len(first.violations) == 2
    np.testing.assert_array_equal(q, HOME)
    assert not np.shares_memory(first.joint_positions, q)
    for index, pair in enumerate(first.violations):
        assert isinstance(pair, PairDistance)
        np.testing.assert_array_equal(pair.points, (np.arange(6) + index).reshape(2, 3))
        assert not np.shares_memory(pair.points, buffers[index])
        with pytest.raises(ValueError):
            pair.points[0, 0] = 10
    with pytest.raises(ValueError):
        first.joint_positions[0] = 10
    for buffer in buffers:
        buffer[:] = -100
    q[-1] += 0.01
    second = checker.check_state(q)
    np.testing.assert_array_equal(first.joint_positions, HOME)
    for index, pair in enumerate(first.violations):
        np.testing.assert_array_equal(pair.points, (np.arange(6) + index).reshape(2, 3))
        assert not np.shares_memory(pair.points, second.violations[index].points)
    expected = HOME.copy()
    expected[-1] += 0.01
    np.testing.assert_array_equal(q, expected)
