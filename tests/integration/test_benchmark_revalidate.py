"""T016: 재검증 비교 규칙 (research R3 비교 표·상태 순서 표, data-model §RevalidationRecord 용도 표).

결과가 해석적으로 정해지는 합성 사례로 시험한다. 장면은 tests/fixtures/benchmark/scenes/(Home에서 forearm 캡슐 위 상자):
``box_clear`` 거리 50 mm(VALID), ``box_near`` 1 mm(Core margin 2 mm 안 → INVALID), ``box_contact`` −10 mm(겹침, 범주 obstacle).

- Home은 원본 ur5e.xml keyframe ``home``. 관절 한계는 원본 MJCF(elbow ±π, 나머지 ±2π).
- ``HOME_TAU``는 wrist_3를 2π 돌린 자세로 Home과 같은 형상이다. Home → ``HOME_TAU`` 구간은 표본이 여러 개 필요하므로
  ``max_samples = 1`` 정책을 주입하면 구간 판정이 ``INCOMPLETE``(표본 한도 초과)가 된다.
"""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import pytest

from motionlab_benchmark.revalidate import CSV_COLUMNS, revalidate_case
from motionlab_core.config import load_collision_policy

SCENES = Path(__file__).resolve().parents[1] / "fixtures" / "benchmark" / "scenes"
HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
HOME_TAU = HOME[:5] + [math.tau]
ELBOW_OUT = [-1.5708, -1.5708, 3.2, -1.5708, -1.5708, 0.0]  # elbow 3.2 rad > π


def _case(case_id, kind, original_type, scene, *, q_start=HOME, q_goal=HOME, q_extra=(), expectation=None, excluded=None):
    return {
        "case_id": case_id,
        "kind": kind,
        "original_type": original_type,
        "source": {"path": "x.json", "sha256": "0" * 64},
        "scene_file": None if scene is None else f"box_{scene}.yaml",
        "q_start": q_start,
        "q_goal": q_goal,
        "q_extra": [{"label": label, "q": q} for label, q in q_extra],
        "original_expectation": expectation if expectation is not None else {"endpoints": "valid"},
        "conversion_basis": {},
        "excluded": excluded,
    }


def _edge(category="OBS", scene="contact", **kw):
    expectation = {"status": "rejected_collision", "collision": {"pairs": [{"category": category}]}}
    return _case("EDGE-HIT-OBS-x", "functional", "EDGE-HIT-OBS", scene, expectation=expectation, **kw)


def _near(states, scene, q_extra):
    expectation = {"states": states, "threshold_m": 1e-05}
    return _case("NEAR-CONTACT-OBS-x", "functional", "NEAR-CONTACT", scene, q_start=None, q_goal=None,
                 q_extra=q_extra, expectation=expectation)  # fmt: skip


def _run(case, policy=None):
    return revalidate_case(case, base_dir=SCENES, policy=policy)


@pytest.fixture(scope="module")
def tiny_policy():
    return replace(load_collision_policy(), max_samples=1)


# ---------------------------------------------------------------------------
# 성능 사례
# ---------------------------------------------------------------------------


def test_performance_valid_endpoints_match_and_are_replay_candidates():
    row = _run(_case("DEV-X", "performance", "OBS-BOX", "clear"))
    assert row["start_verdict"] == "VALID"
    assert row["goal_verdict"] == "VALID"
    assert row["direct_verdict"] == "VALID"
    assert row["comparison"] == "MATCH"
    assert row["reason_code"] == ""
    assert row["uses"] == "normal_state;normal_replay_candidate"


def test_performance_endpoint_inside_core_margin_is_mismatch():
    row = _run(_case("DEV-X", "performance", "OBS-BOX", "near"))
    assert row["start_verdict"] == "INVALID"
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "ENDPOINT_INVALID_UNDER_CORE_MARGIN"
    assert row["reason"]
    assert "start" in row["difference"]
    assert row["uses"] == ""


def test_performance_direct_interval_incomplete_does_not_change_state(tiny_policy):
    row = _run(_case("DEV-X", "performance", "FREE-SHORT", "clear", q_goal=HOME_TAU), tiny_policy)
    assert row["direct_verdict"] == "INCOMPLETE"  # 기록만 하는 항목
    assert row["comparison"] == "MATCH"
    assert row["uses"] == "normal_state"  # 직접 구간이 VALID가 아니면 정상 재생 후보가 아님


def test_performance_endpoint_input_error_is_mismatch():
    row = _run(_case("DEV-X", "performance", "FREE-SHORT", "clear", q_goal=ELBOW_OUT))
    assert row["goal_error_code"] == "OUT_OF_RANGE"
    assert row["goal_verdict"] == ""
    assert row["direct_verdict"] == ""  # 끝점 입력 오류면 구간을 판정하지 않는다
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "ENDPOINT_INPUT_REJECTED"


# ---------------------------------------------------------------------------
# EDGE-HIT: 구간 INVALID + 형상쌍 범주 비교
# ---------------------------------------------------------------------------


def test_edge_hit_through_obstacle_matches_by_category():
    row = _run(_edge("OBS", q_goal=HOME_TAU))
    assert row["direct_verdict"] == "INVALID"
    assert row["direct_first_invalid_s"] == "0.0"
    assert row["direct_first_invalid_category"] == "obstacle"
    assert row["comparison"] == "MATCH"
    assert row["uses"] == "expected_collision"


def test_edge_hit_category_differs_is_mismatch():
    row = _run(_edge("SELF"))
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "CATEGORY_DIFFERS"
    assert row["uses"] == ""


def test_edge_hit_direct_valid_is_mismatch():
    row = _run(_edge("OBS", scene="clear"))
    assert row["direct_verdict"] == "VALID"
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "DIRECT_NOT_INVALID"


def test_edge_hit_incomplete_direct_is_incomplete(tiny_policy):
    row = _run(_edge("OBS", q_goal=HOME_TAU), tiny_policy)
    assert row["direct_verdict"] == "INCOMPLETE"
    assert row["comparison"] == "INCOMPLETE"
    assert row["reason_code"] == "CORE_CHECK_INCOMPLETE"
    assert "SAMPLE_LIMIT_EXCEEDED" in row["difference"]
    assert row["uses"] == ""


def test_incomplete_takes_precedence_over_mismatch(tiny_policy):
    row = _run(_edge("SELF", q_goal=HOME_TAU), tiny_policy)  # 범주도 다르지만 비교에 쓰는 판정이 미완료
    assert row["comparison"] == "INCOMPLETE"


# ---------------------------------------------------------------------------
# INVALID-START/GOAL
# ---------------------------------------------------------------------------


def test_bounds_case_rejected_with_out_of_range_matches():
    case = _case("INVALID-START-bounds", "functional", "INVALID-START", "clear", q_start=ELBOW_OUT,
                 expectation={"status": "invalid_endpoint"})  # fmt: skip
    row = _run(case)
    assert row["start_error_code"] == "OUT_OF_RANGE"
    assert row["comparison"] == "MATCH"
    assert row["uses"] == "error"


def test_bounds_case_accepted_is_mismatch():
    case = _case("INVALID-GOAL-bounds", "functional", "INVALID-GOAL", "clear",
                 expectation={"status": "invalid_endpoint"})  # fmt: skip
    row = _run(case)
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "EXPECTED_INPUT_ERROR_DIFFERS"


def test_collision_endpoint_invalid_matches():
    case = _case("INVALID-GOAL-collision", "functional", "INVALID-GOAL", "contact",
                 expectation={"status": "invalid_endpoint"})  # fmt: skip
    row = _run(case)
    assert row["goal_verdict"] == "INVALID"
    assert row["comparison"] == "MATCH"
    assert row["uses"] == "error"


def test_collision_endpoint_valid_is_mismatch():
    case = _case("INVALID-START-collision", "functional", "INVALID-START", "clear",
                 expectation={"status": "invalid_endpoint"})  # fmt: skip
    row = _run(case)
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "ENDPOINT_VALID_UNDER_CORE"


# ---------------------------------------------------------------------------
# NEAR-CONTACT: 문턱값 차이
# ---------------------------------------------------------------------------


def test_near_contact_threshold_difference_is_mismatch():
    # 원본 문턱값 1e-5 m로는 valid인 1 mm 거리 상태가 Core margin 2 mm로는 INVALID
    row = _run(_near({"q_rad": "valid"}, "near", [("q_rad", HOME)]))
    assert row["extra_verdicts"] == "q_rad=INVALID"
    assert row["comparison"] == "MISMATCH"
    assert row["reason_code"] == "POLICY_THRESHOLD_DIFFERS"


def test_near_contact_same_verdicts_match():
    row = _run(_near({"q_rad": "invalid", "bracket[0]": "valid"}, "contact", [("q_rad", HOME), ("bracket[0]", HOME)]))
    # bracket[0]은 contact 장면에서 INVALID라 원본 valid와 다르다 → 불일치
    assert row["comparison"] == "MISMATCH"
    row = _run(_near({"q_rad": "invalid"}, "contact", [("q_rad", HOME), ("bracket[0]", HOME)]))
    assert row["extra_verdicts"] == "q_rad=INVALID;bracket[0]=INVALID"
    assert row["comparison"] == "MATCH"  # 원본 기대가 있는 상태만 비교
    assert row["uses"] == "near"


# ---------------------------------------------------------------------------
# EXCLUDED와 공통 열
# ---------------------------------------------------------------------------


def test_excluded_case_is_not_revalidated():
    case = _case("DEV-X", "performance", "OBS-BOX", None, q_start=None, q_goal=None,
                 excluded={"reason_code": "SOURCE_MISSING", "reason": "file not found"})  # fmt: skip
    row = _run(case)
    assert row["comparison"] == "EXCLUDED"
    assert row["reason_code"] == "SOURCE_MISSING"
    assert row["reason"] == "file not found"
    assert row["start_verdict"] == row["direct_verdict"] == row["core_scene_id"] == ""
    assert row["uses"] == ""


def test_row_has_every_column_and_core_identifiers():
    row = _run(_case("DEV-X", "performance", "OBS-BOX", "clear"))
    assert set(row) == set(CSV_COLUMNS) - {"run_id"}
    assert row["core_model_id"]
    assert row["core_scene_id"].startswith("box-clear@sha256:")
    assert row["collision_policy_version"] == "collision-policy/1"
    assert len(row["collision_policy_sha256"]) == 64
    assert row["scene_schema"]
    assert row["source_sha256"] == "0" * 64


@pytest.mark.parametrize("comparison_case", ["near", "contact"])
def test_non_match_rows_have_reason(comparison_case):
    row = _run(_case("DEV-X", "performance", "OBS-BOX", comparison_case))
    assert row["comparison"] != "MATCH"
    assert row["reason_code"] and row["reason"] and row["difference"]


# ---------------------------------------------------------------------------
# 합성 원본 → 변환 → 재검증 → 기록 (CLI)
# ---------------------------------------------------------------------------


def test_cli_end_to_end_on_synthetic_source(tmp_path):
    import csv

    from motionlab_benchmark.convert import convert
    from motionlab_benchmark.revalidate import main
    from tests._benchmark_fixture import DEV_CLEAR, DEV_NEAR, EDGE, NEAR, SyntheticSource

    src = SyntheticSource(tmp_path)
    out = tmp_path / "bench"
    convert(src.source_yaml, out, repo_root=src.root)
    runs = tmp_path / "runs"
    assert main(["--cases", str(out / "cases.yaml"), "--output-dir", str(runs)]) == 0

    with (out / "revalidation.csv").open(newline="", encoding="utf-8") as f:
        rows = {r["case_id"]: r for r in csv.DictReader(f)}
    assert list(rows) == [DEV_CLEAR, DEV_NEAR, EDGE, NEAR]
    # 원본 기대 결과와 해석적 구성에서 정해지는 비교 상태(README 참고)
    assert rows[DEV_CLEAR]["comparison"] == "MATCH"
    assert rows[DEV_NEAR]["reason_code"] == "ENDPOINT_INVALID_UNDER_CORE_MARGIN"
    assert rows[EDGE]["comparison"] == "MATCH"
    assert rows[NEAR]["reason_code"] == "POLICY_THRESHOLD_DIFFERS"  # Home은 장애물 없는 장면에서 VALID, 원본 bracket[1]은 invalid
    assert {r["source_dataset"] for r in rows.values()} == {"E1-fixture-synthetic"}

    (run_dir,) = runs.iterdir()
    assert {p.name for p in run_dir.iterdir()} == {"summary.csv", "revalidation.csv", "revalidation-report.md"}
    with (run_dir / "summary.csv").open(newline="", encoding="utf-8") as f:
        (summary,) = list(csv.DictReader(f))
    assert summary["run_id"] == run_dir.name == rows[DEV_CLEAR]["run_id"]
    assert summary["case_count"] == "4"
    assert float(summary["wall_time_s"]) >= 0.0 and float(summary["rss_peak_mib"]) > 0.0
    report = (out / "revalidation-report.md").read_text(encoding="utf-8")
    assert "변환 실행 전후: 변화 없음" in report
    assert DEV_NEAR in report and NEAR in report


@pytest.mark.parametrize(("kind", "missing_field"), [
    ("performance", "q_start"),
    ("performance", "scene"),
    ("edge_hit", "collision.pairs[0].category"),
    ("near_contact", "q_rad"),
    ("near_contact", "statuses[1]"),
])
def test_missing_required_source_fields_exclude_only_that_case(tmp_path, kind, missing_field):
    from motionlab_benchmark.convert import convert
    from motionlab_benchmark.revalidate import revalidate
    from tests._benchmark_fixture import DEV_CLEAR, DEV_NEAR, EDGE, NEAR, SyntheticSource, sha256

    src = SyntheticSource(tmp_path)
    if kind == "performance":
        case_id = DEV_CLEAR
        original = src.perf_file(case_id)
        src.edit_json(original, lambda case: case.pop(missing_field))
    elif kind == "edge_hit":
        case_id = EDGE
        original = src.functional_file
        src.edit_functional(case_id, lambda case: case["collision"]["pairs"][0].pop("category"))
    else:
        case_id = NEAR
        original = src.functional_file

        def remove_near_field(case):
            if missing_field == "q_rad":
                case["status"] = "valid"
                case.pop("q_rad")
            else:
                case["statuses"].pop()

        src.edit_functional(case_id, remove_near_field)

    out = tmp_path / "bench"
    converted = convert(src.source_yaml, out, repo_root=src.root)
    cases = {case["case_id"]: case for case in converted.cases_doc["cases"]}
    expected_hash = sha256(original)
    assert cases[case_id]["source"]["sha256"] == expected_hash
    assert cases[case_id]["scene_file"] is None
    assert cases[case_id]["excluded"]["reason_code"] == "MISSING_REQUIRED_FIELD"
    assert missing_field in cases[case_id]["excluded"]["reason"]

    run = revalidate(out / "cases.yaml", tmp_path / "runs", repo_root=src.root)
    rows = {row["case_id"]: row for row in run.rows}
    assert set(rows) == {DEV_CLEAR, DEV_NEAR, EDGE, NEAR}
    assert rows[case_id]["comparison"] == "EXCLUDED"
    assert rows[case_id]["source_sha256"] == expected_hash
    assert rows[case_id]["reason_code"] == "MISSING_REQUIRED_FIELD"
    assert missing_field in rows[case_id]["reason"]
    assert all(row["comparison"] != "EXCLUDED" for other, row in rows.items() if other != case_id)


def test_missing_required_field_in_previously_converted_case_is_excluded():
    case = _case("DEV-X", "performance", "OBS-BOX", "clear", q_start=None)
    row = _run(case)
    assert row["comparison"] == "EXCLUDED"
    assert row["reason_code"] == "MISSING_REQUIRED_FIELD"
    assert "q_start" in row["reason"]

    near_case = _near({"q_rad": "valid"}, "clear", [("q_rad", HOME)])
    del near_case["q_extra"][0]["label"]
    row = _run(near_case)
    assert row["comparison"] == "EXCLUDED"
    assert row["reason_code"] == "MISSING_REQUIRED_FIELD"
    assert "q_extra[0].label" in row["reason"]


def test_invalid_case_values_are_excluded_before_scene_files_are_written(tmp_path):
    import csv

    import yaml

    from motionlab_benchmark.convert import convert
    from motionlab_benchmark.revalidate import revalidate
    from tests._benchmark_fixture import DEV_CLEAR, DEV_NEAR, EDGE, NEAR, SyntheticSource, sha256

    src = SyntheticSource(tmp_path)
    src.edit_perf_scene(DEV_NEAR, lambda scene: scene["obstacles"][0].update(size=[0.05, 0.05]))
    src.edit_json(src.perf_file(DEV_CLEAR), lambda case: case["q_start"].__setitem__(0, "non-numeric"))
    out = tmp_path / "bench"
    convert(src.source_yaml, out, repo_root=src.root)

    cases = {case["case_id"]: case for case in yaml.safe_load((out / "cases.yaml").read_text(encoding="utf-8"))["cases"]}
    run = revalidate(out / "cases.yaml", tmp_path / "runs", repo_root=src.root)
    with run.csv_path.open(newline="", encoding="utf-8") as stream:
        rows = {row["case_id"]: row for row in csv.DictReader(stream)}
    assert set(rows) == {DEV_CLEAR, DEV_NEAR, EDGE, NEAR}
    for case_id, code, field in (
        (DEV_CLEAR, "INVALID_JOINT_VALUE", "q_start[0]"),
        (DEV_NEAR, "INVALID_SCENE", "obstacles[0].size"),
    ):
        assert cases[case_id]["scene_file"] is None
        assert cases[case_id]["excluded"]["reason_code"] == code
        assert field in cases[case_id]["excluded"]["reason"]
        assert not (out / "scenes" / f"{case_id.lower()}.yaml").exists()
        assert rows[case_id]["comparison"] == "EXCLUDED"
        assert rows[case_id]["reason_code"] == code
        assert field in rows[case_id]["reason"]
        assert rows[case_id]["source_sha256"] == sha256(src.perf_file(case_id))
    assert rows[EDGE]["comparison"] == "MATCH"
    assert rows[NEAR]["comparison"] == "MISMATCH"


def test_previously_converted_invalid_scene_does_not_abort_revalidation(tmp_path):
    import yaml

    from motionlab_benchmark.convert import convert
    from motionlab_benchmark.revalidate import revalidate
    from tests._benchmark_fixture import DEV_CLEAR, DEV_NEAR, EDGE, SyntheticSource, sha256

    src = SyntheticSource(tmp_path)
    out = tmp_path / "bench"
    converted = convert(src.source_yaml, out, repo_root=src.root)
    case = next(case for case in converted.cases_doc["cases"] if case["case_id"] == DEV_NEAR)
    scene_file = out / case["scene_file"]
    scene = yaml.safe_load(scene_file.read_text(encoding="utf-8"))
    scene["obstacles"][0]["size"] = [0.05, 0.05]
    scene_file.write_text(yaml.safe_dump(scene), encoding="utf-8")

    run = revalidate(out / "cases.yaml", tmp_path / "runs", repo_root=src.root)
    rows = {row["case_id"]: row for row in run.rows}
    assert rows[DEV_NEAR]["comparison"] == "EXCLUDED"
    assert rows[DEV_NEAR]["reason_code"] == "INVALID_SCENE"
    assert "obstacles[0].size" in rows[DEV_NEAR]["reason"]
    assert rows[DEV_NEAR]["source_sha256"] == sha256(src.perf_file(DEV_NEAR))
    assert rows[DEV_CLEAR]["comparison"] == rows[EDGE]["comparison"] == "MATCH"


def test_scene_read_failure_still_aborts_revalidation(monkeypatch):
    from motionlab_core import CoreError, ErrorCode

    policy = load_collision_policy()

    def fail_read(*args, **kwargs):
        raise PermissionError("scene is unreadable")

    monkeypatch.setattr(Path, "read_text", fail_read)
    with pytest.raises(CoreError, match="scene is unreadable") as exc:
        _run(_case("DEV-X", "performance", "OBS-BOX", "clear"), policy)
    assert exc.value.code is ErrorCode.INVALID_SCENE
    assert isinstance(exc.value.__cause__, PermissionError)


def test_rerun_gives_same_rows_except_run_id(tmp_path):
    import csv

    from motionlab_benchmark.convert import convert
    from motionlab_benchmark.revalidate import revalidate
    from tests._benchmark_fixture import SyntheticSource

    src = SyntheticSource(tmp_path)
    out = tmp_path / "bench"
    convert(src.source_yaml, out, repo_root=src.root)

    def rows():
        revalidate(out / "cases.yaml", tmp_path / "runs", repo_root=src.root)
        with (out / "revalidation.csv").open(newline="", encoding="utf-8") as f:
            return [{k: v for k, v in r.items() if k != "run_id"} for r in csv.DictReader(f)]

    assert rows() == rows()
