"""T011: 서비스·통신의 Benchmark 사례 선택·로드·실행 (specs/005-benchmark-case-generation contracts/catalog-protocol.md).

시험 카탈로그는 ``tests/fixtures/benchmark-gen/catalogs/``(README.md)다. spec FR-025–FR-028, FR-031.
"""

from __future__ import annotations

import threading
from dataclasses import replace

import pytest
import yaml

from motionlab_core.benchmark_catalog import load_benchmark_catalog
from motionlab_core.contracts import ReplayMode
from motionlab_core.errors import CoreError, ErrorCode
from motionlab_core.service import runs as service_runs
from motionlab_core.service.base_model import build_base_model
from motionlab_core.service.catalog import RequestError, load_catalog
from motionlab_core.service.config import DEFAULT_SERVICE_CONFIG_PATH, BenchmarkConfig, load_service_config
from motionlab_core.service.session import Session
from motionlab_protocol.messages import validate_message
from tests._service_fixture import app_client, running_server

HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
PAN_LEFT = "case/open-space/pan-left"
DETOUR = "case/single-obstacle/arc-detour"
REVIEW = "case/single-obstacle/arc-review"
TYPES = ["open-space", "single-obstacle", "barrier", "cluttered-space", "tabletop", "shelf", "narrow-passage",
         "container", "self-collision", "ground"]


@pytest.fixture(scope="module")
def root(fixtures_dir):
    return fixtures_dir / "benchmark-gen" / "catalogs"


def _config(root, catalog="catalog.yaml", show_review=True, **changes):
    config = load_service_config()
    benchmark = BenchmarkConfig(catalog=root / catalog, review=root / "review.yaml", show_review=show_review)
    return replace(config, benchmark=benchmark, heartbeat_s=0.1, timeout_s=0.6, **changes)


@pytest.fixture(scope="module")
def parts(root):
    config = _config(root)
    return config, load_catalog(config), build_base_model()


@pytest.fixture
def session(parts, tmp_path):
    config, catalog, _ = parts
    with Session(replace(config, output_dir=tmp_path / "runs"), catalog) as session:
        yield session


@pytest.fixture
def fast(monkeypatch):
    monkeypatch.setattr(service_runs, "REALTIME_FACTOR", None)


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------


def _write(tmp_path, benchmark):
    data = yaml.safe_load(DEFAULT_SERVICE_CONFIG_PATH.read_text(encoding="utf-8"))
    base = DEFAULT_SERVICE_CONFIG_PATH.parent
    for key in ("scene_dirs", "path_dirs"):
        data[key] = [str((base / p).resolve()) for p in data[key]]
    for key in ("collision_policy", "tolerances", "output_dir"):
        data[key] = str((base / data[key]).resolve())
    data["benchmark"] = benchmark
    file = tmp_path / "service.yaml"
    file.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return file


def test_benchmark_section(tmp_path, root):
    config = load_service_config(_write(tmp_path, dict(catalog=str(root / "catalog.yaml"))))
    assert config.benchmark == BenchmarkConfig(catalog=root / "catalog.yaml", review=None, show_review=False)
    config = load_service_config(_write(tmp_path, dict(catalog="c.yaml", review="r.yaml", show_review=True)))
    assert config.benchmark == BenchmarkConfig(catalog=tmp_path / "c.yaml", review=tmp_path / "r.yaml",
                                               show_review=True)


@pytest.mark.parametrize("section", [
    dict(cases="cases.yaml", revalidation="r.csv", paths="paths"),  # 이전 형식(E01)
    dict(catalog="c.yaml", paths="paths"),
    dict(review="r.yaml"),
    dict(catalog="c.yaml", show_review="yes"),
    dict(catalog=""),
])
def test_benchmark_section_errors(tmp_path, section):
    with pytest.raises(CoreError) as info:
        load_service_config(_write(tmp_path, section))
    assert info.value.code is ErrorCode.INVALID_CONFIG


def test_packaged_configs(configs_dir, repo_root):
    default = load_service_config(configs_dir / "service" / "default.yaml")
    review = load_service_config(configs_dir / "service" / "review.yaml")
    assert default.benchmark == BenchmarkConfig(repo_root / "benchmark" / "catalog.yaml",
                                                repo_root / "benchmark" / "review.yaml", False)
    assert review.benchmark == replace(default.benchmark, show_review=True)
    assert replace(review, benchmark=default.benchmark) == default
    for config in (default, review):  # 공식 목록의 사례 수와 상관없이 기본 장면으로 시작한다
        with Session(config, load_catalog(config)) as session:
            assert session.scene_message()["scene_key"] == "scene/default"


# ---------------------------------------------------------------------------
# 목록
# ---------------------------------------------------------------------------


def test_catalog_message_lists_types_and_cases(parts):
    message = parts[1].message()
    benchmark = message["benchmark"]
    assert benchmark["show_review"] is True
    assert [t["type_id"] for t in benchmark["types"]] == TYPES
    assert [t["order"] for t in benchmark["types"]] == list(range(1, 11))
    keys = {t["type_id"]: t["case_keys"] for t in benchmark["types"]}
    assert keys["open-space"] == [PAN_LEFT, "case/open-space/wrist-turn"]
    assert keys["single-obstacle"] == [DETOUR, "case/single-obstacle/arc-detour-high", REVIEW]  # 공식 뒤 검토
    assert all(keys[t] == [] for t in TYPES[2:])
    scenes = {s["key"]: s for s in message["scenes"]}
    entry = scenes[REVIEW]
    assert entry["source"] == "benchmark" and entry["error"] is None and entry["title"] == "검토 후보"
    assert entry["path_ids"] == ["single-obstacle_arc-review_ref", "single-obstacle_arc-review_direct"]
    assert set(entry["benchmark"]) == {"type_id", "case_id", "display_name", "description", "motion_intent",
                                       "approval_status", "representative", "expected_direct", "physics_limited",
                                       "start_q", "reference_goal_q"}
    assert entry["benchmark"]["approval_status"] == "pending" and entry["benchmark"]["start_q"] == HOME
    for old in ("comparison", "reason_code", "reason", "uses", "q_start", "q_goal"):
        assert old not in entry["benchmark"]
    paths = {p["path_id"]: p for p in message["paths"]}
    assert paths["single-obstacle_arc-detour_direct"]["purpose"] == "expected_collision"
    assert paths["single-obstacle_arc-detour_ref"]["approved"] is True
    assert paths["single-obstacle_arc-review_ref"]["approved"] is False
    assert scenes["scene/default"]["path_ids"] == ["example-pan"]  # 준비된 장면은 그대로


def test_review_hidden_when_show_review_is_off(root):
    catalog = load_catalog(_config(root, show_review=False))
    benchmark = catalog.message()["benchmark"]
    assert benchmark["show_review"] is False
    keys = {t["type_id"]: t["case_keys"] for t in benchmark["types"]}
    assert keys["single-obstacle"] == [DETOUR, "case/single-obstacle/arc-detour-high"]
    assert REVIEW not in {s.key for s in catalog.scenes}
    assert "single-obstacle_arc-review_ref" not in {p.path_id for p in catalog.paths}


def test_error_cases_are_listed_with_their_reason(root):
    catalog = load_catalog(_config(root, catalog="err-sha.yaml", show_review=False))
    entry = catalog.message()["scenes"]
    bad = next(s for s in entry if s["key"] == PAN_LEFT)
    assert bad["error"]["code"] == "MODEL_SCENE_MISMATCH" and "sha256" in bad["error"]["message"]
    assert bad["benchmark"]["display_name"] == "왼쪽 회전" and bad["path_ids"] == []
    keys = {t["type_id"]: t["case_keys"] for t in catalog.message()["benchmark"]["types"]}
    assert keys["open-space"] == [PAN_LEFT, "case/open-space/wrist-turn"]
    file_error = load_catalog(_config(root, catalog="err-file-format.yaml", show_review=False))
    assert [(s.key, s.error["code"]) for s in file_error.scenes if s.error] == [
        ("file/err-file-format.yaml", "INVALID_CONFIG")]


def test_catalog_entries_match_the_benchmark_module(parts, root):
    cases = load_benchmark_catalog(root / "catalog.yaml", root / "review.yaml")
    for item in cases.entries:
        scene = parts[1].scene(item.key)
        assert scene.scene_id == item.scene_id and scene.definition == item.case_input().scene


# ---------------------------------------------------------------------------
# 선택과 scene 메시지
# ---------------------------------------------------------------------------


def test_select_case_sends_case_fields_and_starts_at_start_q(session, parts):
    session.apply("set_joints", dict(scene_id=session.scene_message()["scene_id"], positions=[0.1] * 6))
    assert session.apply("select_scene", dict(key=DETOUR)) is True
    message = session.scene_message()
    validate_message(message)
    assert message["scene_key"] == DETOUR and message["edited"] is False
    reference = load_benchmark_catalog(parts[0].benchmark.catalog).case_reference("single-obstacle", "arc-detour")
    case_input = load_benchmark_catalog(parts[0].benchmark.catalog).case_input("single-obstacle", "arc-detour")
    assert message["case"] == dict(
        type_id="single-obstacle", case_id="arc-detour", approval_status="approved", physics_limited=False,
        goal_tcp_pose=dict(position=case_input.goal_tcp_pose.position.tolist(),
                           quaternion=case_input.goal_tcp_pose.quaternion.tolist()),
        reference_goal_q=reference.reference_goal_q.tolist())
    assert message["appearance"] == {"box": [0.30, 0.38, 0.52, 1.0]}
    state = session.snapshot()
    assert state["positions"] == HOME == case_input.start_q.tolist() and state["sim_time_s"] == 0.0


def test_plain_scene_has_no_case(session):
    message = session.scene_message()
    assert message["case"] is None and message["appearance"] == {}
    validate_message(message)


def test_error_case_is_refused_with_its_code(root, tmp_path):
    config = _config(root, catalog="err-sha.yaml", show_review=False, output_dir=tmp_path)
    with Session(config, load_catalog(config)) as session:
        before = session.scene_message()
        with pytest.raises(RequestError) as info:
            session.apply("select_scene", dict(key=PAN_LEFT))
        assert info.value.code == "MODEL_SCENE_MISMATCH" and info.value.message
        assert session.scene_message() == before
        assert session.apply("select_scene", dict(key="case/open-space/wrist-turn")) is True


def test_unknown_case_is_not_found(session):
    with pytest.raises(RequestError) as info:
        session.apply("select_scene", dict(key="case/open-space/none"))
    assert info.value.code == "NOT_FOUND"


def test_changing_the_case_while_running_is_refused(session):
    session.apply("select_scene", dict(key=DETOUR))
    session.apply("start", dict(path_id="single-obstacle_arc-detour_ref", mode="KINEMATIC"))
    try:
        assert session.running
        with pytest.raises(CoreError) as info:
            session.apply("select_scene", dict(key=PAN_LEFT))
        assert info.value.code is ErrorCode.INVALID_STATE
        assert session.scene_message()["scene_key"] == DETOUR
    finally:
        session.apply("stop", {})


@pytest.mark.parametrize("mode", [m.value for m in ReplayMode])
@pytest.mark.parametrize(("path_id", "kinematic", "physics"), [
    ("single-obstacle_arc-detour_ref", "VALID", "PASS"),
    ("single-obstacle_arc-detour_direct", "INVALID", "NOT_EVALUATED"),
    ("open-space_pan-left_ref", "VALID", "PASS"),
])
def test_case_paths_run_in_both_modes(session, fast, mode, path_id, kinematic, physics):
    """기대 결과는 시험 카탈로그의 설계(README.md): 참조 경로는 구간 검사 VALID, 직접 연결은 상자를 지난다."""
    key = "case/" + "/".join(path_id.rsplit("_", 1)[0].split("_"))
    session.apply("select_scene", dict(key=key))
    session.apply("start", dict(path_id=path_id, mode=mode))
    session._run.join()
    session._settle()
    result = session.last_result
    assert result["path_id"] == path_id and result["mode"] == mode
    assert result["outcome"] in ((kinematic,) if mode == "KINEMATIC" else (physics, "STOPPED"))
    if mode == "PHYSICS" and physics == "PASS":
        assert result["outcome"] == "PASS"


# ---------------------------------------------------------------------------
# 통신
# ---------------------------------------------------------------------------


def _command(app, number, command, **args):
    app.send("command", id=number, name=command, args=args)


def _response(app) -> tuple[dict, list[str]]:
    """다음 응답과 그 앞에 온 메시지 종류."""
    seen = []
    while (message := app.receive()[0])["type"] != "response":
        seen.append(message["type"])
    return message, seen


def test_protocol_1_client_is_rejected(parts):
    config, catalog, model = parts
    with running_server(config, catalog, model) as server, app_client(server.port) as app:
        app.hello(model.sha256, protocol=1)
        reject = app.expect("reject")
        assert reject["code"] == "PROTOCOL_MISMATCH" and reject["expected"] == 2 and reject["actual"] == 1
        app.expect_closed()


def test_welcome_and_scene_messages(parts):
    config, catalog, model = parts
    with running_server(config, catalog, model) as server, app_client(server.port) as app:
        welcome, scene, _ = app.connect(model.sha256)
        assert welcome["protocol"] == 2
        assert [t["type_id"] for t in welcome["catalog"]["benchmark"]["types"]] == TYPES
        assert scene["case"] is None
        _command(app, 1, "select_scene", key=DETOUR)
        scene = app.expect("scene")
        assert app.expect("response")["status"] == "applied"
        assert scene["case"]["case_id"] == "arc-detour" and scene["appearance"] == {"box": [0.3, 0.38, 0.52, 1.0]}


def test_repeated_select_is_answered_again_without_reapplying(parts):
    config, catalog, model = parts
    with running_server(config, catalog, model) as server, app_client(server.port) as app:
        app.connect(model.sha256)
        _command(app, 1, "select_scene", key=DETOUR)
        first, seen = _response(app)
        assert "scene" in seen
        _command(app, 2, "set_joints", scene_id=catalog.scene(DETOUR).scene_id, positions=[0.1] * 6)
        assert _response(app)[0]["status"] == "applied"
        _command(app, 1, "select_scene", key=DETOUR)  # 재전송: 다시 적용하면 시작 자세로 돌아간다
        again, seen = _response(app)
        assert again == first and "scene" not in seen
        assert server.session.snapshot()["positions"] == [0.1] * 6


def test_quick_selections_end_on_the_last_case(parts):
    """연달아 보낸 두 선택: 받은 순서대로 응답하고, 두 번째 장면 뒤에는 첫 장면의 상태가 오지 않는다."""
    config, catalog, model = parts
    with running_server(config, catalog, model) as server, app_client(server.port, timeout=15) as app:
        app.connect(model.sha256)
        done = threading.Event()

        def publish():
            while not done.is_set():
                server.publish()

        publisher = threading.Thread(target=publish)
        publisher.start()
        try:
            for round_ in range(5):
                first, second = (PAN_LEFT, DETOUR) if round_ % 2 else (DETOUR, PAN_LEFT)
                _command(app, 2 * round_ + 1, "select_scene", key=first)
                _command(app, 2 * round_ + 2, "select_scene", key=second)
                answered, scene = [], None
                while len(answered) < 2:
                    message = app.receive()[0]
                    if message["type"] == "response":
                        answered.append(message["id"])
                    elif message["type"] == "scene":
                        scene = message
                    elif message["type"] == "snapshot" and scene is not None:
                        assert message["scene_id"] == scene["scene_id"]
                assert answered == [2 * round_ + 1, 2 * round_ + 2]
                assert scene["scene_key"] == second
                assert server.session.scene_message()["scene_key"] == second
        finally:
            done.set()
            publisher.join()
