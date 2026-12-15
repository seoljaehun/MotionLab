"""T003: 의존 방향 (research R15, docs/requirements.md FR-001).

core(`core/motionlab_core/`)는 Benchmark 패키지(`motionlab_benchmark`)를 import하지 않는다.
주석·docstring의 언급에 걸리지 않도록 소스를 `ast`로 읽어 import 문만 검사한다.
"""

from __future__ import annotations

import ast
from pathlib import Path

import motionlab_benchmark

REPO_ROOT = Path(__file__).resolve().parents[2]
CORE_DIR = REPO_ROOT / "core" / "motionlab_core"
FORBIDDEN = "motionlab_benchmark"


def _imported_modules(tree: ast.AST) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.append((node.lineno, node.module))
    return found


def _is_forbidden(module: str) -> bool:
    return module == FORBIDDEN or module.startswith(FORBIDDEN + ".")


def test_core_sources_exist() -> None:
    assert sorted(CORE_DIR.rglob("*.py")), f"core 소스를 찾지 못함: {CORE_DIR}"


def test_core_does_not_import_benchmark() -> None:
    violations = []
    for path in sorted(CORE_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        violations.extend(
            f"{path.relative_to(REPO_ROOT)}:{lineno} imports {module}"
            for lineno, module in _imported_modules(tree)
            if _is_forbidden(module)
        )
    assert not violations, "core가 Benchmark 패키지를 import함:\n" + "\n".join(violations)


def test_benchmark_package_importable_from_pytest_path() -> None:
    # T001: pytest pythonpath에 benchmark가 들어가 있어야 한다.
    assert motionlab_benchmark.__file__ is not None
    assert Path(motionlab_benchmark.__file__).resolve().parent.parent == REPO_ROOT / "benchmark"
