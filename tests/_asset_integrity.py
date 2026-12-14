"""원본 Menagerie 자산 sha256 계산 도구(시험 전용).

manifest: tests/fixtures/menagerie_sha256.json (원본 27개 파일, specs/001-core-foundation/research.md R2).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MENAGERIE_DIR = REPO_ROOT / "third_party" / "menagerie"
MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "menagerie_sha256.json"


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def hash_tree(root: Path = MENAGERIE_DIR) -> dict[str, str]:
    """root 아래 모든 파일의 ``{상대 경로(posix): sha256}``."""
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def diff_hashes(expected: dict[str, str], actual: dict[str, str]) -> list[str]:
    """차이 설명 목록. 같으면 빈 목록."""
    out = [f"missing: {k}" for k in sorted(expected.keys() - actual.keys())]
    out += [f"added: {k}" for k in sorted(actual.keys() - expected.keys())]
    out += [f"changed: {k}" for k in sorted(expected.keys() & actual.keys()) if expected[k] != actual[k]]
    return out
