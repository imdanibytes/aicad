"""Hobby servos and their horns (G2b spec §1): `Servo` (SG90, MG90S) and `ServoHorn`, its horn as a part of its own
(a `mech.Swing` turns it about the servo's `shaft`). The horn's sizes are assumed: no sourced drawing. Pure Python."""
from aicad.catalog import M2
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import deg, mm
from aicad.core.xyz import xyz
from aicad.hole import clearance
from aicad.parts.data import _plain
from aicad.parts.drive_data import SG90, HornSpec, ServoSpec, horn, servo

import math


class Servo(Part):
    """A micro servo (`Servo("SG90")`, `Servo("MG90S")`): origin on the output shaft's axis at the body's base, +z up
    to the shaft; the body along x (the shaft `shaft_from_end` from its −x end), the tabs across x at `tab_under`, the
    spline's boss up to `shaft_h`. Ports `tabs` (the two tab holes, M2: the drawn Ø2.0 taken as M2's close
    clearance, 2.2mm, so `screw_fits` and `reach` take them), `shaft` (the spline's top on the axis, n +z:
    `joint(self.servo.shaft, self.horn.hub)`), `base` (n −z). The tab's height spreads 15.9 to 17mm across makers
    (`spec.tab_under.tolerance`): slot or clear the holes. Its material is `servo`, an effective density: the body
    weighs the SG90's 9g."""

    process = "none"
    material = "servo"
    spec: ServoSpec = SG90

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = servo(name)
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
        self.tab_holes = Holes(clearance(M2, "close"), at=[xyz(x=xc - half, y=0 * mm), xyz(x=xc + half, y=0 * mm)]
                               ).through(self.tab_plane)
        self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.shaft_h)), normal="+z")
        self.port("tabs", self.tab_holes, hardware=M2)
        self.port("shaft", self.shaft_frame, hardware=s)
        self.port("base", self.body.bottom)


class ServoHorn(Part):
    """A servo's horn (`ServoHorn("SG90", "single" | "double" | "cross")`): origin on its axis where it sits on the
    shaft, a hub up from it, each arm `arm` long from the axis along its angle at the hub's top. Ports `hub` (n −z:
    `joint(self.servo.shaft, self.horn.hub)`) and `tip` (the first arm's end, n along the arm: where a pen's collar
    rides). Assumed sizes (`aicad.parts.drive_data.HORN_ASSUMED`): measure your horn and give `spec=`."""

    process = "none"
    material = "nylon"
    spec: HornSpec = horn("single")

    def __init__(self, servo=None, style=None, **params):
        if style is not None:
            params["spec"] = horn(style)
        super().__init__(**params)

    def build(self):
        s = self.spec
        hub_h, t, arm, w = _plain(s.hub_h), _plain(s.thickness), _plain(s.arm), _plain(s.width)
        self.boss = Cylinder(_plain(s.hub_d) / 2, hub_h)
        for k, a in enumerate(s.arms):
            c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
            setattr(self, f"arm_{k}", Box(arm, w, t).at(arm / 2 * c, arm / 2 * sn, hub_h - t, turn=a * deg))
        self.tip_frame = Datum.frame(at=(arm, 0 * mm, hub_h - t / 2), normal="+x")
        self.port("hub", self.boss.bottom)
        self.port("tip", self.tip_frame)
