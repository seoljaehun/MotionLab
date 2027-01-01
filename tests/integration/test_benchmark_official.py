"""T056: 공식 Benchmark 카탈로그의 구성과 기록 정합 (specs/005-benchmark-case-generation SC-001–SC-004, FR-018).

승인된 자산이 바뀌거나 빠지지 않았는지 보는 회귀 자료 대조다. 저장된 검증 기록은 Core 정확성의 기대값이 아니다(헌법 III).
기록을 다시 계산해 대조하는 일은 ``motionlab_casegen revalidate-catalog``가 한다.
"""

from __future__ import annotations

from collections import Counter

import pytest
import yaml

from motionlab_core.benchmark_catalog import file_sha256, load_benchmark_catalog
from motionlab_core.service.config import load_service_config
from tests._asset_integrity import REPO_ROOT

BENCH = REPO_ROOT / "benchmark"
CATALOG = load_benchmark_catalog(BENCH / "catalog.yaml")
RAW = yaml.safe_load((BENCH / "catalog.yaml").read_text(encoding="utf-8"))["cases"]
TYPES = {t.type_id: t for t in CATALOG.types}
TYPE_ORDER = ["open-space", "single-obstacle", "barrier", "cluttered-space", "tabletop", "shelf", "narrow-passage",
              "container", "self-collision", "ground"]
# 대표 사례의 직접 연결이 유형 의도대로 막혀야 하는 유형과 위반 범주(spec SC-004, research R14-2)
DETOUR_CATEGORY = {"single-obstacle": "obstacle", "barrier": "obstacle", "cluttered-space": "obstacle",
                   "shelf": "obstacle", "narrow-passage": "obstacle", "container": "obstacle",
                   "self-collision": "self", "ground": "floor"}


def _yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _ids(entries):
    return [f"{e.type_id}/{e.case_id}" for e in entries]


def test_ten_types_have_two_or_three_cases_and_one_representative():
    assert [t.type_id for t in sorted(CATALOG.types, key=lambda t: t.order)] == TYPE_ORDER
    counts = Counter(e.type_id for e in CATALOG.entries)
    assert set(counts) == set(TYPE_ORDER)
    assert all(2 <= n <= 3 for n in counts.values()), counts
    assert 20 <= len(CATALOG.entries) <= 30
    representatives = Counter(e.type_id for e in CATALOG.entries if e.representative)
    assert representatives == {type_id: 1 for type_id in TYPE_ORDER}


def test_every_case_is_usable_and_decided():
    assert not CATALOG.errors, [(e.key, str(e.error)) for e in CATALOG.errors]
    assert {e.approval_status for e in CATALOG.entries} <= {"approved", "approved_kinematic_only"}
    assert _yaml(BENCH / "review.yaml")["cases"] == []


def test_default_service_offers_the_official_catalog_only():
    config = load_service_config()
    assert config.benchmark.catalog.resolve() == (BENCH / "catalog.yaml").resolve()
    assert config.benchmark.show_review is False


@pytest.mark.parametrize("raw", RAW, ids=lambda raw: f"{raw['type_id']}/{raw['case_id']}")
def test_references_exist_and_match_their_hashes(raw):
    for name in ("scene", "direct", "reference", "validation", "approval"):
        file = BENCH / raw[name]["ref"]
        assert file.is_file(), file
        assert file_sha256(file).removeprefix("sha256:") == raw[name]["sha256"].removeprefix("sha256:"), file


@pytest.mark.parametrize("entry", CATALOG.entries, ids=_ids(CATALOG.entries))
def test_recorded_validation_and_approval_agree_with_the_status(entry, tolerances):
    reference = entry.case_reference()
    validation, approval = _yaml(reference.validation_ref), _yaml(reference.approval_ref)
    assert validation["direct"]["verdict"] == validation["direct"]["expected"] == entry.expected_direct
    for check in ("core", "dense", "reload"):
        assert validation["checks"][check]["passed"] is True, check
    assert validation["clearance"]["min_distance_m"] >= tolerances.replay_min_clearance_m
    assert validation["kinematic"]["result"] == "PASS" and validation["kinematic"]["verdict"] == "VALID"
    # 물리 기준을 넘지 못한 사례는 사용자 예외 승인이 있어야 한다(SC-003)
    assert approval["decision"] == entry.approval_status
    assert approval["quote"].strip() and approval["decided_on"]
    if entry.approval_status == "approved":
        assert validation["physics"]["acceptance"] == "PASS"


@pytest.mark.parametrize("type_id", DETOUR_CATEGORY)
def test_representative_detour_is_blocked_as_the_type_intends(type_id):
    category = DETOUR_CATEGORY[type_id]
    assert (TYPES[type_id].expected_direct, TYPES[type_id].intended_violation) == ("BLOCKED", category)
    (entry,) = [e for e in CATALOG.cases_of(type_id) if e.representative]
    direct = _yaml(entry.case_reference().validation_ref)["direct"]
    assert direct["verdict"] == entry.expected_direct == "BLOCKED"
    assert direct["categories"] == [category]
    assert direct["first_invalid"]["category"] == category
