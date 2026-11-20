"""The worm pair (G2a spec §3.2): a cylindrical worm and a non-throated wheel, as values. Pure Python.

`module` is the worm's axial module m_x (KHK's axial system): d1 = z1·m_x/tanγ, d2 = z2·m_x, a = (d1 + d2)/2,
lead z1·π·m_x. The wheel is a helical gear whose helix angle is the lead angle, of the worm's hand, its
transverse module m_x (normal module m_x·cosγ): a plain helical wheel, point contact (the practical choice for
printed drives; a throated wheel is later). The worm's thread is an involute helicoid (a ZI worm), the wheel's
conjugate: its axial tooth is at the axial pressure angle atan(tan α/cosγ) at the pitch radius (the wheel's
transverse one), addendum 1·m_x, dedendum 1.25·m_x, thinned by the backlash along the axis (`WormSpec`).

The layout (G2a Decision 21): the wheel at the layout's origin, its axis +z, its mid-plane at n; the worm's axis
the line at `centre_distance` in direction `at`, running along `at + 90deg`; `worm_frame()` is that frame (u
toward the wheel), `pose_wheel(worm_angle)` the wheel's Pose. At worm turn 0 a thread is centred on the line to the
wheel's centre, at its mid-plane, facing a tooth space."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.checks import declares
from aicad.core.datums import Datum
from aicad.core.pattern import Pose
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import (MIN_TEETH, PRESSURE_ANGLES, GearError, GearSpec, _user_source, check_of, inv,
                                  printed)
from aicad.kits.mech.tooth import FLANK_POINTS
from aicad.profile import gear_backlash_for

LOCKING = (4.0, 11.0)  # deg: below "likely" (KHK), above "no" (Boston Gear: back-driving expected above 11deg)
FDM_MODULE = 1.0  # mm (G1's rule)
FDM_LEAD = 3.0  # deg: under it the worm's thread overhangs a lot printed with its axis vertical
FOOT = 0.05  # mm: the tooth's outline runs this far into the core (as a thread's)
MAX_STARTS = 8
MAX_LEAD = 45.0  # deg: the largest lead angle accepted


def _whole(value, low, high) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _flanks(module: float, pitch_r: float, lead: float, lead_angle: float, pressure_angle: float, thickness: float,
            v: float) -> tuple[list, list, float]:
    """The axial tooth of an involute-helicoid (ZI) worm, `(lower, upper, base_r)`: each flank's points `(u, v)` in
    mm from the foot (FOOT into the core) out to the tip, `FLANK_POINTS` evenly spaced in radius above the base
    circle (one more at the foot when the base circle is above it: the flank runs radially below it), and the base
    radius. The worm is a helical gear of `starts` teeth and helix angle 90deg − γ, so its transverse pressure
    angle is α_t1 = atan(tan α / sinγ) and its base radius r1·cos α_t1; the screw carries its transverse involute
    into the axial section, half-width thickness/2 − (lead/2π)·(inv α_r − inv α_t1) at radius r, cos α_r = r_b/r:
    the flank at the axial pressure angle atan(tan α/cosγ) at the pitch radius. Angles in radians."""
    a1 = math.atan(math.tan(pressure_angle) / math.sin(lead_angle))
    rb = pitch_r * math.cos(a1)
    k = lead / (2 * math.pi)

    def half(r):
        return thickness / 2 - k * (inv(math.acos(min(1.0, rb / max(r, rb)))) - inv(a1))

    tip, foot = pitch_r + module, pitch_r - 1.25 * module - FOOT
    low = max(foot, rb)
    rs = [low + (tip - low) * i / (FLANK_POINTS - 1) for i in range(FLANK_POINTS)]
    if foot < rb:
        rs.insert(0, foot)
    return [(r, v - half(r)) for r in rs], [(r, v + half(r)) for r in rs], rb


def _slope(r: float, rb: float, lead: float) -> float:
    """d(half-width)/dr of the flank at radius r: −(lead/2π)·tan α_r / r (0 at and below the base circle)."""
    if r <= rb:
        return 0.0
    return -lead / (2 * math.pi) * math.tan(math.acos(rb / r)) / r


@dataclass(frozen=True)
class WormSpec:
    """The worm of a `WormPair` (axial module, starts, pitch diameter, lead angle, normal pressure angle, hand,
    backlash): its axial tooth's numbers and outline. The thread is an involute helicoid (a ZI worm, DIN 3975),
    the conjugate of the wheel's involute helical teeth at any lead angle: its axial flank is at the axial
    pressure angle at the pitch radius, within a few µm of that straight line at small lead angles (a
    straight-sided trapezoid, a ZA worm, measured 3.5µm closer to the wheel than the flank gap at 6deg, 29µm at
    15deg, 60µm at 25deg)."""

    module: Quantity
    starts: int
    pitch_d: Quantity
    lead_angle: Quantity
    pressure_angle: Quantity
    hand: str
    given_backlash: Quantity | None = None

    @property
    def axial_pitch(self) -> Quantity:
        """π·m_x: thread to thread along the axis."""
        return math.pi * self.module

    @property
    def lead(self) -> Quantity:
        """starts·π·m_x: the advance per turn."""
        return self.starts * self.axial_pitch

    @property
    def axial_pressure_angle(self) -> Quantity:
        """atan(tan α / cosγ): the flank's angle in the axial section (KHK's axial system)."""
        g, a = math.radians(self.lead_angle.value), math.radians(self.pressure_angle.value)
        return math.degrees(math.atan(math.tan(a) / math.cos(g))) * deg

    @property
    def tip_d(self) -> Quantity:
        """d1 + 2·m_x."""
        return self.pitch_d + 2 * self.module

    @property
    def root_d(self) -> Quantity:
        """d1 − 2.5·m_x: the core's diameter."""
        return self.pitch_d - 2.5 * self.module

    @property
    def backlash(self) -> Quantity:
        """The thread's thinning in force along the axis: the one given, else the project's `[fits]
        gear_backlash` (read now)."""
        return self.given_backlash if self.given_backlash is not None else gear_backlash_for()

    @property
    def axial_thickness(self) -> Quantity:
        """The thread's axial thickness at the pitch diameter: half the axial pitch less the backlash."""
        return self.axial_pitch / 2 - self.backlash

    @property
    def base_d(self) -> Quantity:
        """The involute helicoid's base diameter, d1·cos α_t1, α_t1 = atan(tan α / sinγ) (the worm as a helical
        gear of `starts` teeth)."""
        g, a = math.radians(self.lead_angle.value), math.radians(self.pressure_angle.value)
        return self.pitch_d * math.cos(math.atan(math.tan(a) / math.sin(g)))

    def _flanks(self, v: float) -> tuple[list, list, float]:
        return _flanks(self.module.value, self.pitch_d.value / 2, self.lead.value,
                       math.radians(self.lead_angle.value), math.radians(self.pressure_angle.value),
                       self.axial_thickness.value, v)

    def profile_points(self, v: float = 0.0) -> tuple:
        """The axial tooth `((u, v), ...)` in mm, counterclockwise, centred on `v`: the lower flank from its foot
        (FOOT into the core) out to the tip, then the upper flank back to its foot; each flank the involute
        helicoid's axial section (`_flanks`)."""
        lower, upper, _ = self._flanks(v)
        return tuple(lower) + tuple(reversed(upper))

    def profile(self, v=0 * mm) -> Sketch:
        """The axial tooth as a `Sketch.path` for a `HelicalSweep`: each flank one `spline_through` its exact
        points with its exact end tangents (keys `flank_lo`, `flank_hi`; `base_lo`, `base_hi` the radial lines
        below the base circle when it is above the foot), and the `tip` and `foot` lines."""
        lower, upper, rb = self._flanks(require(v, "length", "WormSpec.profile v", caller_source()).value)
        lead = self.lead.value

        def q(p):
            return (p[0] * mm, p[1] * mm)

        radial = len(lower) > FLANK_POINTS  # the base circle above the foot: a radial line first
        path = Sketch.path(start=q(lower[0]))
        if radial:
            path = path.line_to(q(lower[1]), key="base_lo")
        lo, hi = (lower[1:], upper[1:]) if radial else (lower, upper)
        r0, r1 = lo[0][0], lo[-1][0]
        path = path.spline_through([q(p) for p in lo[1:]], start_tangent=(1.0, -_slope(r0, rb, lead)),
                                   end_tangent=(1.0, -_slope(r1, rb, lead)), key="flank_lo")
        path = path.line_to(q(hi[-1]), key="tip")
        path = path.spline_through([q(p) for p in reversed(hi[:-1])], start_tangent=(-1.0, -_slope(r1, rb, lead)),
                                   end_tangent=(-1.0, -_slope(r0, rb, lead)), key="flank_hi")
        if radial:
            path = path.line_to(q(upper[0]), key="base_hi")
        return path.close(key="foot")


@dataclass(frozen=True, init=False)
class WormPair:
    """A worm and its wheel (G2a spec §3.2): `module` the worm's axial module, `starts` its threads, the wheel's
    `wheel_teeth`, and the worm's pitch diameter `worm_d` or its `lead_angle`. Refusals are `bad-gear`, at the
    line, naming the fix.

        pair = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)
        pair.ratio, pair.lead_angle, pair.centre_distance, pair.self_locking   # 30, 6.12deg, 29.5mm, "possible"
        self.axis = pair.worm_frame()
        self.worm = mech.Worm(pair, 30*mm).on(self.axis, turn=self.crank)
        self.wheel = mech.WormWheel(pair, 8*mm).at(pair.pose_wheel(self.crank))

    `self_locking` is a band, never a guarantee: friction, lubrication and vibration decide whether a worm drive
    holds its load."""

    kind: ClassVar[str] = "worm"  # a Part param type (`Worm(pair, length)`), as GearSpec's "gear"

    module: Quantity
    starts: int
    wheel_teeth: int
    worm_d: Quantity
    pressure_angle: Quantity
    hand: str
    given_backlash: Quantity | None

    def __init__(self, module, starts=1, wheel_teeth=30, worm_d=None, *, lead_angle=None, pressure_angle=20 * deg,
                 hand="right", backlash=None, given_backlash=None):
        # `given_backlash` is the field's name, which `dataclasses.replace` passes (as GearSpec's)
        source = _user_source()
        if backlash is None:
            backlash = given_backlash
        require(module, "length", "WormPair module", source)
        if not (module.value > 0 and math.isfinite(module.value)):
            raise GearError(f"module must be more than 0mm, got {module}: give the worm's axial module, like 1.5*mm",
                            source=source)
        if not _whole(starts, 1, MAX_STARTS):
            raise GearError(f"starts is a whole number from 1 to {MAX_STARTS}, got {value_text(starts)}: 1 for a "
                            f"high ratio, 2 to 4 to run faster", source=source)
        if not _whole(wheel_teeth, MIN_TEETH, 10_000):
            raise GearError(f"wheel_teeth is a whole number, at least {MIN_TEETH}, got {value_text(wheel_teeth)}",
                            source=source)
        if worm_d is not None and lead_angle is not None:
            raise GearError("give worm_d or lead_angle, not both: the other follows (tanγ = starts·module/worm_d)",
                            source=source)
        if worm_d is None and lead_angle is None:
            raise GearError("give worm_d (the worm's pitch diameter, like 14*mm) or lead_angle (like 6*deg)",
                            source=source)
        if lead_angle is not None:
            require(lead_angle, "angle", "WormPair lead_angle", source)
            if not math.isfinite(lead_angle.value):
                raise GearError(f"lead_angle must be a finite angle, like 6*deg, got {lead_angle}", source=source)
            if not 0 < lead_angle.value <= MAX_LEAD:
                raise GearError(f"lead_angle must be more than 0deg and at most {MAX_LEAD:g}deg, got {lead_angle}",
                                source=source)
            worm_d = starts * module / math.tan(math.radians(lead_angle.value))
        require(worm_d, "length", "WormPair worm_d", source)
        if not math.isfinite(worm_d.value):
            raise GearError(f"worm_d must be a finite length, the worm's pitch diameter like 14*mm, got {worm_d}",
                            source=source)
        root = worm_d.value - 2.5 * module.value
        if not root > 0:
            raise GearError(f"the worm's root diameter would be {root:.3g}mm (worm_d {worm_d} less 2.5 x the module): "
                            f"give worm_d above {2.5 * module.value:g}mm", source=source)
        gamma = math.degrees(math.atan(starts * module.value / worm_d.value))
        if gamma > MAX_LEAD:
            raise GearError(f"a lead angle of {gamma:.3g}deg (worm_d {worm_d}, {starts} starts): at most "
                            f"{MAX_LEAD:g}deg: give worm_d >= {starts * module.value:g}mm, or fewer starts",
                            source=source)
        require(pressure_angle, "angle", "WormPair pressure_angle", source)
        low, high = PRESSURE_ANGLES
        if not low <= pressure_angle.value <= high:
            raise GearError(f"pressure_angle must be {low:g}deg to {high:g}deg, got {pressure_angle}: 20deg is the "
                            f"standard", source=source)
        if hand not in ("right", "left"):
            raise GearError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
        if backlash is not None:
            require(backlash, "length", "WormPair backlash", source)
            if not (backlash.value >= 0 and math.isfinite(backlash.value)):
                raise GearError(f"backlash must be 0mm or more, got {backlash}: leave it out for the project's "
                                f"[fits] gear_backlash", source=source)
        for name, value in (("module", module), ("starts", starts), ("wheel_teeth", wheel_teeth),
                            ("worm_d", worm_d), ("pressure_angle", pressure_angle), ("hand", hand),
                            ("given_backlash", backlash)):
            object.__setattr__(self, name, value)
        # pointed after the backlash in force: the given one, else the project's `[fits] gear_backlash` (read now)
        w = self.worm
        thin = w.axial_thickness.value
        lower, upper, _ = _flanks(module.value, worm_d.value / 2, w.lead.value, math.radians(w.lead_angle.value),
                                  math.radians(pressure_angle.value), thin, 0.0)
        if upper[-1][1] - lower[-1][1] <= 0:
            raise GearError(f"{self.label}: the worm's thread is pointed at its tip (its axial pressure angle "
                            f"{w.axial_pressure_angle.value:.3g}deg): a smaller pressure angle or lead angle, or less "
                            f"backlash", source=source)
        self.wheel  # noqa: B018 (the wheel's own refusals, at this line)

    @property
    def label(self) -> str:
        """`"worm m1.5mm 1:30"`."""
        return f"worm m{self.module} {self.starts}:{self.wheel_teeth}"

    @property
    def lead_angle(self) -> Quantity:
        """γ = atan(z1·m_x/d1)."""
        return math.degrees(math.atan(self.starts * self.module.value / self.worm_d.value)) * deg

    @property
    def axial_pitch(self) -> Quantity:
        return math.pi * self.module

    @property
    def lead(self) -> Quantity:
        return self.starts * self.axial_pitch

    @property
    def ratio(self) -> float:
        """Worm turns per wheel turn: z2/z1."""
        return self.wheel_teeth / self.starts

    @property
    def centre_distance(self) -> Quantity:
        """(d1 + d2)/2, d2 = z2·m_x."""
        return (self.worm_d + self.wheel_teeth * self.module) / 2

    @property
    def self_locking(self) -> str:
        """`"likely"` below 4deg (KHK), `"possible"` from 4 to 11deg, `"no"` above (Boston Gear): never guaranteed,
        friction and vibration decide it."""
        g = self.lead_angle.value
        return "likely" if g < LOCKING[0] else "possible" if g <= LOCKING[1] else "no"

    @property
    def worm(self) -> WormSpec:
        return WormSpec(self.module, self.starts, self.worm_d, self.lead_angle, self.pressure_angle, self.hand,
                        self.given_backlash)

    @property
    def wheel(self) -> GearSpec:
        """The wheel: z2 teeth, unshifted, helix angle the lead angle, the worm's hand, normal module m_x·cosγ (so
        its transverse module is m_x)."""
        g = self.lead_angle
        return GearSpec(self.wheel_teeth, self.module * math.cos(math.radians(g.value)), self.pressure_angle, 0.0,
                        self.given_backlash, helix_angle=g, hand=self.hand)

    @property
    def worm_tip_d(self) -> Quantity:
        """The worm's tip diameter, d1 + 2·m_x: its thread's outside."""
        return self.worm.tip_d

    @property
    def wheel_tip_d(self) -> Quantity:
        """The wheel's tip diameter: its teeth's outside (the rim a motor's flange must clear)."""
        return self.wheel.tip_d

    def envelope(self, worm_length, wheel_width) -> dict:
        """The worm's and the wheel's bounding extents in the worm frame (`worm_frame()`: u toward the wheel, v
        along the wheel's axis, n along the worm's, the origin on the worm's axis at the wheel's mid-plane), a worm
        `worm_length` long centred on its origin and a wheel `wheel_width` wide: `{"worm": {"u": (lo, hi), "v":
        ..., "n": ...}, "wheel": {...}}` in mm Quantities. The wheel's tip radius along n is how far its rim reaches
        along the worm's axis: a motor's flange on the worm's axis clears it past n = ±wheel_tip_d/2 (G2a final
        fixes P5)."""
        source = caller_source()
        length = require(worm_length, "length", "WormPair.envelope worm_length", source).value
        width = require(wheel_width, "length", "WormPair.envelope wheel_width", source).value
        r1, r2, a = self.worm_tip_d.value / 2, self.wheel_tip_d.value / 2, self.centre_distance.value

        def span(lo, hi):
            return (lo * mm, hi * mm)

        return {"worm": {"u": span(-r1, r1), "v": span(-r1, r1), "n": span(-length / 2, length / 2)},
                "wheel": {"u": span(a - r2, a + r2), "v": span(-width / 2, width / 2), "n": span(-r2, r2)}}

    @property
    def flank_gap(self) -> Quantity:
        """(b_worm + b_wheel)/2 · cos α_t · cos β_b, as a helical pair's: the mid-plane is a rack (the worm's axial
        section) against the wheel's transverse section."""
        w = self.wheel
        alpha = math.radians(w.transverse_pressure_angle.value)
        lean = math.radians(w.base_helix_angle.value)
        return (self.worm.backlash + w.backlash) / 2 * math.cos(alpha) * math.cos(lean)

    def pose_wheel(self, worm_angle=0 * deg, at=0 * deg, n=0 * mm) -> Pose:
        """The wheel's Pose for the worm turned `worm_angle` (its axis crossed at 90deg, in direction `at` from
        the wheel's centre): turned at + 180deg/z2 − h·(z1/z2)·worm_angle, h +1 for a right hand."""
        source = caller_source()
        phi = require(worm_angle, "angle", "WormPair.pose_wheel worm_angle", source).value
        theta = require(at, "angle", "WormPair.pose_wheel at", source).value
        lift = require(n, "length", "WormPair.pose_wheel n", source)
        h = 1.0 if self.hand == "right" else -1.0
        turn = theta + 180.0 / self.wheel_teeth - h * self.starts / self.wheel_teeth * phi
        return Pose(0 * mm, 0 * mm, lift, (turn % 360) * deg)

    def worm_frame(self, at=0 * deg, n=0 * mm) -> Datum:
        """The worm's frame, a `Datum.frame` to assign in the assembly's build (`self.worm_axis =
        pair.worm_frame()`) and place the worm on (`mech.Worm(pair, length).on(self.worm_axis, turn=...)`): its
        origin `centre_distance` from the wheel's axis in direction `at`, at height n (the wheel's mid-plane); its
        n along the worm's axis (direction at + 90deg); its u toward the wheel; its v +z, along the wheel's axis
        (at 0deg: origin (centre_distance, 0, 0), u -x, v +z, n +y)."""
        source = caller_source()
        theta = math.radians(require(at, "angle", "WormPair.worm_frame at", source).value)
        lift = require(n, "length", "WormPair.worm_frame n", source)
        a = self.centre_distance.value
        return Datum.frame(at=(a * math.cos(theta) * mm, a * math.sin(theta) * mm, lift),
                           normal=(-math.sin(theta), math.cos(theta), 0.0))

    @declares(many=True)  # a refusal fails these checks only, as every check function's does
    def checks(self, name: str | None = None, *, parts=None, process=None):
        """The wheel's own checks, then on an FDM wheel the module (at least 1mm) and on an FDM worm the lead angle
        (a note under 3deg): passing checks with a warning note, as G1's. The pair's module check stands for the
        wheel's own (one check): it reads the smaller of the worm's axial module and the wheel's normal module,
        m_x·cosγ, the one its teeth are cut at. FDM is the process each is made by: `parts=` (the worm's and the
        wheel's parts) or `process=` (a kind for both, or one each); one of them is required (`spec.printed`)."""
        label = name or self.label
        wheel = self.wheel
        worm_fdm, wheel_fdm = printed("WormPair.checks", ("worm", "wheel"), None, parts, process)
        own = f"{wheel.label}: module at least 1mm"  # GearSpec.checks' name for it, replaced by the pair's below
        yield from (c for c in wheel._checks(None, wheel_fdm) if getattr(c, "label", None) != own)
        if wheel_fdm:
            yield from self._module_check(label, wheel)
        if worm_fdm:
            yield from self._lead_check(label)

    def _module_check(self, label: str, wheel: GearSpec):
        """The pair's module check on an FDM wheel (`checks()`)."""
        note = None
        if wheel.module.value < self.module.value and wheel.module.value < FDM_MODULE:
            note = (f"warning: module {round(wheel.module.value, 3):g}mm (the wheel's normal module, m_x·cosγ) is "
                    f"under 1mm, the FDM floor for a well-calibrated printer (Sovol); 1.5 to 2mm suits a 0.4mm "
                    f"nozzle")
        elif self.module.value < FDM_MODULE:
            note = (f"warning: module {self.module} is under 1mm, the FDM floor for a well-calibrated printer "
                    f"(Sovol); 1.5 to 2mm suits a 0.4mm nozzle")
        smaller = min(self.module.value, wheel.module.value) * mm
        yield check_of(f"{label}: module at least 1mm", True, measured=smaller, expected=">= 1mm", note=note)

    def _lead_check(self, label: str):
        """The lead angle's note on an FDM worm (`checks()`)."""
        g = self.lead_angle.value
        note = None
        if g < FDM_LEAD:
            note = (f"warning: a lead angle of {g:.2f}deg (under {FDM_LEAD:g}deg): the worm's thread overhangs a lot "
                    f"when printed with its axis vertical; print it lying down, or use more starts")
        yield check_of(f"{label}: lead angle on FDM", True, measured=round(g, 3) * deg,
                       expected=f">= {FDM_LEAD:g}deg (typical)", note=note)

    def to_plain(self) -> dict:
        """The pair as the tree shows it: its inputs, the lead angle, and the backlash in force and where it came
        from (as GearSpec's)."""
        return {"module": self.module.to_plain(), "starts": self.starts, "wheel_teeth": self.wheel_teeth,
                "worm_d": self.worm_d.to_plain(), "lead_angle": self.lead_angle.to_plain(),
                "pressure_angle": self.pressure_angle.to_plain(), "hand": self.hand,
                "backlash": self.worm.backlash.to_plain(),
                "backlash_from": "given" if self.given_backlash is not None else "project"}
