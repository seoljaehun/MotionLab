"""T060: 활성 실행 참조의 E01 0건과 과거 증거 보존 (specs/005-benchmark-case-generation FR-035, FR-037, SC-006).

범위는 research R13이다. 과거 도구의 시험과 측정 재현 도구는 E01을 계속 쓰므로 아래에 이름을 적어 뺀다.
"""

from __future__ import annotations

import hashlib
import re

import pytest

from tests._asset_integrity import REPO_ROOT

PRESERVED_LIST = REPO_ROOT / "specs/005-benchmark-case-generation/validation/e01-preserved.sha256"
PRESERVED_DIRS = ("benchmark/e01_v6", "benchmark/motionlab_benchmark")
ACTIVE = ("configs", "core", "visualization", "benchmark", "tests")
EXCLUDED = (
    *PRESERVED_DIRS,
    "tests/perf",  # 측정 재현 도구
    "tests/_benchmark_fixture.py", "tests/fixtures/benchmark",  # 과거 도구 시험의 입력
    "tests/unit/test_benchmark_clearance.py", "tests/unit/test_benchmark_convert.py",
    "tests/unit/test_benchmark_source.py", "tests/integration/test_benchmark_artifacts.py",
    "tests/integration/test_benchmark_revalidate.py", "tests/integration/test_benchmark_source_real.py",
    "tests/unit/test_e01_active_refs.py",  # 찾는 문자열을 담은 이 파일
)
TEXT = {".py", ".yaml", ".yml", ".json", ".md", ".csv", ".toml", ".txt", ".xml"}
E01_PATH_IDS = sorted(file.stem for file in (REPO_ROOT / "benchmark/e01_v6/paths").glob("*.yaml"))
E01 = re.compile(r"e01_v6|\b(?:DEV|EDGE|NEAR|INVALID)-[A-Za-z0-9]|" + "|".join(map(re.escape, E01_PATH_IDS)))


def _active_files():
    for top in ACTIVE:
        for file in sorted((REPO_ROOT / top).rglob("*")):
            name = file.relative_to(REPO_ROOT).as_posix()
            excluded = any(name == item or name.startswith(item + "/") for item in EXCLUDED)
            if file.is_file() and file.suffix in TEXT and not excluded:
                yield name, file


def _active_text(name, file):
    text = file.read_text(encoding="utf-8")
    if name == "benchmark/README.md":  # 사용 절차만 활성 범위다. 과거 증거의 위치 안내는 남긴다
        text, heading, _ = text.partition("\n## 과거 증거\n")
        assert heading
    return text


def test_the_search_covers_the_active_files():
    names = {name for name, _ in _active_files()}
    assert {"configs/service/default.yaml", "core/motionlab_core/service/catalog.py", "benchmark/catalog.yaml",
            "benchmark/review.yaml", "benchmark/README.md", "visualization/motionlab_viewer/presenter.py",
            "tests/windows/win_execution.py", "tests/integration/test_replay_benchmark_paths.py"} <= names
    assert len(E01_PATH_IDS) == 14
    assert all((REPO_ROOT / item).exists() for item in EXCLUDED)


@pytest.mark.parametrize("text", ["benchmark/e01_v6/paths", "case/DEV-OBS-BOX-simple", "EDGE-HIT-OBS-simple",
                                  "NEAR-CONTACT-SELF", "INVALID-GOAL-bounds", "dev-obs-box-simple-via-1"])
def test_the_search_finds_e01_names(text):
    assert E01.search(text)


def test_active_files_do_not_refer_to_e01():
    found = [f"{name}:{number}: {line.strip()[:120]}" for name, file in _active_files()
             for number, line in enumerate(_active_text(name, file).splitlines(), 1) if E01.search(line)]
    assert not found, "\n".join(found)


def test_past_evidence_is_unchanged():
    recorded = dict(reversed(line.split("  ", 1)) for line in PRESERVED_LIST.read_text(encoding="utf-8").splitlines())
    present = {file.relative_to(REPO_ROOT).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
               for top in PRESERVED_DIRS for file in (REPO_ROOT / top).rglob("*")
               if file.is_file() and "__pycache__" not in file.parts}
    present.pop("benchmark/e01_v6/README.md")  # 005 T059에서 더한 과거 증거 표시
    assert present == recorded
