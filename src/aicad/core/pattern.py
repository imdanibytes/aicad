"""Indexing shared by every pattern (spec §3.5): instances are 0-based in
list order, `x[i]` is one instance, and `x[a:b]` a list of them. Poses
(`Pose`, `grid`, `polar`) say where each instance of `.at_each()` goes.
Pure Python."""
import math
from dataclasses import dataclass

from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.core.xyz import PartPoint
from aicad.errors import UnknownRoleError, caller_source


class PatternMixin:
    """A pattern of `count` instances. A subclass defines `count` (a
    property), `_instance(i)` (what `x[i]` returns) and `_NOUN`
    (`"datums"`)."""

    _NOUN = "instances"
    count: int

    def indices(self) -> list[int]:
        return list(range(self.count))

    def _range_text(self) -> str:
        n = self.count
        noun = self._NOUN if n != 1 else self._NOUN.removesuffix("s")
        return f"{n} {noun} (0-{n - 1})" if n > 1 else f"{n} {noun} (0)"

    def __iter__(self):
        return iter(self[:])

    def __getitem__(self, index):
        if isinstance(index, slice):
            return [self._instance(i) for i in range(self.count)[index]]
        if isinstance(index, bool) or not isinstance(index, int):
            raise UnknownRoleError(
                f"{self.path} is indexed by an int or a slice, got {value_text(index)}; it has {self._range_text()}",
                source=caller_source(),
            )
        i = index + self.count if index < 0 else index
        if not 0 <= i < self.count:
            raise UnknownRoleError(
                f"{self.path}[{index}]: {self.path} has {self._range_text()}", source=caller_source()
            )
        return self._instance(i)


def _bad(message: str, source: str | None):
    """A `bad-feature-args` ModelError (imported here: `core.graph` imports
    this module for `Feature`'s instances)."""
    from aicad.core.graph import ModelError

    return ModelError(message, code="bad-feature-args", source=source)


# --- poses (spec §3.5) ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Pose:
    """Where one instance of a pattern goes, relative to the placement it
    follows: `(u, v)` along that frame's u and v, `n` along its n, turned
    `turn` about n (right-handed). After `.on(ref)` the frame is `ref`'s,
    from the `.on()` point (its offset and lift applied first); alone, the
    owner's origin frame. Lengths and the angle are quantities."""

    u: Quantity
    v: Quantity
    n: Quantity = 0 * mm
    turn: Quantity = 0 * deg

    def __post_init__(self):
        source = caller_source()
        for axis in "uvn":
            require(getattr(self, axis), "length", f"Pose {axis}", source)
        require(self.turn, "angle", "Pose turn", source)

    def mm(self) -> tuple[float, float, float, float]:
        """(u, v, n) in mm and turn in degrees."""
        return (self.u.value, self.v.value, self.n.value, self.turn.value)


def poses(value: object, what: str, source: str | None) -> list[Pose | PartPoint]:
    """`value`, a non-empty list of poses, as `Pose`s: each item is a pair
    `(u, v)`, a triple `(u, v, n)` or a `Pose`; an `xyz` (a point in the
    part's own axes, L1) is kept as given, resolved on the placement's frame
    at evaluation as `.on(offset=xyz(...))` is. Anything else is
    `bad-feature-args` naming the pose; a wrong unit is `unit-mismatch`."""
    if not isinstance(value, (list, tuple)):
        raise _bad(f"{what}() needs a list of poses like [(0*mm, 0*mm), (10*mm, 0*mm)], got {value_text(value)}", source)
    if not value:
        raise _bad(f"{what}() needs at least one pose", source)
    out = []
    for i, item in enumerate(value):
        if isinstance(item, (Pose, PartPoint)):
            out.append(item)
        elif isinstance(item, (tuple, list)) and len(item) in (2, 3):
            for c, axis in zip(item, "uvn"):
                require(c, "length", f"{what}() pose {i} {axis}", source)
            out.append(Pose(*item))
        else:
            raise _bad(f"{what}() pose {i} must be (u, v), (u, v, n), Pose(u, v, n, turn) or xyz(...), got {value_text(item)}", source)
    return out


def _count(n: object, what: str, source: str | None) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise _bad(f"{what} must be a whole number >= 1, got {value_text(n)}", source)
    return n


def grid(nu: int, nv: int, pitch_u: Quantity, pitch_v: Quantity) -> list[Pose]:
    """`nu` x `nv` poses, centred on the placement point and row-major:
    pose `j*nu + i` is at `u = (i - (nu-1)/2) * pitch_u`,
    `v = (j - (nv-1)/2) * pitch_v`."""
    source = caller_source()
    nu, nv = _count(nu, "grid nu", source), _count(nv, "grid nv", source)
    require(pitch_u, "length", "grid pitch_u", source)
    require(pitch_v, "length", "grid pitch_v", source)
    return [Pose((i - (nu - 1) / 2) * pitch_u, (j - (nv - 1) / 2) * pitch_v) for j in range(nv) for i in range(nu)]


def polar(n: int, radius: Quantity, start: Quantity = 0 * deg) -> list[Pose]:
    """`n` poses on a circle of `radius` about the placement point: pose i
    at the angle `a = start + i * 360deg / n` from u toward v, at
    `(r cos a, r sin a)`, turned `a` so that its +u faces out."""
    source = caller_source()
    n = _count(n, "polar n", source)
    r = require(radius, "length", "polar radius", source).value
    a0 = require(start, "angle", "polar start", source).value
    out = []
    for i in range(n):
        a = a0 + i * 360.0 / n
        rad = math.radians(a)
        out.append(Pose(r * math.cos(rad) * mm, r * math.sin(rad) * mm, turn=a * deg))
    return out
