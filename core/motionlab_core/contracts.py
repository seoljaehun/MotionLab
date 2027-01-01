"""상태·장면 데이터 계약의 코드 정본.

문서 정본은 specs/001-core-foundation/data-model.md다. 경로 실행(재생) 타입은
specs/002-benchmark-path-execution/data-model.md가 문서 정본이다. 단위·프레임·자세 표현은
docs/architecture.md §구성요소 간 약속을 따른다.

공통 규칙(data-model.md 공통 규칙):
- 모든 실수 배열은 float64 사본이고 읽기 전용(writeable=False)이다. 내부 단위는 SI다.
- 관절 순서는 원본 J1→J6이며 길이 6이다. Quaternion은 (w, x, y, z)다.
- 모든 데이터는 frozen dataclass다. 바꾸려면 새 값을 만든다.

여기서는 배열의 dtype·모양만 확인한다. 유한값·관절 한계·Quaternion 노름·ID 일치 검사는
validation.py(T010)의 몫이다. 배열 필드를 가진 타입의 ``==``는 배열 내용을 비교하고, 해시는 지원하지 않는다.
"""

from __future__ import annotations

import datetime as _dt
import math
import re
from dataclasses import dataclass, field, fields
from enum import Enum
from pathlib import Path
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
    "ExecutionObservation",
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
    # 경로 실행(specs/002-benchmark-path-execution/data-model.md)
    "JOINT_LINEAR",
    "TIMETABLE_RULE_CONSTANT_JOINT_SPEED",
    "Acceptance",
    "AcceptanceReason",
    "EvidenceBasis",
    "ExecutionStatus",
    "ForbiddenContact",
    "JointPath",
    "KinematicFirstInvalid",
    "KinematicReplayResult",
    "KinematicSample",
    "PathApproval",
    "PathProvenance",
    "PathPurpose",
    "PhysicsExecutionResult",
    "PhysicsSample",
    "PhysicsSettings",
    "ProvenanceKind",
    "ReplayMode",
    "SegmentSummary",
    "StopReason",
    "Timetable",
    "TimetableRule",
    "TimetableSource",
    "TrackingSummary",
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
# 경로 실행(재생) 계약 (specs/002-benchmark-path-execution/data-model.md)
# ---------------------------------------------------------------------------
#
# 경로 형식 위반은 INVALID_PATH, 시간 정보 위반은 INVALID_TIMING, 행 길이는 DIMENSION_MISMATCH,
# 비유한 waypoint는 NON_FINITE다(data-model §JointPath, §오류). 관절 한계와 장면 일치는
# paths.validate_path의 몫이다. 결과 타입의 불변식 위반은 1단계 타입과 같이 INVALID_INPUT이다.

_PATH_ID_RE = re.compile(_NAME_RE)
# 출처: specs/005-benchmark-case-generation/data-model.md §식별자 — "<type_id>/<case_id>"
_GENERATED_CASE_RE = re.compile(r"([a-z0-9-]{1,40})/([a-z0-9-]{1,40})")


class ReplayMode(str, Enum):
    KINEMATIC = "KINEMATIC"
    PHYSICS = "PHYSICS"


class ExecutionStatus(str, Enum):
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    STOPPED = "STOPPED"


class StopReason(str, Enum):
    USER_STOP = "USER_STOP"
    RESET = "RESET"
    CLOSED = "CLOSED"
    FORBIDDEN_CONTACT = "FORBIDDEN_CONTACT"  # 물리 기반 실행만
    NUMERICAL_ERROR = "NUMERICAL_ERROR"  # 물리 기반 실행만
    ERROR = "ERROR"  # 그 밖의 예외. 오류 code를 함께 남긴다


class PathPurpose(str, Enum):
    NORMAL = "normal"
    EXPECTED_COLLISION = "expected_collision"
    TEST = "test"


class ProvenanceKind(str, Enum):
    BENCHMARK_DIRECT = "benchmark_direct"
    BENCHMARK_GENERATED = "benchmark_generated"  # 5단계 제작 도구가 만든 공식 사례 경로(005 research R10)
    HAND_AUTHORED = "hand_authored"
    TEST_FIXTURE = "test_fixture"
    USER_PROVIDED = "user_provided"


class EvidenceBasis(str, Enum):
    BENCHMARK_EXPECTATION = "benchmark_expectation"
    USER_APPROVAL = "user_approval"
    ANALYTIC = "analytic"


class TimetableSource(str, Enum):
    PATH = "path"  # 경로가 times를 직접 줌
    RULE = "rule"  # 시간표 규칙으로 만듦


class Acceptance(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_EVALUATED = "NOT_EVALUATED"  # 정상 경로가 아니거나 사용자 승인 대기 중


class AcceptanceReason(str, Enum):
    NOT_COMPLETED = "NOT_COMPLETED"
    FORBIDDEN_CONTACT = "FORBIDDEN_CONTACT"
    FINAL_REACH_EXCEEDED = "FINAL_REACH_EXCEEDED"


TIMETABLE_RULE_CONSTANT_JOINT_SPEED = "constant_joint_speed"
JOINT_LINEAR = "joint_linear"


def _path_err(message: str, name: str | None) -> CoreError:
    return CoreError(ErrorCode.INVALID_PATH, message, field=name)


def _req_str(value: Any, name: str, *, code: ErrorCode = ErrorCode.INVALID_PATH) -> str:
    if not isinstance(value, str) or not value:
        raise CoreError(code, f"expected a non-empty string, got {value!r}", field=name)
    return value


def _opt_str(value: Any, name: str) -> str | None:
    return None if value is None else _req_str(value, name)


def _to_date(value: Any, name: str) -> _dt.date:
    """ISO 8601 날짜. YAML은 ``2026-12-15``를 ``date``로 읽는다. 시각이 붙은 값은 거절한다."""
    if isinstance(value, _dt.datetime):
        raise _path_err(f"expected a date without time, got {value!r}", name)
    if isinstance(value, _dt.date):
        return value
    if isinstance(value, str):
        try:
            return _dt.date.fromisoformat(value)
        except ValueError:
            pass
    raise _path_err(f"expected an ISO 8601 date (YYYY-MM-DD), got {value!r}", name)


def _path_enum(enum_type: type[Enum], value: Any, name: str) -> Any:
    try:
        return enum_type(value)
    except ValueError:
        allowed = [m.value for m in enum_type]  # type: ignore[attr-defined]
        raise _path_err(f"expected one of {allowed}, got {value!r}", name) from None


def _finite_float(value: Any, name: str, code: ErrorCode, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise CoreError(code, f"expected a real number, got {value!r}", field=name)
    out = float(value)
    if not math.isfinite(out):
        raise CoreError(code, f"must be finite, got {out}", field=name)
    if positive and out <= 0.0:
        raise CoreError(code, f"must be positive, got {out}", field=name)
    return out


def _check_real(value: Any, name: str, code: ErrorCode) -> None:
    if isinstance(value, (bool, np.bool_, str, bytes)) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise CoreError(code, f"expected a real number, got {value!r}", field=name)


def _waypoint_array(value: Any) -> np.ndarray:
    """N×6 waypoint 배열. 위치를 ``waypoints[i]``·``waypoints[i][j]``로 알린다."""
    if isinstance(value, np.ndarray):
        rows: Any = value if value.ndim == 2 else None
    elif isinstance(value, (list, tuple)):
        rows = value
    else:
        rows = None
    if rows is None:
        raise _path_err(f"expected a list of joint rows, got {type(value).__name__}", "waypoints")
    if len(rows) < 2:
        raise _path_err(f"need at least 2 waypoints, got {len(rows)}", "waypoints")
    for i, row in enumerate(rows):
        if not isinstance(row, (list, tuple, np.ndarray)) or np.ndim(row) != 1:
            raise _path_err(f"expected a list of {JOINT_COUNT} joint values", f"waypoints[{i}]")
        if len(row) != JOINT_COUNT:
            raise CoreError(
                ErrorCode.DIMENSION_MISMATCH, f"expected {JOINT_COUNT} joint values, got {len(row)}", field=f"waypoints[{i}]"
            )
        for j, v in enumerate(row):
            _check_real(v, f"waypoints[{i}][{j}]", ErrorCode.INVALID_PATH)
    arr = np.array(rows, dtype=np.float64, copy=True)
    bad = np.argwhere(~np.isfinite(arr))
    if bad.size:
        i, j = (int(x) for x in bad[0])
        raise CoreError(ErrorCode.NON_FINITE, f"non-finite joint value {arr[i, j]}", field=f"waypoints[{i}][{j}]")
    arr.flags.writeable = False
    return arr


def _times_array(value: Any, count: int, *, code: ErrorCode = ErrorCode.INVALID_TIMING) -> np.ndarray:
    """``times[0] = 0``, 유한값, 엄격히 증가, 길이 ``count``."""
    if isinstance(value, np.ndarray):
        items: Any = value if value.ndim == 1 else None
    elif isinstance(value, (list, tuple)):
        items = value
    else:
        items = None
    if items is None:
        raise CoreError(code, f"expected a list of times, got {type(value).__name__}", field="times")
    if len(items) != count:
        raise CoreError(code, f"expected {count} times (one per waypoint), got {len(items)}", field="times")
    for i, v in enumerate(items):
        _check_real(v, f"times[{i}]", code)
    arr = np.array(items, dtype=np.float64, copy=True)
    for i, t in enumerate(arr):
        if not math.isfinite(t):
            raise CoreError(code, f"non-finite time {t}", field=f"times[{i}]")
        if t < 0.0:
            raise CoreError(code, f"time must not be negative, got {t}", field=f"times[{i}]")
        if i == 0 and t != 0.0:
            raise CoreError(code, f"first time must be 0, got {t}", field="times[0]")
        if i > 0 and t <= arr[i - 1]:
            raise CoreError(code, f"times must strictly increase: {arr[i - 1]} then {t}", field=f"times[{i}]")
    arr.flags.writeable = False
    return arr


@dataclass(frozen=True)
class PathApproval:
    """정상 경로의 사용자 승인 기록(research R5)."""

    approved_by: str
    approved_on: _dt.date
    scope: str
    revalidation_ref: str  # 승인 때 확인한 재검증 기록의 경로와 RunId
    min_distance_m: float  # 승인 때 확인한 기준 거리(고정 쌍 제외, research R13)

    def __post_init__(self) -> None:
        _req_str(self.approved_by, "provenance.approval.approved_by")
        _set(self, "approved_on", _to_date(self.approved_on, "provenance.approval.approved_on"))
        _req_str(self.scope, "provenance.approval.scope")
        _req_str(self.revalidation_ref, "provenance.approval.revalidation_ref")
        _set(
            self,
            "min_distance_m",
            _finite_float(self.min_distance_m, "provenance.approval.min_distance_m", ErrorCode.INVALID_PATH),
        )


@dataclass(frozen=True)
class PathProvenance:
    """경로 출처와 기대 판정의 독립 근거(data-model §PathProvenance, research R5·R14)."""

    kind: ProvenanceKind
    author: str
    created_on: _dt.date
    basis: EvidenceBasis
    source_case: str | None = None  # benchmark_direct·hand_authored의 원본 사례 ID
    approval: PathApproval | None = None
    trace_ref: str | None = None  # "<파일>#<case_id>". source_case가 있으면 필수. Core는 옮겨 적기만 한다

    @property
    def awaiting_approval(self) -> bool:
        return self.basis is EvidenceBasis.USER_APPROVAL and self.approval is None

    def __post_init__(self) -> None:
        _set(self, "kind", _path_enum(ProvenanceKind, self.kind, "provenance.kind"))
        _req_str(self.author, "provenance.author")
        _set(self, "created_on", _to_date(self.created_on, "provenance.created_on"))
        _set(self, "basis", _path_enum(EvidenceBasis, self.basis, "provenance.basis"))
        _opt_str(self.source_case, "provenance.source_case")
        _opt_str(self.trace_ref, "provenance.trace_ref")
        if self.approval is not None and not isinstance(self.approval, PathApproval):
            raise _path_err(f"expected PathApproval, got {type(self.approval).__name__}", "provenance.approval")
        benchmark_candidate = self.source_case is not None and self.kind in (
            ProvenanceKind.BENCHMARK_DIRECT, ProvenanceKind.HAND_AUTHORED, ProvenanceKind.BENCHMARK_GENERATED
        )
        if self.awaiting_approval and not benchmark_candidate:
            raise _path_err("basis 'user_approval' requires an approval record", "provenance.approval")
        if self.kind is ProvenanceKind.BENCHMARK_GENERATED:
            self._check_generated_trace()
        elif self.source_case is not None:
            if self.trace_ref is None:
                raise _path_err("source_case requires trace_ref '<file>#<case_id>'", "provenance.trace_ref")
            _, sep, case = self.trace_ref.partition("#")
            if not sep or case != self.source_case:
                raise _path_err(
                    f"trace_ref case {case!r} does not match source_case {self.source_case!r}", "provenance.trace_ref"
                )

    def _check_generated_trace(self) -> None:
        """``source_case: <type_id>/<case_id>``. ``trace_ref``는 ``#<type_id>/<case_id>``가 있으면 그것으로,
        없으면 경로 안 연속한 두 폴더 ``<type_id>/<case_id>``로 사례를 가리킨다(005 contracts/catalog-format.md §참조 경로)."""
        if self.source_case is None or not _GENERATED_CASE_RE.fullmatch(self.source_case):
            raise _path_err(
                f"benchmark_generated needs source_case '<type_id>/<case_id>', got {self.source_case!r}",
                "provenance.source_case",
            )
        if self.trace_ref is None:
            raise _path_err("source_case requires trace_ref", "provenance.trace_ref")
        file, sep, case = self.trace_ref.partition("#")
        if sep:
            matched = case == self.source_case
        else:
            parts = file.split("/")
            matched = any("/".join(parts[i:i + 2]) == self.source_case for i in range(len(parts) - 2))
        if not matched:
            raise _path_err(
                f"trace_ref {self.trace_ref!r} does not point to source_case {self.source_case!r}", "provenance.trace_ref"
            )


@_frozen
class JointPath(_ArrayEq):
    """관절 공간 경로(data-model §JointPath). 코드 이름은 ``pathlib.Path``와 구분하려고 JointPath다.

    여기서는 형식만 확인한다(식별자 형식, waypoint 수·길이·유한값, 시간 정보, 출처 규칙).
    관절 한계와 실행 장면 일치는 ``paths.validate_path``가 확인한다.
    """

    path_id: str
    model_id: ModelId
    scene_id: SceneId
    waypoints: np.ndarray  # (N, 6) rad, N ≥ 2
    provenance: PathProvenance
    purpose: PathPurpose
    times: np.ndarray | None = None  # (N,) s. 없으면 시간표 규칙으로 만든다
    scene_path: Path | None = None  # 경로 파일의 scene을 경로 파일 기준으로 푼 절대 경로. 파일에서 읽지 않았으면 None

    def __post_init__(self) -> None:
        if not isinstance(self.path_id, str) or not _PATH_ID_RE.fullmatch(self.path_id):
            raise _path_err(f"invalid path_id {self.path_id!r}; expected pattern {_NAME_RE}", "path_id")
        if not isinstance(self.model_id, ModelId):
            raise _path_err(f"expected ModelId, got {type(self.model_id).__name__}", "model_id")
        if not isinstance(self.scene_id, SceneId):
            raise _path_err(f"expected SceneId, got {type(self.scene_id).__name__}", "scene_id")
        _set(self, "waypoints", _waypoint_array(self.waypoints))
        if not isinstance(self.provenance, PathProvenance):
            raise _path_err(f"expected PathProvenance, got {type(self.provenance).__name__}", "provenance")
        _set(self, "purpose", _path_enum(PathPurpose, self.purpose, "purpose"))
        if self.provenance.awaiting_approval and self.purpose is not PathPurpose.NORMAL:
            raise _path_err("pending approval is only supported for normal benchmark paths", "provenance.approval")
        if self.times is not None:
            _set(self, "times", _times_array(self.times, len(self.waypoints)))
        if self.scene_path is not None:
            _set(self, "scene_path", Path(self.scene_path))


@dataclass(frozen=True)
class TimetableRule:
    """시간 정보가 없는 경로의 시간표 규칙(research R6). 위반은 INVALID_CONFIG."""

    max_joint_speed_rad_s: float
    min_segment_s: float
    rule: str = TIMETABLE_RULE_CONSTANT_JOINT_SPEED

    def __post_init__(self) -> None:
        if self.rule != TIMETABLE_RULE_CONSTANT_JOINT_SPEED:
            raise CoreError(
                ErrorCode.INVALID_CONFIG,
                f"unknown timetable rule {self.rule!r}; expected {TIMETABLE_RULE_CONSTANT_JOINT_SPEED!r}",
                field="rule",
            )
        code = ErrorCode.INVALID_CONFIG
        _set(self, "max_joint_speed_rad_s", _finite_float(self.max_joint_speed_rad_s, "max_joint_speed_rad_s", code, positive=True))
        _set(self, "min_segment_s", _finite_float(self.min_segment_s, "min_segment_s", code, positive=True))


@_frozen
class Timetable(_ArrayEq):
    """waypoint별 시간과 구간 안 보간 방식(data-model §Timetable)."""

    times: np.ndarray  # (N,) s, times[0] = 0, 엄격히 증가
    source: TimetableSource
    rule: TimetableRule | None = None  # source = rule일 때 적용한 규칙
    interpolation: str = JOINT_LINEAR
    duration_s: float = field(init=False)  # times[-1]

    def __post_init__(self) -> None:
        times = self.times
        count = len(times) if isinstance(times, (list, tuple, np.ndarray)) and np.ndim(times) == 1 else 0
        if count < 2:
            raise CoreError(ErrorCode.INVALID_INPUT, "need at least 2 times", field="times")
        _set(self, "times", _times_array(times, count, code=ErrorCode.INVALID_INPUT))
        _set(self, "source", _to_enum(TimetableSource, self.source, "source"))
        if self.interpolation != JOINT_LINEAR:
            raise CoreError(ErrorCode.INVALID_INPUT, f"only {JOINT_LINEAR!r} is supported", field="interpolation")
        if (self.source is TimetableSource.RULE) != (self.rule is not None):
            raise CoreError(ErrorCode.INVALID_INPUT, "rule must be given exactly when source is 'rule'", field="rule")
        _set(self, "duration_s", float(self.times[-1]))


@dataclass(frozen=True)
class PhysicsSettings:
    """물리 기반 실행 설정(contracts/replay-api.md). 값은 research R13(확정). 위반은 INVALID_CONFIG."""

    settle_s: float
    final_reach_tolerance_rad: float
    record_every_steps: int = 10

    def __post_init__(self) -> None:
        code = ErrorCode.INVALID_CONFIG
        settle = _finite_float(self.settle_s, "settle_s", code)
        if settle < 0.0:
            raise CoreError(code, f"must be non-negative, got {settle}", field="settle_s")
        _set(self, "settle_s", settle)
        _set(
            self,
            "final_reach_tolerance_rad",
            _finite_float(self.final_reach_tolerance_rad, "final_reach_tolerance_rad", code, positive=True),
        )
        steps = self.record_every_steps
        if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)) or steps <= 0:
            raise CoreError(code, f"must be a positive integer, got {steps!r}", field="record_every_steps")
        _set(self, "record_every_steps", int(steps))


def _check_stop(status: ExecutionStatus, stop_reason: StopReason | None) -> None:
    if status not in (ExecutionStatus.COMPLETED, ExecutionStatus.STOPPED):
        raise CoreError(ErrorCode.INVALID_INPUT, f"result status must be COMPLETED or STOPPED, got {status.value}", "status")
    if (status is ExecutionStatus.STOPPED) != (stop_reason is not None):
        raise CoreError(ErrorCode.INVALID_INPUT, "stop_reason must be given exactly when status is STOPPED", "stop_reason")


@dataclass(frozen=True)
class SegmentSummary:
    """기구학적 재생의 구간 하나(waypoint ``segment → segment+1``) 판정."""

    segment: int
    verdict: Verdict
    sample_count: int
    checked_count: int
    incomplete_reason: IncompleteReason | None = None

    def __post_init__(self) -> None:
        _set(self, "verdict", _to_enum(Verdict, self.verdict, "verdict"))
        if self.incomplete_reason is not None:
            _set(self, "incomplete_reason", _to_enum(IncompleteReason, self.incomplete_reason, "incomplete_reason"))


@_frozen
class KinematicSample(_ArrayEq):
    index: int  # 경로 전체 표본 번호(0부터)
    segment: int  # 구간 번호 i (waypoint i → i+1)
    s: float  # 구간 안 보간 비율 [0, 1]
    path_time_s: float  # times[i] + s · (times[i+1] − times[i])
    joint_positions: np.ndarray  # (6,) rad
    tcp_pose: Pose  # World
    check: StateCheckResult

    def __post_init__(self) -> None:
        _set(self, "s", _to_float(self.s, "s"))
        _set(self, "path_time_s", _to_float(self.path_time_s, "path_time_s"))
        _set(self, "joint_positions", _ro_array(self.joint_positions, (JOINT_COUNT,), "joint_positions"))


@dataclass(frozen=True)
class KinematicFirstInvalid:
    """기구학적 재생에서 처음 무효인 표본의 위치와 위반 쌍."""

    index: int
    segment: int
    s: float
    path_time_s: float  # s
    violations: tuple[PairDistance, ...]

    def __post_init__(self) -> None:
        _set(self, "s", _to_float(self.s, "s"))
        _set(self, "path_time_s", _to_float(self.path_time_s, "path_time_s"))
        _set(self, "violations", tuple(self.violations))


@_frozen
class KinematicReplayResult(_ArrayEq):
    """기구학적 재생 결과(data-model §KinematicReplayResult). STOPPED면 verdict는 INCOMPLETE다."""

    path_id: str
    model_id: ModelId
    scene_id: SceneId
    timetable: Timetable
    status: ExecutionStatus
    policy: StateCheckPolicy
    verdict: Verdict
    segments: tuple[SegmentSummary, ...]
    samples: tuple[KinematicSample, ...]
    sample_policy: IntervalCheckPolicy  # interpolation, max_joint_step, max_samples
    first_invalid: KinematicFirstInvalid | None = None
    invalid_indices: tuple[int, ...] = ()
    stop_reason: StopReason | None = None
    stop_message: str | None = None
    error_code: ErrorCode | None = None  # stop_reason = ERROR일 때
    mode: ReplayMode = ReplayMode.KINEMATIC

    def __post_init__(self) -> None:
        _set(self, "mode", _to_enum(ReplayMode, self.mode, "mode"))
        if self.mode is not ReplayMode.KINEMATIC:
            raise CoreError(ErrorCode.INVALID_INPUT, "mode must be KINEMATIC", field="mode")
        _set(self, "status", _to_enum(ExecutionStatus, self.status, "status"))
        _set(self, "verdict", _to_enum(Verdict, self.verdict, "verdict"))
        if self.stop_reason is not None:
            _set(self, "stop_reason", _to_enum(StopReason, self.stop_reason, "stop_reason"))
        _check_stop(self.status, self.stop_reason)
        if self.status is ExecutionStatus.STOPPED and self.verdict is not Verdict.INCOMPLETE:
            raise CoreError(ErrorCode.INVALID_INPUT, "a stopped replay must have verdict INCOMPLETE", field="verdict")
        _set(self, "segments", tuple(self.segments))
        _set(self, "samples", tuple(self.samples))
        _set(self, "invalid_indices", tuple(int(i) for i in self.invalid_indices))


@_frozen
class PhysicsSample(_ArrayEq):
    step: int  # 실행 시작 뒤 물리 step 수
    sim_time_s: float
    ref_positions: np.ndarray  # (6,) rad, q_ref(t)
    positions: np.ndarray  # (6,) rad
    velocities: np.ndarray  # (6,) rad/s
    joint_error: np.ndarray  # (6,) rad, positions − ref_positions
    ref_tcp: Pose  # World
    tcp: Pose  # World
    tcp_position_error_m: float
    tcp_rotation_error_rad: float

    def __post_init__(self) -> None:
        _set(self, "sim_time_s", _to_float(self.sim_time_s, "sim_time_s"))
        for name in ("ref_positions", "positions", "velocities", "joint_error"):
            _set(self, name, _ro_array(getattr(self, name), (JOINT_COUNT,), name))
        _set(self, "tcp_position_error_m", _to_float(self.tcp_position_error_m, "tcp_position_error_m"))
        _set(self, "tcp_rotation_error_rad", _to_float(self.tcp_rotation_error_rad, "tcp_rotation_error_rad"))


@_frozen
class ExecutionObservation(_ArrayEq):
    """마지막으로 끝난 tick의 값 묶음 (specs/003-windows-integration/data-model.md §ExecutionObservation)."""

    tick: int
    total_ticks: int
    path_time_s: float  # 기구학: 표본의 경로 시간. 물리: min(tick · timestep, duration_s)
    sim_time_s: float
    positions: np.ndarray  # (6,) rad, 적용한(기구학) 또는 실제(물리) 관절각
    velocities: np.ndarray  # (6,) rad/s
    check: StateCheckResult | None = None  # 기구학만
    # 아래는 물리 기반 실행만
    ref_positions: np.ndarray | None = None  # (6,) rad
    joint_error: np.ndarray | None = None  # (6,) rad, positions − ref_positions
    ref_tcp: Pose | None = None  # World
    tcp_position_error_m: float | None = None
    tcp_rotation_error_rad: float | None = None

    def __post_init__(self) -> None:
        for name in ("path_time_s", "sim_time_s"):
            _set(self, name, _to_float(getattr(self, name), name))
        for name in ("positions", "velocities"):
            _set(self, name, _ro_array(getattr(self, name), (JOINT_COUNT,), name))
        for name in ("ref_positions", "joint_error"):
            _set(self, name, _opt_ro_array(getattr(self, name), (JOINT_COUNT,), name))


@dataclass(frozen=True)
class ForbiddenContact:
    sim_time_s: float
    step: int
    contact: Contact

    def __post_init__(self) -> None:
        _set(self, "sim_time_s", _to_float(self.sim_time_s, "sim_time_s"))


@_frozen
class TrackingSummary(_ArrayEq):
    """매 step 추종 오차 요약. 판정에 쓰지 않는다(data-model §PhysicsExecutionResult)."""

    max_abs_joint_error: np.ndarray  # (6,) rad
    rms_joint_error: np.ndarray  # (6,) rad
    max_tcp_position_error_m: float
    max_tcp_rotation_error_rad: float

    def __post_init__(self) -> None:
        _set(self, "max_abs_joint_error", _ro_array(self.max_abs_joint_error, (JOINT_COUNT,), "max_abs_joint_error"))
        _set(self, "rms_joint_error", _ro_array(self.rms_joint_error, (JOINT_COUNT,), "rms_joint_error"))
        _set(self, "max_tcp_position_error_m", _to_float(self.max_tcp_position_error_m, "max_tcp_position_error_m"))
        _set(self, "max_tcp_rotation_error_rad", _to_float(self.max_tcp_rotation_error_rad, "max_tcp_rotation_error_rad"))


@_frozen
class PhysicsExecutionResult(_ArrayEq):
    """물리 기반 실행 결과(data-model §PhysicsExecutionResult).

    ``acceptance``: PASS ⇔ COMPLETED ∧ 금지 접촉 0개 ∧ max|final_error| ≤ 허용차(spec FR-019). purpose가 normal이 아니면
    NOT_EVALUATED. 판정 계산은 실행 쪽의 몫이고, 여기서는 사유 목록과 상태가 서로 맞는지만 확인한다.
    """

    path_id: str
    model_id: ModelId
    scene_id: SceneId
    timetable: Timetable
    status: ExecutionStatus
    policy: StateCheckPolicy
    samples: tuple[PhysicsSample, ...]
    steps_completed: int
    sim_time_end_s: float
    settle_s: float
    final_error: np.ndarray  # (6,) rad, 마지막 실제 관절 상태 − 마지막 waypoint
    final_reach_tolerance_rad: float
    acceptance: Acceptance
    acceptance_reasons: tuple[AcceptanceReason, ...] = ()
    forbidden_contacts: tuple[ForbiddenContact, ...] = ()  # 처음 하나에서 중단하므로 0개 또는 1개
    tracking_summary: TrackingSummary | None = None  # step을 하나도 진행하지 않았으면 None
    stop_reason: StopReason | None = None
    stop_message: str | None = None
    error_code: ErrorCode | None = None  # stop_reason = ERROR일 때
    mode: ReplayMode = ReplayMode.PHYSICS

    def __post_init__(self) -> None:
        _set(self, "mode", _to_enum(ReplayMode, self.mode, "mode"))
        if self.mode is not ReplayMode.PHYSICS:
            raise CoreError(ErrorCode.INVALID_INPUT, "mode must be PHYSICS", field="mode")
        _set(self, "status", _to_enum(ExecutionStatus, self.status, "status"))
        if self.stop_reason is not None:
            _set(self, "stop_reason", _to_enum(StopReason, self.stop_reason, "stop_reason"))
        _check_stop(self.status, self.stop_reason)
        _set(self, "samples", tuple(self.samples))
        _set(self, "sim_time_end_s", _to_float(self.sim_time_end_s, "sim_time_end_s"))
        _set(self, "settle_s", _to_float(self.settle_s, "settle_s"))
        _set(self, "final_error", _ro_array(self.final_error, (JOINT_COUNT,), "final_error"))
        _set(self, "final_reach_tolerance_rad", _to_float(self.final_reach_tolerance_rad, "final_reach_tolerance_rad"))
        _set(self, "acceptance", _to_enum(Acceptance, self.acceptance, "acceptance"))
        reasons = tuple(_to_enum(AcceptanceReason, r, "acceptance_reasons") for r in self.acceptance_reasons)
        _set(self, "acceptance_reasons", reasons)
        _set(self, "forbidden_contacts", tuple(self.forbidden_contacts))
        if len(self.forbidden_contacts) > 1:
            raise CoreError(ErrorCode.INVALID_INPUT, "at most one forbidden contact is recorded", field="forbidden_contacts")
        if (self.acceptance is Acceptance.FAIL) != bool(reasons):
            raise CoreError(
                ErrorCode.INVALID_INPUT, "acceptance_reasons must be non-empty exactly when acceptance is FAIL", "acceptance_reasons"
            )
        if self.acceptance is Acceptance.PASS and (self.status is not ExecutionStatus.COMPLETED or self.forbidden_contacts):
            raise CoreError(ErrorCode.INVALID_INPUT, "PASS requires COMPLETED and no forbidden contact", field="acceptance")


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
        # 경로 실행(specs/002-benchmark-path-execution/data-model.md). TCP Pose는 Pose 항목(World)을 따른다.
        ("PathApproval", "min_distance_m"): ("none", "m"),
        ("JointPath", "waypoints"): ("joint", "rad"),
        ("JointPath", "times"): ("none", "s"),
        ("TimetableRule", "max_joint_speed_rad_s"): ("joint", "rad/s"),
        ("TimetableRule", "min_segment_s"): ("none", "s"),
        ("Timetable", "times"): ("none", "s"),
        ("Timetable", "duration_s"): ("none", "s"),
        ("PhysicsSettings", "settle_s"): ("none", "s"),
        ("PhysicsSettings", "final_reach_tolerance_rad"): ("joint", "rad"),
        ("KinematicSample", "s"): ("none", "1"),
        ("KinematicSample", "path_time_s"): ("none", "s"),
        ("KinematicSample", "joint_positions"): ("joint", "rad"),
        ("KinematicFirstInvalid", "s"): ("none", "1"),
        ("KinematicFirstInvalid", "path_time_s"): ("none", "s"),
        ("PhysicsSample", "sim_time_s"): ("none", "s"),
        ("PhysicsSample", "ref_positions"): ("joint", "rad"),
        ("PhysicsSample", "positions"): ("joint", "rad"),
        ("PhysicsSample", "velocities"): ("joint", "rad/s"),
        ("PhysicsSample", "joint_error"): ("joint", "rad"),
        ("PhysicsSample", "tcp_position_error_m"): ("world", "m"),
        ("PhysicsSample", "tcp_rotation_error_rad"): ("world", "rad"),
        ("ExecutionObservation", "path_time_s"): ("none", "s"),
        ("ExecutionObservation", "sim_time_s"): ("none", "s"),
        ("ExecutionObservation", "positions"): ("joint", "rad"),
        ("ExecutionObservation", "velocities"): ("joint", "rad/s"),
        ("ExecutionObservation", "ref_positions"): ("joint", "rad"),
        ("ExecutionObservation", "joint_error"): ("joint", "rad"),
        ("ExecutionObservation", "tcp_position_error_m"): ("world", "m"),
        ("ExecutionObservation", "tcp_rotation_error_rad"): ("world", "rad"),
        ("ForbiddenContact", "sim_time_s"): ("none", "s"),
        ("TrackingSummary", "max_abs_joint_error"): ("joint", "rad"),
        ("TrackingSummary", "rms_joint_error"): ("joint", "rad"),
        ("TrackingSummary", "max_tcp_position_error_m"): ("world", "m"),
        ("TrackingSummary", "max_tcp_rotation_error_rad"): ("world", "rad"),
        ("PhysicsExecutionResult", "sim_time_end_s"): ("none", "s"),
        ("PhysicsExecutionResult", "settle_s"): ("none", "s"),
        ("PhysicsExecutionResult", "final_error"): ("joint", "rad"),
        ("PhysicsExecutionResult", "final_reach_tolerance_rad"): ("joint", "rad"),
    }
)
