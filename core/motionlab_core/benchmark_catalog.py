"""공식 Benchmark 카탈로그·검토 목록 읽기와 검증 (specs/005-benchmark-case-generation research R11).

파일 형식은 contracts/catalog-format.md, 필드·검증 규칙은 data-model.md §BenchmarkCase가 정본이다.

- 파일만 읽는다. 제작 도구(``motionlab_casegen``)와 OMPL을 import하지 않는다(research R3).
- 항목 하나가 잘못되면 그 항목만 ``error``를 갖고 목록에 남는다. 목록 파일 자체를 읽지 못하면 오류 항목 하나가 된다.
- 공통 입력(``case_input``)과 참조 자료(``case_reference``)를 따로 돌려준다(spec FR-023). 돌려주는 객체는 읽기 전용이고
  호출마다 새로 만든다.
- 오류 code는 기존 것을 쓴다: 형식·필드 ``INVALID_CONFIG``, 장면 ``INVALID_SCENE``, 경로 ``INVALID_PATH``,
  모델·장면·해시 불일치 ``MODEL_SCENE_MISMATCH``(data-model §오류).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

import numpy as np

from .config import DEFAULT_COLLISION_POLICY_PATH, DEFAULT_TOLERANCES_PATH, REPO_ROOT, load_tolerances
from .contracts import JointPath, PathPurpose, Pose, ProvenanceKind, SceneDefinition
from .errors import CoreError, ErrorCode
from .model import compute_model_id
from .paths import load_path
from .scene import compute_scene_id, load_scene
from .transforms import pose_error
from .yaml_io import check_keys, expect_type, join_path, load_yaml

__all__ = [
    "BenchmarkCaseEntry",
    "BenchmarkCaseInput",
    "BenchmarkCaseReference",
    "BenchmarkCatalog",
    "BenchmarkType",
    "CATALOG_FORMAT",
    "DEFAULT_CATALOG_PATH",
    "TYPES_FORMAT",
    "file_sha256",
    "load_benchmark_catalog",
    "load_benchmark_types",
]

CATALOG_FORMAT = "motionlab-benchmark-catalog/1"
TYPES_FORMAT = "motionlab-benchmark-types/1"
DEFAULT_CATALOG_PATH = REPO_ROOT / "benchmark" / "catalog.yaml"
DEFAULT_TYPES_PATH = REPO_ROOT / "benchmark" / "types.yaml"

_CODE = ErrorCode.INVALID_CONFIG
_ID_RE = re.compile(r"[a-z0-9-]{1,40}")
_SHA_RE = re.compile(r"sha256:[0-9a-f]{64}")
_ASSET_DIRS = ("scenes", "cases")

_TYPE_KEYS = ("order", "type_id", "title", "expected_direct", "intended_violation")
_VIOLATIONS = ("self", "base", "floor", "obstacle")
_DIRECT_VERDICTS = ("VALID", "BLOCKED")

_ENTRY_REQUIRED = (
    "type_id", "case_id", "display_name", "description", "motion_intent", "representative", "scene", "start_q",
    "goal_tcp_pose", "constraints", "reference_goal_q", "expected_direct", "direct", "reference", "validation",
    "approval_status", "appearance", "identity",
)
_ENTRY_KEYS = (*_ENTRY_REQUIRED, "approval")
_IDENTITY_KEYS = ("model_id", "collision_policy_sha256", "tolerances_sha256")
_APPROVAL_KEYS = ("decision", "decided_on", "recorded_on", "quote", "scope", "validation_sha256", "exception")
_APPROVED = ("approved", "approved_kinematic_only")
_LISTS = {"catalog": _APPROVED, "review": ("pending",)}


# ---------------------------------------------------------------------------
# 자료형
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BenchmarkType:
    order: int
    type_id: str
    title: str
    expected_direct: str | None  # 대표 사례의 직접 연결 판정. None이면 사례별(tabletop)
    intended_violation: str | None  # self · base · floor · obstacle


@dataclass(frozen=True)
class BenchmarkCaseInput:
    """Pose 기반 공통 입력. 참조 목표 관절 상태·경로·검증 기록을 담지 않는다(spec FR-023)."""

    scene: SceneDefinition
    start_q: np.ndarray  # (6,) rad, 읽기 전용
    goal_tcp_pose: Pose
    constraints: Mapping[str, Any]  # 이 단계는 항상 비어 있다(data-model §BenchmarkCase)


@dataclass(frozen=True)
class BenchmarkCaseReference:
    """검증·재생 자료."""

    reference_goal_q: np.ndarray  # (6,) rad, 읽기 전용
    expected_direct: str
    direct_path: JointPath
    reference_path: JointPath
    direct_file: Path
    reference_file: Path
    validation_ref: Path
    approval_ref: Path | None
    approval_status: str


@dataclass(frozen=True)
class _Loaded:
    """검증을 통과한 항목의 내용(밖에 직접 내보내지 않는다)."""

    scene: SceneDefinition
    scene_id: str
    start_q: tuple[float, ...]
    goal_position: tuple[float, ...]
    goal_quaternion: tuple[float, ...]
    reference_goal_q: tuple[float, ...]
    direct_path: JointPath
    reference_path: JointPath
    direct_file: Path
    reference_file: Path
    validation_ref: Path
    approval_ref: Path | None


@dataclass(frozen=True)
class BenchmarkCaseEntry:
    """카탈로그·검토 목록의 항목 하나. ``error``가 있으면 쓸 수 없다."""

    source: str  # catalog | review
    file: Path  # 항목을 적은 목록 파일
    index: int | None  # 목록 안 순서. 파일 전체 오류면 None
    type_id: str | None = None
    case_id: str | None = None
    display_name: str | None = None
    description: str | None = None
    motion_intent: str | None = None
    representative: bool | None = None
    expected_direct: str | None = None
    approval_status: str | None = None
    appearance: Mapping[str, tuple[float, ...]] = field(default_factory=lambda: MappingProxyType({}))
    error: CoreError | None = None
    _loaded: _Loaded | None = field(default=None, repr=False, compare=False)

    @property
    def key(self) -> str:
        """서비스 장면 키(data-model §식별자). 사례 ID를 읽지 못한 항목은 목록 파일과 순서로 만든다."""
        if self.type_id is not None and self.case_id is not None:
            return f"case/{self.type_id}/{self.case_id}"
        suffix = "" if self.index is None else f"[{self.index}]"
        return f"file/{self.file.name}{suffix}"

    @property
    def physics_limited(self) -> bool:
        return self.approval_status == "approved_kinematic_only"

    @property
    def scene_id(self) -> str | None:
        return None if self._loaded is None else self._loaded.scene_id

    @property
    def path_ids(self) -> tuple[str, ...]:
        if self._loaded is None:
            return ()
        return (self._loaded.reference_path.path_id, self._loaded.direct_path.path_id)

    def _usable(self) -> _Loaded:
        if self._loaded is None:
            raise self.error or CoreError(_CODE, f"{self.key} is not usable")
        return self._loaded

    def case_input(self) -> BenchmarkCaseInput:
        loaded = self._usable()
        return BenchmarkCaseInput(
            scene=loaded.scene,  # SceneDefinition은 불변이다
            start_q=_ro(loaded.start_q),
            goal_tcp_pose=Pose(position=np.array(loaded.goal_position), quaternion=np.array(loaded.goal_quaternion)),
            constraints=MappingProxyType({}),
        )

    def case_reference(self) -> BenchmarkCaseReference:
        loaded = self._usable()
        return BenchmarkCaseReference(
            reference_goal_q=_ro(loaded.reference_goal_q),
            expected_direct=str(self.expected_direct),
            direct_path=loaded.direct_path,
            reference_path=loaded.reference_path,
            direct_file=loaded.direct_file,
            reference_file=loaded.reference_file,
            validation_ref=loaded.validation_ref,
            approval_ref=loaded.approval_ref,
            approval_status=str(self.approval_status),
        )

    def summary(self) -> dict[str, Any]:
        """통신 ``welcome.catalog.scenes[*].benchmark`` 필드(contracts/catalog-protocol.md). 읽은 만큼 채운다."""
        loaded = self._loaded
        return dict(
            type_id=self.type_id, case_id=self.case_id, display_name=self.display_name, description=self.description,
            motion_intent=self.motion_intent, approval_status=self.approval_status,
            representative=self.representative, expected_direct=self.expected_direct,
            physics_limited=self.physics_limited,
            start_q=None if loaded is None else list(loaded.start_q),
            reference_goal_q=None if loaded is None else list(loaded.reference_goal_q),
        )

    def scene_case(self) -> dict[str, Any]:
        """통신 ``scene.case`` 필드."""
        loaded = self._usable()
        return dict(
            type_id=self.type_id, case_id=self.case_id, approval_status=self.approval_status,
            physics_limited=self.physics_limited,
            goal_tcp_pose=dict(position=list(loaded.goal_position), quaternion=list(loaded.goal_quaternion)),
            reference_goal_q=list(loaded.reference_goal_q),
        )


@dataclass(frozen=True)
class BenchmarkCatalog:
    types: tuple[BenchmarkType, ...]
    palette: Mapping[str, tuple[float, ...]]
    entries: tuple[BenchmarkCaseEntry, ...]  # 공식 항목 뒤 검토 항목, 각 파일 순서
    review_included: bool = False

    def entry(self, type_id: str, case_id: str) -> BenchmarkCaseEntry:
        """사례 항목. 없으면 ``INVALID_INPUT``. 오류 항목도 그대로 돌려준다."""
        for item in self.entries:
            if item.type_id == type_id and item.case_id == case_id:
                return item
        raise CoreError(ErrorCode.INVALID_INPUT, f"no benchmark case {type_id}/{case_id}", field="case_id")

    def case_input(self, type_id: str, case_id: str) -> BenchmarkCaseInput:
        """공통 입력. 오류 항목이면 그 오류를 던진다."""
        return self.entry(type_id, case_id).case_input()

    def case_reference(self, type_id: str, case_id: str) -> BenchmarkCaseReference:
        return self.entry(type_id, case_id).case_reference()

    def cases_of(self, type_id: str) -> tuple[BenchmarkCaseEntry, ...]:
        """유형의 항목. 공식 사례 뒤에 검토 후보 순서다(contracts/catalog-protocol.md ``case_keys``)."""
        return tuple(item for item in self.entries if item.type_id == type_id)

    @property
    def errors(self) -> tuple[BenchmarkCaseEntry, ...]:
        return tuple(item for item in self.entries if item.error is not None)


# ---------------------------------------------------------------------------
# 읽기
# ---------------------------------------------------------------------------


def file_sha256(path: str | Path) -> str:
    """파일 바이트의 ``sha256:<64 hex>``."""
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_benchmark_types(
    path: str | Path = DEFAULT_TYPES_PATH,
) -> tuple[tuple[BenchmarkType, ...], Mapping[str, tuple[float, ...]]]:
    """유형 파일을 읽는다. 위반은 ``INVALID_CONFIG``."""
    data = check_keys(load_yaml(path, error_code=_CODE), allowed=("format", "types", "palette"),
                      required=("format", "types", "palette"), error_code=_CODE)
    if data["format"] != TYPES_FORMAT:
        raise CoreError(_CODE, f"expected format {TYPES_FORMAT!r}, got {data['format']!r}", field="format")
    types = []
    for index, raw in enumerate(expect_type(data["types"], list, path="types", error_code=_CODE)):
        where = join_path("types", index)
        item = check_keys(raw, allowed=_TYPE_KEYS, required=_TYPE_KEYS, path=where, error_code=_CODE)
        order = expect_type(item["order"], int, path=f"{where}.order", error_code=_CODE)
        type_id = _identifier(item["type_id"], f"{where}.type_id")
        title = _text(item["title"], f"{where}.title")
        expected = item["expected_direct"]
        if expected is not None and expected not in _DIRECT_VERDICTS:
            raise CoreError(_CODE, f"expected one of {_DIRECT_VERDICTS} or null", field=f"{where}.expected_direct")
        violation = item["intended_violation"]
        if violation is not None and violation not in _VIOLATIONS:
            raise CoreError(_CODE, f"expected one of {_VIOLATIONS} or null", field=f"{where}.intended_violation")
        types.append(BenchmarkType(order, type_id, title, expected, violation))
    if [t.order for t in types] != list(range(1, len(types) + 1)):
        raise CoreError(_CODE, "type order must be 1, 2, ... in file order", field="types")
    if len({t.type_id for t in types}) != len(types):
        raise CoreError(_CODE, "type_id must be unique", field="types")

    palette = {}
    for name, rgba in expect_type(data["palette"], dict, path="palette", error_code=_CODE).items():
        where = f"palette.{name}"
        if not isinstance(name, str) or not _ID_RE.fullmatch(name):
            raise CoreError(_CODE, f"invalid colour name {name!r}", field=where)
        values = _floats(rgba, 4, where)
        if not all(0.0 <= v <= 1.0 for v in values) or values[3] != 1.0:
            raise CoreError(_CODE, "colour components must be within [0, 1] and opaque (alpha 1)", field=where)
        palette[name] = values
    return tuple(types), MappingProxyType(palette)


def load_benchmark_catalog(
    catalog: str | Path = DEFAULT_CATALOG_PATH,
    review: str | Path | None = None,
    *,
    collision_policy: str | Path = DEFAULT_COLLISION_POLICY_PATH,
    tolerances: str | Path = DEFAULT_TOLERANCES_PATH,
) -> BenchmarkCatalog:
    """공식 카탈로그와(주면) 검토 목록을 읽어 검증한다.

    ``collision_policy``·``tolerances``는 현재 쓰는 설정 파일이다. 항목의 ``identity`` 해시를 이 파일들과 비교한다.
    유형 정의는 공식 카탈로그 파일의 ``types``가 가리키는 파일이다. 그 파일을 읽지 못하면 모든 항목이 오류다.
    """
    catalog = Path(catalog).resolve()
    context = _Context(
        model_id=str(compute_model_id()),
        policy_sha=file_sha256(collision_policy),
        tolerances_sha=file_sha256(tolerances),
        fk_tolerances=load_tolerances(tolerances),
    )
    types: tuple[BenchmarkType, ...] = ()
    palette: Mapping[str, tuple[float, ...]] = MappingProxyType({})
    try:
        raw_catalog = _list_file(catalog)
        if "types" not in raw_catalog:
            raise CoreError(_CODE, "the catalog must name its types file", field="types")
        types_path = (catalog.parent / _text(raw_catalog["types"], "types")).resolve()
        types, palette = load_benchmark_types(types_path)
    except CoreError as exc:
        return BenchmarkCatalog((), palette, (BenchmarkCaseEntry("catalog", catalog, None, error=exc),),
                                review is not None)
    context.types = {t.type_id: t for t in types}
    context.palette = palette

    try:
        entries = _entries("catalog", catalog, raw_catalog, context)
        if review is not None:
            review = Path(review).resolve()
            try:
                raw_review = _list_file(review)
            except CoreError as exc:
                entries.append(BenchmarkCaseEntry("review", review, None, error=exc))
            else:
                entries += _entries("review", review, raw_review, context)
    finally:
        context.close()
    return BenchmarkCatalog(types, palette, tuple(_reject_duplicates(entries)), review is not None)


# ---------------------------------------------------------------------------
# 내부
# ---------------------------------------------------------------------------


@dataclass
class _Context:
    model_id: str
    policy_sha: str
    tolerances_sha: str
    fk_tolerances: Any
    types: dict[str, BenchmarkType] = field(default_factory=dict)
    palette: Mapping[str, tuple[float, ...]] = field(default_factory=dict)
    _simulation: Any = None

    def tcp_pose(self, scene: SceneDefinition, q: tuple[float, ...]) -> Pose:
        """공개 FK. 관절 한계 밖이면 ``OUT_OF_RANGE``. 장애물은 FK에 영향이 없어 시뮬레이션 하나를 같이 쓴다."""
        if self._simulation is None:
            from .simulation import Simulation  # 무거운 import·모델 합성은 쓸 때만

            self._simulation = Simulation(SceneDefinition(name="benchmark-fk", base_proxy=scene.base_proxy))
        return self._simulation.kinematics.tcp_pose(np.array(q))

    def close(self) -> None:
        if self._simulation is not None:
            self._simulation.close()
            self._simulation = None


def _list_file(path: Path) -> Mapping[str, Any]:
    data = check_keys(load_yaml(path, error_code=_CODE), allowed=("format", "types", "cases"),
                      required=("format", "cases"), error_code=_CODE)
    if data["format"] != CATALOG_FORMAT:
        raise CoreError(_CODE, f"expected format {CATALOG_FORMAT!r}, got {data['format']!r}", field="format")
    cases = data["cases"]
    if cases is None:
        data = dict(data, cases=[])
    else:
        expect_type(cases, list, path="cases", error_code=_CODE)
    return data


def _entries(source: str, file: Path, data: Mapping[str, Any], context: _Context) -> list[BenchmarkCaseEntry]:
    return [_entry(source, file, index, raw, context) for index, raw in enumerate(data["cases"])]


def _entry(source: str, file: Path, index: int, raw: Any, context: _Context) -> BenchmarkCaseEntry:
    entry = BenchmarkCaseEntry(source, file, index)
    where = join_path("cases", index)
    # 사례 ID는 다른 검사보다 먼저 읽어, 오류 항목도 어느 사례인지 보이게 한다.
    if isinstance(raw, Mapping):
        ids = {k: raw.get(k) for k in ("type_id", "case_id")}
        if all(isinstance(v, str) and _ID_RE.fullmatch(v) for v in ids.values()):
            entry = replace(entry, **ids)
        # 오류 항목도 읽을 수 있는 표시 정보는 보인다(contracts/catalog-protocol.md).
        shown = {k: raw.get(k) for k in ("display_name", "description", "motion_intent", "approval_status",
                                          "expected_direct") if isinstance(raw.get(k), str)}
        if isinstance(raw.get("representative"), bool):
            shown["representative"] = raw["representative"]
        entry = replace(entry, **shown)
    try:
        return _check_entry(entry, raw, where, context)
    except CoreError as exc:
        return replace(entry, error=exc)


def _check_entry(entry: BenchmarkCaseEntry, raw: Any, where: str, context: _Context) -> BenchmarkCaseEntry:
    item = check_keys(raw, allowed=_ENTRY_KEYS, required=_ENTRY_REQUIRED, path=where, error_code=_CODE)
    f = lambda key: f"{where}.{key}"  # noqa: E731
    type_id = _identifier(item["type_id"], f("type_id"))
    case_id = _identifier(item["case_id"], f("case_id"))
    entry = replace(entry, type_id=type_id, case_id=case_id)
    if type_id not in context.types:
        raise CoreError(_CODE, f"unknown type_id {type_id!r}", field=f("type_id"))
    status = _text(item["approval_status"], f("approval_status"))
    if status not in _LISTS[entry.source]:
        raise CoreError(_CODE, f"{entry.source} list accepts approval_status {_LISTS[entry.source]}, got {status!r}",
                        field=f("approval_status"))
    expected_direct = _text(item["expected_direct"], f("expected_direct"))
    if expected_direct not in _DIRECT_VERDICTS:
        raise CoreError(_CODE, f"expected one of {_DIRECT_VERDICTS}", field=f("expected_direct"))
    entry = replace(
        entry,
        display_name=_text(item["display_name"], f("display_name")),
        description=_text(item["description"], f("description")),
        motion_intent=_text(item["motion_intent"], f("motion_intent")),
        representative=expect_type(item["representative"], bool, path=f("representative"), error_code=_CODE),
        expected_direct=expected_direct,
        approval_status=status,
    )
    constraints = item["constraints"]
    if not isinstance(constraints, Mapping) or constraints:
        raise CoreError(_CODE, "this stage defines no request constraints; expected {}", field=f("constraints"))

    # 식별자: 모델·정책·허용차가 현재 값과 다르면 승인 당시와 다른 조건이다.
    identity = check_keys(item["identity"], allowed=_IDENTITY_KEYS, required=_IDENTITY_KEYS, path=f("identity"),
                          error_code=_CODE)
    for key, current in (("model_id", context.model_id), ("collision_policy_sha256", context.policy_sha),
                         ("tolerances_sha256", context.tolerances_sha)):
        if identity[key] != current:
            raise CoreError(ErrorCode.MODEL_SCENE_MISMATCH, f"{key} is {identity[key]!r}, current is {current!r}",
                            field=f"{f('identity')}.{key}")

    # 참조 파일: 위치 → 존재 → 해시
    base = entry.file.parent
    scene_ref = _ref(item["scene"], base, f("scene"), extra=("scene_id",))
    direct_ref = _ref(item["direct"], base, f("direct"))
    reference_ref = _ref(item["reference"], base, f("reference"))
    validation_ref = _ref(item["validation"], base, f("validation"))
    approval_ref = None
    if entry.source == "catalog":
        if "approval" not in item:
            raise CoreError(_CODE, "an approved case needs its approval record", field=f("approval"))
        approval_ref = _ref(item["approval"], base, f("approval"))
    elif "approval" in item:
        raise CoreError(_CODE, "a review candidate has no approval record yet", field=f("approval"))

    # 장면
    scene = load_scene(scene_ref)
    scene_id = str(compute_scene_id(scene, compute_model_id()))
    if item["scene"]["scene_id"] != scene_id:
        raise CoreError(ErrorCode.MODEL_SCENE_MISMATCH,
                        f"scene file has scene_id {scene_id}, catalog says {item['scene']['scene_id']!r}",
                        field=f"{f('scene')}.scene_id")

    # 끝점과 목표 Pose
    start_q = _floats(item["start_q"], 6, f("start_q"))
    goal_q = _floats(item["reference_goal_q"], 6, f("reference_goal_q"))
    initial = scene.initial_joint_positions
    if initial is None or tuple(float(v) for v in initial) != start_q:
        raise CoreError(_CODE, "start_q must equal the scene's initial_joint_positions", field=f("start_q"))
    pose = check_keys(item["goal_tcp_pose"], allowed=("position", "quaternion"), required=("position", "quaternion"),
                      path=f("goal_tcp_pose"), error_code=_CODE)
    goal_position = _floats(pose["position"], 3, f"{f('goal_tcp_pose')}.position")
    goal_quaternion = _floats(pose["quaternion"], 4, f"{f('goal_tcp_pose')}.quaternion")
    if abs(math.fsum(v * v for v in goal_quaternion) - 1.0) > 1e-9:
        raise CoreError(_CODE, "goal quaternion must be a unit quaternion", field=f"{f('goal_tcp_pose')}.quaternion")
    for name, q in (("start_q", start_q), ("reference_goal_q", goal_q)):
        try:
            fk = context.tcp_pose(scene, q)
        except CoreError as exc:
            raise CoreError(_CODE, exc.message, field=f(name)) from None
        if name == "reference_goal_q":
            position_error, rotation_error = pose_error(
                fk, Pose(position=np.array(goal_position), quaternion=np.array(goal_quaternion)))
            tol = context.fk_tolerances
            if position_error > tol.fk_position_m or rotation_error > tol.fk_orientation_rad:
                raise CoreError(
                    _CODE,
                    f"goal_tcp_pose differs from FK(reference_goal_q) by {position_error!r} m, {rotation_error!r} rad",
                    field=f("goal_tcp_pose"),
                )

    # 경로
    direct = _case_path(direct_ref, f("direct"), entry, scene_ref, scene_id, "direct")
    reference = _case_path(reference_ref, f("reference"), entry, scene_ref, scene_id, "ref")
    if direct.waypoints.shape[0] != 2 or tuple(direct.waypoints[0]) != start_q or tuple(direct.waypoints[1]) != goal_q:
        raise CoreError(ErrorCode.INVALID_PATH, "direct path must be [start_q, reference_goal_q]", field=f("direct"))
    want_purpose = PathPurpose.NORMAL if expected_direct == "VALID" else PathPurpose.EXPECTED_COLLISION
    if direct.purpose is not want_purpose:
        raise CoreError(ErrorCode.INVALID_PATH, f"direct path purpose must be {want_purpose.value}", field=f("direct"))
    if tuple(reference.waypoints[0]) != start_q or tuple(reference.waypoints[-1]) != goal_q:
        raise CoreError(ErrorCode.INVALID_PATH, "reference path must run from start_q to reference_goal_q",
                        field=f("reference"))
    if reference.purpose is not PathPurpose.NORMAL or reference.times is None:
        raise CoreError(ErrorCode.INVALID_PATH, "reference path must be a normal path with times", field=f("reference"))
    approved = reference.provenance.approval is not None
    if approved != (entry.source == "catalog"):
        rule = "needs" if entry.source == "catalog" else "must not have"
        raise CoreError(ErrorCode.INVALID_PATH, f"a {entry.source} case's reference path {rule} provenance.approval",
                        field=f("reference"))

    # 승인 기록
    if approval_ref is not None:
        approval = check_keys(load_yaml(approval_ref, error_code=_CODE), allowed=_APPROVAL_KEYS,
                              required=("decision", "decided_on", "recorded_on", "quote", "scope", "validation_sha256"),
                              path="approval", error_code=_CODE)
        if approval["decision"] != entry.approval_status:
            raise CoreError(_CODE, f"approval decision {approval['decision']!r} differs from approval_status",
                            field=f("approval"))
        if approval["validation_sha256"] != item["validation"]["sha256"]:
            raise CoreError(ErrorCode.MODEL_SCENE_MISMATCH,
                            "the validation record changed after approval; revalidate and approve again",
                            field=f("approval"))

    # 표시 색
    appearance_raw = expect_type(item["appearance"], dict, path=f("appearance"), error_code=_CODE)
    names = {o.name for o in scene.obstacles}
    appearance = {}
    for name, colour in appearance_raw.items():
        if name not in names:
            raise CoreError(_CODE, f"the scene has no obstacle {name!r}", field=f"{f('appearance')}.{name}")
        if not isinstance(colour, str) or colour not in context.palette:
            raise CoreError(_CODE, f"{colour!r} is not a palette colour {sorted(context.palette)}",
                            field=f"{f('appearance')}.{name}")
        appearance[name] = context.palette[colour]

    return replace(
        entry,
        appearance=MappingProxyType(appearance),
        _loaded=_Loaded(scene, scene_id, start_q, goal_position, goal_quaternion, goal_q, direct, reference,
                        direct_ref, reference_ref, validation_ref, approval_ref),
    )


def _case_path(
    file: Path, where: str, entry: BenchmarkCaseEntry, scene_ref: Path, scene_id: str, role: str
) -> JointPath:
    try:
        path = load_path(file)
    except CoreError as exc:
        raise CoreError(exc.code, exc.message, field=f"{where}:{exc.field}" if exc.field else where) from None
    expected_id = f"{entry.type_id}_{entry.case_id}_{role}"
    if path.path_id != expected_id:
        raise CoreError(ErrorCode.INVALID_PATH, f"path_id must be {expected_id!r}, got {path.path_id!r}", field=where)
    if path.scene_path != scene_ref or str(path.scene_id) != scene_id:
        raise CoreError(ErrorCode.MODEL_SCENE_MISMATCH, "the path is for another scene file", field=where)
    prov = path.provenance
    if prov.kind is not ProvenanceKind.BENCHMARK_GENERATED or prov.source_case != f"{entry.type_id}/{entry.case_id}":
        raise CoreError(ErrorCode.INVALID_PATH,
                        f"provenance must be benchmark_generated for {entry.type_id}/{entry.case_id}", field=where)
    return path


def _ref(raw: Any, base: Path, where: str, extra: tuple[str, ...] = ()) -> Path:
    """``{ref, sha256}``을 읽고, 실제 위치가 목록 파일 옆 ``scenes/``·``cases/`` 안인지, 해시가 같은지 본다(spec FR-024)."""
    keys = ("ref", "sha256", *extra)
    item = check_keys(raw, allowed=keys, required=keys, path=where, error_code=_CODE)
    ref = _text(item["ref"], f"{where}.ref")
    if Path(ref).is_absolute() or ref.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", ref):
        raise CoreError(_CODE, f"reference must be relative, got {ref!r}", field=f"{where}.ref")
    target = (base / ref).resolve()
    if not any(target.is_relative_to((base / folder).resolve()) for folder in _ASSET_DIRS):
        raise CoreError(_CODE, f"{ref!r} is outside {' and '.join(f'{d}/' for d in _ASSET_DIRS)}",
                        field=f"{where}.ref")
    if not target.is_file():
        raise CoreError(_CODE, f"referenced file {ref!r} does not exist", field=f"{where}.ref")
    sha = _text(item["sha256"], f"{where}.sha256")
    if not _SHA_RE.fullmatch(sha):
        raise CoreError(_CODE, "expected 'sha256:<64 hex>'", field=f"{where}.sha256")
    actual = file_sha256(target)
    if actual != sha:
        raise CoreError(ErrorCode.MODEL_SCENE_MISMATCH, f"{ref} has {actual}, catalog says {sha}",
                        field=f"{where}.sha256")
    return target


def _reject_duplicates(entries: list[BenchmarkCaseEntry]) -> list[BenchmarkCaseEntry]:
    """두 목록을 합쳐 ``(type_id, case_id)``가 겹치면 모두 오류다(contracts/catalog-format.md)."""
    counts = Counter((e.type_id, e.case_id) for e in entries if e.type_id is not None and e.case_id is not None)
    result = []
    for e in entries:
        if counts.get((e.type_id, e.case_id), 0) > 1:
            e = replace(e, error=CoreError(_CODE, f"case {e.type_id}/{e.case_id} is listed more than once",
                                           field="case_id"), _loaded=None)
        result.append(e)
    return result


def _identifier(value: Any, where: str) -> str:
    text = _text(value, where)
    if not _ID_RE.fullmatch(text):
        raise CoreError(_CODE, f"invalid id {text!r}; expected [a-z0-9-]{{1,40}}", field=where)
    return text


def _text(value: Any, where: str) -> str:
    text = expect_type(value, str, path=where, error_code=_CODE)
    if not text.strip():
        raise CoreError(_CODE, "must not be empty", field=where)
    return text


def _floats(value: Any, size: int, where: str) -> tuple[float, ...]:
    items = expect_type(value, list, path=where, error_code=_CODE)
    if len(items) != size:
        raise CoreError(_CODE, f"expected {size} values, got {len(items)}", field=where)
    out = tuple(expect_type(v, float, path=join_path(where, i), error_code=_CODE) for i, v in enumerate(items))
    if not all(math.isfinite(v) for v in out):
        raise CoreError(_CODE, "values must be finite", field=where)
    return out


def _ro(values: tuple[float, ...]) -> np.ndarray:
    out = np.array(values, dtype=np.float64)
    out.flags.writeable = False
    return out
