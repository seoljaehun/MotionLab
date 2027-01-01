"""Run Windows unittest cases against an Ubuntu Core managed by WSL."""

import argparse
import csv
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

WINDOWS_REPO = Path(__file__).resolve().parents[2]
DEFAULT_DISTRO = "Ubuntu-24.04"
DEFAULT_PYTHON = "/home/seolj/miniforge3/envs/motionlab/bin/python"
DEFAULT_SERVICE_CONFIG = "tests/windows/service.yaml"  # the test Benchmark catalog


class WindowsContext:
    def __init__(self, distro: str, python: str, wsl_repo: str, summary_path: Path):
        self.run_dir = summary_path.parent
        self.command = ["wsl.exe", "--distribution", distro, "--cd", wsl_repo, "--exec", python]
        self.summary_path = summary_path

    def tolerances(self, config_path: str = "configs/validation/tolerances.yaml") -> dict:
        result = subprocess.run(
            [*self.command, "tests/windows/run.py", "--dump-tolerances", config_path],
            check=True, capture_output=True, text=True, encoding="utf-8", timeout=15,
        )
        return json.loads(result.stdout)

    def compare_with_headless(self, run_dir: str) -> dict:
        """Repeat a recorded run on Ubuntu without the app and compare its judgement and records."""
        result = subprocess.run([*self.command, "tests/windows/run.py", "--compare-run", run_dir],
                                check=True, capture_output=True, text=True, encoding="utf-8", timeout=120)
        return json.loads(result.stdout)

    def measure(self, test_id: str, name: str, value: float, unit: str) -> None:
        with self.summary_path.open("a", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerow((test_id, name, value, unit))

    @contextmanager
    def start_core(self, initial_scene: str, config_path: str = DEFAULT_SERVICE_CONFIG):
        """Give the test the listening port and stop Core when the context exits."""
        command = [*self.command, "tests/windows/run.py", "--core-child", config_path, initial_scene]
        with subprocess.Popen(command, text=True, encoding="utf-8", stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as process:
            ready: queue.Queue[int | None] = queue.Queue()

            def read_output() -> None:
                for line in process.stdout:
                    print(line, end="", flush=True)
                    if match := re.fullmatch(r"listening on 127\.0\.0\.1:(\d+)\s*", line):
                        ready.put(int(match[1]))
                ready.put(None)

            log_reader = threading.Thread(target=read_output, daemon=True)
            log_reader.start()
            try:
                try:
                    port = ready.get(timeout=20)
                except queue.Empty as exc:
                    raise TimeoutError("Core did not report a listening port") from exc
                if port is None:
                    raise RuntimeError("Core exited before listening")
                yield port
            finally:
                process.stdin.close()
                try:
                    exit_code = process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                    raise
                finally:
                    log_reader.join(timeout=1)
            if exit_code != 0:
                raise RuntimeError(f"Core exited with status {exit_code}")


class _WindowsResult(unittest.TextTestResult):
    def __init__(self, *args, context: WindowsContext, **kwargs):
        super().__init__(*args, **kwargs)
        self.context = context

    def startTest(self, test):
        test.windows = self.context
        super().startTest(test)


def _from_wsl(path: Path, initial_scene: str) -> int:
    """Start the actual service, translating Windows process closure into SIGTERM."""
    import yaml

    from motionlab_core.service.config import load_service_config

    resolved = load_service_config(path)
    config = asdict(resolved)
    config["initial_scene"] = initial_scene
    for field in ("collision_policy", "tolerances", "output_dir"):
        config[field] = str(getattr(resolved, field))
    for field in ("scene_dirs", "path_dirs"):
        config[field] = [str(item) for item in getattr(resolved, field)]
    if resolved.benchmark is not None:
        for field in ("catalog", "review"):
            value = getattr(resolved.benchmark, field)
            config["benchmark"][field] = None if value is None else str(value)
    else:
        del config["benchmark"]

    with tempfile.TemporaryDirectory(prefix="motionlab-windows-") as directory:
        override = Path(directory) / "service.yaml"
        override.write_text(yaml.safe_dump(config), encoding="utf-8")
        command = [sys.executable, "-u", "-m", "motionlab_core.service", "--config", str(override)]
        with subprocess.Popen(command, stdin=subprocess.DEVNULL) as core:
            def watch_stdin() -> None:
                sys.stdin.read()
                if core.poll() is None:
                    core.terminate()
                    try:
                        core.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        core.kill()

            threading.Thread(target=watch_stdin, daemon=True).start()
            return core.wait()


def _compare_run(run_dir: Path) -> dict:
    from dataclasses import replace

    from motionlab_core.replay_run import execute_replay, load_replay_config

    def rows(path: Path) -> list[dict]:
        with path.open(newline="", encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    with tempfile.TemporaryDirectory(prefix="motionlab-headless-") as directory:
        config = replace(load_replay_config(run_dir / "config.yaml"), output_dir=Path(directory))
        headless = execute_replay(config).run_dir
        tables = ("samples.csv",) if config.mode.value == "KINEMATIC" else ("timeseries.csv", "contacts.csv")
        judged = ("status", "stop_reason", "verdict", "acceptance", "acceptance_reasons")
        shown, expected = rows(run_dir / "summary.csv")[0], rows(headless / "summary.csv")[0]
        return dict(
            headless={key: expected[key] for key in judged}, recorded={key: shown[key] for key in judged},
            different_tables=[name for name in tables
                              if (run_dir / name).read_bytes() != (headless / name).read_bytes()],
            realtime_ratio=float(rows(run_dir / "events.csv")[-1]["reason"].split("realtime_ratio=")[1]),
        )


def _wsl_main(args) -> int:
    core_path = str(WINDOWS_REPO / "core")
    sys.path.insert(0, core_path)
    os.environ["PYTHONPATH"] = os.pathsep.join(
        filter(None, (core_path, os.environ.get("PYTHONPATH")))
    )
    if args.dump_tolerances is not None:
        from motionlab_core.config import load_tolerances

        print(json.dumps(asdict(load_tolerances(args.dump_tolerances))))
        return 0
    if args.compare_run is not None:
        print(json.dumps(_compare_run(Path(args.compare_run))))
        return 0
    config, initial_scene = args.core_child
    return _from_wsl(Path(config), initial_scene)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--distribution", default=DEFAULT_DISTRO)
    parser.add_argument("--wsl-python", default=DEFAULT_PYTHON)
    parser.add_argument("--wsl-repo", default="/home/seolj/Workspace/projects/MotionLab")
    parser.add_argument("--pattern", default="win_*.py", help="test files to run")
    internal = parser.add_mutually_exclusive_group()
    internal.add_argument("--dump-tolerances")
    internal.add_argument("--compare-run")
    internal.add_argument("--core-child", nargs=2, metavar=("CONFIG", "INITIAL_SCENE"))
    args = parser.parse_args()
    if any(value is not None for value in (args.dump_tolerances, args.compare_run, args.core_child)):
        return _wsl_main(args)

    sys.path[:0] = [str(WINDOWS_REPO), str(WINDOWS_REPO / "core"), str(WINDOWS_REPO / "visualization")]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    run_dir = WINDOWS_REPO / "runs" / "windows" / run_id
    run_dir.mkdir(parents=True)
    summary_path = run_dir / "summary.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerow(("test", "measurement", "value", "unit"))
    context = WindowsContext(args.distribution, args.wsl_python, args.wsl_repo, summary_path)
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent), pattern=args.pattern)
    if suite.countTestCases() == 0:
        print("No Windows unittest cases have been defined.", file=sys.stderr)
        return 2
    runner = unittest.TextTestRunner(
        verbosity=2, resultclass=lambda *args, **kwargs: _WindowsResult(*args, context=context, **kwargs),
    )
    return 0 if runner.run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
