"""Persistent Warm worker bound to one source copy (contracts/perf-comparison.md §측정 경계).

Started by ``bench.py`` as ``worker.py <batch-id> <variant>`` with ``PYTHONPATH`` pointing at that copy only.
One JSON request per stdin line, one JSON response per stdout line. Ops:

- ``hello``: import location and versions. Start-up and import time is measured by the caller.
- ``replay``: one Warm request, timed with ``perf_counter_ns`` from ``load_replay_config`` entry until
  ``execute_replay`` returns. ``execute_replay`` closes the simulation and collects garbage before it returns,
  so the request's own resource cleanup is inside the timed span. Process CPU user/system and RSS are read just
  before and just after the span.
- ``rss``: current worker RSS.
- ``trim``: RSS before and after glibc ``malloc_trim(0)``; diagnostic only, sent just before ``quit``.
- ``quit``: stop.
"""
import json
import sys
import time

import psutil

from common import batch_dir

BATCH = batch_dir(sys.argv[1])
VARIANT = sys.argv[2]
PROC = psutil.Process()
_protocol = sys.stdout
sys.stdout = sys.stderr  # anything Core prints goes to the worker log, never into the protocol

import motionlab_core  # noqa: E402
from motionlab_core.replay_run import execute_replay, load_replay_config  # noqa: E402


def rss_kb():
    return PROC.memory_info().rss // 1024


def replay(config):
    before = PROC.cpu_times()
    rss_before = rss_kb()
    start = time.perf_counter_ns()
    result = execute_replay(load_replay_config(config))
    elapsed = time.perf_counter_ns() - start
    after = PROC.cpu_times()
    return {
        "elapsed_ns": elapsed,
        "cpu_user_s": max(0.0, after.user - before.user),
        "cpu_system_s": max(0.0, after.system - before.system),
        "rss_before_kb": rss_before,
        "rss_kb": rss_kb(),
        "run_dir": str(result.run_dir),
        "status": result.status,
        "error_code": result.error_code,
        "exit_code": int(result.status != "completed"),
    }


def hello():
    import mujoco
    import numpy

    core = str(motionlab_core.__file__)
    expected = str(BATCH / "src" / VARIANT) + "/"
    if not core.startswith(expected):
        raise RuntimeError(f"{VARIANT} imported Core outside its copy: {core}")
    return {"core_file": core, "pid": PROC.pid, "python": sys.version.split()[0], "executable": sys.executable,
            "mujoco": mujoco.__version__, "numpy": numpy.__version__, "rss_kb": rss_kb()}


def main():
    for line in sys.stdin:
        request = json.loads(line)
        op = request["op"]
        try:
            if op == "hello":
                response = hello()
            elif op == "replay":
                response = replay(request["config"])
            elif op == "rss":
                response = {"rss_kb": rss_kb()}
            elif op == "trim":
                import ctypes

                before = rss_kb()
                ctypes.CDLL("libc.so.6").malloc_trim(0)
                response = {"rss_before_trim_kb": before, "rss_after_trim_kb": rss_kb()}
            elif op == "quit":
                response = {}
            else:
                raise ValueError(f"unknown op {op!r}")
            response["ok"] = True
        except Exception as exc:  # noqa: BLE001 - the controller records every failure as an invalid run
            response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        _protocol.write(json.dumps(response) + "\n")
        _protocol.flush()
        if op == "quit":
            return


if __name__ == "__main__":
    main()
