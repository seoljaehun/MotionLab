"""T021: 독립 추가 조밀 검증 (005 research R6, spec FR-014).

- 간격 ``h = max_joint_step_rad / 2``(현행 0.0025 rad), 구간 분할 수 ``N = max(1, ceil(max|Δq| / h))``, 양 끝점 포함 ``N + 1``개 표본.
- 얇은 판 장면(``tests/fixtures/benchmark-gen/README.md`` §얇은 판)에서 Core 구간 검사는 통과하고 조밀 검증은 거부한다.
- 위반·미완료·오류가 하나라도 있으면 통과가 아니다.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from motionlab_casegen.context import CaseContext
from motionlab_casegen.dense import dense_validate, half_step, path_samples, segment_count, segment_samples
from motionlab_core.collision import CollisionChecker
from motionlab_core.config import load_collision_policy
from motionlab_core.contracts import IncompleteReason, StateCheckPolicy, StateCheckResult, Verdict
from tests._casegen_fixture import HOME, PAN, SCENES

H = 0.0025


def test_half_of_official_step():
    policy = load_collision_policy()
    assert policy.max_joint_step_rad == 0.005  # configs/collision/default.yaml
    assert half_step(policy) == H


@pytest.mark.parametrize(
    ("delta", "count"),
    [
        (0.0, 1),  # 길이 0: N = max(1, 0) = 1, 같은 점 두 개
        (4 * H, 4),  # 정수배
        (4.5 * H, 5),  # 비정수배는 올림
        (H / 3, 1),
    ],
)
def test_segment_count_formula(delta, count):
    # 원점 기준이면 4·h처럼 2의 거듭제곱 배는 나눗셈이 정확하다(HOME 기준 차는 반올림으로 1 ulp 커질 수 있다)
    q0 = np.zeros(6)
    q1 = np.array([0.0, -delta, 0.0, delta / 2, 0.0, 0.0])  # 최대 관절 변화가 delta
    assert segment_count(q0, q1, H) == count
    samples = segment_samples(q0, q1, H)
    assert samples.shape == (count + 1, 6)
    assert np.array_equal(samples[0], q0)
    assert np.array_equal(samples[-1], q1)  # 끝점은 보간 오차 없이 그 값
    for k, q in enumerate(samples):
        assert np.allclose(q, q0 + (k / count) * (q1 - q0), atol=1e-15, rtol=0)


def test_path_samples_share_waypoints_once():
    wps = np.array([np.zeros(6), 4 * H * PAN, 4 * H * PAN, 6 * H * PAN])
    samples = path_samples(wps, H)
    # 구간 N: 4, 1(길이 0), 2 → 표본 1 + 4 + 1 + 2
    assert len(samples) == 1 + 4 + 1 + 2
    assert [s.segment for s in samples] == [0] * 5 + [1] + [2] * 2
    assert np.array_equal(samples[0].q, wps[0]) and np.array_equal(samples[-1].q, wps[-1])
    waypoint_hits = [s for s in samples if s.s in (0.0, 1.0)]
    for w in wps:
        assert any(np.array_equal(s.q, w) for s in waypoint_hits)


@pytest.fixture(scope="module")
def plate():
    # 정책 형식은 그대로, 관절 간격만 0.4 rad로 바꿔 Core 표본(pan −0.6, −0.2, 0.2, 0.6)이 판을 건너뛰게 한다
    policy = dataclasses.replace(load_collision_policy(), max_joint_step_rad=0.4)
    with CaseContext.from_file(SCENES / "thin-plate.yaml", policy=policy) as ctx:
        yield ctx


def test_thin_plate_core_interval_passes_but_dense_rejects(plate):
    q0, q1 = HOME - 0.6 * PAN, HOME + 0.6 * PAN
    core = plate.check_interval(q0, q1)
    assert core.verdict is Verdict.VALID
    assert core.sample_count == 4
    dense = dense_validate(plate, np.array([q0, q1]))
    assert dense.h == pytest.approx(0.2)
    assert dense.sample_count == 7  # pan −0.6 … 0.6, 0.2 간격
    assert not dense.passed
    assert dense.violation_count == 1
    first = dense.first_violation
    assert first["segment"] == 0 and first["s"] == pytest.approx(0.5)
    assert first["categories"] == ["obstacle"]
    assert {"plate"} <= {name for pair in first["pairs"] for name in pair[:2]}


def test_clear_path_passes_with_clearance(plate):
    dense = dense_validate(plate, np.array([HOME + 0.2 * PAN, HOME + 0.6 * PAN]))
    assert dense.passed
    assert (dense.violation_count, dense.incomplete_count, dense.error_count) == (0, 0, 0)
    assert dense.criterion.distance > 0.0
    assert dense.overall.distance <= dense.criterion.distance


def _result(q, verdict):
    return StateCheckResult(
        verdict=verdict, joint_positions=np.asarray(q, dtype=float), violations=(), min_distance=None,
        policy=StateCheckPolicy(margin_m=0.002), incomplete_reason=IncompleteReason.NON_FINITE_DISTANCE,
    )


def test_incomplete_sample_is_not_a_pass(monkeypatch):
    original = CollisionChecker.check_state
    target = HOME + 0.01 * PAN

    def check(self, q):
        if np.array_equal(np.asarray(q), target):
            return _result(q, Verdict.INCOMPLETE)
        return original(self, q)

    with CaseContext.from_file(SCENES / "empty.yaml") as ctx:
        monkeypatch.setattr(CollisionChecker, "check_state", check)
        dense = dense_validate(ctx, np.array([HOME, target]))
    assert not dense.passed
    assert dense.incomplete_count >= 1
    assert dense.violation_count == 0


def test_error_sample_is_not_a_pass(monkeypatch):
    original = CollisionChecker.check_state
    calls = {"n": 0}

    def check(self, q):
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("simulated failure")
        return original(self, q)

    with CaseContext.from_file(SCENES / "empty.yaml") as ctx:
        monkeypatch.setattr(CollisionChecker, "check_state", check)
        dense = dense_validate(ctx, np.array([HOME, HOME + 0.01 * PAN]))
    assert not dense.passed
    assert dense.error_count >= 1
    assert "simulated failure" in dense.errors[0]
