"""T013: 합성 Benchmark 원본(tests/fixtures/benchmark/source/)의 변형을 만드는 도구.

원본 fixture를 임시 폴더로 복사한 뒤 한 곳을 고치고, 바뀐 파일의 SHA-256을 manifest와 ``source.yaml``에 다시 맞춘다.
"SHA 불일치" 변형만 일부러 맞추지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "benchmark" / "source"
REPO_ROOT = Path(__file__).resolve().parents[1]

DEV_CLEAR = "DEV-FIX-CLEAR-simple"
DEV_NEAR = "DEV-FIX-NEAR-simple"
SCREEN = "SCREEN-FIX-simple"
EDGE = "EDGE-HIT-OBS-fixture"
NEAR = "NEAR-CONTACT-SELF-fixture"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, obj: Any) -> None:
    path.write_bytes((json.dumps(obj, indent=1, sort_keys=True) + "\n").encode())


class SyntheticSource:
    """임시 폴더에 복사한 합성 원본. ``root``가 저장소 루트 역할을 한다(``manifest_path`` 기준)."""

    def __init__(self, tmp: Path) -> None:
        self.root = tmp
        self.dir = tmp / "src"
        shutil.copytree(FIXTURE_DIR, self.dir)
        self.source_yaml = self.dir / "source.yaml"
        text = self.source_yaml.read_text(encoding="utf-8")
        self.source_yaml.write_text(
            text.replace("tests/fixtures/benchmark/source/manifest.json", "src/manifest.json"), encoding="utf-8"
        )

    @property
    def manifest(self) -> Path:
        return self.dir / "manifest.json"

    def perf_file(self, scene_id: str) -> Path:
        return self.dir / "performance" / f"{scene_id}.json"

    @property
    def functional_file(self) -> Path:
        return self.dir / "functional.json"

    def edit_json(self, path: Path, change: Callable[[Any], None], *, fix_hash: bool = True) -> None:
        """``path``의 JSON을 ``change``로 고친다. ``fix_hash``면 manifest의 그 파일 SHA-256과 manifest SHA를 다시 맞춘다."""
        obj = json.loads(path.read_text())
        change(obj)
        _write_json(path, obj)
        if fix_hash:
            rel = path.relative_to(self.dir).as_posix()
            new = sha256(path)

            def update(m: dict) -> None:
                for row in m["performance_records"] + m["functional_records"]:
                    if row["source"]["path"] == rel:
                        row["source"]["sha256"] = new

            self.edit_manifest(update)

    def edit_manifest(self, change: Callable[[dict], None], *, fix_hash: bool = True) -> None:
        m = json.loads(self.manifest.read_text())
        change(m)
        _write_json(self.manifest, m)
        if fix_hash:
            self.set_manifest_sha(sha256(self.manifest))

    def set_manifest_sha(self, value: str) -> None:
        lines = self.source_yaml.read_text(encoding="utf-8").splitlines()
        out = [f'manifest_sha256: "{value}"' if line.startswith("manifest_sha256:") else line for line in lines]
        self.source_yaml.write_text("\n".join(out) + "\n", encoding="utf-8")

    def edit_perf_scene(self, scene_id: str, change: Callable[[dict], None]) -> None:
        self.edit_json(self.perf_file(scene_id), lambda raw: change(raw["scene"]))

    def edit_functional(self, case_id: str, change: Callable[[dict], None]) -> None:
        def update(cases: list) -> None:
            for case in cases:
                if case["case_id"] == case_id:
                    change(case)

        self.edit_json(self.functional_file, update)
