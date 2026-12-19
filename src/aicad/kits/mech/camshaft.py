"""Cam lobes and camshafts as parts (the engine, 2026-11-22): a lobe's outline made from its `LiftCurve`, for a flat
(bucket) follower or a roller, and a shaft carrying lobes at their phases and places along it.

- `Lobe(curve, *, width, z=0*mm, phase=0*deg, roller=None)` is a lobe as a value: its lift curve, its `width` along
  the shaft from `z`, the `phase` (the cam's turn at which its nose meets its follower: lift(θ - phase)) and, for a
  roller follower, the roller's radius (None: a flat follower). `lobe.reach(θ, lash=)` is where its follower stands
  from the shaft's axis at the shaft's turn θ, as `CamDrive` stands it (a nested follower placed from it, #88).
- `Camshaft(lobes, *, d, length, journals=())` is a shaft along its own +z from 0 to `length`, `d` across, with each
  lobe and each journal `(z, d, width)` (a bearing journal) on it, one solid. `Cam(lobe, bore=0*mm)` is one lobe as a
  disc (a pump's cam, keyed to its shaft), its bore cut through when given.

**The outline** (`profile`). The shaft turns right-handed about its own +z; at turn 0 a lobe's nose points along its
own -phase direction, so with the shaft turned `phase` the nose points along +x (`CamDrive` places the shaft so +x
there is the first follower's line). For a flat follower the outline is the envelope of the follower's face: with
p(ψ) = base + lift the face's distance from the axis when it faces the shaft's own direction ψ, the contact point is
x = p cos ψ - p' sin ψ, y = p sin ψ + p' cos ψ (p' = dp/dψ, ψ in radians), and its radius of curvature p + p'' must
stay over 0 all round: a law that makes a concave flank is `bad-cam` at the lobe's line (a flat follower cannot
follow a hollow). For a roller the roller's centre runs on the pitch curve base + r + lift, and the outline is that
curve offset inward by r; a pitch curve tighter than the roller (an undercut, the cam cusped) is `bad-cam` too. A
constant-velocity ramp's foot is a short straight run on the outline (the support function's kink). The outline is
one closed periodic spline through `SAMPLES` points, more where a flank of large radius runs far (about `STEP` apart).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.features import Extrude
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.cam_lift import R2D, CamError, LiftCurve

SAMPLES = 360  # the outline's points round the lobe (1deg), and both sides of each ramp's foot
STEP = 0.5  # mm: about the most between two of the outline's points (a flank of large radius gets more)
RAD = 180.0 / math.pi


@dataclass(frozen=True, init=False)
class Lobe:
    """A cam lobe (the module docstring): `curve`, `width`, `z`, `phase` (deg), `roller` (mm, or None: flat)."""

    kind: ClassVar[str] = "cam lobe"  # a Part param type (a `Cam`'s), as catalog items are (`core.part` reads it)

    curve: LiftCurve
    width: Quantity
    z: Quantity
    phase: Quantity
    roller: Quantity | None

    def __init__(self, curve, *, width, z=0 * mm, phase=0 * deg, roller=None):
        source = caller_source()
        if not isinstance(curve, LiftCurve):
            raise CamError(f"a Lobe takes a mech.LiftCurve(base, lift, duration, ...), got {value_text(curve)}",
                           source=source)
        width = require(width, "length", "Lobe width", source)
        if not width.value > 0:
            raise CamError(f"a lobe's width is over 0, got {width}", source=source)
        z = require(z, "length", "Lobe z", source)
        phase = require(phase, "angle", "Lobe phase", source)
        if roller is not None:
            roller = require(roller, "length", "Lobe roller", source)
            if not roller.value > 0:
                raise CamError(f"a roller's radius is over 0, got {roller}", source=source)
        for k, v in (("curve", curve), ("width", width), ("z", z), ("phase", phase), ("roller", roller)):
            object.__setattr__(self, k, v)
        if roller is None:
            r, t = curve.min_radius
            if r <= 0:
                raise CamError(f"the lift curve makes a concave flank for a flat follower: its radius of curvature is "
                               f"{r:.2f}mm at {t:.1f}deg from the nose (base + lift + d²lift/dψ²): a flat face cannot "
                               f"follow a hollow. A larger base circle, a longer duration, a lower lift, a smaller "
                               f"positive= share, or a roller follower (roller=)", source=source)
        else:
            r, t = pitch_min(curve, roller.value)
            if 0 < r <= roller.value:
                raise CamError(f"the roller ({roller.value:g}mm) is larger than the pitch curve's radius of curvature "
                               f"{r:.2f}mm at {t:.1f}deg from the nose: the lobe would be undercut (cusped). A smaller "
                               f"roller, a larger base circle or a longer duration", source=source)

    @property
    def follower(self) -> str:
        return "flat" if self.roller is None else "roller"

    def nose_angle(self, at, turned=0.0) -> float:
        """The lift-curve angle (deg from the nose) a follower sees with the shaft at its own turn `at` (θ, deg or an
        angle), standing `turned` (deg) further round the shaft than the drive's first follower: θ - phase - turned
        (`CamDrive.lobe_angle`)."""
        return _deg(at, "Lobe at") - self.phase.value - _deg(turned, "Lobe turned")

    def reach(self, at, *, lash=0.0, turned=0.0) -> float:
        """Where a follower's own origin stands from the shaft's axis (mm) with the shaft at θ `at`: the base circle,
        out by the lift or the `lash` (mm), whichever is more. What `CamDrive` stands its followers at, so a
        sub-assembly holding a follower (an engine's head and its valve trains) places it from here, from the
        parent's param, before the drive exists (W2, #88; `linkage-pose` checks it)."""
        lash = require(lash, "length", "Lobe lash", caller_source()).value if isinstance(lash, Quantity) else lash
        return self.curve.base.value + max(self.curve.lift(self.nose_angle(at, turned)), lash)

    def __str__(self) -> str:
        on = "a flat follower" if self.roller is None else f"a {self.roller.value:g}mm roller"
        return f"lobe {self.width.value:g}mm wide at z {self.z.value:g}mm, phase {self.phase.value:g}deg, for {on}"


def _deg(x, what: str) -> float:
    """An angle or a number of degrees, as degrees."""
    return require(x, "angle", what, caller_source()).value if isinstance(x, Quantity) else x


def _pitch(curve: LiftCurve, r: float, x: float) -> tuple:
    """A roller's pitch curve at lift-curve angle x (deg): `(R, R', R'')`, R = base + r + lift, per radian of the
    shaft's own ψ (ψ runs against x: the cam turns under the follower)."""
    s, v, a, _ = curve.state(x)
    return curve.base.value + r + s, -v * RAD, a * R2D


def pitch_radius(curve: LiftCurve, r: float, x: float) -> float:
    """The pitch curve's radius of curvature (mm) at lift-curve angle x (deg); inf where it is straight."""
    R, R1, R2 = _pitch(curve, r, x)
    den = R * R + 2 * R1 * R1 - R * R2
    return math.inf if abs(den) < 1e-12 else (R * R + R1 * R1) ** 1.5 / den


def pitch_min(curve: LiftCurve, r: float) -> tuple:
    """`(radius, x)`: the pitch curve's least convex radius of curvature over the event (inf: none)."""
    found = [(pitch_radius(curve, r, t), t) for t in curve.samples(0.1)]
    convex = [p for p in found if p[0] > 0]
    return min(convex) if convex else (math.inf, 0.0)


def pressure_angle(curve: LiftCurve, r: float, x: float) -> float:
    """A radial roller follower's pressure angle (deg) at lift-curve angle x: atan(R'/R)."""
    R, R1, _ = _pitch(curve, r, x)
    return math.degrees(math.atan2(abs(R1), R))


def _point(lobe: Lobe, psi: float) -> tuple:
    """The outline's point (mm, in the shaft's own x and y) where the follower meets it facing own direction `psi`
    (deg)."""
    curve = lobe.curve
    x = -lobe.phase.value - psi  # the lift-curve angle there: the nose at own -phase, run against ψ
    c, s = math.cos(math.radians(psi)), math.sin(math.radians(psi))
    if lobe.roller is None:
        p, v = curve.base.value + curve.lift(x), -curve.velocity(x) * RAD
        return p * c - v * s, p * s + v * c
    r = lobe.roller.value
    R, R1, _ = _pitch(curve, r, x)
    tx, ty = R1 * c - R * s, R1 * s + R * c  # the pitch curve's tangent, ψ increasing (counterclockwise)
    n = math.hypot(tx, ty)
    return R * c - r * ty / n, R * s + r * tx / n  # inward by r along the outward normal (ty, -tx)


def _fill(lobe: Lobe, a: float, p: tuple, b: float, q: tuple, out: list, depth: int = 0) -> None:
    """The outline's points strictly between directions `a` and `b` (deg; points `p` and `q`), appended to `out` so
    none is more than `STEP` from the next: a flank of large radius runs far for each degree, split in halves; a ramp's
    foot (the two sides of one direction) is a straight run, split along its line."""
    k = math.ceil(math.dist(p, q) / STEP)
    if k <= 1:
        return
    if b - a < 1e-3 or depth > 12:
        out += [tuple(x + (y - x) * j / k for x, y in zip(p, q)) for j in range(1, k)]
        return
    m = (a + b) / 2
    r = _point(lobe, m)
    _fill(lobe, a, p, m, r, out, depth + 1)
    out.append(r)
    _fill(lobe, m, r, b, q, out, depth + 1)


def profile(lobe: Lobe) -> tuple:
    """The lobe's outline: `((x, y), ...)` mm counterclockwise in the shaft's own frame (the module docstring)."""
    curve = lobe.curve
    psis = [360.0 * k / SAMPLES for k in range(SAMPLES)]
    if curve.ramp_length > 0:  # each ramp's foot from both sides: the outline's straight run there
        for x in (curve.start, curve.end):
            psi = (-lobe.phase.value - x) % 360.0
            psis += [(psi - 1e-4) % 360.0, (psi + 1e-4) % 360.0]
    out = []
    psis = sorted(set(psis))
    for psi, nxt in zip(psis, psis[1:] + [psis[0] + 360.0]):
        p = _point(lobe, psi)
        if not out or math.dist(p, out[-1]) > 1e-6:
            out.append(p)
        _fill(lobe, psi, p, nxt, _point(lobe, nxt), out)
    if math.dist(out[0], out[-1]) <= 1e-6:
        out.pop()
    return tuple(out)


def _lobe_sketch(lobe: Lobe) -> Sketch:
    return Sketch.spline([(x * mm, y * mm) for x, y in profile(lobe)]).at(0 * mm, 0 * mm, lobe.z)


@dataclass(frozen=True, init=False)
class CamshaftSpec:
    """A camshaft as a value (`Camshaft`'s): its `lobes`, core diameter `d`, `length` and `journals` ((z, d, width),
    mm)."""

    kind: ClassVar[str] = "camshaft"  # a Part param type (a `Camshaft`'s), as catalog items are

    lobes: tuple
    d: Quantity
    length: Quantity
    journals: tuple

    def __init__(self, lobes, *, d, length, journals=()):
        source = caller_source()
        lobes = tuple(lobes) if isinstance(lobes, (list, tuple)) else None
        if not lobes or not all(isinstance(lobe, Lobe) for lobe in lobes):
            raise CamError(f"a Camshaft's lobes are a list of mech.Lobe(curve, width=, z=, phase=), got "
                           f"{value_text(lobes)}", source=source)
        d = require(d, "length", "Camshaft d", source)
        length = require(length, "length", "Camshaft length", source)
        if not 0 < d.value < length.value:
            raise CamError(f"a camshaft's core is over 0 across and shorter than it is long, got d {d}, length "
                           f"{length}", source=source)
        for i, lobe in enumerate(lobes):
            if lobe.z.value < -1e-9 or lobe.z.value + lobe.width.value > length.value + 1e-9:
                raise CamError(f"lobe {i} runs from z {lobe.z.value:g} to {lobe.z.value + lobe.width.value:g}mm, off "
                               f"the shaft (0 to {length.value:g}mm)", source=source)
            if lobe.curve.base.value < d.value / 2:
                raise CamError(f"lobe {i}'s base circle ({lobe.curve.base.value:g}mm) lies inside the shaft's core "
                               f"({d.value / 2:g}mm radius): a larger base circle or a thinner core", source=source)
        rows = []
        for j in journals if isinstance(journals, (list, tuple)) else [None]:
            if not isinstance(j, (list, tuple)) or len(j) != 3:
                raise CamError(f"a camshaft's journals are (z, d, width) each, got {value_text(j)}", source=source)
            z, jd, w = (require(v, "length", "Camshaft journal", source) for v in j)
            if not (jd.value > 0 and w.value > 0 and z.value >= -1e-9 and z.value + w.value <= length.value + 1e-9):
                raise CamError(f"a journal (z {z}, d {jd}, width {w}) is over 0 across and wide, on the shaft (0 to "
                               f"{length})", source=source)
            rows.append((z, jd, w))
        for k, v in (("lobes", lobes), ("d", d), ("length", length), ("journals", tuple(rows))):
            object.__setattr__(self, k, v)


_CURVE = LiftCurve(15 * mm, 6 * mm, 130 * deg)
_LOBE = Lobe(_CURVE, width=12 * mm)


class Camshaft(Part):
    """A camshaft (the module docstring): `Camshaft(lobes, d=, length=, journals=())`, along its own +z from 0 to
    `length`, every lobe and journal one solid with its core. Ports `axis` (its origin, on the axis), `front` and
    `back` (its ends) and `face_<i>` (lobe i's working face). It follows the project's process and material (a
    camshaft is cast or forged, then ground: subclass it to say so)."""

    spec: CamshaftSpec = CamshaftSpec([_LOBE], d=10 * mm, length=20 * mm)

    def __init__(self, lobes=None, *, d=None, length=None, journals=(), **params):
        if lobes is not None:
            params["spec"] = CamshaftSpec(lobes, d=d, length=length, journals=journals)
        super().__init__(**params)

    @property
    def lobes(self) -> tuple:
        return self.spec.lobes

    def build(self):
        s = self.spec
        self.core = Extrude(Sketch.circle(s.d / 2), s.length)
        for i, (z, d, w) in enumerate(s.journals):
            setattr(self, f"journal_{i}", Extrude(Sketch.circle(d / 2).at(0 * mm, 0 * mm, z), w))
        for i, lobe in enumerate(s.lobes):
            setattr(self, f"lobe_{i}", Extrude(_lobe_sketch(lobe), lobe.width))
        self.port("axis", self.origin)
        self.port("front", self.core.start)
        self.port("back", self.core.end)
        for i in range(len(s.lobes)):
            self.port(f"face_{i}", getattr(self, f"lobe_{i}").side)


class Cam(Part):
    """One lobe as a disc cam: `Cam(lobe, bore=0*mm)`, the lobe from its `z` along its own +z, its bore (a diameter;
    0: none) cut through on the axis. Ports `axis`, `face` (its working face), `bottom` and `top`. A `CamDrive` takes
    it as a one-lobe shaft."""

    lobe: Lobe = _LOBE
    bore: Length = 0 * mm

    def __init__(self, lobe=None, bore=None, **params):
        if lobe is not None:
            params["lobe"] = lobe
        if bore is not None:
            params["bore"] = bore
        super().__init__(**params)
        source = caller_source()
        if not isinstance(self.lobe, Lobe):
            raise CamError(f"a Cam takes a mech.Lobe, got {value_text(self.lobe)}", source=source)
        if not 0 <= self.bore.value < 2 * self.lobe.curve.base.value:
            raise CamError(f"a cam's bore is 0 (none) or under its base circle's diameter "
                           f"{2 * self.lobe.curve.base.value:g}mm, got {self.bore}", source=source)

    @property
    def lobes(self) -> tuple:
        return (self.lobe,)

    def build(self):
        self.body = Extrude(_lobe_sketch(self.lobe), self.lobe.width)
        if self.bore.value > 0:
            self.hole = Extrude(Sketch.circle(self.bore / 2).on(self.body.end), cut=True)
        self.port("axis", self.origin)
        self.port("face", self.body.side)
        self.port("bottom", self.body.start)
        self.port("top", self.body.end)
