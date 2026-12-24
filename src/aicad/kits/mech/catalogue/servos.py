"""Hobby servos and their horns (G2b spec §1): `Servo` (SG90, MG90S; standard-size DS3218, DS3225, DS3235) and `ServoHorn`, its horn as a part of its own
(a `mech.Swing` turns it about the servo's `shaft`). The horn's sizes are assumed: no sourced drawing. Pure Python."""
import dataclasses
import math

from aicad.cards._core import Source, sourced
from aicad import catalog
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.power import Power, basis_of
from aicad.core.units import A, V, deg, mm
from aicad.core.xyz import xyz
from aicad.hole import clearance
from aicad.parts.data import _plain
from aicad.kits.mech.catalogue.drive_data import SG90, HornSpec, ServoSpec, horn, servo as servo_lookup
from aicad.materials import known

LEAD_UP = sourced(4 * mm, Source("a micro servo's lead exit", "the case's far end from the shaft, 4mm over its base",
                                 "typical", note="assumed: no drawing places it (W1 spec §2: typical)"))


class Servo(Part):
    """A hobby servo (`Servo("SG90")`, `Servo("MG90S")`; standard-size `Servo("DS3218")`, `"DS3225"`, `"DS3235"`,
    their tabs four M3 holes, the standard case's, typical): origin on the output shaft's axis at the body's base, +z up
    to the shaft; the body along x (the shaft `shaft_from_end` from its −x end), the tabs across x at `tab_under`, the
    spline's boss up to `shaft_h`. Ports `tabs` (the tab holes, M2 (a standard servo's four, M3), at the drawn Ø2.0 as an M2 bolt's own "close"
    hole, so `screw_fits` and `reach` take them), `shaft` (the spline's top on the axis, n +z:
    `joint(self.servo.shaft, self.horn.hub)`), `base` (n −z), `lead` (W1: where its cable leaves, the case's far end
    from the shaft `LEAD_UP` over its base, n +x, typical: a `Cable`'s end; W3: a spec with a supply window and a running
    current gives it `Power.into(window, amps=run, peak=stall)`, its basis its `power_source`'s kind: the SG90 row's
    own figures, assumed; the stall reported beside the supply verdict, not counted). The tab's
    height spreads 15.9 to 17mm
    across makers (`spec.tab_under.tolerance`): slot or clear the holes. Its material is an effective density, so the
    body weighs the datasheet's mass: `servo` (the SG90's 9g) or `servo_mg90s` (its 13.4g), by `spec.name`; another
    spec reads `servo` (give your own `material` for its mass)."""

    traits = frozenset({"lead"})  # `aicad.traits`: its lead is its own cable exit

    process = "none"
    spec: ServoSpec = SG90

    @property
    def material(self) -> str:
        own = f"servo_{self.spec.name.lower()}"
        return own if known(own) else "servo"

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = servo_lookup(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        L, W, end = _plain(s.body_l), _plain(s.body_w), _plain(s.shaft_from_end)
        xc = L / 2 - end  # the body's middle along x, from the shaft
        self.body = Box(L, W, _plain(s.case_h)).at(xc, 0 * mm, 0 * mm)
        self.tab_bar = Box(_plain(s.tabs_l), W, _plain(s.tab_t)).at(xc, 0 * mm, _plain(s.tab_under))
        self.boss = Cylinder(_plain(s.spline_d) / 2, _plain(s.shaft_h) - _plain(s.case_h)).at(
            0 * mm, 0 * mm, _plain(s.case_h))
        self.tab_plane = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.tab_under) + _plain(s.tab_t)), normal="+z")
        half = _plain(s.hole_pitch) / 2
        # the drawing's hole as this bolt's own close hole, not ISO 273's (an M2 in a micro servo's Ø2.0 tab hole is a
        # self-tapping fit, as its own screws are; a standard servo's Ø3.2 takes an M3)
        bolt = getattr(catalog, s.screw)
        drawn = dataclasses.replace(bolt, clearances={"close": _plain(s.hole_d)})
        across = (0 * mm,) if s.hole_across is None else (_plain(s.hole_across) / 2, -_plain(s.hole_across) / 2)
        self.tab_holes = Holes(clearance(drawn, "close"), at=[xyz(x=xc + sx * half, y=y) for sx in (-1, 1)
                                                               for y in across]).through(self.tab_plane)
        self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.shaft_h)), normal="+z")
        # W1: where its lead leaves, the case's far end from the shaft, LEAD_UP over its base, n out (typical)
        self.lead_frame = Datum.frame(at=(L - end, 0 * mm, _plain(LEAD_UP)), normal="+x")
        self.port("tabs", self.tab_holes, hardware=bolt)
        self.port("shaft", self.shaft_frame, hardware=s)
        self.port("base", self.body.bottom)
        power = None
        if s.volts and s.run_amps is not None:  # its lead takes the supply, at its running current
            # generic, from the spec's own figures and source; its stall the
            # lead's peak, which the supply rule reports beside its verdict (what a use stalls is the model's to say)
            stall = None if s.stall_amps is None or s.stall_amps < s.run_amps else s.stall_amps * A
            said = "" if stall is None else f"; its stall {s.stall_amps:g}A its peak, reported and not counted"
            power = Power.into((s.volts[0] * V, s.volts[1] * V), amps=s.run_amps * A, peak=stall,
                               basis=basis_of(s.power_source),
                               source=f"{s.power_source or s.name}: its running current {s.run_amps:g}A{said}")
        # W5: its lead's red + and brown - (typical), where it takes the supply; its orange signal is not a pin of
        # this power port
        from aicad.kits.wiring.device_pins import servo_pins

        self.port("lead", self.lead_frame, power=power, pins=None if power is None else servo_pins(s.name))


class ServoHorn(Part):
    """A servo's horn (`ServoHorn("SG90", "single" | "double" | "cross")`): origin at the bottom of its hub, which
    rests on the servo's case; the hub is bored for the spline (the named servo's `spline_d`, as deep as the spline
    stands over its case) and each arm is `arm` long from the axis along its angle, its top flush with the hub's.
    Ports `hub` (n −z, on the axis at the spline's tip, as the servo's `shaft`: `joint(self.servo.shaft,
    self.horn.hub)` seats the hub on the case, over the spline) and `tip` (the first arm's end, n along the arm: where
    a pen's collar rides). The servo is named so the horn knows its spline (`ServoHorn("MG90S")`, or `fits=` a
    `ServoSpec`); an unknown name is `bad-part`. Assumed sizes (`aicad.kits.mech.catalogue.drive_data.HORN_ASSUMED`): measure
    your horn and give `spec=`."""

    process = "none"
    material = "nylon"
    spec: HornSpec = horn("single")
    fits: ServoSpec = SG90

    def __init__(self, servo=None, style=None, **params):
        if servo is not None:
            params["fits"] = servo if isinstance(servo, ServoSpec) else servo_lookup(servo)
        if style is not None:
            params["spec"] = horn(style)
        super().__init__(**params)

    def build(self):
        s, f = self.spec, self.fits
        hub_h, t, arm, w = _plain(s.hub_h), _plain(s.thickness), _plain(s.arm), _plain(s.width)
        seat = _plain(f.shaft_h) - _plain(f.case_h)  # how far the spline stands over the case
        self.boss = Cylinder(_plain(s.hub_d) / 2, hub_h)
        for k, a in enumerate(s.arms):
            c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
            setattr(self, f"arm_{k}", Box(arm, w, t).at(arm / 2 * c, arm / 2 * sn, hub_h - t, turn=a * deg))
        self.bore = Holes(_plain(f.spline_d), seat).through(self.boss.bottom)
        self.hub_frame = Datum.frame(at=(0 * mm, 0 * mm, seat), normal="-z")
        self.tip_frame = Datum.frame(at=(arm, 0 * mm, hub_h - t / 2), normal="+x")
        self.port("hub", self.hub_frame)
        self.port("tip", self.tip_frame)
