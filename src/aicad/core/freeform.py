"""Freeform solids from numbers: a skin through closed rings of points (organic shapes, 2026-10-28).

    Skin([ring0, ring1, ...])                       # each ring a closed curve: points, or a closed Spine.spline
    Skin([(0*mm, 0*mm, 0*mm), ring1, ..., tip])     # a single point at either end closes it there (a tip)
    Skin.radial(lambda t, s: (30 + 4 * math.cos(3 * t)) * mm, 120 * mm)   # r(angle, fraction up), a vase
    Skin.surface(lambda u, v: (x, y, z))            # any surface, u around (0 to 1, closed), v along (0 to 1)
    Skin.blob([Skin.ball(c, r), Skin.capsule(a, b, r)], smooth=6 * mm)    # an implicit blend of round primitives
    Skin.network([ring0, ring1, tip], [guide0, guide1, guide2, guide3])  # a curve network's Gordon surface

A box is easy for a model to write because it is a few numbers. So is this: a skin is rings of points, and the
constructors make the rings from a formula (`radial`, `surface`) or from a field (`blob`), so a fluted vase, a
pebble, a grip with finger bumps or a Fourier outline is a few lines of math. The kernel turns each ring into one
closed periodic B-spline through its points and skins them in order with one smooth B-spline side
(`BRepOffsetAPI_ThruSections`), closing an end with a flat cap when its ring is flat, or at a point (a tip).

Rings are in the owner's own axes, as a `Spine`'s points are. Every ring but a tip has the same number of points,
each starting at the same seam and running the same way round, so ring k's point i lies over ring k+1's point i
(the constructors make them so). Faces: `side` (the skin), and `start` and `end`, the flat caps where the first or
last ring is a ring, not a tip. An add (`cut=False`) is fused to the body, a cut removes the skin from it.

`wall=` builds it hollow, a shell that thick (`open="start"` or `"end"` leaves that capped end open): the inner skin
runs through the rings moved in along the surface's normal (`aicad.core.inset`), and the kernel sews the two skins
(and the open end's flat `rim`) into one solid with no boolean. Its inside faces are `inner`. Use it rather than
`Shell`: OCCT's join offset fails on a skin, and its smooth offset needs the caps' edges rounded first (OCCT-160);
the wall is also exactly the thickness asked along each ring's normal.

Pure Python (the blob's field is sampled with numpy, imported when used): the kernel builds the solid
(`aicad.kernel.skins`)."""
import math
from dataclasses import dataclass

from aicad.core.graph import Feature, ModelError
from aicad.core.placement import SelfPlaced
from aicad.core.spine import Spine
from aicad.core.units import Quantity, mm, to_mm, value_text
from aicad.errors import caller_source
from aicad.core.graph import bad_feature_args as _args
from aicad.core.spine import _point

Vec = tuple[float, float, float]

GAP = 1e-6  # mm: points closer than this are one point (a ring all of one point is a tip)
AROUND, ALONG = 48, 24  # the constructors' default points per ring, and rings


def _is_point(value) -> bool:
    return isinstance(value, (tuple, list)) and len(value) == 3 and all(isinstance(c, Quantity) for c in value)


def _ring(value, i: int, source: str | None) -> tuple[Vec, ...]:
    """Ring `i` as its points (one point: a tip)."""
    what = f"Skin ring {i}"
    if isinstance(value, Spine):
        if value.kind != "spline" or not value.closed:
            raise _args(f"{what} is a Spine.spline(..., closed=True), a closed ring; got a "
                        f"{value.describe()}", source)
        return value.points
    if _is_point(value):
        return (_point(value, what, source),)
    if not isinstance(value, (tuple, list)):
        raise _args(f"{what} is a list of points (x, y, z), a closed Spine.spline, or one point (a tip); got "
                    f"{value_text(value)}", source)
    pts = tuple(_point(p, f"{what} point {j}", source) for j, p in enumerate(value))
    if len(pts) < 3:
        raise _args(f"{what} has {len(pts)} points: a ring needs at least 3 (one point alone is a tip)", source)
    if all(math.dist(p, pts[0]) <= GAP for p in pts):
        return (pts[0],)  # a ring shrunk to a point: a tip
    if math.dist(pts[0], pts[-1]) <= GAP:
        raise _args(f"{what} returns to its first point by itself: leave the repeated last point out", source)
    return pts


def _run(run, rings: tuple, wall, source: str | None) -> tuple[int, int]:
    """The `run=` of a Skin: its first and last ring's index."""
    whole = isinstance(run, (tuple, list)) and len(run) == 2 and \
        all(isinstance(i, int) and not isinstance(i, bool) for i in run)
    if not whole or not 0 <= run[0] < run[1] < len(rings):
        raise _args(f"Skin run= is the first and last ring to build, (i, j) with 0 <= i < j <= {len(rings) - 1}, got "
                    f"{value_text(run)}", source)
    if wall is not None:
        raise _args("a run of a Skin has no wall: take the smaller run away from the larger instead", source)
    if any(len(r) == 1 for r in rings):
        raise _args("a run is of a Skin through rings, with no tip at either end", source)
    for i in run:
        if not _flat(rings[i]):
            raise _args(f"Skin ring {i} ends the run but does not lie in a plane, so it cannot be capped: make it flat",
                        source)
    return tuple(run)


def _guide(value, j: int, source: str | None) -> tuple[Vec, ...]:
    """Guide `j` of a `Skin.network` as its points."""
    what = f"Skin.network guide {j}"
    if isinstance(value, Spine):
        if value.kind != "spline" or value.closed:
            raise _args(f"{what} is an open Spine.spline or a list of points; got a {value.describe()}", source)
        return value.points
    if not isinstance(value, (tuple, list)) or _is_point(value):
        raise _args(f"{what} is a list of points (x, y, z) or an open Spine.spline; got {value_text(value)}", source)
    pts = tuple(_point(p, f"{what} point {k}", source) for k, p in enumerate(value))
    if len(pts) < 2:
        raise _args(f"{what} has {len(pts)} point: a guide needs at least 2", source)
    return pts


def _flat(pts) -> bool:
    """Whether a ring's points lie in one plane (to 1e-6 of its size)."""
    import itertools

    c = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
    size = max(math.dist(p, c) for p in pts)
    n = (0.0, 0.0, 0.0)
    for a, b in itertools.pairwise(pts + pts[:1]):  # Newell's normal
        n = (n[0] + (a[1] - b[1]) * (a[2] + b[2]), n[1] + (a[2] - b[2]) * (a[0] + b[0]),
             n[2] + (a[0] - b[0]) * (a[1] + b[1]))
    m = math.sqrt(sum(x * x for x in n))
    if m < 1e-12:
        return False
    return all(abs(sum((p[k] - c[k]) * n[k] / m for k in range(3))) <= 1e-6 * max(size, 1.0) for p in pts)


def _count(value, what: str, least: int, source: str | None) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < least:
        raise _args(f"{what} is a whole number, at least {least}, got {value_text(value)}", source)
    return value


def _length(value, what: str, source: str | None) -> float:
    if not isinstance(value, Quantity):
        raise _args(f"{what} must be a length (a formula returns lengths, like (30 + 2 * math.cos(t)) * mm), got "
                    f"{value_text(value)}", source)
    return to_mm(value, what, source) + 0.0


def stations(n: int) -> list[float]:
    """`n` + 1 fractions from 0 to 1, closer together at the ends (cosine spaced): where a constructor puts its rings,
    so a rounded end, whose radius changes fastest there, is followed closely."""
    return [(1 - math.cos(math.pi * j / n)) / 2 for j in range(n + 1)]


class Skin(SelfPlaced, Feature):
    """A solid skinned through closed rings of points, in order: a smooth freeform body from numbers (see the
    module). `rings`: two or more, each a list of at least 3 points (x, y, z) in the owner's axes, a closed
    `Spine.spline`, or, first or last only, one point (or a ring of one repeated point): a tip, where the skin
    closes to a point. Every ring but a tip has the same number of points, seams lined up and running the same way
    round. An end ring that is not a tip must lie in a plane (it is capped flat). `wall=` makes it hollow, `open=`
    ("start" or "end") with an opening at that capped end (module); every constructor takes them (a blob no
    `open=`: its ends are tips).

    `run=(i, j)` builds the stretch from ring i to ring j alone, of the one skin through all the rings: two runs that
    meet at a ring carry on into each other with no crease, where two skins that only share a ring meet at one. It is
    how a passage that would run through itself is made (a volute past its own start): each run its own `Skin`.

    Constructors: `Skin.radial` (a radius formula about +z), `Skin.surface` (a point formula), `Skin.blob` (a
    smooth union of balls, capsules and ellipsoids). Faces: `side`, and `start` and `end` where that end is capped;
    hollow, `inner` (the inside, its caps too) and, open, `rim`.
    Never a pattern: pattern a part holding it."""

    _place_instead = "its rings' points are in the owner's axes; to repeat a skin, pattern a part holding it"
    ROLES = ("start", "end", "side", "inner", "rim")

    def __init__(self, rings: list, *, wall: Quantity | None = None, open: str | None = None, cut: bool = False,
                 how: str | None = None, run: tuple[int, int] | None = None):
        super().__init__()
        src = self._source
        if not isinstance(rings, (list, tuple)):
            raise _args(f"Skin rings is a list of rings, got {value_text(rings)}", src)
        if len(rings) < 2:
            raise _args(f"a Skin needs at least 2 rings, got {len(rings)}", src)
        made = tuple(_ring(r, i, src) for i, r in enumerate(rings))
        for i, r in enumerate(made[1:-1], 1):
            if len(r) == 1:
                raise _args(f"Skin ring {i} is a single point: only the first and last may be tips", src)
        loops = [r for r in made if len(r) > 1]
        if not loops:
            raise _args("a Skin needs at least one ring that is not a tip", src)
        if len({len(r) for r in loops}) > 1:
            listed = ", ".join(f"ring {i}: {len(r)}" for i, r in enumerate(made) if len(r) > 1)
            raise _args(f"every Skin ring but a tip has the same number of points, so they line up ({listed})", src)
        for i in (0, len(made) - 1) if run is None else ():
            if len(made[i]) > 1 and not _flat(made[i]):
                raise _args(f"Skin ring {i} is an end ring but does not lie in a plane, so it cannot be capped: "
                            f"make it flat, or end at a point (a tip)", src)
        for a, b in zip(made, made[1:]):
            if len(a) == len(b) and all(math.dist(p, q) <= GAP for p, q in zip(a, b)):
                raise _args("two Skin rings in a row are the same ring", src)
        if not isinstance(cut, bool):
            raise _args(f"Skin cut= must be True or False, got {value_text(cut)}", src)
        self.rings = made
        self.run = None if run is None else _run(run, made, wall, src)
        self.cut = cut
        self.how = how or f"rings {len(made)}"
        self.wall, self.open, self.inset_rings = None, open, None
        if open is not None and wall is None:
            raise _args("Skin open= goes with wall=: it is the end a hollow skin is open at", src)
        if wall is not None:
            w = to_mm(wall, "Skin wall", src)
            if not w > 0:
                raise _args(f"Skin wall is more than 0mm, got {value_text(wall)}", src)
            if open not in (None, "start", "end"):
                raise _args(f"Skin open= is None, \"start\" or \"end\", got {value_text(open)}", src)
            if open is not None and self.tips[open == "end"]:
                raise _args(f"Skin open={value_text(open)}: that end is a tip (a point), with no cap to open", src)
            if cut:
                raise _args("a cut Skin has no wall: hollow the body it cuts instead", src)
            from aicad.core.inset import inset

            try:
                self.inset_rings = tuple(tuple(r) if len(r) != 3 or not isinstance(r[0], float) else (r,)
                                   for r in inset(made, w, open))
            except ValueError as err:
                raise _args(f"Skin wall: {err}", src) from None
            self.wall = w
            self.how += f", wall {w:g}mm" + (f" open at its {open}" if open else "")

    @property
    def tips(self) -> tuple[bool, bool]:
        """Whether the first and the last ring are tips."""
        return len(self.rings[0]) == 1, len(self.rings[-1]) == 1

    def absent(self) -> dict[str, str]:
        """A tip's or an open end's cap, and `inner` and `rim` unless it is hollow (open)."""
        out = {role: "that end of the Skin is a tip (a point)" for role, tip in zip(("start", "end"), self.tips) if tip}
        if self.open:
            out[self.open] = "the Skin is open there (its rim is rim)"
        else:
            out["rim"] = "only a hollow Skin (wall=) has it, open at an end (open=)"
        if self.wall is None:
            out["inner"] = "only a hollow Skin (wall=) has it"
        return out

    def inputs(self) -> list:
        return []

    # --- constructors ------------------------------------------------------------------------------------------

    @classmethod
    def radial(cls, r, height: Quantity, *, around: int = AROUND, along: int = ALONG,
               at: tuple = None, wall: Quantity | None = None, open: str | None = None, cut: bool = False) -> "Skin":
        """A body about the +z axis through `at` (default the origin), from z 0 to `height`: its radius at angle `t`
        (radians, from +x toward +y) and fraction `s` of the way up (0 to 1) is `r(t, s)`, a length. Where the
        radius is 0 at the bottom or the top, the body closes to a point there (a tip); elsewhere it is above 0.
        A vase is `lambda t, s: (25 + 12 * math.sin(math.pi * s)) * mm`; flutes add `+ 2 * math.cos(8 * t)`; a
        Fourier outline is a sum of such terms. `along` + 1 rings, closer at the ends; `around` points each."""
        src = caller_source()
        around = _count(around, "Skin.radial around", 6, src)
        along = _count(along, "Skin.radial along", 2, src)
        h = to_mm(height, "Skin.radial height", src)
        if not h > 0:
            raise _args(f"Skin.radial height is more than 0mm, got {value_text(height)}", src)
        x0, y0, z0 = (0.0, 0.0, 0.0) if at is None else _point(at, "Skin.radial at", src)
        rings = []
        for j, s in enumerate(stations(along)):
            ring = []
            for i in range(around):
                t = 2 * math.pi * i / around
                rr = _length(_call(r, (t, s), "Skin.radial r", src), f"Skin.radial r({t:.4g}, {s:.4g})", src)
                if rr < -GAP or (rr <= GAP and 0 < j < along):
                    raise _args(f"Skin.radial r({t:.4g}, {s:.4g}) is {rr:.4g}mm: the radius is above 0 except at "
                                f"the bottom or the top (s 0 or 1), where 0 closes the body to a point", src)
                rr = max(rr, 0.0)
                ring.append((x0 + rr * math.cos(t), y0 + rr * math.sin(t), z0 + s * h))
            rings.append(_tip_or(ring))
        return cls._made(rings, cut, f"radial, {along + 1} rings of {around}", src, wall, open)

    @classmethod
    def surface(cls, point, *, around: int = AROUND, along: int = ALONG, wall: Quantity | None = None,
                open: str | None = None, cut: bool = False) -> "Skin":
        """A body whose surface is `point(u, v)`, an (x, y, z) of lengths: `u` from 0 to 1 goes once round (the
        ring closes, u 1 is u 0), `v` from 0 to 1 goes from the first ring to the last. A ring that is one point (a
        sphere's pole) is a tip; an end ring that is not lies flat. An ellipsoid is `lambda u, v: (a * sin(pi * v) *
        cos(2 * pi * u), b * sin(pi * v) * sin(2 * pi * u), -c * cos(pi * v))` in mm. `along` + 1 rings (closer at
        the ends), `around` points each."""
        src = caller_source()
        around = _count(around, "Skin.surface around", 6, src)
        along = _count(along, "Skin.surface along", 2, src)
        rings = []
        for v in stations(along):
            ring = [_point(_call(point, (i / around, v), "Skin.surface point", src),
                           f"Skin.surface point({i / around:.4g}, {v:.4g})", src) for i in range(around)]
            rings.append(_tip_or(ring))
        return cls._made(rings, cut, f"surface, {along + 1} rings of {around}", src, wall, open)

    @classmethod
    def network(cls, rings: list, guides: list, *, around: int = AROUND, along: int = ALONG,
                wall: Quantity | None = None, open: str | None = None, cut: bool = False) -> "Skin":
        """A body through a curve network: `rings`, closed curves across it in order (each a list of points, a
        closed `Spine.spline`, or one point at either end: a tip), and `guides`, three or more open curves running
        from the first ring to the last and crossing every ring on the way (each a list of points or an open
        `Spine.spline`), listed in the order they cross the rings, the way round the rings run. The surface is the
        Gordon surface through both (`aicad.core.network`): it runs through every ring and every guide. Rings may
        have any number of points each; the result is sampled `around` points round and at least `along` steps
        along (every ring at its own station). An end ring that is not a tip must lie in a plane."""
        src = caller_source()
        around = _count(around, "Skin.network around", 6, src)
        along = _count(along, "Skin.network along", 2, src)
        if not isinstance(rings, (list, tuple)) or len(rings) < 2:
            raise _args(f"Skin.network rings is a list of at least 2 rings, got {value_text(rings)}", src)
        if not isinstance(guides, (list, tuple)) or len(guides) < 3:
            raise _args(f"Skin.network guides is a list of at least 3 curves (round a closed ring the guides are "
                        f"interpolated periodically), got {value_text(guides)}", src)
        made = tuple(_ring(r, i, src) for i, r in enumerate(rings))
        for i, r in enumerate(made[1:-1], 1):
            if len(r) == 1:
                raise _args(f"Skin.network ring {i} is a single point: only the first and last may be tips", src)
        lines = tuple(_guide(g, j, src) for j, g in enumerate(guides))
        from aicad.core.network import NetworkError, gordon

        try:
            made_rings = gordon(made, lines, around, along)
        except NetworkError as err:
            raise _args(f"Skin.network: {err}", src) from None
        return cls._made(made_rings, cut, f"network of {len(made)} rings and {len(lines)} guides, "
                                          f"{len(made_rings)} rings of {around}", src, wall, open)

    @staticmethod
    def ball(centre: tuple, r: Quantity) -> "Primitive":
        """A ball for `Skin.blob`: centre (x, y, z), radius `r`."""
        src = caller_source()
        return Primitive("ball", (_point(centre, "Skin.ball centre", src),), (_positive(r, "Skin.ball r", src),))

    @staticmethod
    def capsule(a: tuple, b: tuple, r: Quantity) -> "Primitive":
        """A capsule for `Skin.blob`: the round-ended rod of radius `r` from point `a` to point `b` (a finger, a
        limb, a handle's bar)."""
        src = caller_source()
        return Primitive("capsule", (_point(a, "Skin.capsule a", src), _point(b, "Skin.capsule b", src)),
                         (_positive(r, "Skin.capsule r", src),))

    @staticmethod
    def ellipsoid(centre: tuple, radii: tuple) -> "Primitive":
        """An ellipsoid for `Skin.blob`: centre (x, y, z), semi-axes `radii` (rx, ry, rz) along x, y and z."""
        src = caller_source()
        if not (isinstance(radii, (tuple, list)) and len(radii) == 3):
            raise _args(f"Skin.ellipsoid radii is (rx, ry, rz), three lengths, got {value_text(radii)}", src)
        return Primitive("ellipsoid", (_point(centre, "Skin.ellipsoid centre", src),),
                         tuple(_positive(x, "Skin.ellipsoid radius", src) for x in radii))

    @classmethod
    def blob(cls, parts: list, *, smooth: Quantity, axis: str = "z", around: int = AROUND, along: int = 32,
             wall: Quantity | None = None, cut: bool = False) -> "Skin":
        """The smooth union of round primitives (`Skin.ball`, `Skin.capsule`, `Skin.ellipsoid`): an implicit
        field (the least distance to any of them, blended over `smooth`, so two balls `smooth` apart merge with a
        neck instead of a crease), skinned as rings across `axis` ("x", "y" or "z"). Each slice across the axis
        must be one piece that every ray from its middle leaves once (star-shaped: a pebble, a mouse, a grip, a
        saddle, a bone), else it is refused naming the slice: split the shape into parts, or slice along another axis. The
        ends close to tips. `along` + 1 rings, closer at the ends; `around` points each. What is built is the
        skin through the rings, a B-spline solid, not a mesh: it fillets, shells and cuts as any body does."""
        src = caller_source()
        if not isinstance(parts, (list, tuple)) or not parts or not all(isinstance(p, Primitive) for p in parts):
            raise _args("Skin.blob parts is a list of Skin.ball(...), Skin.capsule(...) and Skin.ellipsoid(...), "
                        f"got {value_text(parts)}", src)
        k = to_mm(smooth, "Skin.blob smooth", src)
        if not k >= 0:
            raise _args(f"Skin.blob smooth is a length, 0 or more, got {value_text(smooth)}", src)
        if axis not in ("x", "y", "z"):
            raise _args(f"Skin.blob axis is \"x\", \"y\" or \"z\", got {value_text(axis)}", src)
        around = _count(around, "Skin.blob around", 6, src)
        along = _count(along, "Skin.blob along", 4, src)
        from aicad.core.blob import rings

        try:
            made = rings(tuple(parts), k, "xyz".index(axis), around, along)
        except ValueError as err:
            raise _args(f"Skin.blob: {err}", src) from None
        return cls._made(made, cut, f"blob of {len(parts)}, smooth {k:g}mm, {along + 1} rings of {around} across "
                                    f"{axis}", src, wall, None)

    @classmethod
    def _made(cls, rings, cut, how, src, wall=None, open=None) -> "Skin":
        return cls([tuple(c * mm for c in r) if _is_xyz(r) else [tuple(c * mm for c in p) for p in r]
                    for r in rings], wall=wall, open=open, cut=cut, how=how)


def _is_xyz(value) -> bool:
    """Whether `value` is one point of plain numbers (a constructor's tip), not a ring of them."""
    return isinstance(value, tuple) and len(value) == 3 and all(isinstance(c, float) for c in value)


def _tip_or(ring: list) -> list | Vec:
    return ring[0] if all(math.dist(p, ring[0]) <= GAP for p in ring) else ring


def _call(fn, args: tuple, what: str, source: str | None):
    if not callable(fn):
        raise _args(f"{what} is a function (a lambda), got {value_text(fn)}", source)
    try:
        return fn(*args)
    except ModelError:
        raise
    except Exception as err:  # the formula's own fault, named with where it was evaluated
        raise _args(f"{what} failed at {', '.join(f'{a:.4g}' for a in args)}: {type(err).__name__}: {err}",
                    source) from None


def _positive(value, what: str, source: str | None) -> float:
    x = to_mm(value, what, source)
    if not x > 0:
        raise _args(f"{what} is more than 0mm, got {value_text(value)}", source)
    return x + 0.0


@dataclass(frozen=True)
class Primitive:
    """One round primitive of a `Skin.blob`: its `kind` ("ball", "capsule", "ellipsoid"), `points` (mm: a centre,
    or a capsule's two ends) and `sizes` (mm: a radius, or an ellipsoid's three)."""

    kind: str
    points: tuple
    sizes: tuple
