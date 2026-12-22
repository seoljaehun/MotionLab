"""T048: 단절, 일시정지 유지와 재연결 (specs/003-windows-integration/contracts/protocol.md §단절, spec SC-006, FR-026)."""

import threading
import time
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime

import pytest
import yaml

from motionlab_core.service.base_model import build_base_model
from motionlab_core.service.catalog import load_catalog
from motionlab_core.service.config import load_service_config
from tests._service_fixture import app_client, running_server
from tests.integration.test_service_runs import (
    MODES,
    Q,
    TABLES,
    TIMEOUT,
    command,
    events,
    observed,
    run_control,
    until,
    wait_result,
)


@pytest.fixture(scope="module")
def parts(tmp_path_factory, fixtures_dir, configs_dir):
    """One analytic path that lasts several times ``timeout_s``."""
    folder = tmp_path_factory.mktemp("paths")
    data = yaml.safe_load((fixtures_dir / "paths/physics_short_pan.yaml").read_text(encoding="utf-8"))
    data.update(path_id="slow-pan", scene=str(configs_dir / "scenes/default.yaml"), times=[0.0, 2.5])
    (folder / "slow_pan.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    config = replace(load_service_config(), benchmark=None, path_dirs=(folder,), heartbeat_s=0.1, timeout_s=0.6)
    return config, load_catalog(config), build_base_model()


@pytest.fixture
def server(parts, tmp_path):
    config, catalog, model = parts
    with running_server(replace(config, output_dir=tmp_path / "runs"), catalog, model) as server:
        yield server


@contextmanager
def connected(server, client_id="app-1"):
    """An app after its handshake, with the first state it received."""
    with app_client(server.port, client_id, timeout=TIMEOUT) as app:
        app.next_id = 0
        _, app.scene, app.first = app.connect(server.base_model.sha256)
        yield app


def start_running(app, mode="PHYSICS"):
    run_control(app, "start", path_id="slow-pan", mode=mode)
    until(app, lambda m: m["type"] == "snapshot" and m["execution"]["tick"] > 0)


def go_silent(app):
    """Return once Core has read every byte sent so far, because one read later would count as a sign of life."""
    command(app, "unknown")
    while app.receive()[0]["type"] != "response":  # commands are answered in order; unlike until(), send no ping
        pass


def leave(app, reason):
    """End the connection in the way that Core reports as ``reason``."""
    if reason == "TCP_CLOSED":
        app.conn.close()
    elif reason == "APP_CLOSED":
        app.send("bye", reason="APP_CLOSED")
    else:
        assert reason == "TIMEOUT"  # stay connected and silent


def wait_for(condition):
    deadline = time.monotonic() + TIMEOUT
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.005)


def wait_paused(server):
    wait_for(lambda: server.session.execution_status() == "PAUSED" and server._holder is None)


def logged(result):
    return [(row["event"], row["reason"]) for row in events(result)]


def records(result, mode):
    tables = {}
    for name in TABLES[mode]:
        with open(f"{result['record_dir']}/{name}", "rb") as file:
            tables[name] = file.read()
    return tables


def judgement(result):
    return {key: value for key, value in result.items() if key not in ("run_id", "record_dir")}


def without_identity(snapshot):
    return {key: value for key, value in snapshot.items() if key not in ("seq", "captured_at")}


@pytest.mark.parametrize("reason", ["TCP_CLOSED", "APP_CLOSED", "TIMEOUT"])
@pytest.mark.parametrize("mode", MODES)
def test_run_waits_paused_and_gives_the_uninterrupted_result(server, mode, reason):
    session = server.session
    with connected(server) as app:
        start_running(app, mode)
        leave(app, reason)
        wait_paused(server)
    paused = observed(session)
    assert paused["execution"]["pause_cause"] == "CONNECTION_LOST"
    time.sleep(0.2)
    assert observed(session) == paused

    with connected(server) as app:
        assert without_identity(app.first) == paused
        assert app.scene["scene_id"] == paused["scene_id"]
        time.sleep(0.2)
        assert observed(session) == paused  # connecting alone does not resume
        run_control(app, "resume")
        until(app, lambda m: m["type"] == "result")
        interrupted = session.last_result

        run_control(app, "start", path_id="slow-pan", mode=mode)
        until(app, lambda m: m["type"] == "result")
        uninterrupted = session.last_result

    assert interrupted["run_id"] != uninterrupted["run_id"]
    assert interrupted["status"] == "COMPLETED" and judgement(interrupted) == judgement(uninterrupted)
    assert records(interrupted, mode) == records(uninterrupted, mode)
    assert logged(interrupted)[:-1] == [
        ("START", ""), ("DISCONNECTED", reason), ("PAUSE", "CONNECTION_LOST"), ("RECONNECTED", ""), ("RESUME", "")]
    times = [datetime.fromisoformat(row["at_utc"]) for row in events(interrupted)]
    assert all(at.tzinfo is not None for at in times)


@pytest.mark.parametrize("reason", ["TCP_CLOSED", "APP_CLOSED", "TIMEOUT"])
def test_idle_state_is_kept(server, reason):
    with connected(server) as app:
        before = run_control(app, "set_joints", scene_id=app.scene["scene_id"], positions=Q)
        leave(app, reason)
        wait_for(lambda: server._holder is None)
    assert observed(server.session) == without_identity(before)
    with connected(server) as app:
        assert without_identity(app.first) == without_identity(before)


def test_pause_of_the_user_keeps_its_cause(server):
    with connected(server) as app:
        start_running(app)
        run_control(app, "pause")
        leave(app, "APP_CLOSED")
        wait_paused(server)
    with connected(server) as app:
        assert app.first["execution"]["pause_cause"] == "USER"
        run_control(app, "stop")
        until(app, lambda m: m["type"] == "result")
    assert logged(server.session.last_result)[:-1] == [
        ("START", ""), ("PAUSE", "USER"), ("DISCONNECTED", "APP_CLOSED"), ("RECONNECTED", "")]


def test_new_connection_of_the_same_app_replaces_the_old_one(server):
    with connected(server) as old:
        start_running(old)
        with connected(server) as new:
            assert new.first["execution"]["status"] == "PAUSED"
            assert new.first["execution"]["pause_cause"] == "CONNECTION_LOST"
            run_control(new, "stop")
            until(new, lambda m: m["type"] == "result")
    assert ("DISCONNECTED", "REPLACED") in logged(server.session.last_result)


def test_silent_connection_gives_way_to_another_app(server):
    with connected(server) as silent:
        start_running(silent)
        go_silent(silent)
        started = time.monotonic()
        with connected(server, "app-2") as other:  # a BUSY rejection would fail the handshake
            assert time.monotonic() - started < 3 * server.config.timeout_s
            assert other.first["execution"]["status"] == "PAUSED"
            run_control(other, "stop")
            until(other, lambda m: m["type"] == "result")
    assert ("DISCONNECTED", "TIMEOUT") in logged(server.session.last_result)


def test_app_that_stops_reading_is_disconnected(server):
    """It keeps sending, so only the send timeout can end the connection."""
    with connected(server) as app:
        start_running(app)
        # Each rejection repeats the name, so the unread answers fill the socket buffers.
        for number in range(2, 14):
            app.send("command", id=number, name="x" * 1_000_000, args={})
        started = time.monotonic()
        while server.session.execution_status() == "RUNNING" and time.monotonic() - started < TIMEOUT:
            try:
                app.send("ping")
            except OSError:
                break
            time.sleep(0.05)
        wait_paused(server)
    server.session.apply("stop", {})
    assert ("DISCONNECTED", "TIMEOUT") in logged(wait_result(server.session))


@pytest.mark.parametrize("mode", MODES)
def test_closing_core_records_the_paused_run_as_stopped(parts, tmp_path, mode):
    config, catalog, model = parts
    with running_server(replace(config, output_dir=tmp_path / "runs"), catalog, model) as server:
        with connected(server) as app:
            start_running(app, mode)
            leave(app, "TCP_CLOSED")
            wait_paused(server)
    result = server.session.last_result
    assert (result["status"], result["stop_reason"], result["outcome"]) == ("STOPPED", "CLOSED", "STOPPED")
    assert logged(result)[-1][0] == "END" and logged(result)[-1][1].startswith("STOPPED;CLOSED")


def test_core_shutdown_is_not_a_disconnection(parts, tmp_path):
    config, catalog, model = parts
    with running_server(replace(config, output_dir=tmp_path / "runs"), catalog, model) as server:
        with connected(server) as app:
            start_running(app)
            server.stop()
            until_bye(app)
    assert [event for event, _ in logged(server.session.last_result)] == ["START", "END"]


def until_bye(app):
    while app.receive()[0]["type"] != "bye":
        pass


def test_losing_the_app_after_the_end_changes_no_record(server):
    with connected(server) as app:
        run_control(app, "start", path_id="slow-pan", mode="KINEMATIC")
        until(app, lambda m: m["type"] == "result")
        before = logged(server.session.last_result)
        leave(app, "TCP_CLOSED")
        wait_for(lambda: server._holder is None)
    result = server.session.last_result
    assert logged(result) == before and before[-1][0] == "END"
    assert result["outcome"] == "VALID" and result["record_error"] is None


def test_connection_is_released_only_after_the_run_is_paused(server, monkeypatch):
    """Otherwise a late pause could hit the run after the next app has resumed it."""
    entered, release = threading.Event(), threading.Event()
    session = server.session
    disconnected = session.disconnected

    def slow(reason):
        entered.set()
        assert release.wait(TIMEOUT)
        disconnected(reason)

    monkeypatch.setattr(session, "disconnected", slow)
    with connected(server) as app:
        start_running(app)
        leave(app, "TCP_CLOSED")
        assert entered.wait(TIMEOUT)
        assert server._holder is not None
        release.set()
        wait_paused(server)
