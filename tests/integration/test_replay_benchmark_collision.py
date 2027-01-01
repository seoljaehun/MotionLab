"""T027: Benchmark 기대 충돌 경로의 기구학적 재생 (002 spec SC-005).

입력은 공식 카탈로그에서 직접 연결이 막힌 사례의 직접 경로다(005 T057). 기대 범주는 유형 정의 ``benchmark/types.yaml``의
``intended_violation``(제작 전에 정한 의도)이다. ``validation.yaml``의 Core 판정은 기대값으로 쓰지 않는다(헌법 III).
공식 유형에 없는 베이스 충돌은 독립 fixture ``kin_base_hit.yaml``로 본다(``tests/fixtures/paths/README.md``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from motionlab_core import (
    ExecutionStatus,
    PathPurpose,
    ReplayMode,
    Simulation,
    TimetableRule,
    Verdict,
    load_path,
    load_scene,
)
from motionlab_core.benchmark_catalog import load_benchmark_catalog
from motionlab_core.config import load_tolerances

REPO_ROOT = Path(__file__).resolve().parents[2]
CATALOG = load_benchmark_catalog(REPO_ROOT / "benchmark" / "catalog.yaml")
INTENDED = {t.type_id: t.intended_violation for t in CATALOG.types}
BASE_HIT = REPO_ROOT / "tests" / "fixtures" / "paths" / "kin_base_hit.yaml"
_TOL = load_tolerances()
# 직접 경로는 시간 정보가 없다. 시간표는 판정에 영향이 없으므로 승인 규칙 값(research R13)을 쓴다
RULE = TimetableRule(max_joint_speed_rad_s=_TOL.replay_max_joint_speed_rad_s, min_segment_s=_TOL.replay_min_segment_s)


def _collision_paths():
    """(경로, 기대 범주) 목록."""
    found = [(load_path(entry.case_reference().direct_file), INTENDED[entry.type_id])
             for entry in CATALOG.entries if entry.expected_direct == "BLOCKED"]
    return [*found, (load_path(BASE_HIT), "base")]


COLLISION_PATHS = _collision_paths()


def test_expected_collision_paths_cover_every_category():
    assert {path.purpose for path, _ in COLLISION_PATHS} == {PathPurpose.EXPECTED_COLLISION}
    assert {category for _, category in COLLISION_PATHS} == {"obstacle", "self", "floor", "base"}


@pytest.mark.parametrize(("path", "expected"), COLLISION_PATHS, ids=[p.path_id for p, _ in COLLISION_PATHS])
def test_expected_collision_path_replays_invalid_with_intended_category(path, expected):
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
        assert execution.advance(10**9) is ExecutionStatus.COMPLETED
        result = execution.result()
    assert result.verdict is Verdict.INVALID
    categories = {v.category.value for v in result.first_invalid.violations}
    assert expected in categories, f"first invalid categories {categories} vs intended {expected}"
