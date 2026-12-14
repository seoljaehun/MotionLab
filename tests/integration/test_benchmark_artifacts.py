"""T017: 커밋한 Benchmark 변환·재검증 기록의 형식과 완전성 (spec SC-002, contracts/benchmark-trace.md).

``revalidation.csv``의 판정 값은 기대값으로 쓰지 않는다(헌법 III). 형식·완전성과 원본 기대 결과·식별자만 본다.
원본 저장소 없이 돈다.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import pytest
import yaml

from motionlab_benchmark.revalidate import COMPARISONS, CSV_COLUMNS, USES
from motionlab_core import load_scene

BENCH = Path(__file__).resolve().parents[2] / "benchmark" / "e01_v6"
DEV_COUNT = 20  # spec FR-007: DEV 20 + 기능 16
FUNCTIONAL_COUNT = 16


@pytest.fixture(scope="module")
def cases_doc():
    return yaml.safe_load((BENCH / "cases.yaml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rows():
    with (BENCH / "revalidation.csv").open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == list(CSV_COLUMNS)
        return list(reader)


def test_cases_yaml_has_36_cases(cases_doc):
    cases = cases_doc["cases"]
    kinds = [c["kind"] for c in cases]
    assert kinds.count("performance") == DEV_COUNT
    assert kinds.count("functional") == FUNCTIONAL_COUNT
    assert len({c["case_id"] for c in cases}) == DEV_COUNT + FUNCTIONAL_COUNT
    assert all(c["case_id"].startswith("DEV-") for c in cases if c["kind"] == "performance")


def test_cases_yaml_records_source_dataset(cases_doc):
    source = cases_doc["source"]
    assert source["dataset_id"] == "E1-fixture-v6.0"
    assert source["manifest_sha256"] == "94b5543317f76210e8542416c3ed39659ed6adf3239f5db6d9e9d9ca01be9b6b"
    assert source["manifest_schema"] == "E1-fixture-manifest-revised-core/1"
    assert source["projection_rule"] == "e01-public/1"
    assert cases_doc["source_integrity"]["unchanged"] is True


def test_every_case_has_source_identity(cases_doc):
    for case in cases_doc["cases"]:
        assert case["source"]["path"], case["case_id"]
        assert re.fullmatch(r"[0-9a-f]{64}", case["source"]["sha256"]), case["case_id"]


def test_every_scene_file_loads(cases_doc):
    scene_files = sorted((BENCH / "scenes").glob("*.yaml"))
    assert scene_files
    for path in scene_files:
        load_scene(path)  # 1단계 형식 위반이면 CoreError
    referenced = {c["scene_file"] for c in cases_doc["cases"] if c["scene_file"]}
    assert referenced == {f"scenes/{p.name}" for p in scene_files}


def test_converted_cases_have_scene_and_excluded_have_reason(cases_doc):
    for case in cases_doc["cases"]:
        if case["excluded"] is None:
            assert case["scene_file"], case["case_id"]
        else:
            assert case["excluded"]["reason_code"] and case["excluded"]["reason"], case["case_id"]


def test_revalidation_csv_has_one_row_per_case(cases_doc, rows):
    assert [r["case_id"] for r in rows] == [c["case_id"] for c in cases_doc["cases"]]


def test_revalidation_rows_are_complete(rows):
    run_ids = {r["run_id"] for r in rows}
    assert len(run_ids) == 1 and run_ids != {""}
    for r in rows:
        cid = r["case_id"]
        assert r["comparison"] in COMPARISONS, cid
        if r["comparison"] != "MATCH":
            assert r["reason_code"] and r["reason"], cid
        uses = [u for u in r["uses"].split(";") if u]
        assert set(uses) <= set(USES), cid
        if r["comparison"] != "MATCH":
            assert uses == [], cid
        # 원본 식별자·버전·SHA, Core 모델·정책·형식 식별자(spec SC-002)
        assert r["source_dataset"] == "E1-fixture-v6.0", cid
        assert re.fullmatch(r"[0-9a-f]{64}", r["source_sha256"]), cid
        assert r["collision_policy_version"] == "collision-policy/1", cid
        assert re.fullmatch(r"[0-9a-f]{64}", r["collision_policy_sha256"]), cid
        assert r["scene_schema"], cid
        if r["comparison"] != "EXCLUDED":
            assert r["core_model_id"] and r["core_scene_id"], cid


def test_report_lists_every_non_match_case(rows):
    report = (BENCH / "revalidation-report.md").read_text(encoding="utf-8")
    for r in rows:
        if r["comparison"] != "MATCH":
            assert r["case_id"] in report
    assert "변화 없음" in report  # 원본 SHA-256 전후 비교(spec SC-003)


def test_expected_collision_paths_cover_matching_edge_hit_cases(cases_doc, rows):
    """T024: 재검증 MATCH인 EDGE-HIT 사례마다 기대 충돌 경로가 있고, 그 밖의 사례에는 없다(spec FR-005)."""
    from motionlab_core import PathPurpose, ProvenanceKind, EvidenceBasis, load_path, validate_path
    from motionlab_core.scene import compose_scene

    by_id = {c["case_id"]: c for c in cases_doc["cases"]}
    by_row = {r["case_id"]: r for r in rows}
    expected = {
        cid for cid, r in by_row.items() if by_id[cid]["original_type"].startswith("EDGE-HIT") and r["comparison"] == "MATCH"
    }
    paths = []
    for file in sorted((BENCH / "paths").glob("*.yaml")):
        path = load_path(file)
        if path.purpose is PathPurpose.EXPECTED_COLLISION:
            paths.append(path)
    found = set()
    for path in paths:
        case_id = path.provenance.source_case
        found.add(case_id)
        case = by_id[case_id]
        assert path.provenance.kind is ProvenanceKind.BENCHMARK_DIRECT
        assert path.provenance.basis is EvidenceBasis.BENCHMARK_EXPECTATION
        assert path.provenance.trace_ref == f"benchmark/e01_v6/revalidation.csv#{case_id}"
        assert path.waypoints.tolist() == [case["q_start"], case["q_goal"]]  # 원본 값 그대로
        assert path.scene_path == (BENCH / case["scene_file"]).resolve()
        assert str(path.scene_id) == by_row[case_id]["core_scene_id"]
        validate_path(path, compose_scene(load_scene(path.scene_path)).scene)
    assert found == expected
    assert len(paths) == len(expected)
