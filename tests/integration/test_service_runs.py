"""T039: 서비스의 경로 실행, 기록과 결과 (specs/003-windows-integration/contracts/service.md, research R6, spec SC-003, SC-012)."""

import csv
import threading
import time
from dataclasses import replace

import numpy as np
import pytest
import yaml

from motionlab_core.contracts import ExecutionStatus, JointState, ReplayMode, StopReason
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.replay import PathExecution
from motionlab_core.replay_run import execute_replay, load_replay_config
from motionlab_core.recording import ReplayRecorder
from motionlab_core.service import runs as service_runs
from motionlab_core.service.base_model import build_base_model
from motionlab_core.service.catalog import RequestError, load_catalog
from motionlab_core.service.config import load_service_config
from motionlab_core.service.session import Session
from motionlab_protocol.messages import validate_message
from tests._service_fixture import app_client, running_server
from tests.integration.test_replay_records import read_summary

TIMEOUT = 20
MODES = ("KINEMATIC", "PHYSICS")
Q = [0.3, -1.2, 1.1, -0.8, 0.5, 0.2]
BROKEN_PATH = """
path_id: broken
scene: {scene}
scene_id: default@sha256:39cde05b94d9
purpose: test
waypoints: [[0, 0, 0, 0, 0, 0], [9, 0, 0, 0, 0, 0]]
provenance: {{kind: test_fixture, author: tests, created_on: 2026-12-15, basis: analytic}}
"""
TABLES = dict(KINEMATIC={"samples.csv"}, PHYSICS={"timeseries.csv", "contacts.csv"})


@pytest.fixture(scope="module")
def parts(tmp_path_factory, fixtures_dir, configs_dir):
    """Short analytic paths, and the scenes they belong to."""
    folder = tmp_path_factory.mktemp("paths")
    for name in ("physics_short_pan", "kin_pan_arc_probe", "kin_start_in_probe", "physics_arc_box", "kin_pan_free_3wp"):
        data = yaml.safe_load((fixtures_dir / "paths" / f"{name}.yaml").read_text(encoding="utf-8"))
        data["scene"] = str((fixtures_dir / "paths" / data["scene"]).resolve())
        (folder / f"{name}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    (folder / "broken.yaml").write_text(BROKEN_PATH.format(scene=configs_dir / "scenes/default.yaml"), encoding="utf-8")
    config = load_service_config()
    config = replace(config, benchmark=None, path_dirs=(folder,), heartbeat_s=0.1, timeout_s=0.6,
                     scene_dirs=(*config.scene_dirs, fixtures_dir / "paths" / "scenes"))
    return config, load_catalog(config), build_base_model()


@pytest.fixture
def fast(monkeypatch):
    """Run as fast as possible where real time is not what the test checks."""
    monkeypatch.setattr(service_runs, "REALTIME_FACTOR", None)


@pytest.fixture
def open_session(parts, tmp_path):
    sessions = []

    def open_one(scene="scene/default"):
        config, catalog, _ = parts
        session = Session(replace(config, initial_scene=scene, output_dir=tmp_path / "runs"), catalog)
        sessions.append(session)
        return session

    yield open_one
    for session in sessions:
        session.close()


@pytest.fixture
def session(open_session):
    return open_session()


def start(session, path_id="physics-short-pan", mode="PHYSICS"):
    assert session.apply("start", dict(path_id=path_id, mode=mode)) is False


def wait_result(session):
    deadline = time.monotonic() + TIMEOUT
    run_id = session.snapshot()["execution"]["run_id"]
    while session.last_result is None or session.last_result["run_id"] != run_id:
        assert time.monotonic() < deadline
        time.sleep(0.005)
    validate_message(session.last_result)
    return session.last_result


def observed(session):
    state = session.snapshot()
    validate_message(state)
    del state["seq"], state["captured_at"]
    return state


def simulation_state(session):
    return session.simulation.snapshot()


def same_state(actual, expected):
    return actual.sim_time == expected.sim_time and np.array_equal(actual.physics_state, expected.physics_state)


def rejected(session, command, code, /, **args):
    with pytest.raises((CoreError, RequestError)) as caught:
        session.apply(command, args)
    assert str(caught.value.code) == code and caught.value.message
    return caught.value


def events(result):
    with open(f"{result['record_dir']}/events.csv", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def edit_args(session):
    return dict(scene_id=session.scene_message()["scene_id"], name="probe", position=[0.9, 0.9, 0.9],
                orientation_rpy=[0.0, 0.0, 0.0], size=[0.01])


# Records equal those of the headless run

@pytest.mark.parametrize(("scene", "path_id", "mode", "outcome"), [
    ("scene/default", "physics-short-pan", "KINEMATIC", "VALID"),
    ("scene/default", "physics-short-pan", "PHYSICS", "PASS"),
    ("scene/kin-arc-probe", "kin-pan-arc-probe", "KINEMATIC", "INVALID"),
    ("scene/physics-arc-box", "physics-arc-box", "PHYSICS", "STOPPED"),
])
def test_records_equal_the_headless_run_of_the_recorded_config(open_session, fast, tmp_path, scene, path_id, mode, outcome):
    session = open_session(scene)
    start(session, path_id, mode)
    result = wait_result(session)
    assert (result["outcome"], result["path_id"], result["mode"]) == (outcome, path_id, mode)
    assert result["record_error"] is None and result["scene_id"] == session.scene_message()["scene_id"]
    folder = tmp_path / "runs" / result["run_id"]
    assert result["record_dir"] == str(folder)
    assert {file.name for file in folder.iterdir()} == {
        "config.yaml", "path.yaml", "run.log", "timetable.csv", "summary.csv", "events.csv", *TABLES[mode]}

    headless = execute_replay(load_replay_config(folder / "config.yaml"))
    for name in ("timetable.csv", *TABLES[mode]):
        assert (folder / name).read_bytes() == (headless.run_dir / name).read_bytes()
    row, expected = read_summary(folder), read_summary(headless.run_dir)
    assert list(row) == list(expected)
    volatile = {"run_id", "started_at_utc", "ended_at_utc", "wall_time_s", "cpu_user_s", "cpu_system_s",
                "rss_peak_mib", "rss_end_mib"}
    assert {k: v for k, v in row.items() if k not in volatile} == {
        k: v for k, v in expected.items() if k not in volatile}
    assert row["resources_released"] == "true"
    assert result["status"] == ("STOPPED" if outcome == "STOPPED" else "COMPLETED")
    if mode == "KINEMATIC":
        assert (result["verdict"], str(result["sample_count"])) == (row["verdict"], row["sample_count"])
        assert (result["first_invalid"] is not None) == (outcome == "INVALID")
        if outcome == "INVALID":
            assert result["first_invalid"]["segment"] == 1  # fixture: the probe is on the second segment
            violation = result["first_invalid"]["violations"][0]
            assert "probe" in (violation["geom1"], violation["geom2"])
    else:
        assert result["acceptance"] == row["acceptance"] == ("PASS" if outcome == "PASS" else "FAIL")
        if outcome == "STOPPED":
            assert result["stop_reason"] == "FORBIDDEN_CONTACT"
            assert "probe" in (result["forbidden_contact"]["geom1"], result["forbidden_contact"]["geom2"])


def test_physics_records_do_not_depend_on_what_happened_before(session, fast):
    tables = []
    for prepare in (lambda: None, lambda: None, lambda: session.apply(
            "set_joints", dict(scene_id=session.scene_message()["scene_id"], positions=Q))):
        prepare()
        start(session)
        folder = wait_result(session)["record_dir"]
        tables.append([open(f"{folder}/{name}", "rb").read() for name in sorted(TABLES["PHYSICS"])])
    assert tables[0] == tables[1] == tables[2]


def test_kinematic_run_keeps_the_simulation_time(session, fast):
    session.simulation.step(7)
    before = session.simulation.time()
    assert before > 0
    start(session, mode="KINEMATIC")
    wait_result(session)
    assert session.snapshot()["sim_time_s"] == before


def test_runs_in_real_time(session, tolerances):
    start(session, mode="KINEMATIC")
    result = wait_result(session)
    first, last = events(result)[0], events(result)[-1]
    assert (first["event"], last["event"]) == ("START", "END")
    assert all(row["at_utc"] for row in (first, last))
    assert "COMPLETED" in last["reason"]
    ratio = float(last["reason"].split("realtime_ratio=")[1])
    assert ratio == pytest.approx(1.0, abs=tolerances.windows_realtime_ratio_tolerance)
    assert float(last["path_time_s"]) == 0.403  # fixture duration


# A refused start changes nothing

def prepare_moved(session):
    session.simulation.step(5)
    state = session.simulation.joint_state()
    session.simulation.set_joint_state(JointState(state.model_id, state.scene_id, Q, velocities=np.full(6, 0.1)))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(("path_id", "code"), [
    ("none", "NOT_FOUND"), ("broken", "OUT_OF_RANGE"), ("kin-pan-arc-probe", "MODEL_SCENE_MISMATCH")])
def test_unusable_path_is_refused(session, mode, path_id, code, tmp_path):
    prepare_moved(session)
    before, seen = simulation_state(session), observed(session)
    rejected(session, "start", code, path_id=path_id, mode=mode)
    assert same_state(simulation_state(session), before) and observed(session) == seen
    assert not (tmp_path / "runs").exists()


def test_invalid_start_state_is_refused(open_session, tmp_path):
    session = open_session("scene/kin-home-probe")
    prepare_moved(session)
    before = simulation_state(session)
    rejected(session, "start", "INVALID_START_STATE", path_id="kin-start-in-probe", mode="PHYSICS")
    assert same_state(simulation_state(session), before)
    assert session.snapshot()["execution"] is None and not (tmp_path / "runs").exists()


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("failure", ["folder", "files", "events"])
def test_records_that_cannot_be_opened_refuse_the_start(session, fast, tmp_path, monkeypatch, mode, failure):
    prepare_moved(session)
    before = simulation_state(session)
    if failure == "folder":
        (tmp_path / "runs").write_text("a file")
    else:
        target, name = ((ReplayRecorder, "open_replay") if failure == "files" else (service_runs, "_open_events"))

        def refuse(*_args, **_kwargs):
            raise CoreError(ErrorCode.RECORD_WRITE_FAILED, "injected")

        monkeypatch.setattr(target, name, refuse)
    rejected(session, "start", "RECORD_WRITE_FAILED", path_id="physics-short-pan", mode=mode)
    assert same_state(simulation_state(session), before)
    assert session.simulation.active_execution() is None and session.snapshot()["execution"] is None
    monkeypatch.undo()
    monkeypatch.setattr(service_runs, "REALTIME_FACTOR", None)
    if failure != "folder":
        start(session, mode=mode)
        assert wait_result(session)["record_error"] is None


def test_edited_scene_has_no_path_until_it_is_selected_again(open_session, fast):
    session = open_session("scene/kin-arc-probe")
    session.apply("edit_obstacle", edit_args(session))
    rejected(session, "start", "MODEL_SCENE_MISMATCH", path_id="kin-pan-arc-probe", mode="KINEMATIC")
    session.apply("select_scene", dict(key="scene/kin-arc-probe"))
    start(session, "kin-pan-arc-probe", "KINEMATIC")
    assert wait_result(session)["outcome"] == "INVALID"


# Control

@pytest.mark.parametrize("mode", MODES)
def test_control_follows_the_execution(session, mode):
    for name in ("pause", "resume", "stop"):
        rejected(session, name, "INVALID_STATE")
    start(session, mode=mode)
    assert session.execution_status() == "RUNNING"
    rejected(session, "start", "INVALID_STATE", path_id="physics-short-pan", mode=mode)
    rejected(session, "resume", "INVALID_STATE")
    time.sleep(0.1)
    session.apply("pause", {})
    paused = observed(session)
    execution = paused["execution"]
    assert (execution["status"], execution["pause_cause"], execution["mode"]) == ("PAUSED", "USER", mode)
    assert 0 < execution["tick"] < execution["total_ticks"] and execution["duration_s"] == 0.403
    session.apply("pause", {})
    time.sleep(0.1)
    assert observed(session) == paused
    session.apply("resume", {})
    state = observed(session)["execution"]
    assert (state["status"], state["pause_cause"]) == ("RUNNING", None)
    session.apply("stop", {})
    stopped = observed(session)["execution"]
    assert (stopped["status"], stopped["stop_reason"]) == ("STOPPED", "USER_STOP")
    result = wait_result(session)
    assert (result["outcome"], result["stop_reason"]) == ("STOPPED", "USER_STOP")
    assert [(row["event"], row["reason"].split(";")[0]) for row in events(result)] == [
        ("START", ""), ("PAUSE", "USER"), ("RESUME", ""), ("END", "STOPPED")]
    assert session.last_result is result
    # After the end: 002 control table
    session.apply("stop", {})
    for name in ("pause", "resume"):
        rejected(session, name, "INVALID_STATE")
    assert observed(session)["execution"] == stopped


@pytest.mark.parametrize("mode", MODES)
def test_paused_run_gives_the_same_records(session, mode):
    records = []
    for pause in (False, True):
        start(session, mode=mode)
        if pause:
            time.sleep(0.1)
            session.apply("pause", {})
            time.sleep(0.05)
            session.apply("resume", {})
        folder = wait_result(session)["record_dir"]
        records.append([open(f"{folder}/{name}", "rb").read() for name in sorted(TABLES[mode])])
    assert records[0] == records[1]


@pytest.mark.parametrize("mode", MODES)
def test_reset_ends_the_run_at_the_initial_state(open_session, mode):
    session = open_session("scene/kin-arc-probe")
    initial = observed(session)["positions"]
    start(session, "kin-pan-arc-probe", mode)
    time.sleep(0.15)
    session.apply("reset", {})
    state = observed(session)
    assert state["positions"] == initial and state["velocities"] == [0.0] * 6 and state["sim_time_s"] == 0.0
    assert (state["execution"]["status"], state["execution"]["stop_reason"]) == ("STOPPED", "RESET")
    result = wait_result(session)
    assert (result["outcome"], result["stop_reason"]) == ("STOPPED", "RESET")
    if mode == "KINEMATIC":  # the recorded end is where the run stopped, not the initial state
        row = read_summary_of(result)
        with open(f"{result['record_dir']}/samples.csv", newline="", encoding="utf-8") as file:
            last = list(csv.DictReader(file))[-1]
        assert [row[f"final_q{i}"] for i in range(1, 7)] == [last[f"q{i}"] for i in range(1, 7)]


def read_summary_of(result):
    with open(f"{result['record_dir']}/summary.csv", newline="", encoding="utf-8") as file:
        (row,) = csv.DictReader(file)
    return row


def test_reset_keeps_edited_obstacles(open_session):
    session = open_session("scene/kin-arc-probe")
    initial = observed(session)["positions"]
    session.apply("edit_obstacle", edit_args(session))
    session.apply("set_joints", dict(scene_id=session.scene_message()["scene_id"], positions=Q))
    edited = session.scene_message()
    assert session.apply("reset", {}) is False
    assert session.scene_message() == edited and edited["edited"]
    assert observed(session)["positions"] == initial


@pytest.mark.parametrize("mode", MODES)
def test_editing_is_refused_while_a_run_is_active(open_session, mode):
    session = open_session("scene/kin-arc-probe")
    start(session, "kin-pan-arc-probe", mode)
    scene = session.scene_message()
    for paused in (False, True):
        if paused:
            session.apply("pause", {})
        rejected(session, "edit_obstacle", "INVALID_STATE", **edit_args(session))
        rejected(session, "set_joints", "INVALID_STATE", scene_id=scene["scene_id"], positions=Q)
        rejected(session, "select_scene", "INVALID_STATE", key="scene/default")
        assert session.scene_message() == scene
        assert session.execution_status() == ("PAUSED" if paused else "RUNNING")


def test_changing_the_scene_forgets_the_run(open_session, fast):
    session = open_session("scene/kin-arc-probe")
    for name, args in (("select_scene", lambda: dict(key="scene/kin-arc-probe")),
                       ("edit_obstacle", lambda: edit_args(session))):
        start(session, "kin-pan-arc-probe", "KINEMATIC")
        result = wait_result(session)
        rejected(session, "select_scene", "NOT_FOUND", key="none")
        assert session.last_result is result
        session.apply(name, args())
        assert session.last_result is None and session.snapshot()["execution"] is None
        rejected(session, "stop", "INVALID_STATE")


# State of a running execution

@pytest.mark.parametrize("mode", MODES)
def test_state_before_the_first_tick(session, monkeypatch, mode):
    release = threading.Event()
    drive = PathExecution._drive

    def held(self, remaining):
        assert release.wait(TIMEOUT)
        return drive(self, remaining)

    monkeypatch.setattr(PathExecution, "_drive", held)
    start(session, mode=mode)
    try:
        state = observed(session)
        execution = state["execution"]
        assert (execution["status"], execution["tick"], execution["path_time_s"]) == ("RUNNING", 0, 0)
        assert state["positions"] == session.simulation.joint_state().positions.tolist()
        if mode == "PHYSICS":
            assert all(execution[name] is None for name in (
                "ref_positions", "joint_error", "ref_tcp_position", "tcp_position_error_m"))
    finally:
        release.set()
        session.apply("stop", {})


def test_running_state_is_one_tick(session):
    start(session)
    states = []
    while session.running:
        states.append(observed(session))
        time.sleep(0.01)
    folder = wait_result(session)["record_dir"]
    with open(f"{folder}/timeseries.csv", newline="", encoding="utf-8") as file:
        rows = {int(row["step"]): row for row in csv.DictReader(file)}
    compared = 0
    for state in states:
        execution = state["execution"]
        if execution["tick"]:
            np.testing.assert_allclose(np.subtract(state["positions"], execution["ref_positions"]),
                                       execution["joint_error"], atol=1e-15)
            assert state["sim_time_s"] == pytest.approx(execution["tick"] * 0.002, abs=1e-9)
        if (row := rows.get(execution["tick"])) is not None:
            compared += 1
            assert state["positions"] == [float(row[f"q{i}"]) for i in range(1, 7)]
            assert execution["ref_tcp_position"] == [float(row[f"ref_tcp_{axis}"]) for axis in "xyz"]
            assert execution["tcp_position_error_m"] == float(row["tcp_pos_err_m"])
    assert len(states) > 20 and compared > 0


def test_state_slightly_past_a_joint_limit_is_still_reported(session, monkeypatch):
    """Physics may leave a joint just outside its limit. That must not end the connection."""
    joint = session.simulation.joint_state()
    outside = replace(joint, positions=np.array([0.0, -1.5, 3.1416, 0.0, 0.0, 0.0]))
    monkeypatch.setattr(session.simulation, "joint_state", lambda: outside)
    state = observed(session)
    assert state["positions"][2] == 3.1416 and state["check"]["verdict"] in ("VALID", "INVALID")


# Recording failures

@pytest.mark.parametrize("method", ["write_physics", "write_summary"])
def test_failed_recording_is_not_a_success(session, fast, monkeypatch, method):
    def refuse(*_args, **_kwargs):
        raise CoreError(ErrorCode.RECORD_WRITE_FAILED, "disk full")

    monkeypatch.setattr(ReplayRecorder, method, refuse)
    start(session)
    result = wait_result(session)
    assert result["outcome"] == "RECORD_FAILED" and result["acceptance"] == "PASS"
    assert result["record_error"]["code"] == "RECORD_WRITE_FAILED" and "disk full" in result["record_error"]["message"]
    monkeypatch.undo()
    monkeypatch.setattr(service_runs, "REALTIME_FACTOR", None)
    start(session)
    assert wait_result(session)["outcome"] == "PASS"


def test_next_command_waits_for_the_records_of_the_last_run(session, fast, monkeypatch):
    writing, release = threading.Event(), threading.Event()
    write = ReplayRecorder.write_physics

    def slow(*args, **kwargs):
        writing.set()
        assert release.wait(TIMEOUT)
        write(*args, **kwargs)

    results = []
    session.on_result = lambda: results.append(session.last_result)
    monkeypatch.setattr(ReplayRecorder, "write_physics", slow)
    start(session)
    assert writing.wait(TIMEOUT)
    assert session.execution_status() == "COMPLETED" and session.last_result is None
    changing = threading.Thread(target=session.apply, args=("select_scene", dict(key="scene/default")))
    changing.start()
    time.sleep(0.05)
    assert changing.is_alive()
    release.set()
    changing.join(TIMEOUT)
    assert [result["outcome"] for result in results] == ["PASS"]
    assert session.last_result is None and session.snapshot()["execution"] is None


def test_closing_records_the_active_run(open_session):
    session = open_session()
    start(session)
    time.sleep(0.05)
    session.close()
    result = session.last_result
    assert (result["outcome"], result["stop_reason"]) == ("STOPPED", StopReason.CLOSED.value)
    assert read_summary_of(result)["status"] == "stopped"
    assert not [t for t in threading.enumerate() if t.name in ("motionlab-path-execution", "motionlab-service-run")]


# Over the connection

@pytest.fixture
def server(parts, tmp_path):
    config, catalog, model = parts
    with running_server(replace(config, output_dir=tmp_path / "runs"), catalog, model) as server:
        yield server


@pytest.fixture
def app(server):
    with app_client(server.port, timeout=TIMEOUT) as app:
        app.connect(server.base_model.sha256)
        app.next_id = 0
        yield app


def command(app, name, **args):
    app.next_id += 1
    app.send("command", id=app.next_id, name=name, args=args)


def until(app, condition):
    """Messages up to and including the first one that satisfies ``condition``."""
    messages = []
    while not messages or not condition(messages[-1]):
        messages.append(app.receive()[0])
        app.send("ping")  # a live app is never silent for timeout_s
    return messages


def run_control(app, name, **args):
    """Send a command and return its response and the first state that contains its result."""
    command(app, name, **args)
    response = until(app, lambda m: m["type"] == "response")[-1]
    assert response["status"] == "applied", response
    return until(app, lambda m: m["type"] == "snapshot" and m["seq"] >= response["seq"])[-1]


@pytest.mark.parametrize("mode", MODES)
def test_states_flow_while_running_and_end_with_the_result(server, app, mode):
    command(app, "start", path_id="physics-short-pan", mode=mode)
    started = time.monotonic()
    messages = until(app, lambda m: m["type"] == "result")
    elapsed = time.monotonic() - started
    result, last = messages[-1], messages[-2]
    assert last["type"] == "snapshot" and last["execution"]["status"] == "COMPLETED"
    assert last["execution"]["tick"] == last["execution"]["total_ticks"]
    assert result["run_id"] == last["execution"]["run_id"]
    states = [m for m in messages if m["type"] == "snapshot"]
    assert [m["seq"] for m in states] == sorted({m["seq"] for m in states})
    assert 20 * elapsed - 3 <= len(states) <= server.config.publish_hz * elapsed + 4  # spec FR-013, publish_hz
    with app_client(server.port, app.client_id, timeout=TIMEOUT) as again:
        again.hello(server.base_model.sha256)
        welcome = again.expect("welcome")
        again.send("ready", model_id=welcome["model_id"], model_sha256=welcome["model_sha256"])
        again.expect("scene")
        assert again.expect("result") == result
        assert again.expect("snapshot")["execution"] == last["execution"]


def test_every_applied_control_is_followed_by_a_new_state(app):
    state = run_control(app, "start", path_id="physics-short-pan", mode="PHYSICS")
    assert state["execution"]["status"] == "RUNNING"
    for name, status in (("pause", "PAUSED"), ("pause", "PAUSED"), ("resume", "RUNNING"), ("stop", "STOPPED"),
                         ("stop", "STOPPED")):
        state = run_control(app, name)
        assert state["execution"]["status"] == status
    state = run_control(app, "reset")
    assert state["sim_time_s"] == 0.0


@pytest.mark.parametrize("silence_s", [0.0, 0.4], ids=["reading", "stops reading"])
def test_slow_app_does_not_change_the_run(server, app, silence_s):
    """A pause in reading shorter than ``timeout_s`` neither slows the steps nor queues states."""
    assert silence_s < server.config.timeout_s
    command(app, "start", path_id="physics-short-pan", mode="PHYSICS")
    until(app, lambda m: m["type"] == "snapshot" and m["execution"] is not None)
    time.sleep(silence_s)
    result = until(app, lambda m: m["type"] == "result")[-1]
    row = read_summary_of(result)
    assert int(row["steps_completed"]) == 1202  # ceil((0.403 + 2) / 0.002), fixture and tolerances
    assert (result["outcome"], row["status"]) == ("PASS", "completed")
    connection = server._holder
    assert len(connection._messages) == 0


def test_edit_during_a_run_is_refused_and_the_run_goes_on(app):
    scene_id = run_control(app, "start", path_id="physics-short-pan", mode="PHYSICS")["scene_id"]
    command(app, "set_joints", scene_id=scene_id, positions=Q)
    response = until(app, lambda m: m["type"] == "response")[-1]
    assert (response["status"], response["code"]) == ("rejected", "INVALID_STATE")
    assert until(app, lambda m: m["type"] == "result")[-1]["outcome"] == "PASS"
