"""T038: replay-config-and-records.md 실행 설정 계약."""

import pytest

from motionlab_core import CoreError, ErrorCode, ReplayMode
from motionlab_core.replay_run import execute_replay, load_replay_config


@pytest.mark.parametrize(
    "name",
    ["unknown_key", "duplicate_key", "mode", "missing_timetable", "settle", "tolerance", "record_every_steps"],
)
def test_invalid_fixtures(fixtures_dir, tmp_path, name):
    fixture = fixtures_dir / "replay" / f"invalid_{name}.yaml"
    config = tmp_path / fixture.name
    # 설정을 임시 위치에서 읽되 입력 경로는 원래 fixture 위치를 사용한다.
    text = fixture.read_text(encoding="utf-8")
    config.write_text(
        text.replace("../paths/", f"{fixtures_dir / 'paths'}/")
        .replace("../../../configs/", f"{fixtures_dir.parents[1] / 'configs'}/")
        .replace("../../../runs/replay-tests", "out"),
        encoding="utf-8",
    )
    with pytest.raises(CoreError) as exc:
        load_replay_config(config)
    assert exc.value.code is ErrorCode.INVALID_CONFIG
    assert not (tmp_path / "out").exists()


def test_blocked_output_dir(fixtures_dir):
    source = fixtures_dir / "replay" / "invalid_output_dir.yaml"
    config = load_replay_config(source)
    with pytest.raises(CoreError) as exc:
        execute_replay(config)
    assert exc.value.code is ErrorCode.RECORD_WRITE_FAILED
    assert config.output_dir.parent.is_file()


def test_defaults_and_relative_paths(fixtures_dir, tmp_path, monkeypatch):
    source = fixtures_dir / "replay" / "physics.yaml"
    monkeypatch.chdir(tmp_path)
    config = load_replay_config(source)
    assert config.mode is ReplayMode.PHYSICS
    assert config.path == fixtures_dir / "paths" / "physics_short_pan.yaml"
    assert config.output_dir == fixtures_dir.parents[1] / "runs" / "replay-tests"
    assert config.physics.settle_s == 2.0  # 승인값, research R13
    assert config.physics.final_reach_tolerance_rad == 0.03
    assert config.physics.record_every_steps == 10
    assert config.samples and config.timeseries and config.seed == 0


def test_omissions_use_selected_tolerances(replay_config_file, repo_root, tmp_path):
    custom = tmp_path / "tolerances.yaml"
    original = (repo_root / "configs/validation/tolerances.yaml").read_text(encoding="utf-8")
    custom.write_text(original.replace("settle_s: 2.0", "settle_s: 1.5")
                      .replace("final_reach_tolerance_rad: 0.03", "final_reach_tolerance_rad: 0.02"), encoding="utf-8")
    config = load_replay_config(replay_config_file(tolerances=custom))
    assert config.physics.settle_s == 1.5
    assert config.physics.final_reach_tolerance_rad == 0.02
    overridden = load_replay_config(replay_config_file(tolerances=custom, settle_s=0))
    assert overridden.physics.settle_s == 0.0


@pytest.mark.parametrize("override", [{"samples": 1}, {"timeseries": "null"}, {"seed": "true"},
                                      {"settle_s": ".inf"}, {"record_every_steps": "true"},
                                      {"timetable": "{rule: constant_joint_speed, max_joint_speed_rad_s: 1}"}])
def test_invalid_types_and_timetable(replay_config_file, override):
    with pytest.raises(CoreError) as exc:
        load_replay_config(replay_config_file(**override))
    assert exc.value.code is ErrorCode.INVALID_CONFIG
