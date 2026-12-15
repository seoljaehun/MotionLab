"""T018: 실제 Benchmark 원본 판독과 변환 재현 (spec SC-003, research R1·R2).

원본 저장소(``../robot-control-playground``)가 있을 때만 돈다. 없으면 사유와 함께 skip한다.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from motionlab_benchmark.convert import convert
from motionlab_benchmark.source import load_source

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH = REPO_ROOT / "benchmark" / "e01_v6"
SOURCE_YAML = BENCH / "source.yaml"
APPROVED_MANIFEST_SHA = "94b5543317f76210e8542416c3ed39659ed6adf3239f5db6d9e9d9ca01be9b6b"  # contracts/benchmark-trace.md


@pytest.fixture(scope="module")
def dataset():
    ds = load_source(SOURCE_YAML)
    if not ds.manifest_file.is_file():
        pytest.skip(f"Benchmark source repository not available: {ds.manifest_file}")
    return ds


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_real_manifest_sha(dataset):
    assert dataset.manifest_sha256 == APPROVED_MANIFEST_SHA
    assert _sha(dataset.manifest_file) == APPROVED_MANIFEST_SHA


def test_reconversion_equals_committed_files_and_source_unchanged(dataset, tmp_path):
    out = tmp_path / "e01_v6"
    result = convert(SOURCE_YAML, out)
    paths = [REPO_ROOT / p for p in result.file_hashes]
    assert any(p.name == "dataset-manifest.v6.lock.json" for p in paths)
    after = {str(p): _sha(p) for p in paths}
    assert after == {str(REPO_ROOT / p): sha for p, sha in result.file_hashes.items()}  # 실행 전후 같음

    assert (out / "cases.yaml").read_bytes() == (BENCH / "cases.yaml").read_bytes()
    new_scenes = sorted(p.name for p in (out / "scenes").glob("*.yaml"))
    old_scenes = sorted(p.name for p in (BENCH / "scenes").glob("*.yaml"))
    assert new_scenes == old_scenes
    for name in new_scenes:
        assert (out / "scenes" / name).read_bytes() == (BENCH / "scenes" / name).read_bytes(), name
