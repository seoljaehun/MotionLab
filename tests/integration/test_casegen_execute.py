"""T029: 참조 경로의 기구학적 재생·물리 기반 실행 연결 (005 research R8, spec FR-016, FR-017).

- 빈 공간에서 Home → pan +0.2 rad 짧은 정상 경로는 두 모드 모두 ``PASS``다(002 ``tests/fixtures/paths/physics_short_pan.yaml``과
  같은 움직임: 기존 actuator·허용차로 최종 관절 오차가 0.03 rad 안에 든다).
- 승인 대기 경로는 Core가 물리 판정을 ``NOT_EVALUATED``로 남기므로 도구가 같은 합격 규칙을 적용한다.
- 기대 충돌 경로(직접 연결)는 물리 실행을 하지 않고 ``NOT_EVALUATED``다.
"""

from __future__ import annotations

import numpy as np
import pytest

from motionlab_casegen.execute import execute_path
from motionlab_casegen.records import write_path_file
from motionlab_core.model import compute_model_id
from motionlab_core.scene import compute_scene_id, load_scene
from tests._casegen_fixture import HOME, PAN, SCENES


def _case(tmp_path, scene_name, waypoints, purpose, times=None, basis="user_approval"):
    scene = tmp_path / "scenes" / f"{scene_name}.yaml"
    scene.parent.mkdir(exist_ok=True)
    scene.write_bytes((SCENES / f"{scene_name}.yaml").read_bytes())
    scene_id = compute_scene_id(load_scene(scene), compute_model_id())
    target = tmp_path / "cases" / "open-space" / "short" / f"{purpose}.yaml"
    write_path_file(
        target, path_id=f"open-space_short_{purpose[:3]}", scene_ref=f"../../../scenes/{scene_name}.yaml",
        scene_id=str(scene_id), purpose=purpose, waypoints=waypoints, times=times,
        provenance={"kind": "benchmark_generated", "source_case": "open-space/short",
                    "trace_ref": "benchmark/cases/open-space/short/validation.yaml", "author": "MotionLab",
                    "created_on": "2026-12-22", "basis": basis},
    )
    return target


def test_short_free_path_passes_both_modes(tmp_path):
    path = _case(tmp_path, "open-space-pan-left", np.array([HOME, HOME + 0.2 * PAN]), "normal", times=[0.0, 0.4])
    kin = execute_path(path, "kinematic", output_dir=tmp_path / "runs")
    assert kin.result == "PASS", kin.reasons
    assert kin.verdict == "VALID" and kin.start_matches and kin.end_matches
    assert (tmp_path / "runs" / kin.run_id / "summary.csv").exists()
    phys = execute_path(path, "physics", output_dir=tmp_path / "runs")
    assert phys.result == "PASS", phys.reasons
    assert phys.core_acceptance == "NOT_EVALUATED"  # 승인 대기 경로
    assert phys.forbidden_contact_count == 0
    assert phys.final_error_max_rad <= phys.final_reach_tolerance_rad == pytest.approx(0.03)
    assert phys.run_id != kin.run_id


def test_expected_collision_path_is_not_physically_evaluated(tmp_path):
    path = _case(tmp_path, "blocking-box", np.array([HOME, HOME + 1.2 * PAN]), "expected_collision", basis="analytic")
    phys = execute_path(path, "physics", output_dir=tmp_path / "runs")
    assert (phys.ran, phys.result) == (False, "NOT_EVALUATED")
    kin = execute_path(path, "kinematic", output_dir=tmp_path / "runs", )
    assert kin.result == "FAIL" and kin.verdict == "INVALID"
