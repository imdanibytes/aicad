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

Pure Python: never imports OCP or aicad.kernel."""
import math
from dataclasses import dataclass

from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.kits.composite.dome import Dome, Point, _length
from aicad.kits.composite.materials import CompositeError, Lamina, LinerMetal


@dataclass(frozen=True)
class Plies:
    """`count` layers of a `lamina`, each `thickness` thick (a helical layer is its +a and -a pass together)."""

    lamina: Lamina
    count: int
    thickness: float

    def __init__(self, lamina, count, thickness):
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

    @property
    def total(self) -> float:
        """The plies' thickness together (mm)."""
        return self.count * self.thickness


@dataclass(frozen=True)
class Liner:
    """A metal liner: its `metal`, its `wall` on the cylinder, its wall at the polar opening (`polar_wall`, twice the
    wall by default: a spun or drawn dome thickens toward its neck), the `neck`'s height above the dome's opening
    and the aft `boss`'s below its own."""

    metal: LinerMetal
    wall: float
    polar_wall: float
    neck: float
    boss: float

    def __init__(self, metal, wall, *, polar_wall=None, neck=25 * mm, boss=12 * mm):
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


GAP = 0.05  # mm between wound layers


class Vessel:
    """A liner and its winding (the module's docstring)."""

    def __init__(self, dome, length, *, liner, helical, hoop=None, cover=None, band=10 * mm, drop=2 * mm, n=24):
        source = caller_source()
        self.source = source
        if not isinstance(dome, Dome):
            raise CompositeError(f"Vessel takes a composite.Dome (Dome.isotensoid ...), got {value_text(dome)}",
                                 source=source)
        for name, value, kind in (("liner", liner, Liner), ("helical", helical, Plies), ("hoop", hoop, Plies),
                                  ("cover", cover, Plies)):
            if not isinstance(value, kind) and not (value is None and name in ("hoop", "cover")):
                raise CompositeError(f"Vessel {name}= takes a composite.{kind.__name__}, got {value_text(value)}",
                                     source=source)
        self.dome = dome
        self.length = _length(length, "Vessel length", source)
        if not self.length >= 0:
            raise CompositeError(f"Vessel length {self.length:g}mm must be 0 or more", source=source)
        self.liner, self.helical, self.hoop, self.cover = liner, helical, hoop, cover
        self.band = _length(band, "Vessel band", source)
        self.drop = _length(drop, "Vessel drop", source)
        if not 0 < self.band < dome.radius - dome.polar:
            raise CompositeError(f"Vessel band {self.band:g}mm: the fibre band's width, more than 0 and under the "
                                 f"dome's {dome.radius - dome.polar:g}mm from the opening to the equator", source=source)
        if liner.polar_wall >= dome.polar + 0.5 * (dome.radius - dome.polar):
            raise CompositeError(f"Liner polar_wall {liner.polar_wall:g}mm is too thick for a dome opening at "
                                 f"{dome.polar:g}mm", source=source)
        self._index = dome.outline_index(n)
        steps = max((self._setback(over) + plies.count for plies, over in ((hoop, None), (cover, hoop))
                     if plies is not None), default=0)
        if steps and 2 * self.drop * steps >= self.length:
            raise CompositeError(f"Vessel: the hoop and cover plies step back {self.drop:g}mm at each end, "
                                 f"{steps} times, which leaves nothing of the {self.length:g}mm cylinder: a cylinder "
                                 f"over {2 * self.drop * steps:g}mm, a smaller drop= or fewer plies", source=source)
        self._check_folds()

    # --- the winding ------------------------------------------------------------------------------------------------
    @property
    def radius(self) -> float:
        """The liner's outside radius on the cylinder (mm): the dome's."""
        return self.dome.radius

    def angle(self, r: float | None = None) -> float:
        """The helical fibres' angle from the axis (radians) at radius `r` (the cylinder's by default): asin(r0 / r)."""
        r = self.radius if r is None else r
        return math.asin(min(1.0, self.dome.polar / r))

    def helical_t(self, r: float) -> float:
        """The helical plies' thickness (mm) at radius `r` on the dome: the fibres crossing the cylinder spread over
        a smaller circle, held at the value a band width out from the opening."""
        R, r0 = self.radius, self.dome.polar
        r = max(r, r0 + self.band)
        return self.helical.total * R * math.cos(self.angle(R)) / (r * math.cos(self.angle(r)))

    # --- the meridians ----------------------------------------------------------------------------------------------
    def _dome(self, offset=None) -> tuple[list[Point], list[Point]]:
        """The fore dome's outline points from the equator to the opening, and the same offset by `offset(r)` along
        the outward normal; the last point's normal is the chord's from the point before it (the meridian turns
        axial in its last fraction of a mm)."""
        pts, g = self.dome.points, self.dome.gamma
        idx = self._index
        base = [pts[i] for i in idx]
        angles = [g[i] for i in idx]
        (a, b) = base[-2], base[-1]
        angles[-1] = math.atan2(a[0] - b[0], b[1] - a[1])
        if offset is None:
            return base, base
        out = [(r + offset(r) * math.cos(t), z + offset(r) * math.sin(t)) for (r, z), t in zip(base, angles)]
        return base, out

    def _fore(self, pts: list[Point]) -> list[Point]:
        return [(r, z + self.length) for r, z in pts]

    @staticmethod
    def _aft(pts: list[Point]) -> list[Point]:
        return [(r, -z) for r, z in reversed(pts)]

    def mandrel(self) -> list[Point]:
        """The liner's outside meridian from the aft opening to the fore one (mm): what the plies are wound on."""
        base, _ = self._dome()
        return [*self._aft(base), *self._fore(base)]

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
        base, _ = self._dome()
        aft, fore = self._aft(base), self._fore(base)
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

    def wall(self, r: float) -> float:
        """The liner's wall (mm) at radius `r` on a dome: the cylinder's at the equator, rising to `polar_wall` at
        the opening, straight in r."""
        R, r0 = self.radius, self.dome.polar
        w = min(1.0, max(0.0, (R - r) / (R - r0)))
        return self.liner.wall + (self.liner.polar_wall - self.liner.wall) * w

    def _cavity_dome(self) -> list[Point]:
        """The fore dome's inside meridian, from the equator to where the cavity's flat roof meets it."""
        pts, g = self.dome.points, self.dome.gamma
        stop = self.dome.polar + self.liner.polar_wall
        out = []
        for i in self._index:
            r, z = pts[i]
            if r < stop:
                break
            w = self.wall(r)
            out.append((r - w * math.cos(g[i]), z - w * math.sin(g[i])))
        return out

    def cavity_section(self) -> Sketch:
        """The liner's inside, to cut: its inside meridian (each dome's offset in by the wall) closed by a flat roof
        and floor across the axis where the wall reaches `polar_wall` from the opening."""
        inner = self._cavity_dome()
        aft, fore = self._aft(inner), self._fore(inner)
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
        return self._cavity_dome()[-1][1] + self.length

    def capacity(self) -> float:
        """The cavity's volume (mm³), by Pappus over its section (as drawn through the outline's points, straight
        between them)."""
        inner = self._cavity_dome()
        ring = [(0.0, -inner[-1][1]), *self._aft(inner), *self._fore(inner), (0.0, inner[-1][1] + self.length)]
        return _revolved_volume(ring)

    def helical_section(self) -> Sketch:
        """The helical plies: the mandrel (inner, a `gap` off it) to the mandrel offset by their thickness (outer),
        across each end at the opening. Keys "outside_a", "outside_cylinder", "outside_b", "fore_end", "inside_a",
        "inside_cylinder", "inside_b", "aft_end"."""
        _, inner_d = self._dome(lambda r: GAP)
        _, outer_d = self._dome(lambda r: GAP + self.helical_t(r))
        inner = [*self._aft(inner_d), *self._fore(inner_d)]
        outer = [*self._aft(outer_d), *self._fore(outer_d)]
        return self._band(inner, outer)

    def _band(self, inner: list[Point], outer: list[Point]) -> Sketch:
        """A closed band between two meridians of the whole vessel, aft end to fore end, each run a spline but for
        the cylinder's straight lines."""
        n = len(self._index)
        path = Sketch.path(start=(outer[0][0] * mm, outer[0][1] * mm))
        path = self._run(path, outer, n, "outside")
        path = path.line_to((inner[-1][0] * mm, inner[-1][1] * mm), key="fore_end")
        path = self._run(path, list(reversed(inner)), n, "inside")
        return path.close(key="aft_end")

    def _run(self, path, pts: list[Point], n: int, key: str):
        """On along a whole-vessel meridian of 2n points (aft dome n, fore dome n): a spline over each dome and a line
        over the cylinder."""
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

    def _stepped(self, plies: Plies, r_in: float, over: "Plies | None" = None) -> Sketch:
        """A hoop band on the cylinder: each ply `drop` shorter at each end than the one under it, the first
        `_setback` drops in from the cylinder's ends (the band's ends as straight steps' chords)."""
        z0 = self.drop * self._setback(over)
        z1 = self.length - z0
        lean = self.drop * plies.count
        r_out = r_in + plies.total
        pts = [(r_in, z0), (r_out, z0 + lean), (r_out, z1 - lean), (r_in, z1)]
        return Sketch.polygon(points=[(r * mm, z * mm) for r, z in pts])

    def hoop_section(self) -> Sketch:
        """The hoop plies on the cylinder, their ends tapering by `drop` a ply."""
        if self.hoop is None:
            raise CompositeError("this Vessel has no hoop plies", source=caller_source())
        return self._stepped(self.hoop, self.hoop_r()[0])

    def cover_section(self) -> Sketch:
        """The cover plies over the hoop plies, stepping on from them."""
        if self.cover is None:
            raise CompositeError("this Vessel has no cover plies", source=caller_source())
        return self._stepped(self.cover, self.cover_r()[0], self.hoop)

    def _check_folds(self) -> None:
        """`bad-winding` when the helical plies' outside folds (the dome bends tighter than they are thick): read
        along the dense meridian, up to 2% of the radius from its end (an isotensoid's last turn, drawn as a chord)."""
        pts, g = self.dome.points, self.dome.gamma
        last = pts[-1]
        keep = [i for i, p in enumerate(pts) if math.dist(p, last) >= 0.02 * self.radius]
        base = [pts[i] for i in keep]
        out = [(r + (GAP + self.helical_t(r)) * math.cos(g[i]), z + (GAP + self.helical_t(r)) * math.sin(g[i]))
               for i, (r, z) in zip(keep, base)]
        for (a, b), (p, q) in zip(zip(out, out[1:]), zip(base, base[1:])):
            if (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1]) <= 0:
                raise CompositeError(f"Vessel: the helical plies' outside folds near ({p[0]:.4g}, {p[1]:.4g})mm on the "
                                     "dome, where it bends tighter than they are thick; a deeper dome or fewer "
                                     "plies", source=self.source)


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
    at `working` and at `test` pressure), its fatigue over `cycles` to `test`, the domes' netting balance and the
    fibres' bridging. Yields each check."""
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
