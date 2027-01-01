"""제작 도구 시험이 함께 쓰는 해석 기준 입력 (specs/005-benchmark-case-generation T019).

값과 근거는 ``tests/fixtures/benchmark-gen/README.md`` §해석 기준 장면과 후보에 있다.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

GEN_DIR = Path(__file__).resolve().parent / "fixtures" / "benchmark-gen"
SCENES = GEN_DIR / "scenes"
CANDIDATES = GEN_DIR / "candidates"

HOME = np.array([-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0])
PAN = np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0])

FLOOR_SWEEP_START = np.array([-1.5708, -0.6, 1.567, -3.3, -1.5708, 0.0])
FLOOR_SWEEP_GOAL = np.array([-1.5708, -0.6, 1.567, 0.8, -1.5708, 0.0])
SELF_SWEEP_START = np.array([-1.57, -0.49, -0.56, 1.12, -3.8, 0.0])
SELF_SWEEP_GOAL = np.array([-1.57, -0.49, -0.56, 1.12, -1.8, 0.0])


def copy_workspace(tmp_path: Path) -> Path:
    """``candidates/``와 ``scenes/``를 같은 배치로 복사한다. 명령이 후보 폴더에 작업 기록을 쓰기 때문이다."""
    root = tmp_path / "benchmark-gen"
    shutil.copytree(CANDIDATES, root / "candidates")
    shutil.copytree(SCENES, root / "scenes")
    return root
