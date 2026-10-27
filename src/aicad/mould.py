"""Moulds (the tire example): how a `mould` part's mould opens, the pieces its faces are drawn by. A part's class sets
`mould = Mould.segmented(...)` or `Mould.two_plate(...)` (inherited, as `pull_direction` is); without one it is a
two-plate mould drawn along `[mould] pull_direction` (+z by default). The moulding lints (`aicad.kernel.mould_lints`)
read each moulded face against the piece that draws it (`Mould.piece`).

- `Mould.two_plate(pull="+z")`: two halves parted across `pull`, one drawn along it and one against it, as a casting's
  cope and drag are. A face facing along the pull is the first half's, one facing against it the second's, and an
  upright one either's.
- `Mould.segmented(axis="+z", split=..., segments=9, start=0*deg)`: a tire's container mould. Round `axis` (through
  the part's origin), the tread is formed by `segments` sectors that open radially outward, each along its own centre
  line (sector i spans `start + i·360deg/segments` to the next), and everything within `split` of the axis by two side
  plates drawn up and down the axis. `segments=None` reads the idealised mould of very many segments: each face is
  drawn out along its own radial line. Angles are read right-handed about `axis` from the part's +x made square to it
  (+y for an axis along x): with `axis="-z"`, `start=10*deg` turns clockwise seen from +z. Beyond `split` every face is
  a segment's, whatever way it faces: a face there facing in (a tire's crown inside) reads a back draft unless a core
  forms it (`Part.cored()`).

Faces a core forms (a tire's bladder, a collapsible or lost core) are named with `Part.cored(...)`: no draft or way out
is read for them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.directions import direction, direction_name
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, deg, require, to_mm, value_text
from aicad.errors import caller_source

Vec = tuple[float, float, float]


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unit(v) -> Vec:
    n = math.sqrt(_dot(v, v))
    return tuple(c / n for c in v)


@dataclass(frozen=True)
class Mould:
    """A mould (the module's docstring): `kind` "two_plate" (`pull`, a unit vector) or "segmented" (`axis`, a unit
    vector through the part's origin; `split`, mm; `segments`, a whole number or None; `start`, degrees)."""

    kind: str
    pull: Vec = (0.0, 0.0, 1.0)
    axis: Vec = (0.0, 0.0, 1.0)
    split: float = 0.0
    segments: int | None = None
    start: float = 0.0
    source: str | None = None

    def __post_init__(self):
        if self.kind not in ("two_plate", "segmented"):
            raise ModelError(f"a Mould is Mould.two_plate(...) or Mould.segmented(...), got kind "
                             f"{value_text(self.kind)}", code="bad-feature-args", source=self.source)

    @classmethod
    def two_plate(cls, pull: object = "+z") -> "Mould":
        """Two halves parted across `pull` (`"+x"` ... `"-z"` or a non-zero (x, y, z), in the part's own axes)."""
        source = caller_source()
        return cls("two_plate", pull=direction(pull, "Mould.two_plate pull", source), source=source)

    @classmethod
    def segmented(cls, axis: object = "+z", *, split: Quantity, segments: int | None = 9,
                  start: Quantity = 0 * deg) -> "Mould":
        """A tire's container mould round `axis`: sectors beyond `split` (a radius) open outward, the side plates
        inside it are drawn along the axis (the module's docstring)."""
        source = caller_source()
        a = direction(axis, "Mould.segmented axis", source)
        r = to_mm(split, "Mould.segmented split", source)
        if not r > 0:
            raise ModelError(f"Mould.segmented split is the radius the tread segments start at, more than 0mm, got "
                             f"{r:g}mm", code="bad-feature-args", source=source)
        if segments is not None and (isinstance(segments, bool) or not isinstance(segments, int) or not 2 <= segments
                                     <= 360):
            raise ModelError(f"Mould.segmented segments must be a whole number from 2 to 360, or None (a segment per "
                             f"face), got {value_text(segments)}", code="bad-feature-args", source=source)
        a0 = float(require(start, "angle", "Mould.segmented start", source).value)
        return cls("segmented", axis=a, split=r, segments=segments, start=a0, source=source)

    def describe(self) -> str:
        if self.kind == "two_plate":
            return f"a two-plate mould drawn along {direction_name(self.pull)}"
        n = "a segment per face" if self.segments is None else f"{self.segments} segments"
        return (f"a segmented mould round {direction_name(self.axis)}: {n} beyond r {self.split:g}mm, side plates "
                f"inside it")

    def _radial(self, p) -> tuple[Vec | None, float]:
        """The unit radial direction of point `p` from the axis, and its radius (None on the axis)."""
        along = _dot(p, self.axis)
        r = tuple(c - along * a for c, a in zip(p, self.axis))
        rr = math.sqrt(_dot(r, r))
        return (None, 0.0) if rr < 1e-9 else (tuple(c / rr for c in r), rr)

    def _segment_direction(self, radial: Vec) -> Vec:
        """The centre line of the segment `radial` lies in."""
        if self.segments is None:
            return radial
        # an in-plane basis: x0 the axis's perpendicular the part's +x (or +y) projects to
        ref = (1.0, 0.0, 0.0) if abs(self.axis[0]) < 0.9 else (0.0, 1.0, 0.0)
        x0 = _unit(tuple(c - _dot(ref, self.axis) * a for c, a in zip(ref, self.axis)))
        y0 = (self.axis[1] * x0[2] - self.axis[2] * x0[1], self.axis[2] * x0[0] - self.axis[0] * x0[2],
              self.axis[0] * x0[1] - self.axis[1] * x0[0])
        angle = math.degrees(math.atan2(_dot(radial, y0), _dot(radial, x0)))
        width = 360.0 / self.segments
        k = math.floor(((angle - self.start) % 360.0) / width)
        mid = math.radians(self.start + (k + 0.5) * width)
        return tuple(math.cos(mid) * a + math.sin(mid) * b for a, b in zip(x0, y0))

    def piece(self, p, n) -> tuple[tuple[Vec, ...], str]:
        """The ways out of the piece(s) that may draw a face at point `p` facing `n` (part axes, mm and a unit
        normal), and the piece's name: one direction, or two for an upright face of a two-plate mould (either half)."""
        eps = math.sin(math.radians(0.5))
        if self.kind == "two_plate":
            s = _dot(n, self.pull)
            if s > eps:
                return (self.pull,), "the half drawn along the pull"
            if s < -eps:
                return (tuple(-c for c in self.pull),), "the half drawn against the pull"
            return (self.pull, tuple(-c for c in self.pull)), "either half"
        radial, r = self._radial(p)
        if radial is not None and r > self.split:
            return (self._segment_direction(radial),), "a tread segment"
        s = _dot(n, self.axis)
        if s > eps:
            return (self.axis,), "the side plate drawn along the axis"
        if s < -eps:
            return (tuple(-c for c in self.axis),), "the side plate drawn against the axis"
        return (self.axis, tuple(-c for c in self.axis)), "either side plate"


def mould_problem(value: object) -> str | None:
    """Why a part's `mould` attribute is not one: None for a `Mould`."""
    if isinstance(value, Mould):
        return None
    return (f"mould must be a Mould, Mould.segmented(axis=\"+z\", split=290*mm) or Mould.two_plate(pull=\"+z\"), got "
            f"{value_text(value) if isinstance(value, (str, int, float)) else type(value).__name__}")
