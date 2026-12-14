"""T049: 실행 설정 읽기 시험 (spec US6, FR-025, contracts/run-config-and-records.md §실행 설정, research R12).

규칙
- 알 수 없는 키·중복 키·타입 불일치·범위 위반은 실행 전에 `INVALID_CONFIG`다.
- `output_dir`은 필수이고 기본값이 없다(research R12).
- 상대 경로는 설정 파일이 있는 폴더 기준으로 절대 경로가 된다(작업 폴더와 무관).
- `actuator_targets` 범위는 원본 `ur5e.xml`의 `ctrlrange`(elbow ±3.1415, 나머지 ±6.2831). 경계값은 허용(FR-016과 같은 규칙).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from motionlab_core.config import RunConfig, load_run_config
from motionlab_core.errors import CoreError, ErrorCode

# 출처: ur5e.xml keyframe home
HOME = (-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0)
ELBOW_CTRL_LIMIT = 3.1415  # 출처: ur5e.xml default class size3_limited ctrlrange


@pytest.fixture(scope="module")
def runs_dir(fixtures_dir: Path) -> Path:
    return fixtures_dir / "runs"


def _config_error(path: Path) -> CoreError:
    with pytest.raises(CoreError) as ei:
        load_run_config(path)
    assert ei.value.code is ErrorCode.INVALID_CONFIG
    return ei.value


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "run.yaml"
    p.write_text(body, encoding="utf-8")
    return p


REQUIRED = "scene: s.yaml\ncollision_policy: c.yaml\noutput_dir: out\nsteps: 10\n"


def test_valid_defaults(runs_dir, repo_root):
    path = runs_dir / "valid.yaml"
    cfg = load_run_config(path)
    assert isinstance(cfg, RunConfig)
    assert cfg.scene == (repo_root / "configs" / "scenes" / "default.yaml").resolve()
    assert cfg.collision_policy == (repo_root / "configs" / "collision" / "default.yaml").resolve()
    assert cfg.output_dir == (runs_dir / "out").resolve()
    assert cfg.steps == 10
    # 기본값: contracts/run-config-and-records.md §실행 설정
    assert cfg.actuator_targets is None  # 장면 초기 관절 상태를 쓴다
    assert cfg.timeseries is False
    assert cfg.timeseries_every == 1
    assert cfg.seed == 0
    assert cfg.source == path.resolve()


def test_valid_full(runs_dir):
    cfg = load_run_config(runs_dir / "valid_full.yaml")
    assert cfg.steps == 20
    np.testing.assert_array_equal(cfg.actuator_targets, [-1.3708, *HOME[1:]])
    assert cfg.timeseries is True
    assert cfg.timeseries_every == 5
    assert cfg.seed == 7


def test_relative_paths_do_not_depend_on_cwd(runs_dir, tmp_path, monkeypatch):
    first = load_run_config(runs_dir / "valid.yaml")
    monkeypatch.chdir(tmp_path)
    assert load_run_config(runs_dir / "valid.yaml") == first


def test_absolute_paths_kept(tmp_path):
    out = tmp_path / "records"
    cfg = load_run_config(_write(tmp_path, REQUIRED.replace("output_dir: out", f"output_dir: {out}")))
    assert cfg.output_dir == out


@pytest.mark.parametrize(
    ("name", "field"),
    [
        ("invalid_unknown_key.yaml", "realtime"),
        ("invalid_duplicate_key.yaml", "steps"),
        ("invalid_missing_output_dir.yaml", "output_dir"),
        ("invalid_steps_zero.yaml", "steps"),
        ("invalid_target_out_of_range.yaml", "actuator_targets[2]"),
    ],
)
def test_invalid_fixtures(runs_dir, name, field):
    assert _config_error(runs_dir / name).field == field


@pytest.mark.parametrize("missing", ["scene", "collision_policy", "output_dir", "steps"])
def test_required_keys(tmp_path, missing):
    body = "".join(line + "\n" for line in REQUIRED.splitlines() if not line.startswith(missing + ":"))
    assert _config_error(_write(tmp_path, body)).field == missing


@pytest.mark.parametrize(
    ("extra", "field"),
    [
        ("steps: 10.0", "steps"),  # 정수만
        ("steps: true", "steps"),  # bool은 정수가 아니다
        ("steps: -3", "steps"),
        ("timeseries: 1", "timeseries"),  # bool만
        ("timeseries: 'yes'", "timeseries"),
        ("timeseries_every: 0", "timeseries_every"),
        ("timeseries_every: true", "timeseries_every"),
        ("seed: 1.5", "seed"),
        ("seed: false", "seed"),
        ("scene: 3", "scene"),
        ("output_dir: ''", "output_dir"),
        ("actuator_targets: [0, 0, 0, 0, 0]", "actuator_targets"),
        ("actuator_targets: 0.0", "actuator_targets"),
        ("actuator_targets: [0, 0, .nan, 0, 0, 0]", "actuator_targets[2]"),
        ("actuator_targets: [0, 0, 0, 0, 0, 'a']", "actuator_targets[5]"),
        ("actuator_targets: [0, 0, 0, 0, 0, true]", "actuator_targets[5]"),
        ("actuator_targets: [-6.3, 0, 0, 0, 0, 0]", "actuator_targets[0]"),
    ],
)
def test_invalid_values(tmp_path, extra, field):
    key = extra.split(":")[0]
    lines = [line for line in REQUIRED.splitlines() if not line.startswith(key + ":")]
    assert _config_error(_write(tmp_path, "\n".join([*lines, extra]) + "\n")).field == field


def test_target_boundary_allowed(tmp_path):
    targets = [0.0, 0.0, ELBOW_CTRL_LIMIT, 0.0, 0.0, -6.2831]
    cfg = load_run_config(_write(tmp_path, REQUIRED + f"actuator_targets: {targets}\n"))
    np.testing.assert_array_equal(cfg.actuator_targets, targets)


def test_integer_targets_accepted_as_float(tmp_path):
    cfg = load_run_config(_write(tmp_path, REQUIRED + "actuator_targets: [0, 0, 1, 0, 0, 0]\n"))
    assert all(isinstance(v, float) for v in cfg.actuator_targets)


def test_not_a_mapping(tmp_path):
    _config_error(_write(tmp_path, "- 1\n- 2\n"))


def test_missing_file(tmp_path):
    _config_error(tmp_path / "nope.yaml")
