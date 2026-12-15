"""T040: replay_run CLI 종료 코드와 실패·중단 기록."""

import os
import subprocess
import sys

import pytest

from motionlab_core import replay_run
from tests.integration.test_replay_records import read_summary


def run_cli(config, repo_root, tmp_path):
    return subprocess.run(
        [sys.executable, "-m", "motionlab_core.replay_run", "--config", str(config)],
        cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(repo_root / "core")},
        capture_output=True, text=True, timeout=120, check=False,
    )


@pytest.mark.parametrize(("mode", "path", "verdict"), [
    ("kinematic", None, "VALID"),
    ("physics", None, ""),
    ("kinematic", "kin_start_in_probe.yaml", "INVALID"),
])
def test_cli_completed(mode, path, verdict, replay_config_file, fixtures_dir, repo_root, tmp_path):
    overrides = {"path": fixtures_dir / "paths" / path} if path else {}
    completed = run_cli(replay_config_file(mode, **overrides), repo_root, tmp_path)
    assert completed.returncode == 0, completed.stderr
    (run_dir,) = (tmp_path / "records").iterdir()
    assert str(run_dir) in completed.stdout
    assert read_summary(run_dir)["verdict"] == verdict


@pytest.mark.parametrize(("case", "code"), [("config", "INVALID_CONFIG"), ("scene", "INVALID_SCENE"),
                                             ("path", "INVALID_TIMING"), ("start", "INVALID_START_STATE")])
def test_input_errors(case, code, replay_config_file, fixtures_dir, repo_root, tmp_path):
    if case == "scene":
        path = tmp_path / "path.yaml"
        raw = (fixtures_dir / "paths/physics_short_pan.yaml").read_text(encoding="utf-8")
        path.write_text(raw.replace("../../../configs/scenes/default.yaml", "missing.yaml"), encoding="utf-8")
        overrides = {"path": path}
    elif case == "path":
        overrides = {"path": fixtures_dir / "paths/invalid_times_first_nonzero.yaml"}
    elif case == "start":
        overrides = {"path": fixtures_dir / "paths/kin_start_in_probe.yaml",
                     "timetable": "{rule: constant_joint_speed, max_joint_speed_rad_s: 0.5, min_segment_s: 0.1}"}
    else:
        overrides = {"settle_s": -1}
    failed = run_cli(replay_config_file(**overrides), repo_root, tmp_path)
    assert failed.returncode == 2
    assert code in failed.stderr
    assert not (tmp_path / "records").exists()


def test_output_error(replay_config_file, repo_root, tmp_path):
    blocker = tmp_path / "file"
    blocker.touch()
    failed = run_cli(replay_config_file(output_dir=blocker), repo_root, tmp_path)
    assert failed.returncode == 1
    assert "RECORD_WRITE_FAILED" in failed.stderr


@pytest.mark.parametrize(("exception", "status"), [(RuntimeError, "failed"), (KeyboardInterrupt, "interrupted")])
def test_tick_exception_recorded_before_cli_exit(exception, status, replay_config_file, monkeypatch, tmp_path):
    execute = replay_run.execute_replay

    def on_tick(_tick):
        raise exception("injected")

    monkeypatch.setattr(replay_run, "execute_replay", lambda config: execute(config, on_tick=on_tick))
    assert replay_run.main(["--config", str(replay_config_file("kinematic"))]) == 1
    (run_dir,) = (tmp_path / "records").iterdir()
    row = read_summary(run_dir)
    assert row["status"] == status
    assert row["error_code"] == exception.__name__
    assert row["resources_released"] == "true"
    assert (run_dir / "samples.csv").is_file()
