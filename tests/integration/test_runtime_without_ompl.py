"""T014: OMPL 없이 실행 구성요소가 동작하는지 (specs/005-benchmark-case-generation research R3, spec FR-011, SC-009).

``ompl``과 ``motionlab_casegen`` import를 막은 하위 프로세스에서 서비스 설정·목록을 읽고, 시험 카탈로그 사례를 로드해
참조 경로를 기구학적으로 재생하고, 서비스 CLI를 시작해 연결 확인까지 한다. 정적 import 검사는 tests/unit/test_dependency_direction.py.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

BLOCK = '''
import importlib.abc, sys
class _Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.partition(".")[0] in ("ompl", "motionlab_casegen"):
            raise ImportError(f"{name} is blocked in this test")
        return None
sys.meta_path.insert(0, _Block())
'''

SCRIPT = BLOCK + '''
import json, socket
from dataclasses import replace
from pathlib import Path

try:
    import ompl  # noqa: F401
    blocked = False
except ImportError:
    blocked = True

from motionlab_core.service.catalog import load_catalog
from motionlab_core.service.config import BenchmarkConfig, load_service_config
from motionlab_core.service import runs
from motionlab_core.service.session import Session

root = Path(sys.argv[1])
runs.REALTIME_FACTOR = None
config = replace(load_service_config(), output_dir=Path(sys.argv[2]),
                 benchmark=BenchmarkConfig(root / "catalog.yaml", root / "review.yaml", show_review=True))
catalog = load_catalog(config)
with Session(config, catalog) as session:
    session.apply("select_scene", dict(key="case/single-obstacle/arc-detour"))
    session.apply("start", dict(path_id="single-obstacle_arc-detour_ref", mode="KINEMATIC"))
    session._run.join()
    session._settle()
    result = session.last_result
print(json.dumps(dict(blocked=blocked, errors=[s.key for s in catalog.scenes if s.error],
                      outcome=result["outcome"], status=result["status"],
                      loaded=sorted(m for m in sys.modules if m.partition(".")[0] in ("ompl", "motionlab_casegen")))))
'''


def _env(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(str(repo_root / p) for p in ("core", "benchmark", "visualization", "."))
    return env


def test_case_load_and_kinematic_replay_without_ompl(repo_root: Path, fixtures_dir: Path, tmp_path: Path):
    done = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(fixtures_dir / "benchmark-gen" / "catalogs"), str(tmp_path)],
        env=_env(repo_root), capture_output=True, text=True, timeout=300, check=False,
    )
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    assert report == dict(blocked=True, errors=[], outcome="VALID", status="COMPLETED", loaded=[])


def test_service_cli_starts_without_ompl(repo_root: Path, tmp_path: Path):
    """서비스 CLI가 기본 설정(빈 공식 카탈로그)으로 시작해 연결 대기에 들어가는지 본다."""
    import socket

    import yaml

    source = repo_root / "configs" / "service" / "default.yaml"
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    for key in ("collision_policy", "tolerances"):
        data[key] = str((source.parent / data[key]).resolve())
    for key in ("scene_dirs", "path_dirs"):
        data[key] = [str((source.parent / value).resolve()) for value in data[key]]
    for key in ("catalog", "review"):
        data["benchmark"][key] = str((source.parent / data["benchmark"][key]).resolve())
    with socket.create_server(("127.0.0.1", 0)) as probe:
        data["port"] = probe.getsockname()[1]
    data["output_dir"] = str(tmp_path / "records")
    config = tmp_path / "service.yaml"
    config.write_text(yaml.safe_dump(data), encoding="utf-8")

    script = BLOCK + "import sys\nfrom motionlab_core.service.__main__ import main\nsys.exit(main(sys.argv[1:]))\n"
    process = subprocess.Popen([sys.executable, "-c", script, "--config", str(config)], env=_env(repo_root),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        deadline_lines = []
        for line in process.stdout:  # 서버가 듣기 시작했다고 알릴 때까지
            deadline_lines.append(line)
            if str(data["port"]) in line:
                break
        with socket.create_connection(("127.0.0.1", data["port"]), timeout=10):
            pass
    finally:
        process.terminate()
        output = process.communicate(timeout=30)[0]
    assert process.returncode == 0, "".join(deadline_lines) + output
    assert "blocked" not in output.lower(), output
