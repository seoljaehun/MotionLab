"""T050: 종료, 단절과 오류 뒤의 자원 정리 (specs/003-windows-integration/contracts/service.md §CLI, spec SC-010)."""

import gc
import os
import threading
from dataclasses import replace

import pytest

from motionlab_core.errors import CoreError
from tests._service_fixture import app_client, running_server
from tests.integration.test_service_disconnect import (  # noqa: F401  (parts is a fixture)
    connected,
    leave,
    logged,
    parts,
    start_running,
    wait_for,
    wait_paused,
)
from tests.integration.test_service_runs import command, observed


def open_files():
    """Targets of every open descriptor: files, sockets, eventfds."""
    targets = []
    for name in os.listdir("/proc/self/fd"):
        try:
            targets.append(os.readlink(f"/proc/self/fd/{name}"))
        except FileNotFoundError:
            pass  # the listing's own descriptor
    return sorted(targets)


def service_threads():
    return [thread.name for thread in threading.enumerate() if thread.name.startswith("motionlab-")]


def normal(server, monkeypatch):
    with connected(server) as app:
        app.send("bye", reason="APP_CLOSED")
        app.expect_closed()


def stopped_while_connected(server, monkeypatch):
    with connected(server):
        server.stop()


def lost(server, monkeypatch):
    for reason in ("TCP_CLOSED", "TIMEOUT"):
        with connected(server) as app:
            leave(app, reason)
            wait_for(lambda: server._holder is None)


def lost_during_the_handshake(server, monkeypatch):
    with app_client(server.port) as app:
        app.hello(server.base_model.sha256)
        app.expect("welcome")


def failed_command(server, monkeypatch):
    with connected(server) as app:
        start_running(app)
        with monkeypatch.context() as patch:
            patch.setattr(server.session, "apply", fail)
            command(app, "pause")
            while (message := app.receive()[0])["type"] != "error":
                pass
            assert message["code"] == "INTERNAL_ERROR"
            app.expect_closed()
        wait_paused(server)
    assert observed(server.session)["execution"]["pause_cause"] == "CONNECTION_LOST"


def failed_state(server, monkeypatch):
    with connected(server) as app:
        start_running(app)
        with monkeypatch.context() as patch:
            patch.setattr(server.session, "snapshot", fail)
            wait_paused(server)


def fail(*args):
    raise RuntimeError("injected")


def running(server, monkeypatch):
    with connected(server) as app:
        start_running(app)
        server.stop()


def paused(server, monkeypatch):
    with connected(server) as app:
        start_running(app)
    wait_paused(server)


@pytest.mark.parametrize("scenario", [
    normal, stopped_while_connected, lost, lost_during_the_handshake, failed_command, failed_state, running, paused,
], ids=lambda scenario: scenario.__name__)
def test_nothing_is_left_and_the_port_is_free(parts, tmp_path, monkeypatch, scenario):  # noqa: F811
    config, catalog, model = parts
    config = replace(config, output_dir=tmp_path / "runs")
    gc.collect()
    before = open_files()
    port = 0
    for _ in range(2):
        with running_server(config, catalog, model, port) as server:
            port = server.port
            simulation = server.session.simulation
            scenario(server, monkeypatch)
        assert service_threads() == []
        with pytest.raises(CoreError):
            simulation.joint_state()
        result = server.session.last_result
        if scenario in (failed_command, failed_state):
            assert ("DISCONNECTED", "INTERNAL_ERROR") in logged(result)
        if scenario in (failed_command, failed_state, running, paused):
            assert (result["status"], result["stop_reason"]) == ("STOPPED", "CLOSED")
            assert logged(result)[-1][0] == "END"
        gc.collect()
        assert open_files() == before
