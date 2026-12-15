"""Convert between Core SI units and the Windows display units."""

from collections.abc import Sequence
from math import pi

M_TO_MM = 1000.0
MM_TO_M = 1.0 / M_TO_MM
RAD_TO_DEG = 180.0 / pi
DEG_TO_RAD = pi / 180.0

_SIZE_FACTORS = {
    "box": (2 * M_TO_MM,) * 3,
    "cylinder": (M_TO_MM, 2 * M_TO_MM),
    "sphere": (M_TO_MM,),
}


def to_display_size(shape: str, dimensions: Sequence[float]) -> tuple[float, ...]:
    """Convert Core half lengths and radii to displayed full lengths and radii in mm."""
    return tuple(value * factor for value, factor in zip(dimensions, _SIZE_FACTORS[shape], strict=True))


def from_display_size(shape: str, dimensions: Sequence[float]) -> tuple[float, ...]:
    """Convert displayed dimensions in mm to Core half lengths and radii in m."""
    return tuple(value / factor for value, factor in zip(dimensions, _SIZE_FACTORS[shape], strict=True))
