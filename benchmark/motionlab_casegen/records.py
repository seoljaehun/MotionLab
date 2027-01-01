"""기록 파일 쓰기와 자동 판정 (data-model §CaseValidation, contracts/catalog-format.md §참조 경로, spec FR-019, FR-020).

- 실수는 float64를 그대로 복원하는 ``repr`` 표기로 쓴다(PyYAML은 ``repr``로 실수를 쓴다).
- ``auto_result``는 끝점·직접 연결 의도·Core 구간 검사·조밀 검증·최소 여유 거리·재로딩 재검증·기구학 재생만으로 정한다. 물리 결과는
  ``physics.acceptance``로 따로 둔다. 최소 여유 거리 기준(0.02 m, 경계 포함)에는 예외가 없다(research R14-1).
"""

from __future__ import annotations

import glob
import json
import math
import os
import shlex
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from motionlab_core.recording import environment_info, utc_now

__all__ = [
    "AUTO_CHECKS",
    "VALIDATION_SECTIONS",
    "auto_result",
    "dump_yaml",
    "meets_clearance",
    "ompl_version",
    "run_info",
    "write_path_file",
    "write_validation",
    "write_yaml",
]

VALIDATION_SECTIONS = (
    "identity", "endpoints", "direct", "search", "clearance", "path", "checks", "timing", "kinematic", "physics",
    "resources", "external_refs", "auto_result",
)
AUTO_CHECKS = ("endpoints", "direct_intent", "core", "dense", "clearance", "reload", "kinematic")


def meets_clearance(distance: float, threshold: float) -> bool:
    return math.isfinite(distance) and distance >= threshold


def auto_result(checks: Mapping[str, bool]) -> tuple[str, list[str]]:
    keys = set(checks)
    if keys != set(AUTO_CHECKS):
        raise ValueError(f"auto_result takes exactly {AUTO_CHECKS}; got extra {sorted(keys - set(AUTO_CHECKS))}, "
                         f"missing {sorted(set(AUTO_CHECKS) - keys)}")
    failed = [name for name in AUTO_CHECKS if checks[name] is not True]
    return ("FAIL" if failed else "PASS"), failed


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, np.ndarray):
        return _plain(value.tolist())
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    return value


def dump_yaml(data: Any) -> str:
    return yaml.safe_dump(_plain(data), allow_unicode=True, sort_keys=False, default_flow_style=None, width=120)


def write_yaml(path: Path, data: Any, header: str | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = dump_yaml(data)
    if header:
        text = "".join(f"# {line}\n" for line in header.splitlines()) + text
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_validation(path: Path, doc: Mapping[str, Any]) -> None:
    missing = [name for name in VALIDATION_SECTIONS if name not in doc]
    extra = [name for name in doc if name not in VALIDATION_SECTIONS]
    if missing or extra:
        raise ValueError(f"validation record sections: missing {missing}, unknown {extra}")
    write_yaml(path, {name: doc[name] for name in VALIDATION_SECTIONS},
               header="사례 검증 기록. 형식: specs/005-benchmark-case-generation/data-model.md §CaseValidation")


def write_path_file(
    path: Path,
    *,
    path_id: str,
    scene_ref: str,
    scene_id: str,
    purpose: str,
    waypoints: Any,
    times: Any | None,
    provenance: Mapping[str, Any],
) -> None:
    """기존 경로 파일 형식(``specs/002-benchmark-path-execution/contracts/path-format.md``)."""
    data: dict[str, Any] = {
        "path_id": path_id,
        "scene": scene_ref,
        "scene_id": scene_id,
        "purpose": purpose,
        "waypoints": [[float(v) for v in row] for row in np.asarray(waypoints, dtype=np.float64)],
    }
    if times is not None:
        data["times"] = [float(v) for v in np.asarray(times, dtype=np.float64)]
    data["provenance"] = dict(provenance)
    write_yaml(path, data)


def ompl_version() -> str:
    """설치된 conda 패키지 기록에서 OMPL 버전을 읽는다(``ompl`` 모듈은 버전을 알려 주지 않는다, research R2)."""
    for meta in sorted(glob.glob(os.path.join(sys.prefix, "conda-meta", "ompl-*.json"))):
        try:
            data = json.loads(Path(meta).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("name") == "ompl":
            return str(data.get("version", "unknown"))
    return "unknown"


def run_info(argv: Sequence[str] | None = None) -> dict[str, Any]:
    """실행 명령·환경·시각·Git 커밋(contracts/casegen-cli.md §공통 규칙)."""
    env = environment_info()
    return {
        "command": shlex.join(list(sys.argv if argv is None else argv)),
        "time_utc": utc_now(),
        "git_commit": env.get("git_commit"),
        "git_dirty": env.get("git_dirty"),
        "versions": {
            "python": env.get("python_version"),
            "mujoco": env.get("mujoco_version"),
            "numpy": env.get("numpy_version"),
            "ompl": ompl_version(),
        },
        "platform": env.get("platform"),
    }
