"""T047: 통로 치수와 링크 여유 기록 (005 data-model §BenchmarkType ``narrow-passage``).

기대 치수는 상자 위치와 반변에서 손으로 구한다. 폭 = 중심 거리 − 두 반변의 합.
"""

from __future__ import annotations

import math

import pytest
import yaml

from motionlab_casegen.candidate import CandidateError, load_candidate
from motionlab_casegen.context import CaseContext
from motionlab_casegen.passage import check_passage, passage_record
from motionlab_core import load_scene
from tests._casegen_fixture import CANDIDATES, HOME, PAN, SCENES

PASSAGE = {"width": ["left", "right"], "height": ["bottom", "top"], "length": {"obstacle": "left", "axis": "y"}}


def _box(name, position, size, turn=0.0):
    return {"name": name, "shape": "box", "position": position, "size": size,
            "orientation": [math.cos(turn / 2), 0.0, 0.0, math.sin(turn / 2)]}


def _scene(tmp_path, turn=0.0):
    """로봇 뒤쪽(y < 0)의 통로. 벽 중심 간격 0.34 m, 반변 0.02 m이므로 폭 0.30 m, 높이 0.44 − 2 × 0.01 = 0.42 m, 길이 0.24 m."""
    c, s = math.cos(turn), math.sin(turn)
    at = lambda x, y, z: [c * x - s * y, -0.8 + s * x + c * y, z]  # noqa: E731
    obstacles = [
        _box("left", at(-0.17, 0.0, 0.4), [0.02, 0.12, 0.3], turn), _box("right", at(0.17, 0.0, 0.4), [0.02, 0.12, 0.3], turn),
        _box("bottom", at(0.0, 0.0, 0.18), [0.14, 0.12, 0.01], turn), _box("top", at(0.0, 0.0, 0.62), [0.14, 0.12, 0.01], turn),
    ]
    path = tmp_path / "scene.yaml"
    path.write_text(yaml.safe_dump({"name": "passage", "base_proxy": "pose_base_proxy", "obstacles": obstacles}),
                    encoding="utf-8")
    return path


@pytest.mark.parametrize("turn", [0.0, 0.6])
def test_dimensions_follow_the_boxes(tmp_path, turn):
    with CaseContext.from_file(_scene(tmp_path, turn)) as ctx:
        record = passage_record(ctx, PASSAGE, [HOME])
    assert record["width_m"] == pytest.approx(0.30, abs=1e-6)
    assert record["height_m"] == pytest.approx(0.42, abs=1e-6)
    assert record["length_m"] == pytest.approx(0.24, abs=1e-12)
    assert record["definition"] == PASSAGE


def test_link_clearance_is_the_smallest_over_all_configurations(tmp_path):
    turned = HOME + math.pi * PAN  # 뒤로 돌면 팔이 통로 쪽으로 온다
    with CaseContext.from_file(_scene(tmp_path)) as ctx:
        near, both = passage_record(ctx, PASSAGE, [turned]), passage_record(ctx, PASSAGE, [HOME, turned])
        far = passage_record(ctx, PASSAGE, [HOME])
        direct = {}
        for pair in ctx.pair_distances(turned):
            for wall, geom in ((pair.geom1, pair.geom2), (pair.geom2, pair.geom1)):
                if wall in ("left", "right", "bottom", "top"):
                    direct[wall] = min(direct.get(wall, math.inf), pair.distance)
    assert {k: v["distance_m"] for k, v in near["obstacle_clearance_m"].items()} == pytest.approx(direct)
    closest = min(v["distance_m"] for v in both["obstacle_clearance_m"].values())
    assert closest == min(v["distance_m"] for v in both["link_clearance_m"].values())
    assert closest == min(direct.values()) < min(v["distance_m"] for v in far["link_clearance_m"].values())


def test_only_the_width_is_needed(tmp_path):
    with CaseContext.from_file(_scene(tmp_path)) as ctx:
        record = passage_record(ctx, {"width": ["left", "right"]}, [HOME])
    assert record["height_m"] is None and record["length_m"] is None
    assert set(record["obstacle_clearance_m"]) == {"left", "right"}


@pytest.mark.parametrize("change", [{"width": ["left", "missing"]}, {"height": ["bottom", "missing"]},
                                    {"length": {"obstacle": "missing", "axis": "x"}}])
def test_unknown_obstacles_are_rejected(tmp_path, change):
    with pytest.raises(ValueError, match="missing"):
        check_passage({**PASSAGE, **change}, load_scene(_scene(tmp_path)))


def _candidate(tmp_path, change):
    data = yaml.safe_load((CANDIDATES / "single-obstacle" / "arc-box" / "candidate.yaml").read_text(encoding="utf-8"))
    data["scene"] = str(SCENES / "single-obstacle-arc-box.yaml")
    data.update(change)
    path = tmp_path / "candidate.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def test_narrow_passage_candidate_must_name_its_passage(tmp_path):
    with pytest.raises(CandidateError) as exc:
        load_candidate(_candidate(tmp_path, {"type_id": "narrow-passage"}))
    assert exc.value.field == "passage"
    assert load_candidate(_candidate(tmp_path, {"type_id": "narrow-passage", "passage": PASSAGE})).passage == PASSAGE
    assert load_candidate(_candidate(tmp_path, {})).passage is None  # 다른 유형에서는 필요 없다


@pytest.mark.parametrize(
    ("passage", "field"),
    [
        ({}, "passage"),
        ({"height": ["a", "b"]}, "passage"),
        ({**PASSAGE, "depth": 1.0}, "passage"),
        ({"width": ["left"]}, "passage.width"),
        ({"width": ["left", "left"]}, "passage.width"),
        ({**PASSAGE, "height": ["bottom", 3]}, "passage.height"),
        ({**PASSAGE, "length": {"obstacle": "left", "axis": "w"}}, "passage.length"),
    ],
)
def test_malformed_passage_is_rejected(tmp_path, passage, field):
    with pytest.raises(CandidateError) as exc:
        load_candidate(_candidate(tmp_path, {"type_id": "narrow-passage", "passage": passage}))
    assert exc.value.field == field
