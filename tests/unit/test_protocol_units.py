"""T008: SI and display units, with hand-calculated obstacle dimensions."""

import pytest

from motionlab_core.config import load_tolerances
from motionlab_protocol.units import from_display_size, to_display_size


@pytest.mark.parametrize(
    ("shape", "core_size", "display_size"),
    [
        ("box", (0.125, 0.25, 0.5), (250.0, 500.0, 1000.0)),
        ("cylinder", (0.125, 0.25), (125.0, 500.0)),
        ("sphere", (0.125,), (125.0,)),
    ],
)
def test_obstacle_size(shape, core_size, display_size):
    tolerance = load_tolerances().roundtrip_abs
    assert to_display_size(shape, core_size) == pytest.approx(display_size, abs=tolerance, rel=0)
    assert from_display_size(shape, display_size) == pytest.approx(core_size, abs=tolerance, rel=0)
    assert from_display_size(shape, to_display_size(shape, core_size)) == pytest.approx(
        core_size, abs=tolerance, rel=0
    )
