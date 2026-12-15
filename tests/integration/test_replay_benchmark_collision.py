"""T027: Benchmark 기대 충돌 경로의 기구학적 재생 (spec SC-005).

기대값은 원본 기대 결과 ``collision.pairs[].category``다(변환 때 ``cases.yaml``의 ``original_expectation``에 그대로 옮김).
``revalidation.csv``의 Core 판정은 기대값으로 쓰지 않는다(헌법 III).
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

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
from motionlab_core.config import load_tolerances

BENCH = Path(__file__).resolve().parents[2] / "benchmark" / "e01_v6"
# 원본 범주 코드 → Core PairCategory 값 (research R3)
SOURCE_CATEGORY = {"OBS": "obstacle", "SELF": "self", "FLOOR": "floor", "BASE": "base"}
_TOL = load_tolerances()
# 원본 경로는 시간 정보가 없다. 시간표는 판정에 영향이 없으므로 승인 규칙 값(research R13)을 쓴다
RULE = TimetableRule(max_joint_speed_rad_s=_TOL.replay_max_joint_speed_rad_s, min_segment_s=_TOL.replay_min_segment_s)


def _collision_paths():
    paths = [load_path(f) for f in sorted((BENCH / "paths").glob("*.yaml"))]
    return [p for p in paths if p.purpose is PathPurpose.EXPECTED_COLLISION]


COLLISION_PATHS = _collision_paths()


@pytest.fixture(scope="module")
def expectations():
    cases = yaml.safe_load((BENCH / "cases.yaml").read_text(encoding="utf-8"))["cases"]
    return {c["case_id"]: c["original_expectation"] for c in cases}


def test_expected_collision_paths_exist():
    assert COLLISION_PATHS, "benchmark/e01_v6/paths/에 purpose: expected_collision 경로가 없다"


@pytest.mark.parametrize("path", COLLISION_PATHS, ids=lambda p: p.path_id)
def test_expected_collision_path_replays_invalid_with_source_category(path, expectations):
    expectation = expectations[path.provenance.source_case]
    expected = {SOURCE_CATEGORY[p["category"]] for p in expectation["collision"]["pairs"]}
    with Simulation(load_scene(path.scene_path)) as sim:
        execution = sim.new_execution(path, ReplayMode.KINEMATIC, timetable_rule=RULE)
        assert execution.advance(10**9) is ExecutionStatus.COMPLETED
        result = execution.result()
    assert result.verdict is Verdict.INVALID
    categories = {v.category.value for v in result.first_invalid.violations}
    assert categories & expected, f"first invalid categories {categories} vs source {expected}"
