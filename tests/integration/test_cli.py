"""T051: 실행 CLI `python -m motionlab_core.run --config <path>` (spec US6, FR-025·FR-029, contracts/run-config-and-records.md).

종료 코드
- 0: 실행 완료, 기록 남김
- 2: 설정 오류(`INVALID_CONFIG`). 실행 전에 거절하므로 기록 폴더를 만들지 않는다
- 1: 실행 중 실패. 여기서는 기록 폴더를 만들 수 없는 경우(`RECORD_WRITE_FAILED`, 성공으로 보고하지 않음)로 만든다.
  subprocess에는 예외 주입 콜백을 넘길 수 없어서다. 주입 예외·중단의 기록은 test_recording.py가 확인한다.
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
from pathlib import Path

import pytest

STEPS = 20
TIMEOUT_S = 120


@pytest.fixture(scope="module")
def cli_env(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(repo_root / "core"), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
    return env


def _run_cli(config: Path, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "motionlab_core.run", "--config", str(config)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_S,
        check=False,
    )


def _write_config(tmp_path: Path, repo_root: Path, output_dir: Path, extra: str = "") -> Path:
    path = tmp_path / "run.yaml"
    path.write_text(
        f"scene: {repo_root / 'configs' / 'scenes' / 'default.yaml'}\n"
        f"collision_policy: {repo_root / 'configs' / 'collision' / 'default.yaml'}\n"
        f"output_dir: {output_dir}\n"
        f"steps: {STEPS}\n" + extra,
        encoding="utf-8",
    )
    return path


def test_success_exit_0_with_records(tmp_path, repo_root, cli_env):
    out = tmp_path / "records"
    proc = _run_cli(_write_config(tmp_path, repo_root, out, "timeseries: true\n"), tmp_path, cli_env)
    assert proc.returncode == 0, proc.stderr
    runs = [p for p in out.iterdir() if p.is_dir()]
    assert len(runs) == 1
    run_dir = runs[0]
    assert {p.name for p in run_dir.iterdir()} == {"run.log", "config.yaml", "summary.csv", "timeseries.csv"}
    with (run_dir / "summary.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1 and rows[0]["status"] == "completed"
    assert int(rows[0]["steps_completed"]) == STEPS
    assert str(run_dir) in proc.stdout  # 기록 폴더 경로를 알려 준다


@pytest.mark.parametrize(
    "extra",
    [
        "realtime: true\n",  # 알 수 없는 키
        "steps: 5\n",  # 중복 키
        "actuator_targets: [0, 0, 3.2, 0, 0, 0]\n",  # elbow ctrlrange 밖
    ],
)
def test_config_error_exit_2_without_run_folder(tmp_path, repo_root, cli_env, extra):
    out = tmp_path / "records"
    proc = _run_cli(_write_config(tmp_path, repo_root, out, extra), tmp_path, cli_env)
    assert proc.returncode == 2, (proc.stdout, proc.stderr)
    assert "INVALID_CONFIG" in proc.stderr
    assert not out.exists()


def test_fixture_config_errors_exit_2(fixtures_dir, tmp_path, cli_env):
    """저장소 fixture(상대 경로 output_dir)도 폴더를 만들지 않고 거절한다."""
    runs = fixtures_dir / "runs"
    for name in ("invalid_missing_output_dir.yaml", "invalid_steps_zero.yaml", "invalid_target_out_of_range.yaml"):
        proc = _run_cli(runs / name, tmp_path, cli_env)
        assert proc.returncode == 2, (name, proc.stderr)
    assert not (runs / "out").exists()


def test_missing_config_file_exit_2(tmp_path, cli_env):
    proc = _run_cli(tmp_path / "nope.yaml", tmp_path, cli_env)
    assert proc.returncode == 2
    assert "INVALID_CONFIG" in proc.stderr


def test_runtime_failure_exit_1(tmp_path, repo_root, cli_env):
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("file, not a folder\n", encoding="utf-8")
    proc = _run_cli(_write_config(tmp_path, repo_root, blocker), tmp_path, cli_env)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert "RECORD_WRITE_FAILED" in proc.stderr
    assert blocker.is_file()


@pytest.mark.parametrize("scene", ["invalid_initial_out_of_limits.yaml", "invalid_obstacle_name_floor.yaml"])
def test_compose_stage_scene_error_exit_2_without_run_folder(fixtures_dir, tmp_path, repo_root, cli_env, scene):
    """합성 단계에서야 드러나는 장면 오류도 기록 폴더를 만들기 전에 거절한다(contracts/core-api.md execute_run)."""
    out = tmp_path / "records"
    path = tmp_path / "run.yaml"
    path.write_text(
        f"scene: {fixtures_dir / 'scenes' / scene}\n"
        f"collision_policy: {repo_root / 'configs' / 'collision' / 'default.yaml'}\n"
        f"output_dir: {out}\n"
        f"steps: {STEPS}\n",
        encoding="utf-8",
    )
    proc = _run_cli(path, tmp_path, cli_env)
    assert proc.returncode == 2, (proc.stdout, proc.stderr)
    assert "INVALID_SCENE" in proc.stderr
    assert not out.exists()
