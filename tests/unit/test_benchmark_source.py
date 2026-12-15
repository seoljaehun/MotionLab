"""T014: Benchmark 원본 판독 규칙 (research R1, contracts/benchmark-trace.md §source.yaml 판독 실패 표).

합성 원본(tests/fixtures/benchmark/source/)과 그 변형으로 시험한다. 실제 원본은 test_benchmark_source_real.py가 본다.
"""

from __future__ import annotations

import pytest

from motionlab_benchmark.convert import convert
from motionlab_benchmark.source import (
    FORBIDDEN_KEYS,
    PUBLIC_FUNCTIONAL_FIELDS,
    PUBLIC_PERFORMANCE_FIELDS,
    SourceError,
    load_source,
    read_cases,
)
from tests._benchmark_fixture import DEV_CLEAR, DEV_NEAR, EDGE, NEAR, SCREEN, SyntheticSource


@pytest.fixture
def src(tmp_path) -> SyntheticSource:
    return SyntheticSource(tmp_path)


def _read(src: SyntheticSource):
    return read_cases(load_source(src.source_yaml, repo_root=src.root))


def _by_id(result):
    return {c.case_id: c for c in result.cases}


# ---------------------------------------------------------------------------
# 정상 판독: 선택과 공개 필드 투영
# ---------------------------------------------------------------------------


def test_selects_dev_performance_and_all_functional_in_manifest_order(src):
    result = _read(src)
    assert [c.case_id for c in result.cases] == [DEV_CLEAR, DEV_NEAR, EDGE, NEAR]
    assert SCREEN not in _by_id(result)
    assert [c.kind for c in result.cases] == ["performance", "performance", "functional", "functional"]
    assert all(c.excluded is None for c in result.cases)


def test_rejects_non_dev_selection_before_reading_manifest(src, tmp_path, monkeypatch, capsys):
    from pathlib import Path

    from motionlab_benchmark.convert import main

    text = src.source_yaml.read_text(encoding="utf-8")
    src.source_yaml.write_text(text.replace("performance_split: DEV", "performance_split: SCREEN"), encoding="utf-8")
    original_open = Path.open
    opened = []

    def track_open(path, *args, **kwargs):
        opened.append(path)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", track_open)
    with pytest.raises(SourceError, match=r"selection\.performance_split.*DEV"):
        _read(src)

    out = tmp_path / "out"
    assert main(["--source", str(src.source_yaml), "--repo-root", str(src.root), "--output-dir", str(out)]) == 2
    assert "selection.performance_split" in capsys.readouterr().err
    assert opened == [src.source_yaml, src.source_yaml]
    assert not out.exists()


def test_original_type_is_evaluation_type_or_family(src):
    cases = _by_id(_read(src))
    assert cases[DEV_CLEAR].original_type == "FREE-SHORT"  # manifest의 evaluation_type
    assert cases[DEV_NEAR].original_type == "OBS-BOX"
    assert cases[EDGE].original_type == "EDGE-HIT-OBS"  # 기능 사례 family
    assert cases[NEAR].original_type == "NEAR-CONTACT"


def test_projection_keeps_only_public_fields(src):
    cases = _by_id(_read(src))
    for case_id in (DEV_CLEAR, DEV_NEAR):
        public = cases[case_id].public
        assert set(public) <= set(PUBLIC_PERFORMANCE_FIELDS) | {"evaluation_type"}
        assert "seed" not in public  # 원본에 있으나 공개 필드가 아님
        assert public["evaluation_type"] == cases[case_id].original_type
    for case_id in (EDGE, NEAR):
        public = cases[case_id].public
        assert set(public) <= set(PUBLIC_FUNCTIONAL_FIELDS)
        assert "witness" not in public


def test_public_field_lists_match_research_r1():
    assert set(PUBLIC_PERFORMANCE_FIELDS) == {
        "scene_id", "split_id", "construction_style", "scene", "scene_hash", "q_start", "q_goal", "start_hash",
        "goal_hash", "model_id", "model_hash", "collision_policy_id", "collision_policy_hash", "task",
    }  # fmt: skip
    assert set(PUBLIC_FUNCTIONAL_FIELDS) == {
        "case_id", "family", "scene", "q_start", "q_goal", "q_rad", "status", "bracket_rad", "bracket",
        "threshold_m", "distances_m", "statuses", "min_distance_m", "collision",
    }  # fmt: skip
    assert FORBIDDEN_KEYS == {
        "seed", "seeds", "p0", "p1", "witness", "anchors", "verification", "proof", "generation", "parent", "source",
    }  # fmt: skip


def test_source_identity_comes_from_manifest(src):
    case = _by_id(_read(src))[DEV_CLEAR]
    assert case.source_path == "src/performance/DEV-FIX-CLEAR-simple.json"  # 저장소 루트 기준
    assert len(case.source_sha256) == 64
    assert case.ids["scene_hash"] == f"sh-{DEV_CLEAR}"
    assert case.ids["start_hash"] == f"st-{DEV_CLEAR}"
    assert case.ids["goal_hash"] == f"gl-{DEV_CLEAR}"


def test_files_read_are_reported_with_hashes(src):
    result = _read(src)
    paths = set(result.file_hashes)
    assert "src/manifest.json" in paths
    assert "src/functional.json" in paths
    assert "src/performance/SCREEN-FIX-simple.json" not in paths  # 선택하지 않은 원본은 열지 않는다


# ---------------------------------------------------------------------------
# 전체 오류: manifest 없음·SHA 불일치·금지 키 (출력 파일을 쓰지 않음)
# ---------------------------------------------------------------------------


def _assert_whole_failure_writes_nothing(src: SyntheticSource, tmp_path) -> None:
    out = tmp_path / "out"
    with pytest.raises(SourceError):
        convert(src.source_yaml, out, repo_root=src.root)
    assert not out.exists()


def test_missing_manifest_is_whole_failure(src, tmp_path):
    src.manifest.unlink()
    with pytest.raises(SourceError, match="manifest"):
        _read(src)
    _assert_whole_failure_writes_nothing(src, tmp_path)


def test_manifest_sha_mismatch_is_whole_failure(src, tmp_path):
    src.set_manifest_sha("0" * 64)
    with pytest.raises(SourceError, match="SHA-256"):
        _read(src)
    _assert_whole_failure_writes_nothing(src, tmp_path)


def test_manifest_schema_mismatch_is_whole_failure(src):
    def change(m):
        m["schema"] = "other/1"

    src.edit_manifest(change)
    with pytest.raises(SourceError, match="schema"):
        _read(src)


def test_forbidden_key_in_projection_is_read_failure(src, tmp_path):
    src.edit_perf_scene(DEV_CLEAR, lambda scene: scene.update(witness=[1, 2]))
    with pytest.raises(SourceError, match="witness"):
        _read(src)
    _assert_whole_failure_writes_nothing(src, tmp_path)


def test_forbidden_key_is_case_insensitive_and_nested(src):
    src.edit_functional(EDGE, lambda case: case["collision"]["pairs"][0].update(Seed=1))
    with pytest.raises(SourceError, match="Seed"):
        _read(src)


# ---------------------------------------------------------------------------
# 사례 단위 제외: 개별 원본 없음·SHA 불일치 (나머지 계속, 제외 사례도 행이 남음)
# ---------------------------------------------------------------------------


def test_missing_individual_source_excludes_only_that_case(src):
    src.perf_file(DEV_NEAR).unlink()
    cases = _by_id(_read(src))
    assert set(cases) == {DEV_CLEAR, DEV_NEAR, EDGE, NEAR}
    assert cases[DEV_NEAR].excluded[0] == "SOURCE_MISSING"
    assert cases[DEV_NEAR].public is None
    assert all(cases[c].excluded is None for c in (DEV_CLEAR, EDGE, NEAR))


def test_individual_source_sha_mismatch_excludes_only_that_case(src):
    src.edit_json(src.perf_file(DEV_CLEAR), lambda raw: raw.update(q_goal=[0.0] * 6), fix_hash=False)
    cases = _by_id(_read(src))
    assert cases[DEV_CLEAR].excluded[0] == "SOURCE_HASH_MISMATCH"
    assert cases[DEV_CLEAR].public is None
    assert cases[DEV_NEAR].excluded is None


def test_functional_file_sha_mismatch_excludes_every_case_in_that_file(src):
    src.edit_json(src.functional_file, lambda cases: cases.reverse(), fix_hash=False)
    cases = _by_id(_read(src))
    assert cases[EDGE].excluded[0] == "SOURCE_HASH_MISMATCH"
    assert cases[NEAR].excluded[0] == "SOURCE_HASH_MISMATCH"
    assert cases[DEV_CLEAR].excluded is None


def test_case_absent_from_functional_file_is_source_missing(src):
    src.edit_json(src.functional_file, lambda cases: cases.pop(1))
    cases = _by_id(_read(src))
    assert cases[NEAR].excluded[0] == "SOURCE_MISSING"
    assert cases[EDGE].excluded is None


def test_excluded_case_still_written_to_cases_yaml(src, tmp_path):
    src.perf_file(DEV_NEAR).unlink()
    result = convert(src.source_yaml, tmp_path / "out", repo_root=src.root)
    rows = {c["case_id"]: c for c in result.cases_doc["cases"]}
    assert rows[DEV_NEAR]["excluded"]["reason_code"] == "SOURCE_MISSING"
    assert rows[DEV_NEAR]["scene_file"] is None


def test_source_files_are_not_modified(src):
    before = {p: p.read_bytes() for p in src.dir.rglob("*") if p.is_file()}
    result = _read(src)
    after = {p: p.read_bytes() for p in src.dir.rglob("*") if p.is_file()}
    assert before == after
    assert result.unchanged_after_read()
