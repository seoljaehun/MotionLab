"""충돌·유효 판정 (docs/architecture.md C08, contracts/collision-policy.md ``collision-policy/1``, research R4–R6).

- 판정 대상 형상쌍: 로봇 링크 충돌 형상 × {다른 로봇 링크(``self``), 베이스 원통(``base``), 바닥(``floor``),
  정적 장애물(``obstacle``)}. 허용 접촉(인접 링크 쌍, 베이스 원통·base 링크–바닥)과 같은 링크 안의 형상끼리,
  로봇 링크가 끼지 않는 쌍은 대상이 아니다.
- 단일 상태: 판정 전용 ``MjData``에서 ``mj_kinematics`` 후 쌍마다 ``mj_geomDistance``. 비유한 거리가 있으면
  ``INCOMPLETE``, 아니면 ``d ≤ margin``인 쌍이 하나라도 있으면 ``INVALID``. 최소 거리 쌍과 정책은 항상 담는다.
- 관절 구간: 관절 공간 선형 보간, 양 끝점 포함 표본을 ``k = 0``부터 검사하고 처음 무효인 표본에서 멈춘다.
- 정책 값은 ``configs/collision/default.yaml`` 한 곳에서 읽는다(시험은 다른 값을 주입할 수 있다).
"""

from __future__ import annotations

import itertools
import math
import threading
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

import mujoco
import numpy as np

from .config import CollisionPolicyConfig, load_collision_policy
from .contracts import (
    FirstInvalid,
    GeomCategory,
    IncompleteReason,
    IntervalCheckPolicy,
    IntervalCheckResult,
    PairCategory,
    PairDistance,
    StateCheckPolicy,
    StateCheckResult,
    Verdict,
    _to_float,
)
from .errors import CoreError, ErrorCode
from .scene import CollisionGeom, ComposedScene
from .validation import check_joint_positions

__all__ = ["CollisionChecker", "GeomPair", "PairTable", "classify_pairs", "geom_labels"]

# 허용 접촉 쌍이 물리 접촉으로 보고될 때의 Contact.category
ALLOWED_CONTACT_CATEGORY = "allowed"

_WORLD_BODY_ID = 0
_OTHER_TO_PAIR = {
    GeomCategory.ROBOT_LINK: PairCategory.SELF,
    GeomCategory.BASE_PROXY: PairCategory.BASE,
    GeomCategory.FLOOR: PairCategory.FLOOR,
    GeomCategory.OBSTACLE: PairCategory.OBSTACLE,
}


def _geom_distance(
    model: mujoco.MjModel, data: mujoco.MjData, geom1: int, geom2: int, distmax: float, fromto: np.ndarray
) -> float:
    """두 형상의 부호 있는 거리(``distmax``에서 잘림)와 최근접점(``fromto``에 기록). 시험이 바꿔 끼울 수 있게 감싼다."""
    return mujoco.mj_geomDistance(model, data, geom1, geom2, distmax, fromto)


# ---------------------------------------------------------------------------
# 형상쌍 분류 (T038)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GeomPair:
    """충돌 형상 두 개. ``geom1_id < geom2_id``. ``category``가 ``None``이면 허용 접촉이다."""

    geom1_id: int
    geom2_id: int
    geom1: str
    geom2: str
    category: PairCategory | None


@dataclass(frozen=True)
class PairTable:
    checked: tuple[GeomPair, ...]  # 판정 대상 쌍(geom 번호 순)
    allowed: tuple[GeomPair, ...]  # 허용 접촉 쌍(판정에서 제외)


def geom_labels(collision_geoms: Iterable[CollisionGeom]) -> dict[int, str]:
    """충돌 형상의 보고용 이름. 이름이 있으면 그 이름, 없으면(원본 로봇 형상) ``"<body>/<그 body 안 순번>"``."""
    labels: dict[int, str] = {}
    counts: Counter[str] = Counter()
    for g in sorted(collision_geoms, key=lambda g: g.geom_id):
        if g.name is not None:
            labels[g.geom_id] = g.name
        else:
            labels[g.geom_id] = f"{g.body}/{counts[g.body]}"
            counts[g.body] += 1
    if len(set(labels.values())) != len(labels):
        raise RuntimeError(f"collision geom labels are not unique: {sorted(labels.values())}")
    return labels


def classify_pairs(composed: ComposedScene) -> PairTable:
    """장면의 충돌 형상 쌍을 판정 대상(범주 포함)과 허용 접촉으로 나눈다(collision-policy §판정 대상 형상쌍)."""
    model = composed.model
    geoms = sorted(composed.scene.collision_geoms, key=lambda g: g.geom_id)
    labels = geom_labels(geoms)
    checked: list[GeomPair] = []
    allowed: list[GeomPair] = []
    for a, b in itertools.combinations(geoms, 2):
        cats = {a.category, b.category}
        robot = GeomCategory.ROBOT_LINK in cats
        if not robot:
            # 허용 접촉 3: 베이스 원통(·base 링크)–바닥. 그 밖의 로봇 링크 없는 쌍은 장면 구성 문제라 대상 아님
            if cats == {GeomCategory.BASE_PROXY, GeomCategory.FLOOR}:
                allowed.append(_pair(a, b, labels, None))
            continue
        body_a = int(model.geom_bodyid[a.geom_id])
        body_b = int(model.geom_bodyid[b.geom_id])
        if body_a == body_b:
            continue  # 한 강체 안의 형상끼리는 쌍이 아니다
        if _adjacent(model, body_a, body_b):
            allowed.append(_pair(a, b, labels, None))  # 허용 접촉 1(베이스 원통–shoulder_link 포함)
            continue
        other = b if a.category is GeomCategory.ROBOT_LINK else a
        checked.append(_pair(a, b, labels, _OTHER_TO_PAIR[other.category]))
    return PairTable(checked=tuple(checked), allowed=tuple(allowed))


def _adjacent(model: mujoco.MjModel, body_a: int, body_b: int) -> bool:
    """관절로 직접 이어진 body 쌍(한쪽이 다른 쪽의 부모). World는 관절로 이어진 링크가 아니다."""
    if _WORLD_BODY_ID in (body_a, body_b):
        return False
    return int(model.body_parentid[body_a]) == body_b or int(model.body_parentid[body_b]) == body_a


def _pair(a: CollisionGeom, b: CollisionGeom, labels: dict[int, str], category: PairCategory | None) -> GeomPair:
    return GeomPair(a.geom_id, b.geom_id, labels[a.geom_id], labels[b.geom_id], category)


# ---------------------------------------------------------------------------
# 판정 (T039·T040)
# ---------------------------------------------------------------------------


class CollisionChecker:
    """``Simulation.collision``으로 얻는다. 판정 전용 ``MjData``를 쓰므로 시뮬레이션 상태를 바꾸지 않는다."""

    def __init__(
        self,
        composed: ComposedScene,
        *,
        policy: CollisionPolicyConfig | None = None,
        current_qpos: Callable[[], np.ndarray] | None = None,
    ) -> None:
        """
        Args:
            composed: 합성한 장면(모델은 읽기만 한다).
            policy: 판정 정책 값. 없으면 ``configs/collision/default.yaml``.
            current_qpos: 현재 시뮬레이션 ``qpos`` 전체의 복사본을 돌려주는 함수. 없으면 장면 초기 관절 상태를 쓴다.
        """
        if policy is not None and not isinstance(policy, CollisionPolicyConfig):
            raise CoreError(ErrorCode.INVALID_INPUT, f"expected CollisionPolicyConfig, got {type(policy).__name__}")
        self._policy: CollisionPolicyConfig = load_collision_policy() if policy is None else policy
        policy = self._policy
        self._model = composed.model
        self._data = mujoco.MjData(self._model)  # 판정 전용
        self._qpos_adr = np.array(composed.info.joint_qpos_adr, dtype=np.intp)
        self._joint_ranges = composed.info.joint_ranges
        self._pairs = classify_pairs(composed)
        self._by_key = {frozenset((p.geom1, p.geom2)): p for p in self._pairs.checked}
        self._labels = set(geom_labels(composed.scene.collision_geoms).values())
        if current_qpos is None:
            initial = self._model.qpos0.copy()
            initial[self._qpos_adr] = composed.scene.initial_joint_positions
            current_qpos = initial.copy
        self._current_qpos = current_qpos
        self._state_policy = StateCheckPolicy(margin_m=policy.margin_m)
        self._interval_policy = IntervalCheckPolicy(
            max_joint_step_rad=policy.max_joint_step_rad,
            max_samples=policy.max_samples,
            margin_m=policy.margin_m,
        )
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 공개 API
    # ------------------------------------------------------------------

    @property
    def policy(self) -> CollisionPolicyConfig:
        return self._policy

    @property
    def pairs(self) -> PairTable:
        return self._pairs

    def check_state(self, joint_positions: Any) -> StateCheckResult:
        """관절 상태 하나를 판정한다. 입력 오류(길이·유한값·관절 한계)는 ``CoreError``다."""
        q = check_joint_positions(joint_positions, self._joint_ranges)
        with self._lock:
            return self._check_locked(q)

    def check_observed_state(self, joint_positions: np.ndarray) -> StateCheckResult:
        """시뮬레이션이 만든 관절 상태를 판정한다. 물리는 관절 한계를 조금 넘을 수 있어 한계를 검사하지 않는다."""
        with self._lock:
            return self._check_locked(joint_positions)

    def check_interval(self, start: Any, end: Any) -> IntervalCheckResult:
        """두 관절 상태 사이 구간을 관절 공간 선형 보간 표본으로 판정한다."""
        q0 = check_joint_positions(start, self._joint_ranges, name="start")
        q1 = check_joint_positions(end, self._joint_ranges, name="end")
        delta = q1 - q0
        max_delta = float(np.max(np.abs(delta)))
        if max_delta == 0.0:
            n = 0  # 길이 0: 표본 1개(s = 0)
        else:
            n = max(1, math.ceil(max_delta / self._policy.max_joint_step_rad))
        sample_count = n + 1

        def result(verdict: Verdict, checked: int, **extra: Any) -> IntervalCheckResult:
            return IntervalCheckResult(
                verdict=verdict,
                start=q0,
                end=q1,
                policy=self._interval_policy,
                sample_count=sample_count,
                checked_count=checked,
                **extra,
            )

        if sample_count > self._policy.max_samples:
            return result(Verdict.INCOMPLETE, 0, incomplete_reason=IncompleteReason.SAMPLE_LIMIT_EXCEEDED)
        with self._lock:
            for k in range(sample_count):
                s = k / n if n else 0.0
                state = self._check_locked(q0 + s * delta)
                if state.verdict is Verdict.INCOMPLETE:
                    return result(Verdict.INCOMPLETE, k + 1, incomplete_reason=IncompleteReason.NON_FINITE_DISTANCE)
                if state.verdict is Verdict.INVALID:
                    return result(Verdict.INVALID, k + 1, first_invalid=FirstInvalid(index=k, s=s, result=state))
        return result(Verdict.VALID, sample_count)

    def distance(self, geom1: str, geom2: str, joint_positions: Any = None) -> PairDistance:
        """판정 대상 쌍 하나의 거리. 순서는 상관없고 결과는 geom 번호 순이다. 관절 상태가 없으면 현재 상태."""
        pair = self._pair(geom1, geom2)
        q = None if joint_positions is None else check_joint_positions(joint_positions, self._joint_ranges)
        with self._lock:
            self._load_locked(q)
            return self._measure_locked(pair)

    # ------------------------------------------------------------------
    # 내부
    # ------------------------------------------------------------------

    def _pair(self, geom1: Any, geom2: Any) -> GeomPair:
        for label in (geom1, geom2):
            if not isinstance(label, str):
                raise CoreError(ErrorCode.INVALID_INPUT, f"geom label must be str, got {type(label).__name__}")
            if label not in self._labels:
                raise CoreError(ErrorCode.INVALID_INPUT, f"unknown collision geom {label!r}")
        pair = self._by_key.get(frozenset((geom1, geom2)))
        if pair is None:
            raise CoreError(
                ErrorCode.INVALID_INPUT,
                f"({geom1!r}, {geom2!r}) is not a checked pair under {self._state_policy.rule_version}",
            )
        return pair

    def _load_locked(self, q: np.ndarray | None) -> None:
        d = self._data
        if q is None:
            d.qpos[:] = self._current_qpos()
        else:
            d.qpos[:] = self._model.qpos0
            d.qpos[self._qpos_adr] = q
        mujoco.mj_kinematics(self._model, d)

    def _measure_locked(self, pair: GeomPair) -> PairDistance:
        fromto = np.zeros(6)
        report_max = self._policy.distance_report_max_m
        dist = _geom_distance(self._model, self._data, pair.geom1_id, pair.geom2_id, report_max, fromto)
        if math.isfinite(dist):
            dist = min(dist, report_max)
        return PairDistance(
            geom1=pair.geom1,
            geom2=pair.geom2,
            category=pair.category,
            distance=dist,
            points=fromto.reshape(2, 3),
        )

    def _check_locked(self, q: np.ndarray) -> StateCheckResult:
        """쌍마다 거리를 한 번 재고, 결과에 들어갈 쌍(최소 거리·위반)만 ``PairDistance``로 만든다.

        쌍 순서·거리 절단·유효성 판단은 ``_measure_locked``와 같다. 최근접점 배열은 쌍마다 새로 만들고(재사용 없음),
        결과에 들어가는 쌍은 그 배열로 기존 생성자를 거친다. 최소 거리는 유한 쌍 중 처음 나온 최소값, 위반은
        ``d ≤ margin``인 유한 쌍을 쌍 순서대로 모은다. 비유한 쌍이 있으면 ``INCOMPLETE``이고 위반은 비운다.
        """
        self._load_locked(q)
        policy = self._policy
        margin = policy.margin_m
        report_max = policy.distance_report_max_m
        model, data = self._model, self._data
        geom_distance = _geom_distance  # 시험이 바꿔 끼운 함수도 그대로 쓴다
        isfinite = math.isfinite
        best: tuple[GeomPair, float, np.ndarray] | None = None
        hits: list[tuple[GeomPair, float, np.ndarray]] = []
        non_finite = False
        for pair in self._pairs.checked:
            fromto = np.zeros(6)
            dist = geom_distance(model, data, pair.geom1_id, pair.geom2_id, report_max, fromto)
            if not isfinite(dist):
                non_finite = True
                continue
            dist = min(dist, report_max)
            if type(dist) is not float:
                dist = _to_float(dist, "distance")  # PairDistance 생성자와 같은 변환·오류
            if not all(map(isfinite, fromto.tolist())):
                non_finite = True
                continue
            entry = (pair, dist, fromto)
            if best is None or dist < best[1]:
                best = entry
            if dist <= margin:
                hits.append(entry)  # 최소 쌍과 같은 쌍이면 원본처럼 같은 결과 객체를 쓴다

        min_distance = None if best is None else _pair_distance(*best)
        if non_finite:
            verdict, violations, reason = Verdict.INCOMPLETE, (), IncompleteReason.NON_FINITE_DISTANCE
        else:
            violations = tuple(min_distance if hit is best else _pair_distance(*hit) for hit in hits)
            verdict, reason = (Verdict.INVALID if violations else Verdict.VALID), None
        return StateCheckResult(
            verdict=verdict,
            joint_positions=q,
            violations=violations,
            min_distance=min_distance,
            policy=self._state_policy,
            incomplete_reason=reason,
        )


def _pair_distance(pair: GeomPair, dist: float, fromto: np.ndarray) -> PairDistance:
    """``_measure_locked``와 같은 생성자 호출. 생성자가 읽기 전용 독립 사본을 만든다."""
    return PairDistance(
        geom1=pair.geom1,
        geom2=pair.geom2,
        category=pair.category,
        distance=dist,
        points=fromto.reshape(2, 3),
    )
