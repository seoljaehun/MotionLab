"""공통 시험 fixture.

- 저장소 경로
- 허용차 표: configs/validation/tolerances.yaml (허용차는 이 파일에서만 읽는다, tasks.md Tests 규칙)
- 기본 장면 정의 파일
- 원본 자산 보호: 시험 세션 시작과 끝의 sha256을 비교해 바뀌었으면 실패(헌법 II, T015)
- ``--motionlab-record-dir=<dir>``: 시험 세션 요약을 ``<dir>/<RunId>/summary.csv``로 남긴다(T056,
  contracts/run-config-and-records.md §pytest 세션 기록, spec SC-011). 성능 값은 기록만 하며 합격 기준이 아니다.
  ``=``로 붙여 쓴다. 띄어 쓰면 폴더가 이미 있을 때 pytest가 그 폴더를 시험 경로로 보고 이 conftest를 읽기 전에
  옵션을 해석해 ``unrecognized arguments``로 끝난다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from motionlab_core.config import Tolerances, load_tolerances
from motionlab_core.contracts import MENAGERIE_COMMIT
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.recording import ResourceMeter, environment_info, new_run_id, utc_now, write_summary
from tests._asset_integrity import MENAGERIE_DIR, REPO_ROOT, diff_hashes, hash_tree


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def configs_dir(repo_root: Path) -> Path:
    return repo_root / "configs"


@pytest.fixture(scope="session")
def fixtures_dir(repo_root: Path) -> Path:
    return repo_root / "tests" / "fixtures"


@pytest.fixture(scope="session")
def menagerie_dir() -> Path:
    return MENAGERIE_DIR


@pytest.fixture(scope="session")
def tolerances() -> Tolerances:
    return load_tolerances()


@pytest.fixture(scope="session")
def default_scene_path(configs_dir: Path) -> Path:
    """기본 장면(바닥 + 베이스 원통) 정의 파일. 장면 로더(load_scene)가 생기면 이 경로로 읽는다."""
    return configs_dir / "scenes" / "default.yaml"


@pytest.fixture(scope="session", autouse=True)
def _menagerie_unchanged():
    """시험 세션 동안 원본 자산이 바뀌지 않았는지 확인한다.

    자산 폴더가 없으면(third_party/는 git에 없음) 비교하지 않는다. 자산 존재와 manifest 일치는
    tests/integration/test_asset_integrity.py가 따로 확인한다.
    """
    if not MENAGERIE_DIR.is_dir():
        yield
        return
    before = hash_tree()
    yield
    changes = diff_hashes(before, hash_tree())
    if changes:
        pytest.fail("original Menagerie assets changed during the test session: " + "; ".join(changes), pytrace=False)


# ---------------------------------------------------------------------------
# 시험 세션 기록 (--motionlab-record-dir)
# ---------------------------------------------------------------------------

# 실행 요약 열(contracts/run-config-and-records.md §summary.csv 열) 중 시험 세션에 해당하는 항목 + 시험 결과 수
SESSION_COLUMNS: tuple[str, ...] = (
    "run_id", "status", "error_code", "error_message", "started_at_utc", "ended_at_utc",
    "python_version", "platform", "mujoco_version", "numpy_version", "scipy_version", "pyyaml_version", "psutil_version",
    "git_commit", "git_dirty", "menagerie_commit",
    "wall_time_s", "cpu_user_s", "cpu_system_s", "rss_peak_mib", "rss_end_mib",
    "tests_passed", "tests_failed", "tests_errors", "tests_skipped",
)  # fmt: skip


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--motionlab-record-dir",
        default=None,
        metavar="DIR",
        help="write a test-session summary (pass/fail counts, wall time, CPU, memory) to DIR/<RunId>/summary.csv",
    )


def pytest_configure(config: pytest.Config) -> None:
    value = config.getoption("--motionlab-record-dir")
    if value:
        path = Path(value)
        if not path.is_absolute():
            path = Path(config.invocation_params.dir) / path
        config.pluginmanager.register(_SessionRecorder(path), "motionlab-session-recorder")


class _SessionRecorder:
    """세션 시작부터 끝까지 실행 시간·CPU·RSS를 재고 시험 결과 수를 센다."""

    def __init__(self, record_dir: Path) -> None:
        self.record_dir = record_dir
        self.run_id = new_run_id()
        self.started = utc_now()
        self.meter = ResourceMeter()
        self.counts = {"tests_passed": 0, "tests_failed": 0, "tests_errors": 0, "tests_skipped": 0}

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self.meter.sample()
        if report.when == "call":
            key = {"passed": "tests_passed", "failed": "tests_failed", "skipped": "tests_skipped"}[report.outcome]
        elif report.failed:  # setup·teardown 실패
            key = "tests_errors"
        elif report.skipped:  # setup에서 건너뜀
            key = "tests_skipped"
        else:
            return
        self.counts[key] += 1

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        code = pytest.ExitCode(exitstatus) if exitstatus in iter(pytest.ExitCode) else None
        status = {pytest.ExitCode.OK: "completed", pytest.ExitCode.INTERRUPTED: "interrupted"}.get(code, "failed")
        row = {
            "run_id": self.run_id,
            "status": status,
            "error_code": None if status == "completed" else (code.name if code is not None else str(exitstatus)),
            "started_at_utc": self.started,
            "ended_at_utc": utc_now(),
            "menagerie_commit": MENAGERIE_COMMIT,
            **environment_info(),
            **self.meter.finish(),
            **self.counts,
        }
        run_dir = self.record_dir / self.run_id
        try:
            try:
                run_dir.mkdir(parents=True, exist_ok=False)
            except OSError as exc:
                raise CoreError(ErrorCode.RECORD_WRITE_FAILED, f"cannot create {run_dir}: {exc}") from exc
            write_summary(run_dir / "summary.csv", row, SESSION_COLUMNS)
        except CoreError as exc:
            # 기록을 못 남겼으면 세션을 성공으로 보고하지 않는다(contracts/run-config-and-records.md §기록 실패)
            tw = session.config.get_terminal_writer()
            tw.line()
            tw.line(f"motionlab session record failed: {exc}", red=True)
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
            return
        tw = session.config.get_terminal_writer()
        tw.line()
        tw.line(f"motionlab session record: {run_dir / 'summary.csv'}")


@pytest.fixture
def replay_config_file(fixtures_dir, tmp_path):
    """실행 설정 fixture의 상대 입력 경로를 보존하고 출력만 임시 디렉터리로 보낸다."""
    def write(mode="physics", **overrides):
        fixture = fixtures_dir / "replay" / f"{mode}.yaml"
        lines = {}
        for line in fixture.read_text(encoding="utf-8").splitlines():
            key, value = line.split(": ", 1)
            lines[key] = (fixture.parent / value).resolve() if key in {"path", "collision_policy", "tolerances"} else value
        lines["output_dir"] = tmp_path / "records"
        lines.update(overrides)
        config = tmp_path / "replay.yaml"
        config.write_text("".join(f"{key}: {value}\n" for key, value in lines.items()), encoding="utf-8")
        return config

    return write
