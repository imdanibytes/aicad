"""The small helpers the wood kit's joints share: axis names, quantities as text, grain and clearance. Split out
of `aicad.kits.wood`."""
from aicad.core.boolean import RegionInfo
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import Quantity, mm, to_mm, value_text


_EPS = 1e-6  # mm: thicknesses and depths closer than this agree


def _q(value: float) -> str:
    """`9mm`, `4.5mm`."""
    return str(round(float(value), 6) * mm)


_AXES = "xyz"


def _axis(face: str) -> int:
    return _AXES.index(face[1])


def _deg(value: float) -> str:
    return f"{round(float(value), 6) + 0.0:g}deg"


def _square(a: str, b: str, info: RegionInfo) -> str | None:
    """Every joint of the kit is between boards square to each other."""
    if info.square:
        return None
    return (f"{a} and {b} meet at {_deg(info.angle)}; the wood kit's joints need a square corner: turn {b} to a "
            f"multiple of 90deg to {a}, or write the joint out with meeting() and Cut")


def _clearance(clearance: Quantity, call: str, source: str | None) -> float:
    value = to_mm(clearance, f"{call} clearance", source)
    if value < 0:
        raise ModelError(f"{call}() clearance={value_text(clearance)} is negative: a clearance is 0mm or more",
                         code="bad-feature-args", source=source)
    return value


def _p(values: dict) -> tuple:
    """A point from `{axis: mm}` (all three axes)."""
    return tuple(float(values[i]) for i in range(3))


def _sign(face: str) -> float:
    return 1.0 if face[0] == "+" else -1.0


def _grain(part: Part, extents) -> int:
    from aicad.processes.wood.wood_rules import grain_axis

    return grain_axis(part, extents)[0]


def _dedupe(pts: list) -> list:
    """`pts` less each point equal to the one before it (a polygon's repeated corner: a lap of 0)."""
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) <= 1e-9 and abs(out[0][1] - out[-1][1]) <= 1e-9:
        out.pop()
    return out
