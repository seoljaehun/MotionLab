"""T031: 해석 기준 후보를 quickstart §3 순서(``direct`` → ``plan`` → ``validate``)로 끝까지 실행한다 (005 contracts/casegen-cli.md).

- 종료 코드: ``direct`` 0 판정 완료·2 입력 오류, ``plan`` 0 정확해 채택·2 입력 오류(의도한 BLOCKED가 아님), ``validate`` 0 ``PASS``.
- 표준 출력의 요약과 기록 파일의 판정이 같다. 기록에 실행 명령·시각·Git 커밋이 있다.
- ``validate``가 쓴 경로 파일은 Core가 읽고, 검증 기록에는 data-model §CaseValidation의 절이 모두 있다.

후보와 장면은 ``tests/fixtures/benchmark-gen/``의 해석 기준 자산이다(README §후보). 출력은 임시 폴더에만 쓴다.
"""

from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pytest
import yaml

from motionlab_casegen.records import VALIDATION_SECTIONS
from motionlab_core import load_path
from motionlab_core.config import REPO_ROOT
from tests._casegen_fixture import HOME, PAN, copy_workspace


def _cli(*args):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "core"), str(REPO_ROOT / "benchmark")])
    proc = subprocess.run([sys.executable, "-m", "motionlab_casegen", *map(str, args)], capture_output=True, text=True,
                          cwd=REPO_ROOT, env=env, timeout=900)
    out = dict(line.split(": ", 1) for line in proc.stdout.splitlines() if ": " in line)
    return proc.returncode, out, proc


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    return copy_workspace(tmp_path_factory.mktemp("casegen-cli"))


def _yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _check_validation(root, type_id, case_id, out):
    case = root / "benchmark" / "cases" / type_id / case_id
    record = _yaml(case / "validation.yaml")
    assert tuple(record) == VALIDATION_SECTIONS
    assert record["auto_result"]["result"] == out["validate"] == "PASS"
    assert record["physics"]["acceptance"] == out["physics"]
    assert record["physics"]["acceptance"] in ("PASS", "FAIL")  # 검토 전 확정(PENDING 없음)
    assert record["clearance"]["min_distance_m"] >= 0.02 and record["clearance"]["meets_threshold"]
    assert record["identity"]["command"].startswith("python -m motionlab_casegen validate")
    assert record["identity"]["git_commit"] and record["identity"]["time_utc"]
    assert record["identity"]["versions"]["ompl"] == "2.0.2"
    reference = load_path(case / "reference.yaml")
    direct = load_path(case / "direct.yaml")
    assert reference.path_id == f"{type_id}_{case_id}_ref" and direct.path_id == f"{type_id}_{case_id}_direct"
    assert reference.provenance.kind.value == "benchmark_generated"
    assert reference.provenance.awaiting_approval  # 승인 전
    assert reference.times is not None and record["timing"]["total_s"] == reference.times[-1]
    assert (root / "benchmark" / "scenes" / f"{type_id}-{case_id}.yaml").exists()
    assert record["kinematic"]["result"] == "PASS"
    assert (root / "runs" / record["kinematic"]["run_id"] / "summary.csv").exists()
    return record, reference, direct


def test_open_space_direct_candidate_end_to_end(work):
    cand = work / "candidates" / "open-space" / "pan-left" / "candidate.yaml"
    code, out, proc = _cli("direct", cand)
    assert code == 0, proc.stdout + proc.stderr
    record = _yaml(cand.parent / "direct-result.yaml")
    assert out["direct"] == record["verdict"] == "VALID"
    assert out["action"] == record["action"] == "use_direct"
    assert record["run"]["command"] == f"python -m motionlab_casegen direct {cand}"

    code, out, _ = _cli("plan", cand)  # 직접 연결을 쓰는 사례는 탐색하지 않는다
    assert code == 2 and out["result"] == "INPUT_ERROR"
    assert not (cand.parent / "plan-result.yaml").exists()

    code, out, proc = _cli("validate", cand, "--assets-root", work / "benchmark", "--runs-dir", work / "runs")
    assert code == 0, proc.stdout + proc.stderr
    record, reference, direct = _check_validation(work, "open-space", "pan-left", out)
    assert np.array_equal(reference.waypoints, np.array([HOME, HOME + 0.5 * PAN]))
    assert direct.purpose.value == "normal"
    assert record["search"]["used"] is False


def test_box_candidate_is_searched_then_validated(work):
    cand = work / "candidates" / "single-obstacle" / "arc-box" / "candidate.yaml"
    code, out, _ = _cli("direct", cand)
    assert code == 0
    assert (out["direct"], out["intent"], out["action"]) == ("BLOCKED", "MATCH", "search")

    code, out, proc = _cli("plan", cand)
    assert code == 0, proc.stdout + proc.stderr
    plan = _yaml(cand.parent / "plan-result.yaml")
    assert out["plan"] == plan["status"] == "FOUND"
    assert plan["attempts"][0]["method"] == "rrt_connect" and plan["attempts"][0]["seed"] == 101
    assert plan["budget_s"] == 330.0
    attempt_dir = cand.parent / "plan" / "attempt-1-rrt_connect-101"
    assert (attempt_dir / "stderr.txt").exists() and (attempt_dir / "request.json").exists()
    raw, short = np.array(plan["raw_waypoints"]), np.array(plan["shortcut_waypoints"])
    assert all(any(np.array_equal(w, r) for r in raw) for w in short)  # 정리는 waypoint 제거만

    code, out, proc = _cli("validate", cand, "--assets-root", work / "benchmark", "--runs-dir", work / "runs")
    assert code == 0, proc.stdout + proc.stderr
    record, reference, direct = _check_validation(work, "single-obstacle", "arc-box", out)
    assert np.array_equal(reference.waypoints, np.array(plan["reference_waypoints"]))
    assert direct.purpose.value == "expected_collision"
    assert record["search"]["used"] and record["search"]["adopted_attempt"] == 1
    assert record["direct"]["verdict"] == "BLOCKED" and record["direct"]["categories"] == ["obstacle"]


def test_changed_expectation_and_colliding_endpoint_are_input_errors(work, tmp_path):
    cand = work / "candidates" / "single-obstacle" / "arc-box" / "candidate.yaml"
    data = _yaml(cand)
    data["representative"] = False
    data["expected_direct"]["verdict"] = "VALID"
    changed = tmp_path / "single-obstacle" / "arc-box" / "candidate.yaml"
    changed.parent.mkdir(parents=True)
    (changed.parent / "direct-result.yaml").write_bytes((cand.parent / "direct-result.yaml").read_bytes())
    data["scene"] = str(work / "scenes" / "single-obstacle-arc-box.yaml")
    changed.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    code, out, _ = _cli("validate", changed, "--assets-root", tmp_path / "benchmark", "--runs-dir", tmp_path / "runs")
    assert code == 2 and "expected verdict changed" in out["error"]

    data["expected_direct"]["verdict"] = "BLOCKED"
    data["start_q"] = [float(v) for v in HOME + 0.6 * PAN]  # TCP가 상자 중심
    bad = tmp_path / "bad" / "single-obstacle" / "arc-box" / "candidate.yaml"
    bad.parent.mkdir(parents=True)
    bad.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    code, out, _ = _cli("direct", bad)
    assert code == 2 and "INVALID_START_STATE" in out["error"]
    assert _yaml(bad.parent / "direct-result.yaml")["result"] == "INPUT_ERROR"
