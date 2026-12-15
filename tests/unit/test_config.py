"""T013: 허용차·충돌 정책 설정 읽기 시험."""

from pathlib import Path

import pytest

from motionlab_core.config import load_collision_policy, load_tolerances
from motionlab_core.errors import CoreError, ErrorCode

POLICY_OK = "margin_m: 0.002\nmax_joint_step_rad: 0.005\nmax_samples: 10000\ndistance_report_max_m: 1.0\n"


def _write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "c.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def _config_error(fn, path) -> CoreError:
    with pytest.raises(CoreError) as ei:
        fn(path)
    assert ei.value.code is ErrorCode.INVALID_CONFIG
    return ei.value


def test_default_collision_policy():
    p = load_collision_policy()
    # 값 출처: specs/001-core-foundation/research.md R14 (contracts/collision-policy.md §설정 값)
    assert (p.margin_m, p.max_joint_step_rad, p.max_samples, p.distance_report_max_m) == (0.002, 0.005, 10000, 1.0)


def test_default_tolerances(tolerances):
    t = load_tolerances()
    assert t == tolerances
    # 값 출처: specs/001-core-foundation/research.md R14
    assert t.fk_position_m == 1e-9 and t.roundtrip_abs == 1e-12 and t.jacobian_fd_step_rad == 1e-6
    assert t.determinism == "exact"
    assert t.actuator_response.joint == "shoulder_pan" and t.actuator_response.max_error_ratio == 0.5


def test_margin_zero_allowed(tmp_path):
    assert load_collision_policy(_write(tmp_path, POLICY_OK.replace("0.002", "0.0"))).margin_m == 0.0


@pytest.mark.parametrize(
    ("old", "new", "field"),
    [
        ("margin_m: 0.002", "margin_m: -0.001", "margin_m"),
        ("max_joint_step_rad: 0.005", "max_joint_step_rad: 0.0", "max_joint_step_rad"),
        ("max_samples: 10000", "max_samples: 0", "max_samples"),
        ("max_samples: 10000", "max_samples: 1.5", "max_samples"),
        ("max_samples: 10000", "max_samples: true", "max_samples"),
        ("distance_report_max_m: 1.0", "distance_report_max_m: .inf", "distance_report_max_m"),
        ("distance_report_max_m: 1.0", "distance_report_max_m: 0.001", "distance_report_max_m"),
        ("margin_m: 0.002", "margin_m: '0.002'", "margin_m"),
        ("margin_m: 0.002", "margin_m: .nan", "margin_m"),
    ],
)
def test_collision_policy_bad_values(tmp_path, old, new, field):
    err = _config_error(load_collision_policy, _write(tmp_path, POLICY_OK.replace(old, new)))
    assert err.field == field


@pytest.mark.parametrize(
    "text",
    [
        POLICY_OK + "extra: 1\n",  # 알 수 없는 키
        POLICY_OK + "margin_m: 0.003\n",  # 중복 키
        POLICY_OK.replace("max_samples: 10000\n", ""),  # 빠진 키
    ],
)
def test_collision_policy_bad_keys(tmp_path, text):
    _config_error(load_collision_policy, _write(tmp_path, text))


def _tolerance_text(configs_dir: Path) -> str:
    return (configs_dir / "validation" / "tolerances.yaml").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("old", "new", "field"),
    [
        ("position_m: 1.0e-9", "position_m: 0.0", "fk.position_m"),
        ("abs: 1.0e-12", "abs: -1.0e-12", "roundtrip.abs"),
        ("nm: 1.0e-9", "nm: abc", "gravity_torque.nm"),
        ("determinism: exact", "determinism: 1.0e-9", "determinism"),
        ("determinism: exact", "determinism: approx", "determinism"),
        ("joint: shoulder_pan", "joint: gripper", "actuator_response.joint"),
        ("step_rad: 0.2", "step_rad: 0.0", "actuator_response.step_rad"),
        ("max_error_ratio: 0.5", "max_error_ratio: 1.0", "actuator_response.max_error_ratio"),
        ("  m: 1.0e-6", "  m: 1.0e-6\n  mm: 1.0e-3", "distance.mm"),
        ("settle_s: 2.0", "settle_s: 0.0", "replay.settle_s"),
        ("min_clearance_m: 0.02", "min_clearance_m: -0.02", "replay.min_clearance_m"),
        ("min_display_updates_hz: 20", "min_display_updates_hz: true", "windows.min_display_updates_hz"),
        ("tcp_rotation_rad: 1.0e-6", "tcp_rotation_rad: .nan", "windows.tcp_rotation_rad"),
        ("realtime_ratio_tolerance: 0.05", "realtime_ratio_tolerance: 0", "windows.realtime_ratio_tolerance"),
        ("max_disconnect_display_s: 2.5", "", "windows.max_disconnect_display_s"),
    ],
)
def test_tolerances_bad_values(tmp_path, configs_dir, old, new, field):
    text = _tolerance_text(configs_dir)
    assert old in text
    err = _config_error(load_tolerances, _write(tmp_path, text.replace(old, new, 1)))
    assert err.field == field


def test_tolerances_missing_group(tmp_path, configs_dir):
    text = _tolerance_text(configs_dir).replace("gravity_torque:\n  nm: 1.0e-9", "")
    _config_error(load_tolerances, _write(tmp_path, text))


def test_replay_tolerances_match_approved_values(configs_dir):
    """specs/002-benchmark-path-execution/research.md R13(2026-12-14 사용자 승인, 확정) 값과 같다."""
    tol = load_tolerances(configs_dir / "validation" / "tolerances.yaml")
    assert tol.replay_final_reach_tolerance_rad == 0.03
    assert tol.replay_settle_s == 2.0
    assert tol.replay_max_joint_speed_rad_s == 0.5
    assert tol.replay_min_segment_s == 0.1
    assert tol.replay_min_clearance_m == 0.02


def test_windows_tolerances_match_approved_values():
    """Compare the configuration with 003 spec FR-013 and research R10."""
    tol = load_tolerances()
    assert tol.windows_min_display_updates_hz == 20
    assert tol.windows_max_command_reflect_s == 0.5
    assert tol.windows_max_disconnect_display_s == 2.5
    assert tol.windows_tcp_position_m == 1e-6
    assert tol.windows_tcp_rotation_rad == 1e-6
    assert tol.windows_realtime_ratio_tolerance == 0.05


def test_earlier_tolerances_file_without_windows_group(tmp_path, configs_dir):
    text = _tolerance_text(configs_dir).split("\nwindows:\n", 1)[0]
    previous = load_tolerances(_write(tmp_path, text))
    assert previous.windows_min_display_updates_hz is None
    assert previous.replay_settle_s == load_tolerances().replay_settle_s
