"""T062: 프레임·단위 등록표 (spec FR-017, data-model.md §계산 결과).

- T008이 나열한 공개 타입의 숫자 필드(`np.ndarray`, `float`, 그 Optional)마다 `FIELD_FRAMES_UNITS` 항목이 정확히
  하나 있고, 등록표에 없는 타입·필드를 가리키는 항목이 없다.
- `Pose`·`Jacobian`·`ExternalForce`·`Contact`·`DynamicsTerms` 항목은 data-model.md의 문서 정본 값과 같다.
"""

from __future__ import annotations

import dataclasses
import types
import typing

import numpy as np
import pytest

from motionlab_core import contracts
from motionlab_core.contracts import FIELD_FRAMES_UNITS

# T008 / data-model §관절 상태와 입력, §계산 결과, §검증 결과의 프레임·단위 대상 타입
REGISTERED_TYPES = (
    "JointState",
    "ActuatorTargets",
    "ExternalForce",
    "Pose",
    "Jacobian",
    "DynamicsTerms",
    "InverseDynamicsResult",
    "ForwardDynamicsResult",
    "Contact",
    "PairDistance",
    # specs/002-benchmark-path-execution T007/T008: 재생 타입
    "PathApproval",
    "JointPath",
    "TimetableRule",
    "Timetable",
    "PhysicsSettings",
    "KinematicSample",
    "KinematicFirstInvalid",
    "PhysicsSample",
    "ForbiddenContact",
    "TrackingSummary",
    "PhysicsExecutionResult",
    "ExecutionObservation",  # specs/003-windows-integration
)
_NUMERIC = (np.ndarray, float)

# 출처: specs/001-core-foundation/data-model.md
# - §관절 상태와 입력 ExternalForce: `wrench` 6 실수 [Fx, Fy, Fz, Tx, Ty, Tz] [N, N·m], World 프레임
# - §계산 결과 Pose: `position`(3) m, `quaternion`(4, w,x,y,z) 단위 Quaternion, frame "world"
# - §계산 결과 Jacobian: 위 3행 선속도 [m/rad], 아래 3행 각속도 [1], World 기준
# - §계산 결과 DynamicsTerms: `mass_matrix` kg·m², `bias_force`·`gravity_force` N·m (관절 공간)
# - §계산 결과 Contact: World, N, m. `normal`은 단위 벡터, `distance`는 부호 있는 거리(프레임 없음)
# 표기는 등록표 규칙(프레임 없는 값은 joint/none, 구간별 단위는 "단위 (구간)")을 따른다.
DOCUMENTED = {
    ("ExternalForce", "wrench"): ("world", "N (0:3), N·m (3:6)"),
    ("Pose", "position"): ("world", "m"),
    ("Pose", "quaternion"): ("world", "1"),
    ("Jacobian", "matrix"): ("world", "m/rad (rows 0:3), 1 (rows 3:6)"),
    ("DynamicsTerms", "mass_matrix"): ("joint", "kg·m²"),
    ("DynamicsTerms", "bias_force"): ("joint", "N·m"),
    ("DynamicsTerms", "gravity_force"): ("joint", "N·m"),
    ("Contact", "position"): ("world", "m"),
    ("Contact", "normal"): ("world", "1"),
    ("Contact", "force_world"): ("world", "N"),
    ("Contact", "distance"): ("none", "m"),
}


def _is_numeric(hint: object) -> bool:
    if isinstance(hint, types.UnionType) or typing.get_origin(hint) is typing.Union:
        args = [a for a in typing.get_args(hint) if a is not type(None)]
        return bool(args) and all(_is_numeric(a) for a in args)
    return isinstance(hint, type) and issubclass(hint, _NUMERIC)


def _numeric_fields() -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for name in REGISTERED_TYPES:
        cls = getattr(contracts, name)
        hints = typing.get_type_hints(cls)
        out |= {(name, f.name) for f in dataclasses.fields(cls) if _is_numeric(hints[f.name])}
    return out


def test_numeric_field_detection_sanity():
    fields = _numeric_fields()
    assert ("JointState", "sim_time") in fields  # float | None
    assert ("Contact", "geom1") not in fields  # str
    assert ("JointState", "model_id") not in fields  # 식별자


def test_every_numeric_field_has_one_entry():
    keys = list(FIELD_FRAMES_UNITS)
    assert len(keys) == len(set(keys))
    missing = _numeric_fields() - set(keys)
    assert not missing, f"numeric fields without frame/unit entry: {sorted(missing)}"


def test_no_entry_points_to_missing_field():
    stale = set(FIELD_FRAMES_UNITS) - _numeric_fields()
    assert not stale, f"entries for unknown or non-numeric fields: {sorted(stale)}"


def test_entries_are_frame_unit_strings():
    for key, value in FIELD_FRAMES_UNITS.items():
        assert isinstance(value, tuple) and len(value) == 2, key
        frame, unit = value
        assert frame in {"world", "joint", "none"}, key
        assert isinstance(unit, str) and unit, key


@pytest.mark.parametrize("key", list(DOCUMENTED), ids=lambda k: f"{k[0]}.{k[1]}")
def test_documented_entries_match_data_model(key):
    assert FIELD_FRAMES_UNITS[key] == DOCUMENTED[key]


def test_documented_types_fully_covered():
    """문서 비교 대상 5개 타입의 숫자 필드가 DOCUMENTED에 빠짐없이 있다."""
    targets = {"Pose", "Jacobian", "ExternalForce", "Contact", "DynamicsTerms"}
    expected = {k for k in _numeric_fields() if k[0] in targets}
    assert set(DOCUMENTED) == expected


def test_registry_is_read_only():
    with pytest.raises(TypeError):
        FIELD_FRAMES_UNITS[("Pose", "position")] = ("world", "mm")  # type: ignore[index]
