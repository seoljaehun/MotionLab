"""T032: 검토 목록 등록·사용자 결정·승격·재검증 대조 (005 contracts/casegen-cli.md, data-model §사용자 결정별 처리·§승격·
§CaseApproval·§다시 검증할 때의 대조, spec FR-017, FR-020, SC-010).

해석 기준 후보 ``open-space/pan-left``(``tests/fixtures/benchmark-gen/README.md`` §후보)를 모듈마다 한 번 ``direct`` → ``validate``로
임시 자산 위치에 만든 뒤, 시험마다 그 자산 위치를 복사해 쓴다. 공식 ``benchmark/``는 건드리지 않는다.
"""

from __future__ import annotations

import shutil
from types import SimpleNamespace

import pytest
import yaml

from motionlab_casegen.__main__ import main
from motionlab_casegen.records import write_yaml
from motionlab_casegen.revalidate import compare_validation
from motionlab_casegen.review import cmd_record_approval, with_approval
from motionlab_core import load_path
from motionlab_core.benchmark_catalog import file_sha256, load_benchmark_catalog
from motionlab_core.config import REPO_ROOT
from tests._casegen_fixture import copy_workspace

TYPE, CASE = "open-space", "pan-left"
KEY = f"case/{TYPE}/{CASE}"
DECIDED = "2026-12-21T10:30"


def _yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _run(capsys, *args):
    code = main([str(a) for a in args])
    out = dict(line.split(": ", 1) for line in capsys.readouterr().out.splitlines() if ": " in line)
    return code, out


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """검증까지 마친 임시 작업 공간(후보·자산·실행 기록)."""
    root = copy_workspace(tmp_path_factory.mktemp("review-flow"))
    assets = root / "assets"
    assets.mkdir()
    (assets / "catalog.yaml").write_text(
        f"format: motionlab-benchmark-catalog/1\ntypes: {REPO_ROOT / 'benchmark' / 'types.yaml'}\ncases: []\n",
        encoding="utf-8")
    cand = root / "candidates" / TYPE / CASE / "candidate.yaml"
    assert main(["direct", str(cand)]) == 0
    assert main(["validate", str(cand), "--assets-root", str(assets), "--runs-dir", str(root / "runs")]) == 0
    return root


@pytest.fixture
def ws(built, tmp_path):
    """시험마다 새로 복사한 자산 위치. 검증 기록의 후보 파일 경로는 모듈 작업 공간을 그대로 가리킨다."""
    assets = tmp_path / "assets"
    shutil.copytree(built / "assets", assets)
    return SimpleNamespace(root=built, assets=assets, catalog=assets / "catalog.yaml", review=assets / "review.yaml",
                           case=assets / "cases" / TYPE / CASE, runs=tmp_path / "runs")


def _promote(capsys, ws):
    code, out = _run(capsys, "promote-review", ws.case)
    assert code == 0, out
    return out


def _listed(path):
    if not path.exists():
        return []
    return [(e["type_id"], e["case_id"], e["approval_status"]) for e in _yaml(path)["cases"] or []]


def _snapshot(ws):
    files = [ws.catalog, ws.review, *sorted(ws.case.iterdir())]
    return {f: f.read_bytes() for f in files if f.exists()}


# ---------------------------------------------------------------------------
# promote-review
# ---------------------------------------------------------------------------


def test_promote_lists_a_pending_candidate_that_loads_cleanly(capsys, ws):
    out = _promote(capsys, ws)
    assert out["promote_review"] == "LISTED" and out["physics"] == "PASS"
    assert _listed(ws.review) == [(TYPE, CASE, "pending")]
    assert _listed(ws.catalog) == []
    catalog = load_benchmark_catalog(ws.catalog, ws.review)
    assert not catalog.errors
    entry = catalog.entry(TYPE, CASE)
    assert entry.source == "review" and entry.approval_status == "pending"
    cand = _yaml(ws.root / "candidates" / TYPE / CASE / "candidate.yaml")
    assert entry.display_name == cand["display_name"] and entry.motion_intent == cand["motion_intent"]
    assert list(entry.case_input().start_q) == cand["start_q"]
    assert not (ws.case / "approval.yaml").exists()


@pytest.mark.parametrize("change, reason", [
    (lambda v: v["physics"].update(acceptance="PENDING"), "physics result must be settled"),
    (lambda v: v["physics"].update(acceptance="NOT_EVALUATED"), "physics result must be settled"),
    (lambda v: v["auto_result"].update(result="FAIL", failed_checks=["clearance"]), "auto_result is FAIL"),
    (lambda v: v["identity"].update(reference_sha256="sha256:" + "0" * 64), "reference path file changed"),
    (lambda v: v["identity"].update(candidate_sha256="sha256:" + "0" * 64), "candidate file changed"),
])
def test_promote_refuses_unsettled_or_failed_or_stale_cases(capsys, ws, change, reason):
    record = _yaml(ws.case / "validation.yaml")
    change(record)
    write_yaml(ws.case / "validation.yaml", record)
    before = _snapshot(ws)
    code, out = _run(capsys, "promote-review", ws.case)
    assert code == 1 and out["promote_review"] == "REJECTED"
    assert reason in out["reason"]
    assert _snapshot(ws) == before  # 검토 목록을 만들지도 바꾸지도 않는다


def test_promote_refuses_a_case_already_listed(capsys, ws):
    _promote(capsys, ws)
    before = _snapshot(ws)
    code, out = _run(capsys, "promote-review", ws.case)
    assert code == 1 and "already listed in review.yaml" in out["reason"]
    assert _snapshot(ws) == before


def test_validate_refuses_to_overwrite_a_listed_case(capsys, ws):
    _promote(capsys, ws)
    cand = ws.root / "candidates" / TYPE / CASE / "candidate.yaml"
    code, out = _run(capsys, "validate", cand, "--assets-root", ws.assets, "--runs-dir", ws.runs)
    assert code == 2 and "listed in review.yaml" in out["error"]


# ---------------------------------------------------------------------------
# record-approval: 승인과 승격
# ---------------------------------------------------------------------------


def test_approval_promotes_to_the_catalog_with_only_the_allowed_changes(capsys, ws):
    _promote(capsys, ws)
    ref_before = _yaml(ws.case / "reference.yaml")
    kept = {name: (ws.case / name).read_bytes() for name in ("direct.yaml", "validation.yaml")}
    scene = ws.assets / "scenes" / f"{TYPE}-{CASE}.yaml"
    scene_bytes = scene.read_bytes()
    quote = "pan-left 사례는 그대로 승인합니다."
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", quote,
                     "--decided-on", DECIDED)
    assert code == 0, out
    assert out["record_approval"] == "RECORDED"

    # 목록: 검토 → 공식
    assert _listed(ws.review) == []
    assert _listed(ws.catalog) == [(TYPE, CASE, "approved")]
    catalog = load_benchmark_catalog(ws.catalog, ws.review)
    assert not catalog.errors
    entry = catalog.entry(TYPE, CASE)
    assert entry.source == "catalog" and entry.approval_status == "approved"

    # 결정 원문·일시
    approval = _yaml(ws.case / "approval.yaml")
    assert approval["decision"] == "approved" and approval["quote"] == quote
    assert approval["decided_on"] == DECIDED and approval["recorded_on"]
    assert approval["validation_sha256"] == file_sha256(ws.case / "validation.yaml")

    # 바뀌는 것은 provenance.approval뿐, 나머지 경로 값과 자산 바이트는 그대로
    ref_after = _yaml(ws.case / "reference.yaml")
    for key in ("path_id", "scene", "scene_id", "purpose", "waypoints", "times"):
        assert ref_after[key] == ref_before[key], key
    assert {k: v for k, v in ref_after["provenance"].items() if k != "approval"} == ref_before["provenance"]
    assert ref_after["provenance"]["approval"]["approved_on"] == DECIDED[:10]
    assert all((ws.case / name).read_bytes() == data for name, data in kept.items())
    assert scene.read_bytes() == scene_bytes
    loaded = load_path(ws.case / "reference.yaml")
    assert loaded.provenance.approval is not None and not loaded.provenance.awaiting_approval


def test_promotion_is_refused_and_undone_when_path_values_change(capsys, ws):
    _promote(capsys, ws)
    before = _snapshot(ws)

    def tampered(reference, approval):
        out = with_approval(reference, approval)
        out["waypoints"] = [list(row) for row in out["waypoints"]]
        out["waypoints"][-1][5] += 1e-6
        return out

    code = cmd_record_approval(ws.case, "approved", "승인", DECIDED, reference_change=tampered)
    out = capsys.readouterr().out
    assert code == 1 and "record_approval: REJECTED" in out
    assert "reference.yaml waypoints changed during promotion" in out
    assert _snapshot(ws) == before  # 참조 경로·목록·결정 기록 모두 되돌림
    assert not (ws.case / "approval.yaml").exists()


def test_physics_rules_for_approval_decisions(capsys, ws):
    _promote(capsys, ws)
    before = _snapshot(ws)
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved_kinematic_only", "--quote", "예외",
                     "--decided-on", DECIDED, "--exception", "물리 미달")
    assert code == 1 and "approved_kinematic_only is for a physics FAIL case" in out["reason"]
    assert _snapshot(ws) == before


def test_decision_needs_a_review_candidate_and_a_valid_time(capsys, ws):
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", "승인",
                     "--decided-on", DECIDED)
    assert code == 2 and "not in" in out["error"]
    _promote(capsys, ws)
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", "승인",
                     "--decided-on", "어제")
    assert code == 2 and "--decided-on" in out["error"]


# ---------------------------------------------------------------------------
# record-approval: 수정·교체·제외
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("decision", ["revise", "replace", "exclude"])
def test_non_approval_decisions_leave_the_lists_and_keep_the_record(capsys, ws, decision):
    _promote(capsys, ws)
    kept = {name: (ws.case / name).read_bytes() for name in ("direct.yaml", "reference.yaml", "validation.yaml")}
    quote = f"{decision} 결정 원문"
    code, out = _run(capsys, "record-approval", ws.case, "--decision", decision, "--quote", quote,
                     "--decided-on", DECIDED)
    assert code == 0, out
    assert _listed(ws.review) == [] and _listed(ws.catalog) == []
    approval = _yaml(ws.case / "approval.yaml")
    assert approval["decision"] == decision and approval["quote"] == quote and approval["decided_on"] == DECIDED
    assert all((ws.case / name).read_bytes() == data for name, data in kept.items())
    assert not load_benchmark_catalog(ws.catalog, ws.review).errors


def test_revised_case_can_be_validated_listed_and_approved_again(capsys, ws):
    _promote(capsys, ws)
    assert _run(capsys, "record-approval", ws.case, "--decision", "revise", "--quote", "다시 만들어 주세요",
                "--decided-on", DECIDED)[0] == 0
    cand = ws.root / "candidates" / TYPE / CASE / "candidate.yaml"
    code, out = _run(capsys, "validate", cand, "--assets-root", ws.assets, "--runs-dir", ws.runs)
    assert code == 0, out
    _promote(capsys, ws)
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", "이제 승인",
                     "--decided-on", "2026-12-21T11:00")
    assert code == 0, out
    assert _listed(ws.catalog) == [(TYPE, CASE, "approved")]
    history = sorted(ws.case.glob("approval-*-revise.yaml"))
    assert len(history) == 1 and _yaml(history[0])["quote"] == "다시 만들어 주세요"
    assert _yaml(ws.case / "approval.yaml")["quote"] == "이제 승인"
    # 승인된 사례는 다시 덮어쓰지 않는다
    code, out = _run(capsys, "validate", cand, "--assets-root", ws.assets, "--runs-dir", ws.runs)
    assert code == 2 and "approval record (approved)" in out["error"]


@pytest.mark.parametrize("decision", ["revise", "replace", "exclude"])
def test_an_approved_case_leaves_the_catalog_by_a_later_decision(capsys, ws, decision):
    """data-model §상태 전이: 승인 뒤 사용자가 수정·교체·제외를 정하면 공식 목록에서 빠지고 승인 기록은 보존된다."""
    _approve(capsys, ws)
    assets = {name: (ws.case / name).read_bytes() for name in ("direct.yaml", "reference.yaml", "validation.yaml")}
    first = (ws.case / "approval.yaml").read_bytes()
    code, out = _run(capsys, "record-approval", ws.case, "--decision", decision, "--quote", "다시 봐 주세요",
                     "--decided-on", "2026-12-21T12:00")
    assert code == 0, out
    assert _listed(ws.catalog) == [] and _listed(ws.review) == []
    assert _yaml(ws.case / "approval.yaml")["decision"] == decision
    history = list(ws.case.glob("approval-*-approved.yaml"))
    assert len(history) == 1 and history[0].read_bytes() == first
    assert all((ws.case / name).read_bytes() == data for name, data in assets.items())
    assert not load_benchmark_catalog(ws.catalog, ws.review).errors


def test_an_approved_case_cannot_be_approved_again_without_a_review(capsys, ws):
    _approve(capsys, ws)
    before = _snapshot(ws)
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", "승인",
                     "--decided-on", DECIDED)
    assert code == 2 and "not in" in out["error"]
    assert _snapshot(ws) == before


# ---------------------------------------------------------------------------
# 승인 뒤 자산 변경
# ---------------------------------------------------------------------------


def _approve(capsys, ws):
    _promote(capsys, ws)
    code, out = _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", "승인",
                     "--decided-on", DECIDED)
    assert code == 0, out


def _error_of(ws):
    entry = load_benchmark_catalog(ws.catalog).entry(TYPE, CASE)
    assert entry.error is not None
    return entry.error


@pytest.mark.parametrize("name", ["validation.yaml", "reference.yaml", "direct.yaml", "approval.yaml"])
def test_changing_an_approved_asset_breaks_the_catalog(capsys, ws, name):
    _approve(capsys, ws)
    file = ws.case / name
    file.write_bytes(file.read_bytes() + b"# changed\n")
    assert _error_of(ws).code.value == "MODEL_SCENE_MISMATCH"


def test_revalidated_record_with_a_new_hash_needs_a_new_approval(capsys, ws):
    """검증 기록을 바꾸고 카탈로그 해시만 맞춰도 승인 당시 해시와 달라 오류다(data-model §CaseApproval)."""
    _approve(capsys, ws)
    file = ws.case / "validation.yaml"
    file.write_bytes(file.read_bytes() + b"# revalidated\n")
    data = _yaml(ws.catalog)
    data["cases"][0]["validation"]["sha256"] = file_sha256(file)
    write_yaml(ws.catalog, data)
    error = _error_of(ws)
    assert error.code.value == "MODEL_SCENE_MISMATCH" and "approve again" in error.message


# ---------------------------------------------------------------------------
# revalidate-catalog와 대조 규칙
# ---------------------------------------------------------------------------


def test_revalidate_catalog_matches_the_stored_record(capsys, ws):
    _approve(capsys, ws)
    code, out = _run(capsys, "revalidate-catalog", ws.catalog, "--runs-dir", ws.runs)
    assert code == 0, out
    assert out["revalidate_catalog"] == "MATCH" and out["cases"] == "1"
    report = _yaml(next(ws.runs.glob("revalidate-*/report.yaml")))
    assert report["result"] == "MATCH" and report["cases"][0]["case"] == KEY
    assert report["run"]["command"].startswith("python -m motionlab_casegen revalidate-catalog")


def test_revalidate_catalog_reports_a_broken_entry(capsys, ws):
    _approve(capsys, ws)
    (ws.case / "validation.yaml").write_bytes((ws.case / "validation.yaml").read_bytes() + b"# x\n")
    code, out = _run(capsys, "revalidate-catalog", ws.catalog, "--runs-dir", ws.runs)
    assert code == 1 and out["revalidate_catalog"] == "MISMATCH" and out["result"] == "ERROR"


def _stored(ws):
    return _yaml(ws.case / "validation.yaml")


def test_comparison_ignores_time_commit_command_resources_search_and_run_folders(ws):
    stored = _stored(ws)
    fresh = yaml.safe_load(yaml.safe_dump(stored))
    fresh["identity"].update(time_utc="2030-01-01T00:00:00Z", git_commit="0" * 40, git_dirty=True,
                             command="python -m motionlab_casegen revalidate-catalog x", candidate="/elsewhere")
    fresh["resources"] = {"wall_s": 999.0}
    fresh["search"] = {"used": False, "attempts": [{"note": "different"}]}
    fresh["kinematic"].update(run_id="other", run_dir="/other")
    fresh["physics"].update(run_id="other", run_dir="/other", tracking={"max_joint_error_rad": 1.0})
    assert compare_validation(stored, fresh) == ("MATCH", [])


@pytest.mark.parametrize("change, where", [
    (lambda v: v["path"].update(joint_path_length_rad=v["path"]["joint_path_length_rad"] + 1e-12),
     "path.joint_path_length_rad"),
    (lambda v: v["clearance"].update(min_distance_m=v["clearance"]["min_distance_m"] * (1 + 1e-15)),
     "clearance.min_distance_m"),
    (lambda v: v["direct"].update(verdict="BLOCKED"), "direct.verdict"),
    (lambda v: v["auto_result"].update(result="FAIL"), "auto_result.result"),
    (lambda v: v["physics"].update(acceptance="FAIL"), "physics.acceptance"),
    (lambda v: v["physics"].update(final_error_max_rad=v["physics"]["final_error_max_rad"] + 1e-9),
     "physics.final_error_max_rad"),
    (lambda v: v["kinematic"].update(sample_count=v["kinematic"]["sample_count"] + 1), "kinematic.sample_count"),
    (lambda v: v["identity"].update(reference_sha256="sha256:" + "1" * 64), "identity.reference_sha256"),
    (lambda v: v["timing"].update(total_s=v["timing"]["total_s"] + 0.1), "timing.total_s"),
])
def test_comparison_reports_any_verdict_or_number_difference(ws, change, where):
    stored = _stored(ws)
    fresh = yaml.safe_load(yaml.safe_dump(stored))
    change(fresh)
    result, diffs = compare_validation(stored, fresh)
    assert result == "MISMATCH"
    assert any(d.startswith(where) for d in diffs), diffs


def test_comparison_reports_a_different_environment_without_comparing(ws):
    stored = _stored(ws)
    fresh = yaml.safe_load(yaml.safe_dump(stored))
    fresh["identity"]["versions"]["mujoco"] = "0.0.0"
    fresh["path"]["waypoint_count"] = 99
    result, diffs = compare_validation(stored, fresh)
    assert result == "ENV_MISMATCH" and len(diffs) == 1 and diffs[0].startswith("identity.versions")


# ---------------------------------------------------------------------------
# type-report
# ---------------------------------------------------------------------------


def test_type_report_shows_the_review_state_and_measurements(capsys, ws):
    _promote(capsys, ws)
    code, out = _run(capsys, "type-report", TYPE, "--assets-root", ws.assets)
    assert code == 0, out
    report = (ws.assets / "validation" / f"{TYPE}-review.md").read_text(encoding="utf-8")
    assert f"`{KEY}`" in report and "[승인 대기]" in report
    assert "| `pan-left` | 검토 |" in report and "VALID / VALID" in report
    assert "직접 연결 채택" in report
    reason = yaml.safe_load((ws.case / "validation.yaml").read_text(encoding="utf-8"))["endpoints"]["expected_reason"]
    assert reason and f"- `pan-left`: VALID — {reason}" in report  # 기대 판정의 근거(spec FR-006)
    assert "승인된 사례 0개" in report and "사용자 결정 대기" in report

    assert _run(capsys, "record-approval", ws.case, "--decision", "approved", "--quote", "보고 확인 후 승인",
                "--decided-on", DECIDED)[0] == 0
    assert _run(capsys, "type-report", TYPE, "--assets-root", ws.assets)[0] == 0
    report = (ws.assets / "validation" / f"{TYPE}-review.md").read_text(encoding="utf-8")
    assert "| `pan-left` | 공식 |" in report and "보고 확인 후 승인" in report and "승인된 사례 1개" in report


def test_passage_record_reaches_the_report_and_is_revalidated(capsys, tmp_path):
    """T047: 후보의 통로 정의가 검증 기록·보고서에 남고, 재검증이 저장된 정의로 같은 값을 다시 잰다."""
    root = copy_workspace(tmp_path)
    assets = root / "assets"
    assets.mkdir()
    catalog = assets / "catalog.yaml"
    catalog.write_text(f"format: motionlab-benchmark-catalog/1\ntypes: {REPO_ROOT / 'benchmark' / 'types.yaml'}\ncases: []\n",
                       encoding="utf-8")
    scene = root / "scenes" / "open-space-pan-left.yaml"
    data = _yaml(scene)
    # 로봇 뒤쪽 두 벽: 중심 간격 0.60 m, 반변 0.05 m이므로 폭 0.50 m
    data["obstacles"] = [{"name": name, "shape": "box", "position": [x, -0.7, 0.3], "orientation": [1.0, 0.0, 0.0, 0.0],
                          "size": [0.05, 0.1, 0.3]} for name, x in (("left", -0.3), ("right", 0.3))]
    write_yaml(scene, data)
    cand = root / "candidates" / TYPE / CASE / "candidate.yaml"
    write_yaml(cand, {**_yaml(cand), "passage": {"width": ["left", "right"]},
                      "appearance": {"left": "brown", "right": "brown"}})
    assert _run(capsys, "direct", cand)[0] == 0
    code, out = _run(capsys, "validate", cand, "--assets-root", assets, "--runs-dir", root / "runs")
    assert code == 0, out
    case = assets / "cases" / TYPE / CASE
    record = _yaml(case / "validation.yaml")["clearance"]["passage"]
    assert record["width_m"] == pytest.approx(0.50, abs=1e-6) and record["height_m"] is None
    assert record["definition"] == {"width": ["left", "right"]}

    assert _run(capsys, "promote-review", case)[0] == 0
    assert _run(capsys, "record-approval", case, "--decision", "approved", "--quote", "승인", "--decided-on", DECIDED)[0] == 0
    code, out = _run(capsys, "revalidate-catalog", catalog, "--runs-dir", root / "runs")
    assert code == 0 and out["revalidate_catalog"] == "MATCH", out
    assert _run(capsys, "type-report", TYPE, "--assets-root", assets)[0] == 0
    report = (assets / "validation" / f"{TYPE}-review.md").read_text(encoding="utf-8")
    assert "## 통로 치수와 링크 여유" in report and f"| `{CASE}` | 0.500 | — | — | left " in report
