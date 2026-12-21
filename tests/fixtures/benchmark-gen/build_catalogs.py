"""시험 카탈로그 자산을 만든다(specs/005-benchmark-case-generation tasks T007).

    PYTHONPATH=core /home/seolj/miniforge3/envs/motionlab/bin/python tests/fixtures/benchmark-gen/build_catalogs.py

결과는 ``tests/fixtures/benchmark-gen/catalogs/``에 쓰고 Git으로 추적한다. 다시 실행하면 같은 파일이 나온다(날짜·값 고정).
장면과 경로는 기본 장면 기하에서 정한 해석적 입력이다. Core로 구하는 것은 식별자와 정의값뿐이다: 장면 ID, 파일 해시, 목표 TCP Pose
(정의상 FK(reference_goal_q), data-model §BenchmarkCase), 기존 규칙의 시간표. 참조 경로가 구간 검사를 통과하는지는 만들 때 확인만
하고(시험 자산의 전제), 기대 판정으로 저장하지 않는다. 자세한 내용은 같은 폴더의 README.md.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import numpy as np
import yaml

from motionlab_core.benchmark_catalog import CATALOG_FORMAT, file_sha256
from motionlab_core.config import DEFAULT_COLLISION_POLICY_PATH, DEFAULT_TOLERANCES_PATH
from motionlab_core.contracts import JointPath, PathProvenance, TimetableRule
from motionlab_core.model import compute_model_id
from motionlab_core.paths import build_timetable
from motionlab_core.scene import compute_scene_id, parse_scene_definition
from motionlab_core.simulation import Simulation

ROOT = Path(__file__).resolve().parent / "catalogs"
TYPES_REF = "../../../../benchmark/types.yaml"
DATE = "2026-12-21"
HOME = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]  # ur5e.xml keyframe home
HOME_TCP = (-0.134, 0.492, 0.488)  # tests/fixtures/paths/README.md 기구학 fixture
RULE = TimetableRule(max_joint_speed_rad_s=0.5, min_segment_s=0.1)  # configs/validation/tolerances.yaml replay


def _rz(angle: float, p: tuple[float, float, float]) -> list[float]:
    c, s = math.cos(angle), math.sin(angle)
    return [round(c * p[0] - s * p[1], 4), round(s * p[0] + c * p[1], 4), p[2]]


def _q(*delta: float) -> list[float]:
    return [round(h + d, 6) for h, d in zip(HOME, delta + (0.0,) * (6 - len(delta)))]


# 장면: 장애물 없음, 그리고 상자 하나(Home TCP를 World z축으로 0.6 rad 돌린 위치, 반변 0.05 m). pan만 +1.0 rad 이상 도는 직접
# 연결은 0.6 rad에서 손목이 상자를 지나므로 막힌다. shoulder_lift를 −1.9(또는 −2.2) rad로 젖혀 TCP를 올리고 당긴 뒤 돌면 피한다.
SCENES = {
    "open-space-home": dict(obstacles=[]),
    "single-obstacle-arc-box": dict(obstacles=[dict(name="box", shape="box", position=_rz(0.6, HOME_TCP),
                                                    orientation=[1.0, 0.0, 0.0, 0.0], size=[0.05, 0.05, 0.05])]),
}


def _detour(pan: float, lift: float) -> list[list[float]]:
    return [HOME, _q(0.0, lift - HOME[1]), _q(pan, lift - HOME[1]), _q(pan)]


# (type_id, case_id, 목록, 장면, waypoints, expected_direct, appearance, 표시 이름, 설명, 관찰 의도)
CASES = [
    ("open-space", "pan-left", "catalog", "open-space-home", [HOME, _q(0.5)], "VALID", {},
     "왼쪽 회전", "Home에서 shoulder_pan만 +0.5 rad", "어깨 회전만으로 TCP가 옆으로 이동"),
    ("open-space", "wrist-turn", "catalog", "open-space-home", [HOME, _q(-0.4, 0, 0, -0.3, 0, 0.5)], "VALID", {},
     "손목 자세 변화", "pan −0.4, wrist_1 −0.3, wrist_3 +0.5 rad", "위치와 방향이 함께 바뀜"),
    ("single-obstacle", "arc-detour", "catalog", "single-obstacle-arc-box", _detour(1.2, -1.9), "BLOCKED",
     {"box": "slate-blue"}, "상자 위 우회", "pan +1.2 rad 사이에 상자", "팔을 젖혀 상자 위로 지나감"),
    ("single-obstacle", "arc-detour-high", "catalog", "single-obstacle-arc-box", _detour(1.0, -2.2), "BLOCKED",
     {"box": "brown"}, "더 높이 우회", "pan +1.0 rad 사이에 상자", "더 크게 젖혀 지나감"),
    ("single-obstacle", "arc-review", "review", "single-obstacle-arc-box", _detour(1.4, -1.9), "BLOCKED",
     {"box": "warm-gray"}, "검토 후보", "pan +1.4 rad 사이에 상자", "승인 대기 후보"),
]


class _NoAliasDumper(yaml.SafeDumper):
    def ignore_aliases(self, data: object) -> bool:
        return True


def _dump(path: Path, data: object, header: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.dump(data, Dumper=_NoAliasDumper, sort_keys=False, allow_unicode=True, default_flow_style=None, width=120)
    path.write_text(header + text, encoding="utf-8")


def _scene_files(model_id) -> dict[str, tuple[Path, str, object]]:
    out = {}
    for name, extra in SCENES.items():
        data = dict(name=name, base_proxy="pose_base_proxy", initial_joint_positions=HOME, **extra)
        definition = parse_scene_definition(data)
        file = ROOT / "scenes" / f"{name}.yaml"
        _dump(file, data, "# 시험 카탈로그 장면. build_catalogs.py가 만든다.\n")
        out[name] = (file, compute_scene_id(definition, model_id), definition)
    return out


def _path_file(file: Path, path_id: str, scene_rel: str, scene_id: str, purpose: str, waypoints, times, source_case: str,
               basis: str, approved: bool) -> None:
    provenance = dict(kind="benchmark_generated", source_case=source_case,
                      trace_ref=f"benchmark/cases/{source_case}/validation.yaml", author="tests", created_on=DATE,
                      basis=basis)
    if approved:
        provenance["approval"] = dict(approved_by="tests", approved_on=DATE, scope="시험 카탈로그",
                                      revalidation_ref="validation.yaml", min_distance_m=0.02)
    PathProvenance(**provenance | {"approval": None})  # 형식 확인(승인 기록 제외)
    data = dict(path_id=path_id, scene=scene_rel, scene_id=scene_id, purpose=purpose, waypoints=waypoints)
    if times is not None:
        data["times"] = times
    data["provenance"] = provenance
    _dump(file, data, "# 시험 카탈로그 경로. build_catalogs.py가 만든다.\n")


def _ref(file: Path) -> dict[str, str]:
    return dict(ref=file.relative_to(ROOT).as_posix(), sha256=file_sha256(file))


def build() -> dict[str, list[dict]]:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    model_id = compute_model_id()
    identity = dict(model_id=str(model_id), collision_policy_sha256=file_sha256(DEFAULT_COLLISION_POLICY_PATH),
                    tolerances_sha256=file_sha256(DEFAULT_TOLERANCES_PATH))
    scenes = _scene_files(model_id)
    lists: dict[str, list[dict]] = {"catalog": [], "review": []}
    for type_id, case_id, listed, scene_name, waypoints, expected, appearance, title, description, intent in CASES:
        scene_file, scene_sid, definition = scenes[scene_name]
        scene_id = str(scene_sid)
        folder = ROOT / "cases" / type_id / case_id
        scene_rel = Path("../../../scenes") / scene_file.name
        start, goal = waypoints[0], waypoints[-1]
        source_case = f"{type_id}/{case_id}"

        with Simulation(definition) as sim:
            for a, b in zip(waypoints[:-1], waypoints[1:]):
                verdict = sim.collision.check_interval(a, b).verdict.value
                assert verdict == "VALID", (case_id, a, b, verdict)
            direct_verdict = sim.collision.check_interval(start, goal).verdict.value
            assert (direct_verdict == "VALID") == (expected == "VALID"), (case_id, direct_verdict)
            pose = sim.kinematics.tcp_pose(goal)

        joint_path = JointPath(path_id="tmp", model_id=model_id, scene_id=scene_sid, waypoints=waypoints,
                               provenance=PathProvenance(kind="test_fixture", author="t", created_on=DATE,
                                                         basis="analytic"), purpose="normal")
        times = build_timetable(joint_path, RULE).times.tolist()
        approved = listed == "catalog"
        _path_file(folder / "direct.yaml", f"{type_id}_{case_id}_direct", scene_rel.as_posix(), scene_id,
                   "normal" if expected == "VALID" else "expected_collision", [start, goal], None, source_case,
                   "analytic", False)
        _path_file(folder / "reference.yaml", f"{type_id}_{case_id}_ref", scene_rel.as_posix(), scene_id, "normal",
                   waypoints, times, source_case, "user_approval", approved)
        _dump(folder / "validation.yaml", dict(fixture=True, auto_result="PASS", note="시험 카탈로그용 자리 표시 기록"))
        entry = dict(
            type_id=type_id, case_id=case_id, display_name=title, description=description, motion_intent=intent,
            representative=expected == "BLOCKED" or case_id == "pan-left",
            scene=dict(ref=f"scenes/{scene_file.name}", scene_id=scene_id, sha256=file_sha256(scene_file)),
            start_q=start, goal_tcp_pose=dict(position=pose.position.tolist(), quaternion=pose.quaternion.tolist()),
            constraints={}, reference_goal_q=goal, expected_direct=expected,
            direct=_ref(folder / "direct.yaml"), reference=_ref(folder / "reference.yaml"),
            validation=_ref(folder / "validation.yaml"),
        )
        if approved:
            _dump(folder / "approval.yaml", dict(
                decision="approved", decided_on=f"{DATE}T22:00", recorded_on=f"{DATE}T22:00",
                quote="시험 카탈로그 자산(사용자 결정 아님)", scope="시험 카탈로그",
                validation_sha256=entry["validation"]["sha256"]))
            entry["approval"] = _ref(folder / "approval.yaml")
        entry.update(approval_status="approved" if approved else "pending", appearance=appearance, identity=identity)
        lists[listed].append(entry)
    return lists


def _variant(name: str, cases: list[dict], comment: str, *, types: bool = True) -> None:
    data: dict = dict(format=CATALOG_FORMAT)
    if types:
        data["types"] = TYPES_REF
    data["cases"] = cases
    _dump(ROOT / name, data, f"# {comment}\n")


def _with(entry: dict, **changes) -> dict:
    out = {**entry}
    for key, value in changes.items():
        if "." in key:
            outer, inner = key.split(".", 1)
            out[outer] = {**out[outer], inner: value}
        else:
            out[key] = value
    return out


def main() -> None:
    lists = build()
    catalog, review = lists["catalog"], lists["review"]
    a = catalog[0]  # open-space/pan-left
    s = catalog[2]  # single-obstacle/arc-detour
    zero = "sha256:" + "0" * 64

    # 정상과 경계
    _variant("catalog.yaml", catalog, "정상: 공식 사례 4개(open-space 2, single-obstacle 2)")
    _variant("review.yaml", review, "정상 검토 목록: single-obstacle 후보 1개", types=False)
    _variant("review-only.yaml", [], "경계: 공식 사례 없음(검토 목록만 쓰는 경우)")

    # 항목 오류(첫 항목만 바꾸고 나머지는 정상으로 둔다)
    errors = {
        "err-duplicate.yaml": ("중복 (type_id, case_id)", [a, _with(a, display_name="중복")]),
        "err-unknown-type.yaml": ("알 수 없는 유형", [_with(a, type_id="warehouse")]),
        "err-missing-ref.yaml": ("없는 참조 파일", [_with(a, **{"validation.ref": "cases/open-space/pan-left/none.yaml"})]),
        "err-sha.yaml": ("SHA-256 불일치", [_with(a, **{"reference.sha256": zero})]),
        "err-scene-id.yaml": ("장면 ID 불일치", [_with(a, **{"scene.scene_id": "open-space-home@sha256:000000000000"})]),
        "err-model.yaml": ("모델 ID 불일치", [_with(a, **{"identity.model_id": "menagerie/other@x"})]),
        "err-policy.yaml": ("충돌 정책 해시 불일치", [_with(a, **{"identity.collision_policy_sha256": zero})]),
        "err-tolerances.yaml": ("허용차 해시 불일치", [_with(a, **{"identity.tolerances_sha256": zero})]),
        "err-pending.yaml": ("공식 목록의 pending 항목", [_with(a, approval_status="pending")]),
        "err-no-approval.yaml": ("승인 기록 없음", [{k: v for k, v in a.items() if k != "approval"}]),
        "err-unknown-key.yaml": ("항목의 알 수 없는 키", [_with(a, speed=1.0)]),
        "err-ref-experiment.yaml": ("experiment/ 상대 경로", [_with(a, **{"validation.ref": "experiment/validation.yaml"})]),
        "err-ref-absolute.yaml": ("절대 경로", [_with(a, **{"validation.ref": "/tmp/validation.yaml"})]),
        "err-ref-dotdot.yaml": ("..로 밖을 가리킴", [_with(a, **{"validation.ref": "cases/../experiment/validation.yaml"})]),
        "err-ref-repo.yaml": ("..로 카탈로그 밖", [_with(a, **{"scene.ref": "../../../../configs/scenes/default.yaml"})]),
        "err-appearance-palette.yaml": ("팔레트에 없는 색", [_with(s, appearance={"box": "red"})]),
        "err-appearance-obstacle.yaml": ("장면에 없는 장애물", [_with(s, appearance={"table": "brown"})]),
        "err-constraints.yaml": ("요청 제약이 비어 있지 않음", [_with(a, constraints={"max_time_s": 3.0})]),
        "err-goal-pose.yaml": ("목표 Pose가 FK와 다름", [_with(a, **{"goal_tcp_pose.position": [0.1, 0.2, 0.3]})]),
        "err-start-q.yaml": ("start_q가 장면 초기 자세와 다름", [_with(a, start_q=HOME[:5] + [0.1])]),
    }
    for name, (comment, cases) in errors.items():
        _variant(name, cases + catalog[1:2], f"오류: {comment}. 둘째 항목은 정상")
    _variant("review-err-approved.yaml", [_with(review[0], approval_status="approved")],
             "오류(검토 목록): approved 항목", types=False)
    _variant("review-err-duplicate.yaml", [_with(review[0], case_id=a["case_id"], type_id=a["type_id"])],
             "오류(검토 목록): 공식 목록과 겹치는 사례", types=False)
    # Windows 시험(tests/windows/win_benchmark.py)용: 정상 사례와 오류 사례 네 종류를 한 목록에 둔다.
    # 오류 항목은 case_id가 달라 서로 겹치지 않고, 각각 의도한 검사에서 먼저 걸린다.
    _variant("windows-errors.yaml", [
        a, s,
        _with(a, case_id="err-missing", display_name="오류: 없는 파일",
              **{"validation.ref": "cases/open-space/pan-left/none.yaml"}),
        _with(a, case_id="err-scene-id", display_name="오류: 장면 ID",
              **{"scene.scene_id": "open-space-home@sha256:000000000000"}),
        _with(a, case_id="err-sha", display_name="오류: 해시", **{"reference.sha256": zero}),
        _with(a, case_id="err-policy", display_name="오류: 설정 불일치",
              **{"identity.collision_policy_sha256": zero}),
    ], "Windows 시험: 정상 2개와 오류 4개(없는 파일, 장면 ID, 해시, 충돌 정책 해시)")
    # experiment/ 아래 파일(밖을 가리키는 참조의 대상, 존재해야 위치 검사가 원인임을 보인다)
    _dump(ROOT / "experiment" / "validation.yaml", dict(fixture=True))

    # 파일 전체 오류
    (ROOT / "err-file-duplicate-key.yaml").write_text(
        f"# 파일 오류: 최상위 중복 키\nformat: {CATALOG_FORMAT}\ntypes: {TYPES_REF}\ncases: []\ncases: []\n", encoding="utf-8")
    (ROOT / "err-file-unknown-key.yaml").write_text(
        f"# 파일 오류: 최상위 알 수 없는 키\nformat: {CATALOG_FORMAT}\ntypes: {TYPES_REF}\ncases: []\nowner: x\n",
        encoding="utf-8")
    (ROOT / "err-file-format.yaml").write_text(
        f"# 파일 오류: 형식 이름\nformat: motionlab-benchmark-catalog/9\ntypes: {TYPES_REF}\ncases: []\n", encoding="utf-8")
    (ROOT / "err-file-types.yaml").write_text(
        f"# 파일 오류: 유형 파일 없음\nformat: {CATALOG_FORMAT}\ntypes: none.yaml\ncases: []\n", encoding="utf-8")


if __name__ == "__main__":
    main()
