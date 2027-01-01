"""Shared paths, provenance and isolated process environment."""
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VARIANTS = ("base", "candidate")
SEED = 20261218
# Official Benchmark paths by path_id.
PATHS = {
    "open-space_long-move_ref": "benchmark/cases/open-space/long-move/reference.yaml",
    "single-obstacle_box-side-detour_ref": "benchmark/cases/single-obstacle/box-side-detour/reference.yaml",
    "single-obstacle_cylinder-detour_ref": "benchmark/cases/single-obstacle/cylinder-detour/reference.yaml",
    "single-obstacle_box-side-detour_direct": "benchmark/cases/single-obstacle/box-side-detour/direct.yaml",
    "cluttered-space_under-board-over-box_ref": "benchmark/cases/cluttered-space/under-board-over-box/reference.yaml",
}
# The three files the Core optimization changed. ``prepare.py --base-core-from`` restores them to an earlier commit.
OPTIMIZED_FILES = ("core/motionlab_core/collision.py", "core/motionlab_core/replay.py", "core/motionlab_core/transforms.py")
CONDITIONS = {
    "W-K-FREE": ("kinematic", "open-space_long-move_ref"),
    "W-K-BOX": ("kinematic", "single-obstacle_box-side-detour_ref"),
    "W-K-CYL": ("kinematic", "single-obstacle_cylinder-detour_ref"),
    "W-K-EDGE": ("kinematic", "single-obstacle_box-side-detour_direct"),
    "W-K-CLUT": ("kinematic", "cluttered-space_under-board-over-box_ref"),
    "W-P-FREE": ("physics", "open-space_long-move_ref"),
    "W-P-BOX": ("physics", "single-obstacle_box-side-detour_ref"),
    "W-P-CYL": ("physics", "single-obstacle_cylinder-detour_ref"),
    "W-P-CLUT": ("physics", "cluttered-space_under-board-over-box_ref"),
    "C-K-FREE": ("kinematic", "open-space_long-move_ref"),
    "C-K-CYL": ("kinematic", "single-obstacle_cylinder-detour_ref"),
    "C-P-FREE": ("physics", "open-space_long-move_ref"),
    "C-P-CYL": ("physics", "single-obstacle_cylinder-detour_ref"),
}


def batch_dir(batch):
    if not batch or Path(batch).name != batch or batch in (".", ".."):
        raise ValueError("batch must be a single directory name")
    return ROOT / "runs/perf" / batch


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tree_hashes(root, directories):
    return {
        str(path.relative_to(root)): sha(path)
        for directory in directories
        for path in sorted((root / directory).rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def variant_env(batch, variant):
    src = batch / "src" / variant
    return dict(os.environ, PYTHONPATH=os.pathsep.join(str(src / p) for p in ("core", "benchmark")),
                PYTHONDONTWRITEBYTECODE="1")


def environment_info():
    import psutil

    packages = {}
    for name in ("mujoco", "numpy", "scipy", "PyYAML", "psutil", "pytest"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = "미설치"

    def read(path):
        try:
            return Path(path).read_text().strip()
        except OSError:
            return "미측정"

    def windows_query(command):
        try:
            data = subprocess.check_output(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                stderr=subprocess.DEVNULL, timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return "미측정"
        for encoding in ("utf-8", "cp949"):  # Windows console output may use the local code page
            try:
                return data.decode(encoding).strip() or "미측정"
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", "replace").strip() or "미측정"

    cpuinfo = read("/proc/cpuinfo")
    cpu = next((line.split(":", 1)[1].strip() for line in cpuinfo.splitlines()
                if line.startswith("model name")), platform.processor())
    return {
        "interpreter": sys.executable, "python": platform.python_version(), "packages": packages,
        "platform": platform.platform(), "os": read("/etc/os-release"), "wsl": platform.release(),
        "cpu": cpu, "logical_cpus": os.cpu_count(), "affinity": psutil.Process().cpu_affinity(),
        "memory": psutil.virtual_memory()._asdict(), "swap": psutil.swap_memory()._asdict(),
        "load_average": os.getloadavg(),
        "power_mode": windows_query("powercfg /GETACTIVESCHEME"),
        "ac": windows_query("Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus"),
    }
