"""W4: the router's mains box, on the outer face of the LRS-350's panel at the base's right edge: a 6061 case pocketed
from its outer side and closed by a cover, holding the fused, switched IEC inlet (in its floor, the cord plugged in
from below, outside the base), the emergency stop and the start button (in its front wall, facing the operator), the
contactor on a TH35 rail on its back, and the earth stud the protective conductors land on. Every part is placed in
the router's world axes (the box is the router's child at its origin). The parts' own values are their catalogue rows'
(`aicad catalog inlet`, `pushbutton`, `contactor`); the layout here is this example's.

The circuit (IEC 60204-1 stop category 0, no restart on its own): the inlet's line to the contactor's first pole's
line side, from there to the stop's NC contact's line side and on to the second pole's; the stop's output to the
start button and to the contactor's third pole (the hold-in), the start button's output and the hold-in's to the
coil. While the coil is fed, its first pole feeds the LRS-350-48 and the LRS-50-24 (the controller's 24V), its second
the spindle's governor: an e-stop takes the power from all three (`estop_ok`), so the controller boots after a reset
in its homing alarm ($22=1): the axes are homed again before any move. The neutral
(through the inlet's second pole and the contactor's second) and the coil's return (A2) are not modelled: one line
per circuit."""
from aicad import *
from aicad import hole
from aicad.catalog import PanelPart
from aicad.parts import Cable, Clip, Contactor, DinRail, EarthStud, IecInlet, MainsButton, button, inlet

from lib.stage import tap

# the case, in world mm: on the panel's outer face (x 290), overhanging the base's edge
X0, X1 = 290 * mm, 370 * mm        # its back (on the panel) and its open side (the cover's)
Y0, Y1 = -140 * mm, 20 * mm        # its front (the operator's side) and rear
Z0, Z1 = 30 * mm, 240 * mm         # its floor's underside and its top
BACK, FRONT, REAR, FLOOR, TOP_T = 8 * mm, 6 * mm, 4 * mm, 6 * mm, 4 * mm   # its walls
POCKET_R = 25 * mm                 # the pocket's corners: a third of its 72mm depth (Hubs), no cnc-inside-corner
COVER_T = 3 * mm
MAINS_V = 230 * V
# the parts' places
STOP_AT = (314 * mm, 185 * mm)     # x, z of the stop's axis in the front wall
START_AT = (314 * mm, 125 * mm)    # x, z of the start button's
INLET_AT = (350 * mm, -75.75 * mm)  # x, y of the inlet's cut-out in the floor, clear of the pocket's corner
K_AT = (-10 * mm, 162 * mm)        # y, z of the contactor's middle on its rail
STUD_AT = (-110 * mm, 95 * mm)     # y, z of the earth stud in the back
K_X = X0 + BACK + 7.5 * mm + 30.4 * mm  # the contactor's terminals' x: its rail's top, half its 60.8mm depth
RAIL_L, RAIL_PITCH = 50 * mm, 30 * mm
# the case's four M5 into the panel's taps (y, z), counterbored inside its back
CASE_SCREWS = ((-125 * mm, 60 * mm), (-125 * mm, 215 * mm), (-20 * mm, 60 * mm), (-20 * mm, 215 * mm))
COVER_SCREWS = [xyz(y=y, z=z) for y in (Y0 + 8 * mm, Y1 - 8 * mm) for z in (Z0 + 8 * mm, Z1 - 8 * mm)]  # the corners


GLAND = PanelPart(name="GLAND_M16", thread="M16x1.5", hole_d=16.2 * mm, panel_min=1 * mm, panel_max=10 * mm,
                  source="assumed: an M16 x 1.5 nylon cable gland (cable 4.5 to 10mm), its 16.2mm hole; no maker's "
                         "sheet read (W4)", what="an M16 cable gland: a cord's way out of the box, its strain relief")
# the three cords' glands in its rear wall (x, z), out toward the base's back: the governor's, the LRS-50's, the LRS-350's
GLANDS_AT = {"gov": (314 * mm, 80 * mm), "psu24": (336 * mm, 80 * mm), "psu": (358 * mm, 80 * mm)}
CLIP_Z = 45 * mm  # the cords' clips on the case's rear face, under the glands: down from there to under the base


def _rounded(w, h, r):
    """A w x h rectangle centred on its origin, its corners rounded to r (as examples/htmcnc's)."""
    a, b = w / 2, h / 2
    return (Sketch.path(start=(0 * mm, -b)).line_to((a, -b)).fillet(r).line_to((a, b)).fillet(r)
            .line_to((-a, b)).fillet(r).line_to((-a, -b)).fillet(r).close())


class MainsCase(Part):
    """The mains box's case: an 80 x 160 x 210 6061 block pocketed 72mm from its open (+x) side, walls 4 to 8mm. Its
    back's four M5 counterbored into the panel; the stop's and the start button's 22.3mm holes in its front wall; the
    inlet's cut-out and its two M3 taps in its floor, with the cords' glands; the rail's two M5 and the earth stud's M5
    tapped into its back; the cover's four M3 tapped into its rim."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        dx, dy, dz = X1 - X0, Y1 - Y0, Z1 - Z0
        self.body = Box(dx, dy, dz).at((X0 + X1) / 2, (Y0 + Y1) / 2, Z0)
        py, pz = dy - FRONT - REAR, dz - FLOOR - TOP_T
        self.pocket = Extrude(_rounded(py, pz, POCKET_R).at(X1, Y0 + FRONT + py / 2, Z0 + FLOOR + pz / 2, axis="+x"),
                              dx - BACK, cut=True)
        self.inner_back = Datum.frame(at=(X0 + BACK, 0 * mm, 0 * mm), normal="+x")
        self.outer_back = Datum.frame(at=(X0, 0 * mm, 0 * mm), normal="-x")
        self.front_face = Datum.frame(at=(0 * mm, Y0, 0 * mm), normal="-y")
        self.floor_face = Datum.frame(at=(0 * mm, 0 * mm, Z0), normal="-z")
        self.rim = Datum.frame(at=(X1, 0 * mm, 0 * mm), normal="+x")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(y=y, z=z) for y, z in CASE_SCREWS]).through(self.inner_back)
        self.stop_hole = Holes(hole.panel(button("XB5AS8444").panel_part),
                               at=[xyz(x=STOP_AT[0], z=STOP_AT[1])]).through(self.front_face)
        self.start_hole = Holes(hole.panel(button("XB5AA31").panel_part),
                                at=[xyz(x=START_AT[0], z=START_AT[1])]).through(self.front_face)
        s = inlet("SCHURTER_KD")
        cw, ch = s.cutout
        self.inlet_cut = Extrude(_rounded(ch * mm, cw * mm, 2 * mm).at(INLET_AT[0], INLET_AT[1], Z0, axis="-z"),
                                 FLOOR, cut=True)
        self.inlet_taps = Holes(*tap(M3, FLOOR), at=[xyz(x=INLET_AT[0], y=INLET_AT[1] + u * s.screws / 2 * mm)
                                                     for u in (-1, 1)]).through(self.floor_face)
        self.rear_face = Datum.frame(at=(0 * mm, Y1, 0 * mm), normal="+y")
        self.glands = Holes(hole.panel(GLAND), at=[xyz(x=x, z=z) for x, z in GLANDS_AT.values()]).through(self.rear_face)
        for name, (x, z) in GLANDS_AT.items():  # each gland's axis, the way its cord runs out: a cord's via
            setattr(self, f"{name}_gland_frame", Datum.frame(at=(x, Y1 - REAR / 2, z), normal="+y"))
            self.port(f"{name}_gland", getattr(self, f"{name}_gland_frame"))
        self.rail_taps = Holes(*tap(M5, BACK), at=[xyz(y=K_AT[0] + u * RAIL_PITCH / 2, z=K_AT[1]) for u in (-1, 1)]
                               ).through(self.inner_back)
        self.stud_tap = Holes(*tap(M5, BACK), at=[xyz(y=STUD_AT[0], z=STUD_AT[1])]).through(self.inner_back)
        self.cover_taps = Holes(*tap(M3, 8 * mm), at=COVER_SCREWS).through(self.rim)


class MainsCover(Part):
    """The mains box's cover: a 3mm 6061 plate over its open side, four M3 into the case's rim. A tool takes it off
    (IEC 60204-1 6.2.2: live parts behind a cover opened only with a tool)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(COVER_T, Y1 - Y0, Z1 - Z0).at(X1 + COVER_T / 2, (Y0 + Y1) / 2, Z0)
        self.outer = Datum.frame(at=(X1 + COVER_T, 0 * mm, 0 * mm), normal="+x")
        self.screws = Holes(hole.clearance(M3), at=COVER_SCREWS).through(self.outer)


class MainsBox(Assembly):
    """The router's mains box (see the module): its case and cover, the inlet (`fuse`, at `mains`), the stop, the
    start button, the contactor on its rail, the earth stud, and the wires between them inside it."""

    mains = MAINS_V  # a variant's line: class Mains115(MainsBox): mains = 115 * V
    fuse = "LF218_T10A"

    def build(self):
        self.case = MainsCase()
        self.cover = MainsCover()
        self.inlet = IecInlet("SCHURTER_KD", fuse=self.fuse, mains=self.mains).at(
            INLET_AT[0], INLET_AT[1], Z0, turn=90 * deg, axis="-z")
        self.stop = MainsButton("XB5AS8444", mains=self.mains).at(STOP_AT[0], Y0, STOP_AT[1], axis="-y")
        self.start = MainsButton("XB5AA31", mains=self.mains).at(START_AT[0], Y0, START_AT[1], axis="-y")
        self.rail = DinRail(length=RAIL_L, pitch=RAIL_PITCH).at(X0 + BACK, K_AT[0], K_AT[1], axis="+x")
        self.k = Contactor("FINDER_22_34_230").at(X0 + BACK + 7.5 * mm, K_AT[0], K_AT[1], axis="+x")
        self.stud = EarthStud().at(X0 + BACK, STUD_AT[0], STUD_AT[1], axis="+x")
        core, tab, lug = "H07V_K_1", "FASTON_48_F", "RING_M5"
        self.w_in = Cable(core, ends=(self.inlet.line, self.k.l1), terminals=(tab, None))
        self.w_stop = Cable(core, ends=(self.k.l1, self.stop.line))
        self.w_l2 = Cable(core, ends=(self.stop.line, self.k.l2))
        self.w_start = Cable(core, ends=(self.stop.load, self.start.line))
        self.w_hold = Cable(core, ends=(self.stop.load, self.k.l3))
        self.w_coil = Cable(core, ends=(self.start.load, self.k.a1))
        self.w_coil2 = Cable(core, ends=(self.k.t3, self.k.a1))
        self.e_in = Cable("H07V_K_25_GNYE", ends=(self.inlet.pe, self.stud.pe), terminals=(tab, lug))
        # the cords' clips on the case's rear face, each under its gland: down from there to under the base
        for name, (x, _) in GLANDS_AT.items():
            setattr(self, f"{name}_clip", Clip("HT_MB4A", on=self.case, face="+y", at=xyz(x=x, z=CLIP_Z), along="z",
                                               fix="screw"))
            self.port(f"{name}_clip", getattr(self, f"{name}_clip"))
        # what the router's cords and checks reach: the contactor's poles, the stud, the glands, the stop
        for name in ("k", "stud", "case", "stop", "start", "rail", "inlet"):
            self.port(name, getattr(self, name))


__all__ = ["CASE_SCREWS", "MainsBox", "MainsCase", "MainsCover"]
