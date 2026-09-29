"""Directions in a node's own axes (spec §3.3): the strings `"+x"` … `"-z"`,
the same in Python and in paths, or a non-zero 3-tuple of numbers. Pure
Python."""
import math
from numbers import Real

from aicad.core.graph import ModelError
from aicad.core.units import value_text

Vec = tuple[float, float, float]

DIRECTIONS: dict[str, Vec] = {
    "+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0),
    "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
    "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0),
}

_NAMES = ", ".join(f'"{name}"' for name in DIRECTIONS)


def _number(x: object) -> bool:
    return isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(x)


def direction(value: object, what: str, source: str | None) -> Vec:
    """`value` as a unit vector: one of `DIRECTIONS`, or a non-zero, finite
    `(x, y, z)` of plain numbers, normalised. Anything else is
    `bad-feature-args`, naming `what` and the value."""
    if isinstance(value, str) and value in DIRECTIONS:
        return DIRECTIONS[value]
    if isinstance(value, (tuple, list)) and len(value) == 3 and all(_number(c) for c in value):
        length = math.sqrt(sum(float(c) * float(c) for c in value))
        if length > 0:
            return tuple(float(c) / length for c in value)
    raise ModelError(
        f"{what} must be one of {_NAMES} or a non-zero (x, y, z), got {value_text(value)}",
        code="bad-feature-args", source=source,
    )


def direction_name(v: Vec) -> str:
    """`"+z"` for an axis direction, else the vector rounded (`(0, 0.6, 0.8)`)."""
    for name, axis in DIRECTIONS.items():
        if all(abs(a - b) < 1e-12 for a, b in zip(v, axis)):
            return name
    return "(" + ", ".join(f"{round(c, 6):g}" for c in v) + ")"
