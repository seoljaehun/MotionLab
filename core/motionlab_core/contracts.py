"""상태·장면 데이터 계약의 코드 정본.

문서 정본은 specs/001-core-foundation/data-model.md다. 단위·프레임·자세 표현은
docs/architecture.md §구성요소 간 약속을 따른다.

공통 규칙(data-model.md 공통 규칙):
- 모든 실수 배열은 float64 사본이고 읽기 전용(writeable=False)이다. 내부 단위는 SI다.
- 관절 순서는 원본 J1→J6이며 길이 6이다. Quaternion은 (w, x, y, z)다.
- 모든 데이터는 frozen dataclass다. 바꾸려면 새 값을 만든다.

여기서는 배열의 dtype·모양만 확인한다. 유한값·관절 한계·Quaternion 노름·ID 일치 검사는
validation.py(T010)의 몫이다. 배열 필드를 가진 타입의 ``==``는 배열 내용을 비교하고, 해시는 지원하지 않는다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, fields
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping

import numpy as np

from .errors import CoreError, ErrorCode

__all__ = [
    "BASE_PROXY",
    "BASE_PROXY_NAME",
    "COLLISION_POLICY_VERSION",
    "FIELD_FRAMES_UNITS",
    "JOINT_COUNT",
    "JOINT_NAMES",
    "MENAGERIE_COMMIT",
    "OBSTACLE_SIZE_LENGTH",
    "ActuatorTargets",
    "BaseProxyGeometry",
    "Contact",
    "DynamicsTerms",
    "ExternalForce",
    "FirstInvalid",
    "ForwardDynamicsResult",
    "GeomCategory",
    "IncompleteReason",
    "IntervalCheckPolicy",
    "IntervalCheckResult",
    "InverseDynamicsResult",
    "Jacobian",
    "JointState",
    "ModelId",
    "Obstacle",
    "ObstacleShape",
    "PairCategory",
    "PairDistance",
    "Pose",
    "RunId",
    "SceneDefinition",
    "SceneId",
    "SimulationSnapshot",
    "SimulationStatus",
    "StateCheckPolicy",
    "StateCheckResult",
    "Verdict",
]

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

# 출처: docs/architecture.md §구성요소 간 약속 — 로봇 모델 정본(확인된 Menagerie 커밋)
MENAGERIE_COMMIT = "8161bba264d7fa7c99ca301e91e7fb44737676ad"

# 출처: data-model.md 공통 규칙 — 원본 J1→J6 관절 순서
JOINT_NAMES: tuple[str, ...] = ("shoulder_pan", "shoulder_lift", "elbow", "wrist_1", "wrist_2", "wrist_3")
JOINT_COUNT = len(JOINT_NAMES)

# 출처: contracts/collision-policy.md — 정책 버전
COLLISION_POLICY_VERSION = "collision-policy/1"


@dataclass(frozen=True)
class BaseProxyGeometry:
    """베이스 충돌 원통의 형상. base body 로컬 좌표, 단위 m."""

    name: str
    radius: float
    half_height: float
    local_center: tuple[float, float, float]
    local_quaternion: tuple[float, float, float, float]  # (w, x, y, z)


# 출처: docs/architecture.md §구성요소 간 약속 — 베이스 충돌 형상
# (반지름 0.075526 m, 반높이 0.049551 m, 로컬 중심 (0, 0, 0.04955) m, 로컬 Quaternion (1, 0, 0, 0))
BASE_PROXY = BaseProxyGeometry(
    name="pose_base_proxy",
    radius=0.075526,
    half_height=0.049551,
    local_center=(0.0, 0.0, 0.04955),
    local_quaternion=(1.0, 0.0, 0.0, 0.0),
)
BASE_PROXY_NAME = BASE_PROXY.name

# ---------------------------------------------------------------------------
# 내부 도구
# ---------------------------------------------------------------------------


def _ro_array(value: Any, shape: tuple[int | None, ...], name: str) -> np.ndarray:
    """float64 읽기 전용 사본을 만든다. ``None``인 축은 길이를 확인하지 않는다."""
    try:
        arr = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise CoreError(ErrorCode.INVALID_INPUT, f"cannot convert to float64 array: {exc}", field=name) from exc
    if arr.ndim != len(shape) or any(s is not None and s != a for s, a in zip(shape, arr.shape)):
        want = str(tuple("n" if s is None else s for s in shape)).replace("'", "")
        raise CoreError(ErrorCode.DIMENSION_MISMATCH, f"expected shape {want}, got {arr.shape}", field=name)
    arr.flags.writeable = False
    return arr


def _opt_ro_array(value: Any, shape: tuple[int | None, ...], name: str) -> np.ndarray | None:
    return None if value is None else _ro_array(value, shape, name)


def _set(obj: Any, name: str, value: Any) -> None:
    object.__setattr__(obj, name, value)


def _to_float(value: Any, name: str) -> float:
    if isinstance(value, bool):
        raise CoreError(ErrorCode.INVALID_INPUT, "expected a real number, got bool", field=name)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise CoreError(ErrorCode.INVALID_INPUT, f"expected a real number: {exc}", field=name) from exc


def _to_enum(enum_type: type[Enum], value: Any, name: str) -> Any:
    try:
        return enum_type(value)
    except ValueError:
        allowed = [m.value for m in enum_type]  # type: ignore[attr-defined]
        raise CoreError(ErrorCode.INVALID_INPUT, f"expected one of {allowed}, got {value!r}", field=name) from None


def _values_equal(a: Any, b: Any) -> bool:
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        if not (isinstance(a, np.ndarray) and isinstance(b, np.ndarray)):
            return False
        return a.shape == b.shape and bool(np.array_equal(a, b))
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(_values_equal(x, y) for x, y in zip(a, b))
    return bool(a == b)


class _ArrayEq:
    """배열 필드를 내용으로 비교한다(dataclass(eq=False)와 함께 쓴다)."""

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return all(_values_equal(getattr(self, f.name), getattr(other, f.name)) for f in fields(self))  # type: ignore[arg-type]

    __hash__ = None  # type: ignore[assignment]


_frozen = dataclass(frozen=True, eq=False)

# ---------------------------------------------------------------------------
# 식별자 (data-model.md §식별자)
# ---------------------------------------------------------------------------

_NAME_RE = r"[a-z0-9_-]{1,64}"
_MODEL_ID_RE = re.compile(r"menagerie/universal_robots_ur5e@[0-9a-f]{40}\+sha256:[0-9a-f]{12}")
_SCENE_ID_RE = re.compile(rf"{_NAME_RE}@sha256:[0-9a-f]{{12}}")
_RUN_ID_RE = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{6}")


class _Id:
    _pattern: re.Pattern[str]
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not self._pattern.fullmatch(self.value):
            raise CoreError(
                ErrorCode.INVALID_INPUT,
                f"invalid {type(self).__name__} {self.value!r}; expected pattern {self._pattern.pattern}",
                field=type(self).__name__,
            )

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class ModelId(_Id):
    """``menagerie/universal_robots_ur5e@<커밋 40자>+sha256:<ur5e.xml 해시 12자>``."""

    value: str
    _pattern = _MODEL_ID_RE


@dataclass(frozen=True)
class SceneId(_Id):
    """``<scene name>@sha256:<정규화한 장면 정의 해시 12자>``."""

    value: str
    _pattern = _SCENE_ID_RE


@dataclass(frozen=True)
class RunId(_Id):
    """``<YYYYMMDDTHHMMSSZ>-<6자 hex>``. 실행 기록 폴더 이름."""

    value: str
    _pattern = _RUN_ID_RE


# ---------------------------------------------------------------------------
# 열거형
# ---------------------------------------------------------------------------


class ObstacleShape(str, Enum):
    BOX = "box"
    CYLINDER = "cylinder"
    SPHERE = "sphere"


# 장애물 size의 원소 개수: box [hx, hy, hz], cylinder [radius, half_length], sphere [radius]
OBSTACLE_SIZE_LENGTH: Mapping[ObstacleShape, int] = MappingProxyType(
    {ObstacleShape.BOX: 3, ObstacleShape.CYLINDER: 2, ObstacleShape.SPHERE: 1}
)


class GeomCategory(str, Enum):
    """불러온 장면의 충돌 형상 범주(data-model.md §Scene)."""

    ROBOT_LINK = "robot_link"
    BASE_PROXY = "base_proxy"
    FLOOR = "floor"
    OBSTACLE = "obstacle"


class PairCategory(str, Enum):
    """판정 대상 형상쌍 범주(contracts/collision-policy.md §판정 대상 형상쌍)."""

    SELF = "self"
    BASE = "base"
    FLOOR = "floor"
    OBSTACLE = "obstacle"


class SimulationStatus(str, Enum):
    PAUSED = "PAUSED"
    RUNNING = "RUNNING"
    CLOSED = "CLOSED"  # close() 뒤. 다시 열 수 없다(data-model §SimulationStatus)


class Verdict(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    INCOMPLETE = "INCOMPLETE"


class IncompleteReason(str, Enum):
    NON_FINITE_DISTANCE = "NON_FINITE_DISTANCE"
    SAMPLE_LIMIT_EXCEEDED = "SAMPLE_LIMIT_EXCEEDED"


# ---------------------------------------------------------------------------
# 장면 (data-model.md §장면)
# ---------------------------------------------------------------------------


@_frozen
class Obstacle(_ArrayEq):
    name: str
    shape: ObstacleShape
    position: np.ndarray  # (3,) m, World
    orientation: np.ndarray  # (4,) (w, x, y, z)
    size: np.ndarray  # box (3,), cylinder (2,), sphere (1,) m

    def __post_init__(self) -> None:
        shape = _to_enum(ObstacleShape, self.shape, "shape")
        _set(self, "shape", shape)
        _set(self, "position", _ro_array(self.position, (3,), "position"))
        _set(self, "orientation", _ro_array(self.orientation, (4,), "orientation"))
        _set(self, "size", _ro_array(self.size, (OBSTACLE_SIZE_LENGTH[shape],), "size"))


@_frozen
class SceneDefinition(_ArrayEq):
    name: str
    base_proxy: str
    obstacles: tuple[Obstacle, ...] = ()
    initial_joint_positions: np.ndarray | None = None  # (6,) rad. None이면 Home

    def __post_init__(self) -> None:
        _set(self, "obstacles", tuple(self.obstacles))
        _set(
            self,
            "initial_joint_positions",
            _opt_ro_array(self.initial_joint_positions, (JOINT_COUNT,), "initial_joint_positions"),
        )


# ---------------------------------------------------------------------------
# 관절 상태와 입력 (data-model.md §관절 상태와 입력)
# ---------------------------------------------------------------------------


@_frozen
class JointState(_ArrayEq):
    model_id: ModelId
    scene_id: SceneId
    positions: np.ndarray  # (6,) rad
    velocities: np.ndarray | None = None  # (6,) rad/s. 적용 시 없으면 0
    accelerations: np.ndarray | None = None  # (6,) rad/s². 조회 전용. step 뒤에는 step 직전 상태의 qacc(data-model §JointState)
    sim_time: float | None = None  # s. 조회 전용

    def __post_init__(self) -> None:
        _set(self, "positions", _ro_array(self.positions, (JOINT_COUNT,), "positions"))
        _set(self, "velocities", _opt_ro_array(self.velocities, (JOINT_COUNT,), "velocities"))
        _set(self, "accelerations", _opt_ro_array(self.accelerations, (JOINT_COUNT,), "accelerations"))
        if self.sim_time is not None:
            _set(self, "sim_time", _to_float(self.sim_time, "sim_time"))


@_frozen
class ActuatorTargets(_ArrayEq):
    positions: np.ndarray  # (6,) rad, 원본 ctrlrange 안

    def __post_init__(self) -> None:
        _set(self, "positions", _ro_array(self.positions, (JOINT_COUNT,), "positions"))


@_frozen
class ExternalForce(_ArrayEq):
    body: str
    wrench: np.ndarray  # (6,) [Fx, Fy, Fz, Tx, Ty, Tz] N, N·m, World, body COM에 작용

    def __post_init__(self) -> None:
        _set(self, "wrench", _ro_array(self.wrench, (6,), "wrench"))


# ---------------------------------------------------------------------------
# 계산 결과 (data-model.md §계산 결과)
# ---------------------------------------------------------------------------


@_frozen
class Pose(_ArrayEq):
    position: np.ndarray  # (3,) m
    quaternion: np.ndarray  # (4,) (w, x, y, z) 단위 Quaternion
    frame: str = "world"

    def __post_init__(self) -> None:
        _set(self, "position", _ro_array(self.position, (3,), "position"))
        _set(self, "quaternion", _ro_array(self.quaternion, (4,), "quaternion"))


@_frozen
class Jacobian(_ArrayEq):
    matrix: np.ndarray  # (6, 6) 위 3행 선속도 m/rad, 아래 3행 각속도 1. World, 기준점은 대상 원점
    target: str

    def __post_init__(self) -> None:
        _set(self, "matrix", _ro_array(self.matrix, (6, JOINT_COUNT), "matrix"))


@_frozen
class DynamicsTerms(_ArrayEq):
    mass_matrix: np.ndarray  # (6, 6) kg·m²
    bias_force: np.ndarray  # (6,) N·m
    gravity_force: np.ndarray  # (6,) N·m

    def __post_init__(self) -> None:
        _set(self, "mass_matrix", _ro_array(self.mass_matrix, (JOINT_COUNT, JOINT_COUNT), "mass_matrix"))
        _set(self, "bias_force", _ro_array(self.bias_force, (JOINT_COUNT,), "bias_force"))
        _set(self, "gravity_force", _ro_array(self.gravity_force, (JOINT_COUNT,), "gravity_force"))


@_frozen
class InverseDynamicsResult(_ArrayEq):
    joint_forces: np.ndarray  # (6,) N·m

    def __post_init__(self) -> None:
        _set(self, "joint_forces", _ro_array(self.joint_forces, (JOINT_COUNT,), "joint_forces"))


@_frozen
class ForwardDynamicsResult(_ArrayEq):
    joint_accelerations: np.ndarray  # (6,) rad/s²

    def __post_init__(self) -> None:
        _set(self, "joint_accelerations", _ro_array(self.joint_accelerations, (JOINT_COUNT,), "joint_accelerations"))


@_frozen
class Contact(_ArrayEq):
    """물리 시뮬레이션의 접촉(기하 판정과 별개, spec FR-022).

    ``normal``은 geom1 → geom2 단위 벡터, ``force_world``는 geom1이 geom2에 가하는 힘,
    ``force_world · normal > 0``은 밀어내는 힘, ``distance < 0``은 침투다.
    """

    geom1: str
    geom2: str
    category: str
    position: np.ndarray  # (3,) m, World
    normal: np.ndarray  # (3,) 1, World
    force_world: np.ndarray  # (3,) N, World
    distance: float  # m

    def __post_init__(self) -> None:
        _set(self, "position", _ro_array(self.position, (3,), "position"))
        _set(self, "normal", _ro_array(self.normal, (3,), "normal"))
        _set(self, "force_world", _ro_array(self.force_world, (3,), "force_world"))
        _set(self, "distance", _to_float(self.distance, "distance"))


# ---------------------------------------------------------------------------
# 시뮬레이션 상태 (data-model.md §시뮬레이션 상태)
# ---------------------------------------------------------------------------


@_frozen
class SimulationSnapshot(_ArrayEq):
    model_id: ModelId
    scene_id: SceneId
    sim_time: float  # s
    physics_state: np.ndarray  # (n,) MuJoCo 전체 적분 상태(구동 입력·외력 포함)

    def __post_init__(self) -> None:
        _set(self, "sim_time", _to_float(self.sim_time, "sim_time"))
        _set(self, "physics_state", _ro_array(self.physics_state, (None,), "physics_state"))


# ---------------------------------------------------------------------------
# 검증 결과 (data-model.md §검증 결과, contracts/collision-policy.md)
# ---------------------------------------------------------------------------


@_frozen
class PairDistance(_ArrayEq):
    geom1: str
    geom2: str
    category: PairCategory
    distance: float  # m, distance_report_max에서 잘림
    points: np.ndarray  # (2, 3) 두 최근접점, m, World. distance가 distance_report_max에서 잘렸으면 0(의미 없음)

    def __post_init__(self) -> None:
        _set(self, "category", _to_enum(PairCategory, self.category, "category"))
        _set(self, "distance", _to_float(self.distance, "distance"))
        _set(self, "points", _ro_array(self.points, (2, 3), "points"))


@dataclass(frozen=True)
class StateCheckPolicy:
    """단일 상태 판정에 적용한 정책 값."""

    margin_m: float
    rule_version: str = COLLISION_POLICY_VERSION


@dataclass(frozen=True)
class IntervalCheckPolicy:
    """관절 구간 판정에 적용한 정책 값."""

    max_joint_step_rad: float
    max_samples: int
    margin_m: float
    interpolation: str = "joint_linear"
    rule_version: str = COLLISION_POLICY_VERSION


@_frozen
class StateCheckResult(_ArrayEq):
    verdict: Verdict
    joint_positions: np.ndarray  # (6,) rad
    violations: tuple[PairDistance, ...]  # 거리 ≤ margin인 쌍(무효일 때)
    min_distance: PairDistance | None  # 판정 대상 쌍 중 최소 거리 쌍
    policy: StateCheckPolicy
    incomplete_reason: IncompleteReason | None = None  # NON_FINITE_DISTANCE만 가능

    def __post_init__(self) -> None:
        _set(self, "verdict", _to_enum(Verdict, self.verdict, "verdict"))
        _set(self, "joint_positions", _ro_array(self.joint_positions, (JOINT_COUNT,), "joint_positions"))
        _set(self, "violations", tuple(self.violations))
        if self.incomplete_reason is not None:
            _set(self, "incomplete_reason", _to_enum(IncompleteReason, self.incomplete_reason, "incomplete_reason"))


@dataclass(frozen=True)
class FirstInvalid:
    """구간 판정에서 처음 무효인 표본."""

    index: int
    s: float  # 보간 비율 ∈ [0, 1]
    result: StateCheckResult


@_frozen
class IntervalCheckResult(_ArrayEq):
    verdict: Verdict
    start: np.ndarray  # (6,) rad
    end: np.ndarray  # (6,) rad
    policy: IntervalCheckPolicy
    sample_count: int  # 계획한 표본 수
    checked_count: int  # 실제 검사한 표본 수
    first_invalid: FirstInvalid | None = None
    incomplete_reason: IncompleteReason | None = None  # SAMPLE_LIMIT_EXCEEDED · NON_FINITE_DISTANCE

    def __post_init__(self) -> None:
        _set(self, "verdict", _to_enum(Verdict, self.verdict, "verdict"))
        _set(self, "start", _ro_array(self.start, (JOINT_COUNT,), "start"))
        _set(self, "end", _ro_array(self.end, (JOINT_COUNT,), "end"))
        if self.incomplete_reason is not None:
            _set(self, "incomplete_reason", _to_enum(IncompleteReason, self.incomplete_reason, "incomplete_reason"))


# ---------------------------------------------------------------------------
# 프레임·단위 등록표 (spec FR-017)
# ---------------------------------------------------------------------------

# 출처: specs/001-core-foundation/data-model.md §관절 상태와 입력, §계산 결과, §검증 결과에서 옮김.
# (타입 이름, 필드 이름) → (프레임, 단위). 프레임이 없는 값은 "joint"(관절 공간) 또는 "none".
# 행마다 단위가 다른 값은 "단위 (구간)"을 쉼표로 잇는다.
FIELD_FRAMES_UNITS: Mapping[tuple[str, str], tuple[str, str]] = MappingProxyType(
    {
        ("JointState", "positions"): ("joint", "rad"),
        ("JointState", "velocities"): ("joint", "rad/s"),
        ("JointState", "accelerations"): ("joint", "rad/s²"),
        ("JointState", "sim_time"): ("none", "s"),
        ("ActuatorTargets", "positions"): ("joint", "rad"),
        ("ExternalForce", "wrench"): ("world", "N (0:3), N·m (3:6)"),
        ("Pose", "position"): ("world", "m"),
        ("Pose", "quaternion"): ("world", "1"),
        ("Jacobian", "matrix"): ("world", "m/rad (rows 0:3), 1 (rows 3:6)"),
        ("DynamicsTerms", "mass_matrix"): ("joint", "kg·m²"),
        ("DynamicsTerms", "bias_force"): ("joint", "N·m"),
        ("DynamicsTerms", "gravity_force"): ("joint", "N·m"),
        ("InverseDynamicsResult", "joint_forces"): ("joint", "N·m"),
        ("ForwardDynamicsResult", "joint_accelerations"): ("joint", "rad/s²"),
        ("Contact", "position"): ("world", "m"),
        ("Contact", "normal"): ("world", "1"),
        ("Contact", "force_world"): ("world", "N"),
        ("Contact", "distance"): ("none", "m"),
        ("PairDistance", "distance"): ("none", "m"),
        ("PairDistance", "points"): ("world", "m"),
    }
)
