"""T003: 의존 방향 (research R15, docs/requirements.md FR-001).

core(`core/motionlab_core/`)는 Benchmark 패키지(`motionlab_benchmark`)를 import하지 않는다.
주석·docstring의 언급에 걸리지 않도록 소스를 `ast`로 읽어 import 문만 검사한다.

005 T014(research R3, spec FR-011·SC-009): Core·통신·Viewer는 OMPL(`ompl`)과 오프라인 제작 도구(`motionlab_casegen`)를
import하지 않는다. 실행 중 분리는 tests/integration/test_runtime_without_ompl.py가 확인한다.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

import motionlab_benchmark

REPO_ROOT = Path(__file__).resolve().parents[2]
CORE_DIR = REPO_ROOT / "core" / "motionlab_core"
FORBIDDEN = "motionlab_benchmark"
PROTOCOL_DIR = REPO_ROOT / "core" / "motionlab_protocol"
VIEWER_DIR = REPO_ROOT / "visualization" / "motionlab_viewer"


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


def _source_imports(paths: Iterable[Path]) -> Iterator[tuple[str, str]]:
    for path in sorted(paths):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for lineno, module in _imported_modules(tree):
            root = module.partition(".")[0]
            location = f"{path.relative_to(REPO_ROOT)}:{lineno} imports {module}"
            yield root, location


def test_protocol_imports_only_standard_library_and_itself() -> None:
    assert (PROTOCOL_DIR / "__init__.py").is_file()
    allowed = sys.stdlib_module_names | {"motionlab_protocol"}
    violations = [
        location
        for root, location in _source_imports(PROTOCOL_DIR.rglob("*.py"))
        if root not in allowed
    ]
    assert not violations, "motionlab_protocol의 외부 의존성:\n" + "\n".join(violations)


def test_core_does_not_import_viewer_or_qt() -> None:
    violations = [
        location
        for root, location in _source_imports(CORE_DIR.rglob("*.py"))
        if root in {"motionlab_viewer", "visualization", "PySide6"}
    ]
    assert not violations, "motionlab_core의 Viewer 또는 Qt 의존성:\n" + "\n".join(violations)


def test_viewer_does_not_import_core() -> None:
    assert (VIEWER_DIR / "__init__.py").is_file()
    violations = [
        location
        for root, location in _source_imports(VIEWER_DIR.rglob("*.py"))
        if root == "motionlab_core"
    ]
    assert not violations, "motionlab_viewer의 Core 의존성:\n" + "\n".join(violations)


def test_headless_viewer_modules_do_not_import_qt_or_mujoco() -> None:
    paths = (VIEWER_DIR / name for name in ("connection.py", "presenter.py", "settings.py"))
    violations = [
        location
        for root, location in _source_imports(path for path in paths if path.is_file())
        if root in {"PySide6", "mujoco"}
    ]
    assert not violations, "Viewer의 headless 모듈에 Qt 또는 MuJoCo 의존성:\n" + "\n".join(violations)


OFFLINE_ONLY = {"ompl", "motionlab_casegen"}  # 005 research R3: 오프라인 제작 도구 전용


def test_runtime_packages_do_not_import_offline_tools() -> None:
    for directory in (CORE_DIR, PROTOCOL_DIR, VIEWER_DIR):
        assert sorted(directory.rglob("*.py")), directory
    violations = [
        location
        for directory in (CORE_DIR, PROTOCOL_DIR, VIEWER_DIR)
        for root, location in _source_imports(directory.rglob("*.py"))
        if root in OFFLINE_ONLY
    ]
    assert not violations, "실행 구성요소의 OMPL·제작 도구 의존성:\n" + "\n".join(violations)


def test_offline_import_check_finds_violations(tmp_path: Path) -> None:
    """검사 자체가 import 문을 찾는지(주석·문자열은 무시) 확인한다."""
    sample = tmp_path / "sample.py"
    sample.write_text("# import ompl\nimport os\nfrom ompl import base\nimport motionlab_casegen.planning as p\n"
                      "text = 'import ompl'\n", encoding="utf-8")
    roots = [module.partition(".")[0] for _, module in _imported_modules(ast.parse(sample.read_text()))]
    assert [r for r in roots if r in OFFLINE_ONLY] == ["ompl", "motionlab_casegen"]
