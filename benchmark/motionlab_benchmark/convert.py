"""Benchmark 사례 변환 (T020, specs/002-benchmark-path-execution research R2, data-model §ConvertedCase).

``python -m motionlab_benchmark.convert --source benchmark/e01_v6/source.yaml`` → ``cases.yaml``, ``scenes/<name>.yaml``.

- 장면 이름은 원본 ID를 소문자로 바꾸고 ``[a-z0-9_-]`` 밖의 문자를 ``-``로 바꾼다. 원본 ID는 ``case_id``에 그대로 둔다.
- 장애물은 원본 ``name``·``type``·``pos``·``quat``·``size``를 ``name``·``shape``·``position``·``orientation``·``size``로
  값 그대로 옮긴다(단위·Quaternion 순서·반크기 규약이 같다). ``box``·``cylinder`` 밖의 ``type``은 그 사례를 제외한다.
- 베이스 원통은 원본 ``geometry.base_proxy``가 Core 상수와 같은지 확인만 한다. 원본 로봇 충돌 형상은 Core가 합성한 형상과
  종류·크기·로컬 위치를 대조한다(값은 완전 일치로 비교). 다르면 그 사례를 제외한다.
- 출력은 결정적이다(시각 같은 실행마다 바뀌는 값을 쓰지 않는다). 판독 시각은 재검증 실행 기록에 남긴다.
- 원본 전체 오류(:class:`SourceError`)면 아무 파일도 쓰지 않고 종료 코드 2로 끝낸다.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import mujoco
import yaml

from motionlab_core.config import REPO_ROOT
from motionlab_core.contracts import BASE_PROXY, GeomCategory, SceneDefinition
from motionlab_core.collision import geom_labels
from motionlab_core.errors import CoreError
from motionlab_core.scene import compose_scene, parse_scene_definition

from .source import SourceCase, SourceError, SourceRead, load_source, read_cases

__all__ = [
    "CASES_FORMAT",
    "CONVERSION_RULE",
    "ConversionExcluded",
    "ConversionResult",
    "convert",
    "convert_obstacle",
    "main",
    "normalize_name",
]

CASES_FORMAT = "motionlab-benchmark-cases/1"
CONVERSION_RULE = "e01-convert/1"  # research R2 규칙의 버전
SUPPORTED_SHAPES = ("box", "cylinder")

_NAME_RE = re.compile(r"[a-z0-9_-]{1,64}")
_MJ_CYLINDER = "mjGEOM_CYLINDER"
_EXPECTATION_KEYS = ("status", "collision", "statuses", "threshold_m", "distances_m", "min_distance_m")
_MATCH = "MATCH"
_NOT_AVAILABLE = "NOT_AVAILABLE"


class ConversionExcluded(Exception):
    """사례 하나를 변환하지 않고 제외한다(research R2 사유 코드)."""

    def __init__(self, reason_code: str, reason: str) -> None:
        super().__init__(f"{reason_code}: {reason}")
        self.reason_code = reason_code
        self.reason = reason


@dataclass(frozen=True)
class ConversionResult:
    output_dir: Path
    cases_doc: dict[str, Any]
    scenes: dict[str, dict[str, Any]]  # 파일 이름 → 장면 정의
    file_hashes: Mapping[str, str]  # 읽은 원본 파일 → SHA-256(읽기 전)


# ---------------------------------------------------------------------------
# 규칙
# ---------------------------------------------------------------------------


def normalize_name(text: str) -> str:
    """원본 ID → 장면 이름(001 data-model §SceneDefinition 이름 규칙)."""
    name = re.sub(r"[^a-z0-9_-]", "-", text.lower())
    if not _NAME_RE.fullmatch(name):
        raise ValueError(f"cannot normalize {text!r} to a scene name matching {_NAME_RE.pattern}")
    return name


def _float_list(value: Any, field: str, *, reason_code: str) -> list[float]:
    if isinstance(value, (str, bytes, Mapping)):
        raise ConversionExcluded(reason_code, f"{field}: expected an array of numbers")
    try:
        items = enumerate(value)
    except TypeError as exc:
        raise ConversionExcluded(reason_code, f"{field}: expected an array of numbers") from exc
    result = []
    for index, item in items:
        if isinstance(item, bool):
            raise ConversionExcluded(reason_code, f"{field}[{index}]: expected a number, got {item!r}")
        try:
            result.append(float(item))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ConversionExcluded(reason_code, f"{field}[{index}]: expected a number, got {item!r}") from exc
    return result


def convert_obstacle(raw: Mapping[str, Any], *, field: str = "obstacle") -> dict[str, Any]:
    """원본 장애물 하나를 1:1로 옮긴다. 지원하지 않는 형상은 :class:`ConversionExcluded`."""
    shape = raw["type"]
    if shape not in SUPPORTED_SHAPES:
        raise ConversionExcluded(
            "UNSUPPORTED_SHAPE", f"obstacle {raw.get('name')!r} has type {shape!r}; supported: {list(SUPPORTED_SHAPES)}"
        )
    return {
        "name": raw["name"],
        "shape": shape,
        "position": _float_list(raw["pos"], f"{field}.position", reason_code="INVALID_SCENE"),
        "orientation": _float_list(raw["quat"], f"{field}.orientation", reason_code="INVALID_SCENE"),
        "size": _float_list(raw["size"], f"{field}.size", reason_code="INVALID_SCENE"),
    }


def _check_base_proxy(geometry: Mapping[str, Any] | None) -> str:
    if geometry is None:
        return _NOT_AVAILABLE
    raw = geometry.get("base_proxy")
    if not isinstance(raw, Mapping):
        raise ConversionExcluded("BASE_PROXY_MISMATCH", "scene.geometry.base_proxy: expected a mapping")
    expected = {
        "type": _MJ_CYLINDER,
        "size_m": [BASE_PROXY.radius, BASE_PROXY.half_height],
        "local_xyz_m": list(BASE_PROXY.local_center),
        "local_quat_wxyz": list(BASE_PROXY.local_quaternion),
    }
    raw_size = raw.get("size_m")
    actual = {
        "type": raw.get("type"),
        "size_m": raw_size[:2] if isinstance(raw_size, list) else raw_size,
        "local_xyz_m": raw.get("local_xyz_m"),
        "local_quat_wxyz": raw.get("local_quat_wxyz"),
    }
    diff = [k for k in expected if expected[k] != actual[k]]
    if diff:
        detail = "; ".join(f"{k}: original {actual[k]} vs Core {expected[k]}" for k in diff)
        raise ConversionExcluded("BASE_PROXY_MISMATCH", f"base proxy differs from Core constant ({detail})")
    return _MATCH


@lru_cache(maxsize=1)
def _core_robot_geometry() -> dict[str, dict[str, Any]]:
    """Core가 원본 모델로 합성한 로봇 링크 충돌 형상(라벨 → body·종류·크기·로컬 위치)."""
    composed = compose_scene(SceneDefinition(name="reference", base_proxy=BASE_PROXY.name, obstacles=()))
    model = composed.model
    labels = geom_labels(composed.scene.collision_geoms)
    result = {}
    for g in composed.scene.collision_geoms:
        if g.category is not GeomCategory.ROBOT_LINK:
            continue
        result[labels[g.geom_id]] = {
            "body": g.body,
            "type": mujoco.mjtGeom(int(model.geom_type[g.geom_id])).name,
            "size_m": [float(x) for x in model.geom_size[g.geom_id]],
            "local_xyz_m": [float(x) for x in model.geom_pos[g.geom_id]],
        }
    return result


def _check_robot_geometry(geometry: Mapping[str, Any] | None) -> str:
    if geometry is None:
        return _NOT_AVAILABLE
    original = {
        k: v for k, v in geometry.items() if k != "base_proxy" and not k.startswith(("world/", "obstacle/"))
    }
    core = _core_robot_geometry()
    if set(original) != set(core):
        raise ConversionExcluded(
            "MODEL_GEOMETRY_MISMATCH",
            f"robot collision geoms differ: original {sorted(original)} vs Core {sorted(core)}",
        )
    for label in sorted(core):
        original_geom = original[label]
        if not isinstance(original_geom, Mapping):
            raise ConversionExcluded("MODEL_GEOMETRY_MISMATCH", f"scene.geometry.{label}: expected a mapping")
        for key, expected in core[label].items():
            actual = original_geom.get(key)
            if actual != expected:
                raise ConversionExcluded(
                    "MODEL_GEOMETRY_MISMATCH", f"{label}.{key}: original {actual} vs Core {expected}"
                )
    return _MATCH


def _q(value: Any, field: str) -> list[float] | None:
    return None if value is None else _float_list(value, field, reason_code="INVALID_JOINT_VALUE")


def _missing_required_field(field: str) -> ConversionExcluded:
    return ConversionExcluded("MISSING_REQUIRED_FIELD", f"missing required field: {field}")


def _require_fields(record: Mapping[str, Any] | None, *fields: str, prefix: str = "") -> None:
    for field in fields:
        if record is None or record.get(field) is None:
            raise _missing_required_field(prefix + field)


def _validate_converted_case(case: Mapping[str, Any]) -> None:
    """변환과 재검증 모두에서 비교에 필요한 입력이 있는지 확인한다."""
    _require_fields(case, "scene_file", "original_expectation")
    family = case["original_type"]
    expectation = case["original_expectation"]
    extra = case.get("q_extra") or []
    for index, item in enumerate(extra):
        _require_fields(item, "label", "q", prefix=f"q_extra[{index}].")
    if case["kind"] == "performance":
        _require_fields(case, "q_start", "q_goal")
        _require_fields(expectation, "endpoints", prefix="original_expectation.")
    elif family.startswith("EDGE-HIT"):
        _require_fields(case, "q_start", "q_goal")
        pairs = (expectation.get("collision") or {}).get("pairs")
        if not pairs:
            raise _missing_required_field("collision.pairs")
        for index, pair in enumerate(pairs):
            _require_fields(pair, "category", prefix=f"collision.pairs[{index}].")
    elif family in ("INVALID-START", "INVALID-GOAL"):
        _require_fields(case, "q_start" if family == "INVALID-START" else "q_goal")
        _require_fields(expectation, "status", prefix="original_expectation.")
    elif family == "NEAR-CONTACT":
        states = expectation.get("states")
        if not states:
            raise _missing_required_field("original_expectation.states")
        positions = {item["label"]: item["q"] for item in extra}
        for label in states:
            _require_fields(positions, label, prefix="q_extra.")
            _require_fields(states, label, prefix="original_expectation.states.")


def _extra_states(public: Mapping[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """``q_rad``·``bracket``·``bracket_rad`` → 상태 목록(라벨, 관절값)과 원본 판정이 있는 상태의 판정."""
    states: list[dict[str, Any]] = []
    expected: dict[str, str] = {}
    if public.get("family") == "NEAR-CONTACT" and "status" in public:
        _require_fields(public, "q_rad", "status")
        expected["q_rad"] = public["status"]
    if public.get("q_rad") is not None:
        states.append({"label": "q_rad", "q": _q(public["q_rad"], "q_rad")})
    statuses = public.get("statuses")
    if statuses is not None and public.get("bracket") is None and public.get("bracket_rad") is None:
        raise _missing_required_field("bracket or bracket_rad")
    for key in ("bracket", "bracket_rad"):
        items = public.get(key)
        if items is None:
            continue
        for i, item in enumerate(items):
            label = f"{key}[{i}]"
            if isinstance(item, Mapping):  # {q_rad, status, distance_m, ...}
                _require_fields(item, "q_rad", prefix=f"{label}.")
                states.append({"label": label, "q": _q(item["q_rad"], f"{label}.q_rad")})
                if "status" in item:
                    expected[label] = item["status"]
            else:
                if item is None:
                    raise _missing_required_field(label)
                states.append({"label": label, "q": _q(item, label)})
                if statuses is not None:
                    if i >= len(statuses) or statuses[i] is None:
                        raise _missing_required_field(f"statuses[{i}]")
                    expected[label] = statuses[i]
        if statuses is not None and len(statuses) > len(items):
            raise _missing_required_field(f"{key}[{len(items)}]")
    return states, expected


def _expectation(case: SourceCase, states: dict[str, str]) -> dict[str, Any]:
    if case.kind == "performance":
        # 성능 사례: 시작·목표가 유효한 계획 문제라는 Benchmark 전제(research R3). 직접 구간 기대 결과는 없다
        return {"endpoints": "valid"}
    public = case.public or {}
    expectation = {k: public[k] for k in _EXPECTATION_KEYS if k in public}
    if case.original_type == "NEAR-CONTACT":
        expectation["states"] = states
    return expectation


# ---------------------------------------------------------------------------
# 사례 변환
# ---------------------------------------------------------------------------


def _source_record(case: SourceCase) -> dict[str, Any]:
    record: dict[str, Any] = {"path": case.source_path, "sha256": case.source_sha256, **dict(case.ids)}
    public = case.public or {}
    scene = public.get("scene")
    if not isinstance(scene, Mapping):
        scene = {}
    record["model_id"] = public.get("model_id", scene.get("model_id"))
    record["collision_policy_id"] = public.get("collision_policy_id", scene.get("collision_policy_id"))
    if case.kind == "functional" and scene.get("scene_hash"):
        record["scene_hash"] = scene["scene_hash"]
    return record


def _convert_case(case: SourceCase) -> tuple[dict[str, Any], tuple[str, dict[str, Any]] | None]:
    record: dict[str, Any] = {
        "case_id": case.case_id,
        "kind": case.kind,
        "original_type": case.original_type,
        "source": _source_record(case),
        "scene_file": None,
        "q_start": None,
        "q_goal": None,
        "q_extra": [],
        "original_expectation": None,
        "conversion_basis": {"rule": CONVERSION_RULE, "base_proxy": None, "robot_geometry": None},
        "excluded": None,
    }
    if case.excluded is not None:
        record["excluded"] = {"reason_code": case.excluded[0], "reason": case.excluded[1]}
        return record, None
    public = case.public or {}
    scene = public.get("scene")
    try:
        try:
            name = normalize_name(case.case_id)
        except ValueError as exc:
            raise ConversionExcluded("INVALID_SCENE", f"name: {exc}") from exc
        scene_optional = case.kind == "functional" and (
            case.original_type in ("EDGE-HIT-SELF", "EDGE-HIT-FLOOR")
            or case.case_id.startswith(("NEAR-CONTACT-SELF", "NEAR-CONTACT-BASE", "NEAR-CONTACT-FLOOR"))
        )
        if not scene_optional:
            _require_fields(public, "scene")
        if scene is not None and not isinstance(scene, Mapping):
            raise ConversionExcluded("INVALID_SCENE", "scene: expected a mapping")
        geometry = None if scene is None else scene.get("geometry")
        if geometry is not None and not isinstance(geometry, Mapping):
            raise ConversionExcluded("INVALID_SCENE", "scene.geometry: expected a mapping")
        record["conversion_basis"]["base_proxy"] = _check_base_proxy(geometry)
        record["conversion_basis"]["robot_geometry"] = _check_robot_geometry(geometry)
        obstacles = []
        if scene is not None:
            _require_fields(scene, "obstacles", prefix="scene.")
            if not isinstance(scene["obstacles"], list):
                raise ConversionExcluded("INVALID_SCENE", "scene.obstacles: expected a list")
            for index, obstacle in enumerate(scene["obstacles"]):
                field = f"obstacles[{index}]"
                if obstacle is not None and not isinstance(obstacle, Mapping):
                    raise ConversionExcluded("INVALID_SCENE", f"scene.{field}: expected a mapping")
                _require_fields(obstacle, "name", "type", "pos", "quat", "size", prefix=f"scene.{field}.")
                obstacles.append(convert_obstacle(obstacle, field=field))
        scene_def: dict[str, Any] = {"name": name, "base_proxy": BASE_PROXY.name}
        if obstacles:
            scene_def["obstacles"] = obstacles
        try:
            parse_scene_definition(scene_def)
        except CoreError as exc:
            raise ConversionExcluded(exc.code.value, str(exc)) from exc
        q_extra, expected_states = _extra_states(public) if case.kind == "functional" else ([], {})
        converted = dict(
            record,
            scene_file=f"scenes/{name}.yaml",
            q_start=_q(public.get("q_start"), "q_start"),
            q_goal=_q(public.get("q_goal"), "q_goal"),
            q_extra=q_extra,
            original_expectation=_expectation(case, expected_states),
        )
        _validate_converted_case(converted)
    except ConversionExcluded as exc:
        record["excluded"] = {"reason_code": exc.reason_code, "reason": exc.reason}
        return record, None
    return converted, (f"{name}.yaml", scene_def)


def build(read: SourceRead) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """판독 결과 → (``cases.yaml`` 문서, 장면 파일 이름 → 장면 정의). 파일은 쓰지 않는다."""
    records = []
    scenes: dict[str, dict[str, Any]] = {}
    for case in read.cases:
        record, scene = _convert_case(case)
        records.append(record)
        if scene is not None:
            if scene[0] in scenes:
                raise SourceError(f"two cases normalize to the same scene file {scene[0]}")
            scenes[scene[0]] = scene[1]
    after = read.current_hashes()
    files = [
        {"path": rel, "sha256_before": before, "sha256_after": after[rel]}
        for rel, before in sorted(read.file_hashes.items())
    ]
    doc = {
        "format": CASES_FORMAT,
        "conversion_rule": CONVERSION_RULE,
        "source": read.dataset.as_record(),
        "source_integrity": {"unchanged": all(f["sha256_before"] == f["sha256_after"] for f in files), "files": files},
        "cases": records,
    }
    return doc, scenes


# ---------------------------------------------------------------------------
# 파일 쓰기
# ---------------------------------------------------------------------------


class _Dumper(yaml.SafeDumper):
    """숫자 목록만 한 줄(flow)로 쓴다."""


def _represent_list(dumper: yaml.SafeDumper, data: list) -> yaml.Node:
    flow = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in data) and bool(data)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


_Dumper.add_representer(list, _represent_list)


def _dump(obj: Any) -> str:
    return yaml.dump(obj, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=1000)


def _write(path: Path, header: str, obj: Any) -> None:
    path.write_text(header + _dump(obj), encoding="utf-8")


def convert(
    source_yaml: str | Path, output_dir: str | Path | None = None, *, repo_root: str | Path = REPO_ROOT
) -> ConversionResult:
    """원본을 판독·변환해 ``output_dir``(기본: ``source.yaml``이 있는 폴더)에 쓴다.

    원본 전체 오류는 :class:`SourceError`이고, 이때는 아무 파일도 쓰지 않는다.
    """
    source_yaml = Path(source_yaml)
    out = source_yaml.parent if output_dir is None else Path(output_dir)
    read = read_cases(load_source(source_yaml, repo_root=repo_root))
    doc, scenes = build(read)

    scenes_dir = out / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    for stale in scenes_dir.glob("*.yaml"):
        if stale.name not in scenes:
            stale.unlink()
    for file_name, scene_def in scenes.items():
        _write(
            scenes_dir / file_name,
            f"# motionlab_benchmark.convert ({CONVERSION_RULE})가 만든 파일. 직접 고치지 않는다.\n"
            f"# 원본 사례는 ../cases.yaml에서 scene_file: scenes/{file_name}인 항목\n",
            scene_def,
        )
    _write(
        out / "cases.yaml",
        "# motionlab_benchmark.convert가 만든 파일. 직접 고치지 않는다.\n"
        "# 형식: specs/002-benchmark-path-execution/data-model.md §ConvertedCase, contracts/benchmark-trace.md\n",
        doc,
    )
    return ConversionResult(output_dir=out, cases_doc=doc, scenes=scenes, file_hashes=dict(read.file_hashes))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m motionlab_benchmark.convert", description="Benchmark 사례 변환 (research R2)")
    parser.add_argument("--source", required=True, help="source.yaml 경로")
    parser.add_argument("--output-dir", help="출력 폴더(기본: source.yaml이 있는 폴더)")
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="manifest_path의 기준 폴더(기본: 저장소 루트)")
    args = parser.parse_args(argv)
    try:
        result = convert(args.source, args.output_dir, repo_root=args.repo_root)
    except SourceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    cases = result.cases_doc["cases"]
    excluded = sum(1 for c in cases if c["excluded"] is not None)
    print(f"converted {len(cases) - excluded} case(s), excluded {excluded}; wrote {result.output_dir / 'cases.yaml'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
