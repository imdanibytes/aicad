"""Wound vessels (the COPV, 2026-10-28): a liner and the plies wound over it, as half-sections to revolve.

    DOME = composite.Dome.isotensoid(72.5 * mm, 16 * mm)
    VESSEL = composite.Vessel(DOME, 300 * mm,
                              liner=composite.Liner(composite.AL6061_T6, 2.7 * mm, neck=26 * mm),
                              helical=composite.Plies(composite.T700_EPOXY, 3, 0.6 * mm),
                              hoop=composite.Plies(composite.T700_EPOXY, 7, 0.4 * mm),
                              cover=composite.Plies(composite.EGLASS_EPOXY, 1, 0.5 * mm))
    self.body = Revolve(VESSEL.liner_section().on(Datum.axial("+z")))
    self.cavity = Revolve(VESSEL.cavity_section().on(Datum.axial("+z")), cut=True)
    self.shell = Revolve(VESSEL.helical_section().on(Datum.axial("+z")))

The vessel stands on its axis, +z: the cylinder from z 0 to `length`, the fore dome above it with the neck, the aft
dome below with its boss (the stub the mandrel's shaft holds while it is wound). Every section is (r, z) in mm, drawn
for `Revolve(...on(Datum.axial("+z")))`.

The helical plies cover the whole liner, wound on geodesics that turn at the dome's polar opening (Clairaut: r sin a
= r0, so a = asin(r0 / R) on the cylinder). The same fibres pass every parallel circle, so a helical ply thickens
toward the opening as t(r) = t R cos a_R / (r cos a(r)), held at its value one band width (`band`) out from the
opening (inside that the band's own width spreads it). The hoop plies (at 90deg) cover the cylinder only, each
stepping back `drop` from the one under it at each end; the cover plies (a glass hoop layer against knocks) go over
them. Each layer is apart from the one under it by `gap` (0.05mm), as `Layup`'s, so OpenCascade never meets two
faces that only nearly coincide.

The two ends are alike unless `aft=` gives the aft one its own dome. Hoop plies stop inside the cylinder unless their
`reach` says how far past its ends they are wound, over the helical plies on the domes. `cure` and `tension` are what
winding leaves in the wall: it sets hot, and the liner shrinks more than the plies as it cools.

Pure Python: never imports OCP or aicad.kernel."""
import math
from dataclasses import dataclass

from aicad.core.sketch import Sketch
from aicad.core.units import MPa, Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.composite.dome import Dome, Point, _length
from aicad.kits.composite.materials import CompositeError, Lamina, LinerMetal


@dataclass(frozen=True)
class Plies:
    """`count` layers of a `lamina`, each `thickness` thick (a helical layer is its +a and -a pass together). `reach`,
    of hoop or cover plies: how far past the cylinder's (aft, fore) ends the lowest of them is wound, a length less than
    0 stopping short of it; without it they step back from both."""

    lamina: Lamina
    count: int
    thickness: float
    reach: tuple[float, float] | None

    def __init__(self, lamina, count, thickness, *, reach=None):
        source = caller_source()
        if not isinstance(lamina, Lamina):
            raise CompositeError(f"Plies takes a composite.Lamina (composite.T700_EPOXY ...), got {value_text(lamina)}",
                                 source=source)
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise CompositeError(f"Plies count must be a whole number of 1 or more, got {value_text(count)}",
                                 source=source)
        t = _length(thickness, "Plies thickness", source)
        if not 0.05 <= t <= 3:
            raise CompositeError(f"Plies thickness {t:g}mm: a wound layer is 0.05 to 3mm", source=source)
        object.__setattr__(self, "lamina", lamina)
        object.__setattr__(self, "count", count)
        object.__setattr__(self, "thickness", t)
        if reach is not None and (not isinstance(reach, (list, tuple)) or len(reach) != 2):
            raise CompositeError(f"Plies reach is a length past each end, (aft, fore), got {value_text(reach)}",
                                 source=source)
        object.__setattr__(self, "reach", None if reach is None else tuple(
            _length(x, "Plies reach", source) for x in reach))

    @property
    def total(self) -> float:
        """The plies' thickness together (mm)."""
        return self.count * self.thickness


@dataclass(frozen=True)
class Liner:
    """A metal liner: its `metal`, its `wall` on the cylinder, its wall at the polar opening (`polar_wall`, twice the
    wall by default: a spun or drawn dome thickens toward its neck; it does from the equator, or from the radius
    `even_to`, outside which it is `wall`), the `neck`'s height above the dome's opening and the aft `boss`'s below its
    own."""

    metal: LinerMetal
    wall: float
    polar_wall: float
    neck: float
    boss: float
    even_to: float | None

    def __init__(self, metal, wall, *, polar_wall=None, neck=25 * mm, boss=12 * mm, even_to=None):
        source = caller_source()
        if not isinstance(metal, LinerMetal):
            raise CompositeError(f"Liner takes a composite.LinerMetal (composite.AL6061_T6), got {value_text(metal)}",
                                 source=source)
        w = _length(wall, "Liner wall", source)
        pw = 2 * w if polar_wall is None else _length(polar_wall, "Liner polar_wall", source)
        if not 0.3 <= w <= 30 or not w <= pw <= 60:
            raise CompositeError(f"Liner wall {w:g}mm (0.3 to 30mm) and polar_wall {pw:g}mm (the wall to 60mm)",
                                 source=source)
        object.__setattr__(self, "metal", metal)
        object.__setattr__(self, "wall", w)
        object.__setattr__(self, "polar_wall", pw)
        object.__setattr__(self, "neck", _length(neck, "Liner neck", source))
        object.__setattr__(self, "boss", _length(boss, "Liner boss", source))
        object.__setattr__(self, "even_to", None if even_to is None else _length(even_to, "Liner even_to", source))


GAP = 0.05  # mm between wound layers
ROOM = 20.0  # °C, where a cured vessel is used and tested


class Vessel:
    """A liner and its winding (the module's docstring)."""

    def __init__(self, dome, length, *, liner, helical, hoop=None, cover=None, band=10 * mm, drop=2 * mm, n=24, aft=None,
                 cure=120.0, tension=0 * MPa):
        source = caller_source()
        self.source = source
        aft = dome if aft is None else aft
        for end in (dome, aft):
            if not isinstance(end, Dome):
                raise CompositeError(f"Vessel takes a composite.Dome (Dome.isotensoid ...), got {value_text(end)}",
                                     source=source)
        if aft.radius != dome.radius:
            raise CompositeError(f"Vessel aft= is a dome of radius {aft.radius:g}mm on a cylinder of {dome.radius:g}mm",
                                 source=source)
        for name, value, kind in (("liner", liner, Liner), ("helical", helical, Plies), ("hoop", hoop, Plies),
                                  ("cover", cover, Plies)):
            if not isinstance(value, kind) and not (value is None and name in ("hoop", "cover")):
                raise CompositeError(f"Vessel {name}= takes a composite.{kind.__name__}, got {value_text(value)}",
                                     source=source)
        if isinstance(cure, bool) or not isinstance(cure, (int, float)) or not ROOM <= cure <= 250:
            raise CompositeError(f"Vessel cure= is the temperature it sets at, {ROOM:g} to 250 * degC, got "
                                 f"{value_text(cure)}", source=source)
        self.dome, self.aft, self.cure = dome, aft, float(cure)
        self.tension = require(tension, "stress", "Vessel tension", source).value
        if not 0 <= self.tension < 0.5 * helical.lamina.strength:
            raise CompositeError(f"Vessel tension {self.tension:g}MPa: the pull on a roving over its wound section, 0 to "
                                 "under half the plies' strength", source=source)
        self.length = _length(length, "Vessel length", source)
        if not self.length >= 0:
            raise CompositeError(f"Vessel length {self.length:g}mm must be 0 or more", source=source)
        self.liner, self.helical, self.hoop, self.cover = liner, helical, hoop, cover
        self.band = _length(band, "Vessel band", source)
        self.drop = _length(drop, "Vessel drop", source)
        for end in (aft, dome):
            if not 0 < self.band < end.radius - end.polar:
                raise CompositeError(f"Vessel band {self.band:g}mm: the fibre band's width, more than 0 and under the "
                                     f"dome's {end.radius - end.polar:g}mm from the opening to the equator", source=source)
            if liner.polar_wall >= end.polar + 0.5 * (end.radius - end.polar):
                raise CompositeError(f"Liner polar_wall {liner.polar_wall:g}mm is too thick for a dome opening at "
                                     f"{end.polar:g}mm", source=source)
            if liner.even_to is not None and not end.polar < liner.even_to <= end.radius:
                raise CompositeError(f"Liner even_to {liner.even_to:g}mm: a radius between the opening's {end.polar:g}mm "
                                     f"and the cylinder's {end.radius:g}mm", source=source)
        self._n = n
        steps = max((self._setback(over) + plies.count for plies, over in ((hoop, None), (cover, hoop))
                     if plies is not None and plies.reach is None), default=0)
        if steps and 2 * self.drop * steps >= self.length:
            raise CompositeError(f"Vessel: the hoop and cover plies step back {self.drop:g}mm at each end, "
                                 f"{steps} times, which leaves nothing of the {self.length:g}mm cylinder: a cylinder "
                                 f"over {2 * self.drop * steps:g}mm, a smaller drop= or fewer plies", source=source)
        self._check_reach()
        self._check_folds()

    # --- the winding ------------------------------------------------------------------------------------------------
    @property
    def radius(self) -> float:
        """The liner's outside radius on the cylinder (mm): the dome's."""
        return self.dome.radius

    def angle(self, r: float | None = None, dome: Dome | None = None) -> float:
        """The helical fibres' angle from the axis (radians) at radius `r` (the cylinder's by default) of a `dome` (the
        fore one): asin(r0 / r)."""
        r = self.radius if r is None else r
        return math.asin(min(1.0, (dome or self.dome).polar / r))

    def helical_t(self, r: float, dome: Dome | None = None) -> float:
        """The helical plies' thickness (mm) at radius `r` on a `dome` (the fore one): the fibres crossing the cylinder
        spread over a smaller circle, held at the value a band width out from the opening."""
        dome = dome or self.dome
        R = self.radius
        r = max(r, dome.polar + self.band)
        return self.helical.total * R * math.cos(self.angle(R, dome)) / (r * math.cos(self.angle(r, dome)))

    # --- the meridians ----------------------------------------------------------------------------------------------
    def _outline(self, dome: Dome, offset=None, n: int | None = None) -> list[Point]:
        """A dome's outline points from the equator to the opening, offset by `offset(r)` along the outward normal; the
        last point's normal is the chord's from the point before it (the meridian turns axial in its last fraction of a
        mm)."""
        pts, g = dome.points, dome.gamma
        idx = dome.outline_index(n or self._n)
        base = [pts[i] for i in idx]
        if offset is None:
            return base
        angles = [g[i] for i in idx]
        (a, b) = base[-2], base[-1]
        angles[-1] = math.atan2(a[0] - b[0], b[1] - a[1])
        return [(r + offset(r) * math.cos(t), z + offset(r) * math.sin(t)) for (r, z), t in zip(base, angles)]

    def _fore(self, pts: list[Point]) -> list[Point]:
        return [(r, z + self.length) for r, z in pts]

    @staticmethod
    def _aft(pts: list[Point]) -> list[Point]:
        return [(r, -z) for r, z in reversed(pts)]

    def mandrel(self) -> list[Point]:
        """The liner's outside meridian from the aft opening to the fore one (mm): what the plies are wound on."""
        return [*self._aft(self._outline(self.aft)), *self._fore(self._outline(self.dome))]

    @property
    def top(self) -> float:
        """The z of the fore dome's opening (mm)."""
        return self.length + self.dome.depth

    def _path(self, aft: list[Point], fore: list[Point]) -> Sketch:
        """A closed sketch along `aft` (a spline), the cylinder (a line) and `fore` (a spline): the start of the path,
        to be closed by the caller."""
        path = Sketch.path(start=(aft[0][0] * mm, aft[0][1] * mm))
        path = path.spline_through([(r * mm, z * mm) for r, z in aft[1:]], key="aft")
        if self.length > 0:
            path = path.line_to((fore[0][0] * mm, fore[0][1] * mm), key="cylinder")
            return path.spline_through([(r * mm, z * mm) for r, z in fore[1:]], key="fore")
        return path.spline_through([(r * mm, z * mm) for r, z in fore[1:]], key="fore")

    def liner_section(self) -> Sketch:
        """The liner's outside, solid (the cavity is `cavity_section`'s cut): the aft boss from its end, the aft
        dome, the cylinder, the fore dome and the neck up to its end, closed along the axis. Keys "aft", "cylinder",
        "fore" (the meridian), "neck" (the neck's side), "neck_end", "boss" and "boss_end"."""
        aft, fore = self._aft(self._outline(self.aft)), self._fore(self._outline(self.dome))
        r_end, top = fore[-1][0], fore[-1][1]
        bottom = aft[0][1]
        path = Sketch.path(start=(0 * mm, (bottom - self.liner.boss) * mm))
        path = path.line_to((aft[0][0] * mm, (bottom - self.liner.boss) * mm), key="boss_end")
        path = path.line_to((aft[0][0] * mm, aft[0][1] * mm), key="boss")
        path = path.spline_through([(r * mm, z * mm) for r, z in aft[1:]], key="aft")
        if self.length > 0:
            path = path.line_to((fore[0][0] * mm, fore[0][1] * mm), key="cylinder")
        path = path.spline_through([(r * mm, z * mm) for r, z in fore[1:]], key="fore")
        path = path.line_to((r_end * mm, (top + self.liner.neck) * mm), key="neck")
        path = path.line_to((0 * mm, (top + self.liner.neck) * mm), key="neck_end")
        return path.close(key="axis")

    def wall(self, r: float, dome: Dome | None = None) -> float:
        """The liner's wall (mm) at radius `r` on a `dome` (the fore one): the cylinder's to the equator, or to
        `even_to`, rising to `polar_wall` at the opening, straight in r."""
        R, r0 = self.liner.even_to or self.radius, (dome or self.dome).polar
        w = min(1.0, max(0.0, (R - r) / (R - r0)))
        return self.liner.wall + (self.liner.polar_wall - self.liner.wall) * w

    def _cavity_dome(self, dome: Dome) -> list[Point]:
        """A dome's inside meridian, from the equator to where the cavity's flat roof or floor meets it."""
        pts, g = dome.points, dome.gamma
        stop = dome.polar + self.liner.polar_wall
        out = []
        for i in dome.outline_index(self._n):
            r, z = pts[i]
            if r < stop:
                break
            w = self.wall(r, dome)
            out.append((r - w * math.cos(g[i]), z - w * math.sin(g[i])))
        return out

    def cavity_section(self) -> Sketch:
        """The liner's inside, to cut: its inside meridian (each dome's offset in by the wall) closed by a flat roof
        and floor across the axis where the wall reaches `polar_wall` from the opening."""
        aft, fore = self._aft(self._cavity_dome(self.aft)), self._fore(self._cavity_dome(self.dome))
        path = Sketch.path(start=(0 * mm, aft[0][1] * mm))
        path = path.line_to((aft[0][0] * mm, aft[0][1] * mm), key="floor")
        path = path.spline_through([(r * mm, z * mm) for r, z in aft[1:]], key="aft")
        if self.length > 0:
            path = path.line_to((fore[0][0] * mm, fore[0][1] * mm), key="cylinder")
        path = path.spline_through([(r * mm, z * mm) for r, z in fore[1:]], key="fore")
        path = path.line_to((0 * mm, fore[-1][1] * mm), key="roof")
        return path.close(key="axis")

    @property
    def roof(self) -> float:
        """The z of the cavity's flat roof under the neck (mm)."""
        return self._cavity_dome(self.dome)[-1][1] + self.length

    def capacity(self) -> float:
        """The cavity's volume (mm³), by Pappus over its section (as drawn through the outline's points, straight
        between them)."""
        ring = [*self._aft(self._cavity_dome(self.aft)), *self._fore(self._cavity_dome(self.dome))]
        return _revolved_volume([(0.0, ring[0][1]), *ring, (0.0, ring[-1][1])])

    def _outside(self, offset, n: int | None = None) -> list[Point]:
        """The liner's outside from the aft opening to the fore one, `offset(r, dome)` out."""
        aft, fore = (self._outline(d, lambda r, d=d: offset(r, d), n) for d in (self.aft, self.dome))
        return [*self._aft(aft), *self._fore(fore)]

    def helical_section(self) -> Sketch:
        """The helical plies: the mandrel (inner, a `gap` off it) to the mandrel offset by their thickness (outer),
        across each end at the opening. Keys "outside_a", "outside_cylinder", "outside_b", "fore_end", "inside_a",
        "inside_cylinder", "inside_b", "aft_end"."""
        return self._band(self._outside(lambda r, d: GAP), self._outside(lambda r, d: GAP + self.helical_t(r, d)))

    def _band(self, inner: list[Point], outer: list[Point]) -> Sketch:
        """A closed band between two meridians of the whole vessel, aft end to fore end, each run a spline but for
        the cylinder's straight lines."""
        n = len(self.aft.outline_index(self._n))
        path = Sketch.path(start=(outer[0][0] * mm, outer[0][1] * mm))
        path = self._run(path, outer, n, "outside")
        path = path.line_to((inner[-1][0] * mm, inner[-1][1] * mm), key="fore_end")
        path = self._run(path, list(reversed(inner)), len(inner) - n, "inside")
        return path.close(key="aft_end")

    def _run(self, path, pts: list[Point], n: int, key: str):
        """On along a whole-vessel meridian, `n` points on its first dome: a spline over each dome and a line over the
        cylinder."""
        first, second = pts[:n], pts[n:]
        path = path.spline_through([(r * mm, z * mm) for r, z in first[1:]], key=f"{key}_a")
        if self.length > 0:
            path = path.line_to((second[0][0] * mm, second[0][1] * mm), key=f"{key}_cylinder")
        return path.spline_through([(r * mm, z * mm) for r, z in second[1:]], key=f"{key}_b")

    def hoop_r(self) -> tuple[float, float]:
        """The hoop plies' inside and outside radius on the cylinder (mm)."""
        r = self.radius + GAP + self.helical.total + GAP
        return r, r + (self.hoop.total if self.hoop else 0.0)

    def cover_r(self) -> tuple[float, float]:
        """The cover plies' inside and outside radius on the cylinder (mm)."""
        r = self.hoop_r()[1] + (GAP if self.hoop else 0.0)
        return r, r + (self.cover.total if self.cover else 0.0)

    @staticmethod
    def _setback(over: "Plies | None") -> int:
        """How many drops in from the cylinder's ends a band's plies begin: one past those of the band it is `over`."""
        return 1 + (over.count if over else 0)

    def span(self, what: str, ply: int = 0) -> tuple[float, float]:
        """The heights (mm) where a ply of the "hoop" or the "cover" starts and stops: its band's `reach`, or `_setback`
        drops in from the cylinder's ends, each ply `drop` shorter at each end than the one under it."""
        inset = self.drop * self._setback(self.hoop if what == "cover" else None)
        aft, fore = (self.cover if what == "cover" else self.hoop).reach or (-inset, -inset)
        return -aft + self.drop * ply, self.length + fore - self.drop * ply

    def _check_reach(self) -> None:
        """`bad-winding` where hoop or cover plies cross in the middle, run past the domes' openings or hang off the
        plies under them."""
        for plies, what in ((self.hoop, "hoop"), (self.cover, "cover")):
            if plies is None or (plies.reach is None and what == "hoop"):
                continue
            (z0, z1), (top0, top1) = self.span(what), self.span(what, plies.count)
            if top0 >= top1:
                raise CompositeError(f"Vessel: the {what} plies' reach leaves them nothing to cover", source=self.source)
            under = (self.span("hoop", self.hoop.count) if what == "cover" and self.hoop else
                     (-0.8 * self.aft.depth, self.length + 0.8 * self.dome.depth))
            if z0 < under[0] or z1 > under[1]:
                raise CompositeError(f"Vessel: the {what} plies are wound from z {z0:g}mm to {z1:g}mm, past what lies "
                                     f"under them ({under[0]:g}mm to {under[1]:g}mm): a shorter reach", source=self.source)

    def _stepped(self, what: str, plies: Plies, r_in: float) -> Sketch:
        """A hoop band, `r_in` its inside radius on the cylinder and as far off the helical plies on the domes, its
        ends' steps drawn as an even taper; in chords short enough to stay in the gap over their curve."""
        off = r_in - self.radius - self.helical.total
        under = self._outside(lambda r, d: self.helical_t(r, d) + off, 200)
        (z0, z1), (top0, top1) = self.span(what), self.span(what, plies.count)
        apart, ends = 0.01 * self.radius, {z0, top0, top1, z1}
        zs = sorted(ends | {z for _, z in under if z0 < z < z1 and all(abs(z - end) > apart for end in ends)})

        def share(z):
            return 1.0 if top0 <= z <= top1 else (z - z0) / (top0 - z0) if z < top0 else (z1 - z) / (z1 - top1)

        inner = [(_at(under, z), z) for z in zs]
        outer = [(r + plies.total * share(z), z) for r, z in inner if share(z) > 0]
        return Sketch.polygon(points=[(r * mm, z * mm) for r, z in [*outer, *reversed(inner)]])

    def hoop_section(self) -> Sketch:
        """The hoop plies on the cylinder, their ends tapering by `drop` a ply."""
        if self.hoop is None:
            raise CompositeError("this Vessel has no hoop plies", source=caller_source())
        return self._stepped("hoop", self.hoop, self.hoop_r()[0])

    def cover_section(self) -> Sketch:
        """The cover plies over the hoop plies, stepping on from them."""
        if self.cover is None:
            raise CompositeError("this Vessel has no cover plies", source=caller_source())
        return self._stepped("cover", self.cover, self.cover_r()[0])

    def _check_folds(self) -> None:
        """`bad-winding` when the helical plies' outside folds (the dome bends tighter than they are thick): read
        along the dense meridian, up to 2% of the radius from its end (an isotensoid's last turn, drawn as a chord)."""
        for dome in {self.aft, self.dome}:
            self._check_fold(dome)

    def _check_fold(self, dome: Dome) -> None:
        pts, g = dome.points, dome.gamma
        last = pts[-1]
        keep = [i for i, p in enumerate(pts) if math.dist(p, last) >= 0.02 * self.radius]
        base = [pts[i] for i in keep]
        off = [GAP + self.helical_t(r, dome) for r, _ in base]
        out = [(r + t * math.cos(g[i]), z + t * math.sin(g[i])) for i, t, (r, z) in zip(keep, off, base)]
        for (a, b), (p, q) in zip(zip(out, out[1:]), zip(base, base[1:])):
            if (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1]) <= 0:
                raise CompositeError(f"Vessel: the helical plies' outside folds near ({p[0]:.4g}, {p[1]:.4g})mm on the "
                                     "dome, where it bends tighter than they are thick; a deeper dome or fewer "
                                     "plies", source=self.source)


def _at(line: list[Point], z: float) -> float:
    """The radius of a meridian at height `z`, straight between its points."""
    return next(r1 + (r2 - r1) * (z - z1) / (z2 - z1) for (r1, z1), (r2, z2) in zip(line, line[1:])
                if z1 <= z <= z2 and z2 > z1)


def _revolved_volume(ring: list[Point]) -> float:
    """The volume (mm³) a closed (r, z) polygon sweeps about the axis: Pappus, 2 pi r_c A, summed by segments."""
    v = 0.0
    for (r1, z1), (r2, z2) in zip(ring, [*ring[1:], ring[0]]):
        v += (z2 - z1) * (r1 * r1 + r1 * r2 + r2 * r2)
    return abs(v) * math.pi / 3


def _pressure(value, what: str, source) -> float:
    """A pressure as MPa: `300 * composite.bar`."""
    if not isinstance(value, Quantity) or value.dim != "stress":
        raise CompositeError(f"{what} must be a pressure like 300 * composite.bar, got {value_text(value)}",
                             source=source)
    if not value.value > 0:
        raise CompositeError(f"{what} must be more than 0, got {value_text(value)}", source=source)
    return value.value


def _checks(self, *, working, test, autofrettage, burst=None, cycles: int = 10000, name: str = "vessel"):
    """The vessel's strength checks (`aicad.kits.composite.analysis`): its burst against `burst` (twice `test` by
    default) and where it starts, ISO 11119-2's fibre stress ratio, the liner through its `autofrettage` (at zero,
    at `working` and at `test` pressure), its fatigue over `cycles` to `test` and the fibres' bridging. Yields each check."""
    from aicad.kits.composite.analysis import vessel_checks

    source = caller_source()
    w, t, a = (_pressure(working, "checks working", source), _pressure(test, "checks test", source),
               _pressure(autofrettage, "checks autofrettage", source))
    b = None if burst is None else _pressure(burst, "checks burst", source)
    if not w < t:
        raise CompositeError(f"checks: the test pressure {t * 10:g}bar must be above the working {w * 10:g}bar",
                             source=source)
    if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 1:
        raise CompositeError(f"checks cycles must be a whole number of 1 or more, got {value_text(cycles)}",
                             source=source)
    if self.hoop is None:
        raise CompositeError("checks: a vessel's cylinder needs hoop plies (the helical ones alone carry only half "
                             "its hoop load at a winding angle under 54.7deg)", source=source)
    yield from vessel_checks(self, working=w, test=t, autofrettage=a, burst=b, cycles=cycles, name=name)


Vessel.checks = _checks
