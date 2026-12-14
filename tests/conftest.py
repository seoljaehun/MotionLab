"""공통 시험 fixture.

- 저장소 경로
- 허용차 표: configs/validation/tolerances.yaml (허용차는 이 파일에서만 읽는다, tasks.md Tests 규칙)
- 기본 장면 정의 파일
- 원본 자산 보호: 시험 세션 시작과 끝의 sha256을 비교해 바뀌었으면 실패(헌법 II, T015)
"""

from __future__ import annotations

from pathlib import Path

import pytest

from motionlab_core.config import Tolerances, load_tolerances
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
