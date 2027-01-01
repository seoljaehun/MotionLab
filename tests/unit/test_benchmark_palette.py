"""T009: Benchmark 장애물 팔레트가 로봇·표식·결과 색과 구별되는지 (specs/005-benchmark-case-generation spec FR-003).

기준: 팔레트 색은 불투명이고, 비교 대상 색과 RGB 유클리드 거리 0.25 이상, 팔레트끼리도 0.25 이상(data-model §팔레트).
비교 대상 색은 코드·원본 자산에서 다시 읽는다: 로봇 재질(원본 ur5e.xml), 참조 TCP 표식·목표 TCP 마커(``renderer.py``),
결과 성공·실패 색(``panels.py``). ``panels.py``는 PySide6가 필요해 import하지 않고 소스의 상수를 읽는다.
실제 화면에서 구별되는지는 사용자 승인이 최종이다.
"""

from __future__ import annotations

import ast
import itertools
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from motionlab_core.benchmark_catalog import load_benchmark_types
from motionlab_core.model import ORIGINAL_ROBOT_XML

MIN_DISTANCE = 0.25  # spec FR-003


def _rgb_distance(a, b) -> float:
    return math.dist(a[:3], b[:3])


def _hex(text: str) -> tuple[float, float, float]:
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _constant(file: Path, name: str):
    for node in ast.parse(file.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return node.value
    raise AssertionError(f"{name} not found in {file}")


@pytest.fixture(scope="module")
def palette(repo_root: Path):
    return load_benchmark_types(repo_root / "benchmark" / "types.yaml")[1]


@pytest.fixture(scope="module")
def others(repo_root: Path) -> dict[str, tuple[float, ...]]:
    from motionlab_viewer import renderer

    colours: dict[str, tuple[float, ...]] = {}
    if ORIGINAL_ROBOT_XML.is_file():
        for material in ET.parse(ORIGINAL_ROBOT_XML).getroot().iter("material"):
            if material.get("name") in ("black", "jointgray", "linkgray", "urblue"):
                colours[f"robot:{material.get('name')}"] = tuple(float(v) for v in material.get("rgba").split())
        assert len(colours) == 4, colours
    colours["reference_tcp"] = tuple(float(v) for v in renderer._REFERENCE_RGBA)
    colours["goal_tcp"] = tuple(float(v) for v in renderer._GOAL_RGBA)
    panels = repo_root / "visualization" / "motionlab_viewer" / "panels.py"
    for name in ("_SUCCESS_COLOR", "_FAILURE_COLOR"):
        colours[name] = _hex(ast.literal_eval(_constant(panels, name)))
    return colours


def test_palette_is_opaque(palette):
    assert palette and all(rgba[3] == 1.0 for rgba in palette.values())


def test_goal_marker_colour_is_data_model_value():
    from motionlab_viewer import renderer

    assert [round(float(v), 6) for v in renderer._GOAL_RGBA] == [0.85, 0.25, 0.75, 1.0]  # data-model §팔레트


def test_palette_differs_from_robot_markers_and_results(palette, others):
    for (name, rgba), (other, colour) in itertools.product(palette.items(), others.items()):
        assert _rgb_distance(rgba, colour) >= MIN_DISTANCE, (name, other, _rgb_distance(rgba, colour))


def test_palette_colours_differ_from_each_other(palette):
    for (a, ca), (b, cb) in itertools.combinations(palette.items(), 2):
        assert _rgb_distance(ca, cb) >= MIN_DISTANCE, (a, b)


def test_minimum_matches_recorded_value(palette, others):
    """data-model §팔레트의 2026-12-21 계산값(최소 0.261 beige–linkgray, 팔레트끼리 0.289)이 코드 상수와 맞는지."""
    if "robot:linkgray" not in others:
        pytest.skip("original MJCF is not available")
    pairs = {(n, o): _rgb_distance(c, oc) for (n, c), (o, oc) in itertools.product(palette.items(), others.items())}
    (name, other), value = min(pairs.items(), key=lambda kv: kv[1])
    assert (name, other) == ("beige", "robot:linkgray") and round(value, 3) == 0.261
    within = min(_rgb_distance(ca, cb) for (_, ca), (_, cb) in itertools.combinations(palette.items(), 2))
    assert round(within, 3) == 0.289
