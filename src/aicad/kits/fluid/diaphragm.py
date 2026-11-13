"""Diaphragms (fluids round two, 2026-10-28): a clamped, fabric-reinforced rubber membrane with a rigid plate in its
middle, the sensing element of most hose and gas regulators. `diaphragm(D, d, t, depth=)` is the value (its effective
area over its stroke, the membrane's stress, its checks); `Diaphragm(spec, z, travel=)` the part as fitted.

The model (`EFFECTIVE`): the free annulus between the clamp's inside (radius R) and the plate's edge (radius r) is a
membrane of fixed meridian length s (fabric does not stretch), drawn as a circular arc from the rim (R, 0) to the
plate's edge (r, x), x the plate's travel from the mid position (its plane level with the clamp's), bulging the way
the convolution was moulded (`bulge`, away from the pressure). An axisymmetric membrane that carries the pressure on
its meridian tension passes no axial force where its tangent is square to the axis, so the plate and the membrane
inside that circle take the pressure on its area: the effective area is pi r_e^2, r_e the arc's centre radius (a
membrane of constant meridian curvature under pressure is a torus section, and its equilibrium gives pi c^2, c the
centre's radius, whether or not the arc reaches its square point). When the membrane is drawn taut (a straight cone)
the classical flat diaphragm's pi/12 (D^2 + D d + d^2) holds; `checks` fails a travel where the loop no longer rolls
(its square point off the arc) or is taut. The membrane's meridian tension is p rho (rho the arc's radius), its stress p rho / t against the
fabric-reinforced rubber's strength over a safety.

Pure Python: never imports OCP or aicad.kernel."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.datums import Datum
from aicad.core.features import Revolve
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.fluid.seals import SealError
from aicad.kits.mech.spec import check_of

STRENGTH = 8.0  # MPa: a nylon-fabric-reinforced NBR membrane's working tensile strength, typical
EFFECTIVE = Source("the effective area of a convoluted diaphragm", "a clamped membrane with a rigid centre plate takes "
                   "the pressure on pi r_e^2, r_e the radius where its meridian is square to the axis (the middle of "
                   "the convolution, (D + d)/4 when it is symmetric); a flat or taut one pi/12 (D^2 + D d + d^2)",
                   "typical",
                   note="the circle where the membrane's tangent is square to the stroke carries no axial tension, so "
                        "the force across it is the pressure on its area: an equilibrium argument, exact for any "
                        "axisymmetric membrane carrying the load in meridian tension. The arc's shape is aicad's "
                        "model (a constant-curvature loop, as the makers' convolutions are drawn); the flat formula "
                        "is the handbooks' (Giesecke's and the regulator makers' design notes), from memory")
FABRIC = Source("fabric-reinforced elastomer diaphragms", "a working membrane stress of about 8MPa for a nylon "
                "fabric inserted NBR, the meridian tension p rho over the thickness", "typical",
                note="from memory: the makers rate a sheet by its burst pressure on a given span; aicad takes a "
                     "working stress well under a woven nylon's 30 to 50MPa ply strength")


def _theta(ratio: float) -> float:
    """The half-angle theta (0 to pi) of a circular arc whose length over its chord is `ratio` (>= 1):
    theta / sin(theta) = ratio."""
    if ratio <= 1 + 1e-12:
        return 0.0
    lo, hi = 1e-9, math.pi - 1e-9
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid / math.sin(mid) < ratio:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


@dataclass(frozen=True)
class Meridian:
    """The membrane's meridian at a travel: a circular arc from `rim` (R, 0) to `edge` (r, x) in (radius, axial) mm,
    its `centre`, radius `rho` and `apex` (the point farthest from the chord, the way it bulges); `taut` a straight
    line (no centre, rho inf)."""

    rim: tuple
    edge: tuple
    centre: tuple | None
    rho: float
    apex: tuple

    @property
    def taut(self) -> bool:
        return self.centre is None

    def _angles(self) -> tuple[float, float]:
        """The rim's angle about the centre and the signed sweep to the edge that passes the apex."""
        cu, cv = self.centre
        a0 = math.atan2(self.rim[1] - cv, self.rim[0] - cu)
        a1 = math.atan2(self.edge[1] - cv, self.edge[0] - cu)
        ap = math.atan2(self.apex[1] - cv, self.apex[0] - cu)
        ccw = (a1 - a0) % (2 * math.pi)
        return a0, ccw if (ap - a0) % (2 * math.pi) <= ccw else ccw - 2 * math.pi

    def holds(self, angle: float) -> bool:
        """Whether the point of the circle at `angle` (about the centre) lies on the arc."""
        a0, sweep = self._angles()
        if sweep >= 0:
            return (angle - a0) % (2 * math.pi) <= sweep + 1e-9
        return (a0 - angle) % (2 * math.pi) <= -sweep + 1e-9

    def points(self, n: int = 24) -> list:
        """`n + 1` points from the rim to the plate's edge."""
        if self.taut:
            return [(self.rim[0] + (self.edge[0] - self.rim[0]) * k / n,
                     self.rim[1] + (self.edge[1] - self.rim[1]) * k / n) for k in range(n + 1)]
        cu, cv = self.centre
        a0, sweep = self._angles()
        return [(cu + self.rho * math.cos(a0 + sweep * k / n), cv + self.rho * math.sin(a0 + sweep * k / n))
                for k in range(n + 1)]


@dataclass(frozen=True)
class DiaphragmSpec:
    """A diaphragm (the module): clamped at `D` (the clamp's inside, where the free membrane starts), a rigid plate
    `d` across in its middle, a membrane `t` thick, its convolution `depth` deep at mid-travel (moulded), bulging
    `bulge` ("-z" or "+z", away from the pressure). `slack`: the membrane's meridian length over the annulus's width;
    `effective_area(x)`, `stroke` (the travel either way before it draws taut), `tension(p, x)`, `checks(...)`."""

    kind: ClassVar[str] = "diaphragm"  # a Part param type, as a gland is

    D: Quantity
    d: Quantity
    t: Quantity
    depth: Quantity
    bulge: str = "-z"
    strength: float = STRENGTH
    material: str = "nbr"

    @property
    def name(self) -> str:
        return (f"diaphragm Ø{self.D.value:g} on a Ø{self.d.value:g} plate, {self.t.value:g}mm "
                f"{self.material.upper()} fabric, {self.depth.value:g}mm convolution")

    def __str__(self) -> str:
        return self.name

    @property
    def width(self) -> float:
        """The free annulus's radial width (R - r), mm."""
        return (self.D.value - self.d.value) / 2

    @property
    def length(self) -> float:
        """The membrane's meridian length s (mm): the arc of `depth` sag over the annulus's width at mid-travel."""
        w, h = self.width, self.depth.value
        if h <= 0:
            return w
        rho = (w * w / 4 + h * h) / (2 * h)
        theta = math.asin(min(1.0, w / 2 / rho)) if h <= w / 2 else math.pi - math.asin(min(1.0, w / 2 / rho))
        return 2 * rho * theta

    @property
    def stroke(self) -> Quantity:
        """The plate's travel either way from mid before the membrane draws taut: sqrt(s^2 - w^2)."""
        return math.sqrt(max(0.0, self.length ** 2 - self.width ** 2)) * mm

    @property
    def flat_area(self) -> Quantity:
        """The flat (taut) diaphragm's effective area, pi/12 (D^2 + D d + d^2)."""
        D, d = self.D.value, self.d.value
        return Quantity(math.pi / 12 * (D * D + D * d + d * d), "area")

    def arc(self, x: float) -> Meridian:
        """The membrane's meridian with the plate `x` mm from mid (positive along +z)."""
        R, r, s = self.D.value / 2, self.d.value / 2, self.length
        rim, edge = (R, 0.0), (r, x)
        c = math.hypot(R - r, x)
        sign = -1.0 if self.bulge == "-z" else 1.0
        if s <= c + 1e-9:
            return Meridian(rim, edge, None, math.inf, ((R + r) / 2, x / 2))
        theta = _theta(s / c)
        rho = c / (2 * math.sin(theta))
        mu, mv = (R + r) / 2, x / 2
        nu, nv = -(x - 0.0) / c, (r - R) / c  # a unit normal to the chord
        if nv * sign < 0 or (abs(nv) < 1e-12 and nu > 0):
            nu, nv = -nu, -nv  # n points the way the arc bulges
        off = rho * math.cos(theta)  # the centre lies off the chord's middle against the bulge (theta < pi/2)
        centre = (mu - off * nu, mv - off * nv)
        return Meridian(rim, edge, centre, rho, (mu + (rho - off) * nu, mv + (rho - off) * nv))

    def effective_radius(self, x) -> float | None:
        """r_e (mm) at travel `x`: the arc's centre radius (the torus section's equilibrium, `EFFECTIVE`); None when
        the membrane is taut."""
        a = self.arc(_mm(x))
        return None if a.taut else a.centre[0]

    def rolling(self, x) -> bool:
        """Whether the loop still rolls at travel `x`: slack, its point square to the axis (the farthest along the
        bulge) on the arc between the rim and the plate."""
        a = self.arc(_mm(x))
        return not a.taut and a.holds(math.pi / 2 if self.bulge == "+z" else -math.pi / 2)

    def effective_area(self, x=0.0) -> Quantity:
        """The effective area (mm²) at travel `x` (a length or mm from mid): pi r_e^2, or the flat formula once the
        membrane no longer turns square to the axis (`EFFECTIVE`)."""
        r = self.effective_radius(x)
        return self.flat_area if r is None else Quantity(math.pi * r * r, "area")

    def curve(self, x0, x1, n: int = 11) -> list:
        """[(x mm, area mm²)] at `n` travels from `x0` to `x1`: the effective area over the stroke."""
        a, b = _mm(x0), _mm(x1)
        return [(a + (b - a) * k / (n - 1), self.effective_area(a + (b - a) * k / (n - 1)).value) for k in range(n)]

    def rate(self, pressure, x=0.0) -> Quantity:
        """The diaphragm's own spring rate at `pressure` (N/mm): p dA/dx, the force change a millimetre of travel
        makes as the effective area moves (dA/dx along +z: for a "-z" bulge the area grows as the plate rises, against
        the bulge, and shrinks as it travels with it)."""
        p = require(pressure, "stress", "Diaphragm.rate pressure", caller_source()).value
        x, h = _mm(x), 0.05
        return Quantity(p * (self.effective_area(x + h).value - self.effective_area(x - h).value) / (2 * h),
                        "stiffness")

    def tension(self, pressure, x=0.0) -> float:
        """The membrane's meridian stress (MPa) at `pressure` and travel `x`: p rho / t (a taut membrane at the
        stroke's end: its arc of the slack's least curvature is past drawing, inf)."""
        p = require(pressure, "stress", "Diaphragm.tension pressure", caller_source()).value
        a = self.arc(_mm(x))
        return p * a.rho / self.t.value

    def checks(self, pressure, travel, *, safety: float = 2.0, name: str | None = None):
        """The diaphragm over its working `travel` (lo, hi) lengths from mid at `pressure` (the most it holds): the
        membrane is slack at both ends (its effective area defined: it turns square to the axis), the effective area's
        change over the travel, and the membrane's stress against `strength` / `safety`."""
        source = caller_source()
        p = require(pressure, "stress", "Diaphragm.checks pressure", source).value
        if not (isinstance(travel, (tuple, list)) and len(travel) == 2):
            raise SealError(f"Diaphragm.checks travel is (lo, hi) lengths from mid, got {value_text(travel)}",
                            source=source)
        lo, hi = (require(v, "length", "Diaphragm.checks travel", source).value for v in travel)
        label = name or "diaphragm"
        bad = [x for x in (lo, hi) if not self.rolling(x)]
        yield check_of(f"{label}: slack over its travel", not bad,
                       measured=f"{lo:g} to {hi:g}mm", expected=f"within ±{self.stroke.value:.2f}mm, the loop rolling",
                       fix="a deeper convolution (diaphragm(depth=)) or a shorter travel",
                       note=(f"taut or not rolling at {', '.join(f'{x:g}' for x in bad)}mm; " if bad else "")
                       + f"meridian {self.length:.2f}mm over a {self.width:.2f}mm annulus ({EFFECTIVE.title}, typical)")
        a0, a1 = self.effective_area(lo).value, self.effective_area(hi).value
        mid = self.effective_area((lo + hi) / 2).value
        change = abs(a1 - a0) / mid
        yield check_of(f"{label}: effective area over its travel", change <= 0.10 + 1e-9,
                       measured=f"{a0:.0f} to {a1:.0f}mm² ({change:.1%})", expected="within 10%",
                       fix="a wider convolution (a smaller plate or a larger clamp) or a shorter travel",
                       note=f"pi r_e^2, r_e where the membrane is square to the axis ({EFFECTIVE.title}, typical)")
        worst = max(self.tension(pressure, x) for x in (lo, (lo + hi) / 2, hi))
        allow = self.strength / safety
        yield check_of(f"{label}: membrane stress", worst <= allow, measured=f"{worst:.2f}MPa",
                       expected=f"<= {allow:.1f}MPa ({self.strength:g}MPa / {safety:g})",
                       fix="a thicker membrane or a tighter loop (a narrower annulus)",
                       note=f"p rho / t at {p * 10:g}bar ({FABRIC.title}, typical)")


def _from_level(points: list, level: float) -> list:
    """`points` from the first crossing of `level` (from above it to below) on: the crossing point first, so a
    wall stops where the flat part under it begins."""
    for k in range(len(points) - 1):
        (u0, v0), (u1, v1) = points[k], points[k + 1]
        if v0 >= level >= v1 and v0 != v1:
            t = (v0 - level) / (v0 - v1)
            return [(u0 + t * (u1 - u0), level), *points[k + 1:]]
    return points


def _mm(x) -> float:
    if isinstance(x, Quantity):
        return require(x, "length", "diaphragm travel", caller_source()).value
    return float(x)


def diaphragm(D, d, t, *, depth, bulge: str = "-z", strength: float = STRENGTH,
              material: str = "nbr") -> DiaphragmSpec:
    """A fabric-reinforced diaphragm clamped at `D` (the clamp's inside diameter) on a plate `d` across, `t` thick,
    its convolution moulded `depth` deep at mid-travel, bulging `bulge` (away from the pressure): `fluid.diaphragm(
    40*mm, 26*mm, 0.8*mm, depth=3*mm)`."""
    source = caller_source()
    D = require(D, "length", "diaphragm D", source)
    d = require(d, "length", "diaphragm d", source)
    t = require(t, "length", "diaphragm t", source)
    depth = require(depth, "length", "diaphragm depth", source)
    if not 0 < d.value < D.value:
        raise SealError(f"a diaphragm's plate is narrower than its clamp, over 0mm: got d {d} in D {D}",
                        source=source)
    if not 0 < t.value < (D.value - d.value) / 4:
        raise SealError(f"a diaphragm's membrane is over 0mm thick and under half its annulus's width "
                        f"({(D.value - d.value) / 4:g}mm), got {t}", source=source)
    if not 0 <= depth.value <= (D.value - d.value) / 4 + 1e-9:
        raise SealError(f"a diaphragm's convolution is 0mm to half its annulus's width ({(D.value - d.value) / 4:g}mm) "
                        f"deep (at most a half-round loop), got {depth}", source=source)
    if bulge not in ("+z", "-z"):
        raise SealError(f'a diaphragm bulges "-z" or "+z" (away from the pressure), got {value_text(bulge)}',
                        source=source)
    if not (isinstance(strength, (int, float)) and strength > 0):
        raise SealError(f"a diaphragm's strength is in MPa, over 0, got {value_text(strength)}", source=source)
    return DiaphragmSpec(D, d, t, depth, bulge, float(strength), material)


_SAMPLE = DiaphragmSpec(40 * mm, 26 * mm, 0.8 * mm, 3 * mm)


class Diaphragm(Part):
    """A diaphragm as fitted, turned about the owner's z: its clamped rim from `spec.D` out to `rim` (the clamp's
    outside) at height `z` (the membrane's mid-plane there), the membrane's loop at `travel` from mid, and the
    centre under the plate from `spec.d` in to `hole` (the stem's hole; 0 for none). Bought, NBR (trait `seal`: the
    clamp squeezes it, by design)."""

    process = "none"
    material = "nbr"
    traits = frozenset({"seal"})
    spec: DiaphragmSpec = _SAMPLE
    z: Length = 0 * mm
    travel: Length = 0 * mm
    rim: Length = 46 * mm
    hole: Length = 0 * mm

    def __init__(self, spec=None, z=None, **params):
        if spec is not None:
            params["spec"] = spec
        if z is not None:
            params["z"] = z
        super().__init__(**params)
        if not isinstance(self.spec, DiaphragmSpec):
            raise SealError(f"Diaphragm takes a fluid.diaphragm(...), got {value_text(self.spec)}",
                            source=caller_source())
        if not self.rim.value > self.spec.D.value:
            raise SealError(f"a diaphragm's rim reaches past its clamp's inside Ø{self.spec.D.value:g}, got "
                            f"{self.rim}", source=caller_source())
        if not 0 <= self.hole.value < self.spec.d.value:
            raise SealError(f"a diaphragm's hole is under its plate's Ø{self.spec.d.value:g}, got {self.hole}",
                            source=caller_source())

    def section_points(self) -> list:
        """The membrane's half-section (r, z) mm as a closed outline: the clamped rim (z +- t/2 from `spec.D` out to
        `rim`), the loop's pressure side down to the plate, the centre (from `spec.d` in to `hole`, at the travel), the
        loop's other side back. Drawn for a loop bulging -z, mirrored about `z` for +z."""
        s, h = self.spec, self.spec.t.value / 2
        sign = -1.0 if s.bulge == "-z" else 1.0
        x = self.travel.value * -sign  # in the -z-bulging frame
        mirror = DiaphragmSpec(s.D, s.d, s.t, s.depth, "-z", s.strength, s.material)
        arc = mirror.arc(x)
        pts = arc.points(32)
        inner, outer = [], []  # the loop's inside (toward its centre, the pressure side) and outside
        for k, (u, v) in enumerate(pts):
            if arc.taut:
                a, b = pts[max(k - 1, 0)], pts[min(k + 1, len(pts) - 1)]
                tu, tv = b[0] - a[0], b[1] - a[1]
                size = math.hypot(tu, tv) or 1.0
                nu, nv = -tv / size, tu / size
                if nv < 0:
                    nu, nv = -nu, -nv
            else:
                nu, nv = (arc.centre[0] - u) / arc.rho, (arc.centre[1] - v) / arc.rho
            inner.append((u + h * nu, v + h * nv))
            outer.append((u - h * nu, v - h * nv))
        lo_rim, lo_plate = -h, x - h  # the rim's and the plate's undersides
        outer = _from_level(list(reversed(outer)), lo_plate)  # from the plate back to the rim
        outer = list(reversed(_from_level(list(reversed(outer)), lo_rim)))
        local = [(self.rim.value / 2, -h), (self.rim.value / 2, h), (inner[0][0], h), *inner,
                 (inner[-1][0], x + h), (self.hole.value / 2, x + h), (self.hole.value / 2, x - h), *outer]
        z = self.z.value
        if sign < 0:
            return [(u, z + v) for u, v in local]
        return [(u, z - v) for u, v in reversed(local)]  # mirrored: listed the other way round to stay counterclockwise

    def build(self):
        pts = self.section_points()
        self.axial = Datum.axial("+z")
        if self.hole.value > 0:
            self.body = Revolve(Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts]).on(self.axial))
        else:  # a solid centre: the outline closes on the axis
            pts = [(max(u, 0.0), v) for u, v in pts]
            self.body = Revolve(Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts]).on(self.axial))
