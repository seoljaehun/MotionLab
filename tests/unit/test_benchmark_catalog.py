"""T008: 공식 Benchmark 카탈로그 읽기·검증 (specs/005-benchmark-case-generation research R11, contracts/catalog-format.md).

시험 자산은 ``tests/fixtures/benchmark-gen/catalogs/``(README.md). 오류 카탈로그는 첫 항목 하나만 잘못됐고 둘째 항목은 정상이다.
기대 code·필드는 data-model §오류의 분류에서 정한 것이다(spec FR-021–FR-024).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

from motionlab_core import CoreError, ErrorCode
from motionlab_core.benchmark_catalog import (
    BenchmarkCaseInput,
    BenchmarkCaseReference,
    load_benchmark_catalog,
    load_benchmark_types,
)
from motionlab_core.contracts import JointPath, Pose, SceneDefinition

HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
OFFICIAL = [
    "case/open-space/pan-left", "case/open-space/wrist-turn",
    "case/single-obstacle/arc-detour", "case/single-obstacle/arc-detour-high",
]


@pytest.fixture(scope="module")
def root(fixtures_dir: Path) -> Path:
    return fixtures_dir / "benchmark-gen" / "catalogs"


@pytest.fixture(scope="module")
def catalog(root: Path):
    return load_benchmark_catalog(root / "catalog.yaml", root / "review.yaml")


def _problems(catalog) -> list[tuple[str, str, str | None]]:
    return [(e.key, e.error.code.value, e.error.field) for e in catalog.entries if e.error is not None]


# ---------------------------------------------------------------------------
# 유형
# ---------------------------------------------------------------------------


def test_types_file(repo_root: Path):
    types, palette = load_benchmark_types(repo_root / "benchmark" / "types.yaml")
    assert [t.type_id for t in types] == [
        "open-space", "single-obstacle", "barrier", "cluttered-space", "tabletop", "shelf", "narrow-passage",
        "container", "self-collision", "ground",
    ]  # data-model §BenchmarkType
    assert [t.order for t in types] == list(range(1, 11))
    by_id = {t.type_id: t for t in types}
    assert by_id["open-space"].expected_direct == "VALID" and by_id["open-space"].intended_violation is None
    assert by_id["tabletop"].expected_direct is None and by_id["tabletop"].intended_violation == "obstacle"
    assert by_id["self-collision"].intended_violation == "self"
    assert by_id["ground"].intended_violation == "floor"
    assert all(by_id[t].expected_direct == "BLOCKED" for t in (
        "single-obstacle", "barrier", "cluttered-space", "shelf", "narrow-passage", "container", "self-collision",
        "ground"))
    assert set(palette) == {"brown", "beige", "warm-gray", "slate-blue"}


@pytest.mark.parametrize(
    ("text", "field"),
    [
        ("format: x\ntypes: []\npalette: {}\n", "format"),
        ("format: motionlab-benchmark-types/1\ntypes:\n  - {order: 2, type_id: a, title: A, expected_direct: VALID, "
         "intended_violation: null}\npalette: {}\n", "types"),
        ("format: motionlab-benchmark-types/1\ntypes: []\npalette: {red: [1.0, 0.0, 0.0, 0.5]}\n", "palette.red"),
        ("format: motionlab-benchmark-types/1\ntypes:\n  - {order: 1, type_id: a, title: A, expected_direct: MAYBE, "
         "intended_violation: null}\npalette: {}\n", "types[0].expected_direct"),
    ],
)
def test_types_errors(tmp_path: Path, text: str, field: str):
    file = tmp_path / "types.yaml"
    file.write_text(text, encoding="utf-8")
    with pytest.raises(CoreError) as info:
        load_benchmark_types(file)
    assert info.value.code is ErrorCode.INVALID_CONFIG and info.value.field == field


# ---------------------------------------------------------------------------
# 정상과 경계
# ---------------------------------------------------------------------------


def test_valid_catalog_and_review(catalog):
    assert _problems(catalog) == []
    assert [e.key for e in catalog.entries] == [*OFFICIAL, "case/single-obstacle/arc-review"]
    assert [e.source for e in catalog.entries] == ["catalog"] * 4 + ["review"]
    assert [e.case_id for e in catalog.cases_of("single-obstacle")] == ["arc-detour", "arc-detour-high", "arc-review"]
    assert [e.case_id for e in catalog.cases_of("open-space")] == ["pan-left", "wrist-turn"]
    assert catalog.cases_of("barrier") == ()
    review = catalog.entry("single-obstacle", "arc-review")
    assert review.approval_status == "pending" and not review.physics_limited
    official = catalog.entry("open-space", "pan-left")
    assert official.approval_status == "approved" and official.expected_direct == "VALID" and official.representative
    assert official.path_ids == ("open-space_pan-left_ref", "open-space_pan-left_direct")
    blocked = catalog.entry("single-obstacle", "arc-detour")
    assert blocked.expected_direct == "BLOCKED"
    assert dict(blocked.appearance) == {"box": (0.30, 0.38, 0.52, 1.0)}  # slate-blue (data-model §팔레트)


def test_official_only(root: Path):
    catalog = load_benchmark_catalog(root / "catalog.yaml")
    assert _problems(catalog) == [] and [e.key for e in catalog.entries] == OFFICIAL
    assert not catalog.review_included


def test_review_only(root: Path):
    catalog = load_benchmark_catalog(root / "review-only.yaml", root / "review.yaml")
    assert _problems(catalog) == [] and [e.key for e in catalog.entries] == ["case/single-obstacle/arc-review"]


# ---------------------------------------------------------------------------
# 공통 입력과 참조 자료 분리 (spec FR-023)
# ---------------------------------------------------------------------------


def test_case_input_has_only_common_fields(catalog):
    item = catalog.case_input("open-space", "pan-left")
    assert isinstance(item, BenchmarkCaseInput)
    assert {f for f in vars(item)} == {"scene", "start_q", "goal_tcp_pose", "constraints"}
    assert isinstance(item.scene, SceneDefinition) and isinstance(item.goal_tcp_pose, Pose)
    assert item.start_q.tolist() == HOME
    assert dict(item.constraints) == {}
    for name in ("reference_goal_q", "reference_path", "direct_path", "validation_ref", "approval_status", "path"):
        assert not hasattr(item, name), name


def test_case_reference(catalog):
    ref = catalog.case_reference("single-obstacle", "arc-detour")
    assert isinstance(ref, BenchmarkCaseReference)
    assert ref.reference_goal_q.tolist() == [-0.3708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
    assert isinstance(ref.reference_path, JointPath) and isinstance(ref.direct_path, JointPath)
    assert ref.reference_path.waypoints.shape == (4, 6) and ref.reference_path.times is not None
    assert ref.direct_path.purpose.value == "expected_collision"
    assert ref.validation_ref.name == "validation.yaml" and ref.approval_ref is not None
    assert catalog.case_reference("single-obstacle", "arc-review").approval_ref is None


def test_returned_objects_are_read_only_and_independent(catalog):
    a = catalog.case_input("open-space", "pan-left")
    b = catalog.case_input("open-space", "pan-left")
    assert a.start_q is not b.start_q and a.goal_tcp_pose.position is not b.goal_tcp_pose.position
    for array in (a.start_q, a.goal_tcp_pose.position, a.goal_tcp_pose.quaternion,
                  catalog.case_reference("open-space", "pan-left").reference_goal_q):
        assert not array.flags.writeable
        with pytest.raises(ValueError):
            array[0] = 1.0
    with pytest.raises(TypeError):
        a.constraints["x"] = 1  # type: ignore[index]
    with pytest.raises(AttributeError):
        a.start_q = np.zeros(6)  # type: ignore[misc]
    # 앞 호출의 결과를 바꾸려 해도 다음 호출은 같은 값이다
    np.testing.assert_array_equal(b.start_q, catalog.case_input("open-space", "pan-left").start_q)


def test_missing_case(catalog):
    with pytest.raises(CoreError) as info:
        catalog.case_input("open-space", "none")
    assert info.value.code is ErrorCode.INVALID_INPUT


# ---------------------------------------------------------------------------
# 항목 오류 (첫 항목만 오류, 둘째 항목은 정상)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "key", "code", "field"),
    [
        ("err-unknown-type", "case/warehouse/pan-left", "INVALID_CONFIG", "cases[0].type_id"),
        ("err-missing-ref", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].validation.ref"),
        ("err-sha", "case/open-space/pan-left", "MODEL_SCENE_MISMATCH", "cases[0].reference.sha256"),
        ("err-scene-id", "case/open-space/pan-left", "MODEL_SCENE_MISMATCH", "cases[0].scene.scene_id"),
        ("err-model", "case/open-space/pan-left", "MODEL_SCENE_MISMATCH", "cases[0].identity.model_id"),
        ("err-policy", "case/open-space/pan-left", "MODEL_SCENE_MISMATCH", "cases[0].identity.collision_policy_sha256"),
        ("err-tolerances", "case/open-space/pan-left", "MODEL_SCENE_MISMATCH", "cases[0].identity.tolerances_sha256"),
        ("err-pending", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].approval_status"),
        ("err-no-approval", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].approval"),
        ("err-unknown-key", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].speed"),
        ("err-ref-experiment", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].validation.ref"),
        ("err-ref-absolute", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].validation.ref"),
        ("err-ref-dotdot", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].validation.ref"),
        ("err-ref-repo", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].scene.ref"),
        ("err-appearance-palette", "case/single-obstacle/arc-detour", "INVALID_CONFIG", "cases[0].appearance.box"),
        ("err-appearance-obstacle", "case/single-obstacle/arc-detour", "INVALID_CONFIG", "cases[0].appearance.table"),
        ("err-constraints", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].constraints"),
        ("err-goal-pose", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].goal_tcp_pose"),
        ("err-start-q", "case/open-space/pan-left", "INVALID_CONFIG", "cases[0].start_q"),
    ],
)
def test_entry_errors(root: Path, name: str, key: str, code: str, field: str):
    catalog = load_benchmark_catalog(root / f"{name}.yaml")
    assert _problems(catalog) == [(key, code, field)]
    assert [e.key for e in catalog.entries] == [key, "case/open-space/wrist-turn"]
    bad = catalog.entries[0]
    assert bad.path_ids == () and bad.scene_id is None
    with pytest.raises(CoreError) as info:
        bad.case_input()
    assert info.value.code.value == code
    assert bad.display_name  # 오류 항목도 읽을 수 있는 표시 정보는 남는다
    catalog.entries[1].case_input()  # 정상 항목은 영향받지 않는다


def test_reason_messages(root: Path):
    assert "outside" in load_benchmark_catalog(root / "err-ref-experiment.yaml").entries[0].error.message
    assert "does not exist" in load_benchmark_catalog(root / "err-missing-ref.yaml").entries[0].error.message
    assert "relative" in load_benchmark_catalog(root / "err-ref-absolute.yaml").entries[0].error.message


def test_duplicate_case_in_one_list(root: Path):
    catalog = load_benchmark_catalog(root / "err-duplicate.yaml")
    assert _problems(catalog) == [("case/open-space/pan-left", "INVALID_CONFIG", "case_id")] * 2


def test_review_errors(root: Path):
    catalog = load_benchmark_catalog(root / "catalog.yaml", root / "review-err-approved.yaml")
    assert _problems(catalog) == [("case/single-obstacle/arc-review", "INVALID_CONFIG", "cases[0].approval_status")]
    catalog = load_benchmark_catalog(root / "catalog.yaml", root / "review-err-duplicate.yaml")
    assert _problems(catalog) == [("case/open-space/pan-left", "INVALID_CONFIG", "case_id")] * 2
    assert [e.source for e in catalog.entries if e.error] == ["catalog", "review"]


def test_symlink_outside_is_rejected(root: Path, tmp_path: Path):
    """``scenes/`` 안의 이름이어도 링크가 밖을 가리키면 거부한다(spec FR-024)."""
    copy = tmp_path / "catalogs"
    shutil.copytree(root, copy, symlinks=True)
    original = copy / "scenes" / "open-space-home.yaml"
    outside = tmp_path / "outside.yaml"
    shutil.move(original, outside)
    original.symlink_to(outside)
    text = (copy / "catalog.yaml").read_text(encoding="utf-8")
    types = (root / "../../../../benchmark/types.yaml").resolve()
    (copy / "catalog.yaml").write_text(text.replace("../../../../benchmark/types.yaml", str(types)), encoding="utf-8")
    catalog = load_benchmark_catalog(copy / "catalog.yaml")
    assert ("case/open-space/pan-left", "INVALID_CONFIG", "cases[0].scene.ref") in _problems(catalog)


# ---------------------------------------------------------------------------
# 파일 전체 오류
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "field"),
    [
        ("err-file-duplicate-key", "cases"),
        ("err-file-unknown-key", "owner"),
        ("err-file-format", "format"),
        ("err-file-types", None),
        ("missing", None),
    ],
)
def test_file_errors(root: Path, name: str, field: str | None):
    catalog = load_benchmark_catalog(root / f"{name}.yaml")
    assert [(e.key, e.index) for e in catalog.entries] == [(f"file/{name}.yaml", None)]
    error = catalog.entries[0].error
    assert error.code is ErrorCode.INVALID_CONFIG and error.field == field


def test_unreadable_review_keeps_catalog(root: Path):
    catalog = load_benchmark_catalog(root / "catalog.yaml", root / "missing-review.yaml")
    assert [e.key for e in catalog.entries] == [*OFFICIAL, "file/missing-review.yaml"]
    assert _problems(catalog) == [("file/missing-review.yaml", "INVALID_CONFIG", None)]
