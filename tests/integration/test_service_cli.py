"""T022: 서비스 CLI의 시작·종료 코드 (specs/003-windows-integration/contracts/service.md §CLI)."""

import os
import signal
import socket
import subprocess
import sys
from contextlib import contextmanager

import pytest
import yaml

from tests._service_fixture import app_client


@pytest.fixture
def write_config(configs_dir, tmp_path):
    """Copy the packaged service config next to temporary output, on a free port."""
    def write(**overrides):
        source = configs_dir / "service" / "default.yaml"
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
        for key in ("collision_policy", "tolerances"):
            data[key] = str((source.parent / data[key]).resolve())
        for key in ("scene_dirs", "path_dirs"):
            data[key] = [str((source.parent / value).resolve()) for value in data[key]]
        del data["benchmark"]
        with socket.create_server(("127.0.0.1", 0)) as probe:
            data["port"] = probe.getsockname()[1]
        data["output_dir"] = str(tmp_path / "records")
        path = tmp_path / "service.yaml"
        path.write_text(yaml.safe_dump({**data, **overrides}), encoding="utf-8")
        return path

    return write


@contextmanager
def service(repo_root, config):
    environment = {**os.environ, "PYTHONPATH": str(repo_root / "core")}
    process = subprocess.Popen([sys.executable, "-m", "motionlab_core.service", "--config", str(config)],
                               cwd=repo_root, env=environment, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate()


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT])
def test_signal_ends_normally_and_frees_the_port(repo_root, write_config, signum):
    config = write_config()
    port = yaml.safe_load(config.read_text(encoding="utf-8"))["port"]
    for _ in range(2):
        with service(repo_root, config) as process:
            assert process.stdout.readline() == f"listening on 127.0.0.1:{port}\n"
            with app_client(port) as app:
                app.hello()
                app.expect("welcome")
                process.send_signal(signum)
                assert process.wait(timeout=10) == 0


@pytest.mark.parametrize("overrides", [
    dict(heartbeat_s=-1), dict(initial_scene="scene/none"), dict(collision_policy="missing.yaml"),
], ids=["setting", "scene", "policy"])
def test_invalid_start_exits_with_2(repo_root, write_config, overrides):
    with service(repo_root, write_config(**overrides)) as process:
        output, error = process.communicate(timeout=30)
        assert (process.returncode, output) == (2, "")
        assert "[" in error and "Traceback" not in error


def test_unreadable_initial_scene_exits_with_2(repo_root, write_config, tmp_path):
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "bad.yaml").write_text("name: bad\n", encoding="utf-8")
    config = write_config(scene_dirs=[str(tmp_path / "scenes")], initial_scene="scene/bad")
    with service(repo_root, config) as process:
        _, error = process.communicate(timeout=30)
        assert process.returncode == 2 and "INVALID_SCENE" in error


def test_tolerances_without_the_windows_group_exit_with_2(repo_root, configs_dir, write_config, tmp_path):
    """Headless runs accept such a file, but the app needs these values to connect."""
    data = yaml.safe_load((configs_dir / "validation" / "tolerances.yaml").read_text(encoding="utf-8"))
    del data["windows"]
    path = tmp_path / "tolerances.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with service(repo_root, write_config(tolerances=str(path))) as process:
        output, error = process.communicate(timeout=30)
        assert (process.returncode, output) == (2, "")
        assert "INVALID_CONFIG" in error and "windows" in error and "Traceback" not in error


def test_port_in_use_exits_with_2(repo_root, write_config):
    with socket.create_server(("127.0.0.1", 0)) as taken:
        port = taken.getsockname()[1]
        with service(repo_root, write_config(port=port)) as process:
            _, error = process.communicate(timeout=30)
            assert process.returncode == 2 and str(port) in error
