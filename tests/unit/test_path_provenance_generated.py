"""T005: 경로 출처 ``kind: benchmark_generated`` 확장 (specs/005-benchmark-case-generation research R10).

형식 정본은 specs/005-benchmark-case-generation/contracts/catalog-format.md §참조 경로다.

- 새 kind는 ``source_case: <type_id>/<case_id>``와 ``trace_ref``를 함께 가진다. ``trace_ref``의 사례 ID는
  ``#<type_id>/<case_id>`` 또는 경로 안 ``.../<type_id>/<case_id>/...`` 두 폴더로 적고, ``source_case``와 달라야 하면 ``INVALID_PATH``다.
- 기존 kind와 기존 fixture의 판정은 바뀌지 않는다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from motionlab_core import CoreError, ErrorCode
from motionlab_core.contracts import EvidenceBasis, PathApproval, PathProvenance, ProvenanceKind
from motionlab_core.paths import load_path

TRACE = "benchmark/cases/single-obstacle/box-side/validation.yaml"


def _prov(**fields) -> PathProvenance:
    base = dict(kind="benchmark_generated", author="MotionLab", created_on="2026-12-22", basis="analytic",
                source_case="single-obstacle/box-side", trace_ref=TRACE)
    base.update(fields)
    return PathProvenance(**base)


def _error(**fields) -> CoreError:
    with pytest.raises(CoreError) as info:
        _prov(**fields)
    return info.value


def test_kind_value():
    assert ProvenanceKind("benchmark_generated") is ProvenanceKind.BENCHMARK_GENERATED


@pytest.mark.parametrize(
    "trace_ref",
    [
        TRACE,
        "cases/single-obstacle/box-side/validation.yaml",
        "benchmark/validation.yaml#single-obstacle/box-side",
    ],
)
def test_generated_trace_ref_matches(trace_ref):
    prov = _prov(trace_ref=trace_ref)
    assert prov.kind is ProvenanceKind.BENCHMARK_GENERATED
    assert prov.source_case == "single-obstacle/box-side"


def test_generated_awaiting_approval_is_allowed():
    """검토 목록의 참조 경로는 승인 전(basis user_approval, approval 없음)이다."""
    prov = _prov(basis="user_approval")
    assert prov.awaiting_approval and prov.basis is EvidenceBasis.USER_APPROVAL


def test_generated_with_approval():
    approval = PathApproval(approved_by="user", approved_on="2026-12-22", scope="공식 Benchmark",
                            revalidation_ref="validation.yaml", min_distance_m=0.05)
    assert not _prov(basis="user_approval", approval=approval).awaiting_approval


@pytest.mark.parametrize(
    "trace_ref",
    [
        "benchmark/cases/single-obstacle/other-case/validation.yaml",  # 다른 사례
        "benchmark/cases/barrier/box-side/validation.yaml",  # 다른 유형
        "benchmark/cases/box-side/single-obstacle/validation.yaml",  # 순서 바뀜
        "benchmark/cases/single-obstacle-box-side/validation.yaml",  # 폴더 경계 아님
        "benchmark/validation.yaml#single-obstacle/other",  # 다른 # 사례
        "benchmark/cases/single-obstacle/box-side/validation.yaml#barrier/x",  # # 사례가 우선
        "validation.yaml",  # 사례 ID 없음
    ],
)
def test_generated_trace_ref_mismatch(trace_ref):
    err = _error(trace_ref=trace_ref)
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.trace_ref"


def test_generated_requires_source_case_and_trace_ref():
    err = _error(source_case=None, trace_ref=None)
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.source_case"
    err = _error(trace_ref=None)
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.trace_ref"


@pytest.mark.parametrize("source_case", ["box-side", "single-obstacle/", "/box-side", "a/b/c", "Single/Box", "a b/c"])
def test_generated_source_case_format(source_case):
    err = _error(source_case=source_case, trace_ref=f"x.yaml#{source_case}")
    assert err.code is ErrorCode.INVALID_PATH and err.field == "provenance.source_case"


# ---------------------------------------------------------------------------
# 기존 kind 불변
# ---------------------------------------------------------------------------


def test_existing_kind_hash_rule_unchanged():
    prov = PathProvenance(kind="benchmark_direct", author="t", created_on="2026-12-14", basis="benchmark_expectation",
                          source_case="CASE-A", trace_ref="file.csv#CASE-A")
    assert prov.source_case == "CASE-A"
    with pytest.raises(CoreError) as info:
        # 기존 kind는 경로 안 사례 ID를 받지 않는다(# 형식만)
        PathProvenance(kind="hand_authored", author="t", created_on="2026-12-14", basis="analytic",
                       source_case="CASE-A", trace_ref="cases/CASE-A/x.yaml")
    assert info.value.field == "provenance.trace_ref"


def test_existing_kind_slash_source_case_still_hash_only():
    """기존 kind의 source_case는 형식 제한이 없고 # 일치만 본다."""
    prov = PathProvenance(kind="benchmark_direct", author="t", created_on="2026-12-14", basis="benchmark_expectation",
                          source_case="a/b", trace_ref="f#a/b")
    assert prov.trace_ref == "f#a/b"


def test_test_fixture_without_source_case_unchanged():
    prov = PathProvenance(kind="test_fixture", author="t", created_on="2026-12-14", basis="analytic")
    assert prov.source_case is None and prov.trace_ref is None


def test_existing_fixtures_load(fixtures_dir: Path):
    folder = fixtures_dir / "paths"
    for name in ("valid_no_times", "valid_with_times", "kin_pan_free_3wp", "physics_short_pan"):
        load_path(folder / f"{name}.yaml")
    for name in ("invalid_trace_ref_missing", "invalid_trace_ref_case_mismatch"):
        with pytest.raises(CoreError) as info:
            load_path(folder / f"{name}.yaml")
        assert info.value.code is ErrorCode.INVALID_PATH and info.value.field == "provenance.trace_ref"


# ---------------------------------------------------------------------------
# 파일에서 읽기
# ---------------------------------------------------------------------------

_FILE = """\
path_id: single-obstacle_box-side_direct
scene: {scene}
scene_id: default@sha256:39cde05b94d9
purpose: expected_collision
waypoints:
  - [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
  - [-1.2708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
provenance:
  kind: benchmark_generated
  source_case: {source_case}
  trace_ref: benchmark/cases/single-obstacle/box-side/validation.yaml
  author: MotionLab
  created_on: 2026-12-22
  basis: analytic
"""


def test_load_generated_path(tmp_path: Path, default_scene_path: Path):
    file = tmp_path / "direct.yaml"
    file.write_text(_FILE.format(scene=default_scene_path, source_case="single-obstacle/box-side"), encoding="utf-8")
    path = load_path(file)
    assert path.provenance.kind is ProvenanceKind.BENCHMARK_GENERATED
    assert path.path_id == "single-obstacle_box-side_direct"


def test_load_generated_path_mismatch(tmp_path: Path, default_scene_path: Path):
    file = tmp_path / "direct.yaml"
    file.write_text(_FILE.format(scene=default_scene_path, source_case="single-obstacle/other"), encoding="utf-8")
    with pytest.raises(CoreError) as info:
        load_path(file)
    assert info.value.code is ErrorCode.INVALID_PATH and info.value.field == "provenance.trace_ref"
