"""W4: the router's mains box, on the outer face of the LRS-350's panel at the base's right edge: a 6061 case pocketed
from its outer side and closed by a cover, holding the fused, switched IEC inlet (in its rear wall, the cord plugged
in from the machine's back), the emergency stop and the start button (in its front wall, facing the operator), the
contactor on a TH35 rail on its back, the earth stud the protective conductors land on, and the three cords' glands in
its floor, out past the base's edge. Every part is placed in
the router's world axes (the box is the router's child at its origin). The parts' own values are their catalogue rows'
(`aicad catalog inlet`, `pushbutton`, `contactor`); the layout here is this example's.

The circuit (IEC 60204-1 stop category 0, no restart on its own): the inlet's line to the contactor's first pole's
line side, from there to the stop's NC contact's line side and on to the second pole's; the stop's output to the
start button and to the contactor's third pole (the hold-in), the start button's output and the hold-in's to the
coil. While the coil is fed, its first pole feeds the LRS-350-48 and the LRS-50-24 (the controller's 24V), its second
the spindle's governor: an e-stop takes the power from all three (`estop_ok`), so the controller boots after a reset
in its homing alarm ($22=1): the axes are homed again before any move. The neutral (fab gaps 2026-11-07): the
inlet's N to a five-way lever splice on the case's back, the coil's return (A2) to it too, and each cord's blue core
from it to its supply's N (`neutral=`). The neutral is not switched (a single-pole contactor feed, as the stop's).

The enclosure redesign (2026-11-16): `controls_at` and `inlet_at` ("box", the open router's box above, unchanged; or
"remote", each on its own), set as external state (`box.controls_at = "remote"`). Remote controls: the stop and the
start leave the front wall for a control station (`lib/remote.py`'s `ControlStation`), and the wall's two 22.3mm holes
become one M16 gland (`ctl_gland`) the control cores come in through, landing where the buttons' wires did: the feed
to the stop's 11 from the box's line, the stop's 12 back to the hold-in pole (5/L3), the start's 14 back to the coil
(A1). Remote inlet: the inlet leaves the rear wall for an inlet plate (`InletPlate`) and its cut-out becomes an M16
gland (`cord_gland`); the plate's cord lands its L on a second WAGO 221-415 (`lbar`, role L) that feeds pole 1, pole 2
and the stop's feed (inside the box the stop's 11 passed pole 2 its line; on a station it cannot), its blue on the
neutral splice and its green-yellow on the stud. The cores and the cord are the owner's (`lib/remote.py`'s
`control_cores` and `inlet_cord`): the assembly that holds both the box and the station or the plate."""
from aicad import *
from aicad import hole
from aicad.parts import (GLAND_M16, ButtonHead, Cable, CableGland, Contactor, DinRail, EarthStud, GlandNut, IecInlet,
                         MainsButton, Splice, button, inlet)

from aicad.errors import caller_source
from aicad.parts.data import PartError

from lib.remote import MultiGland
from lib.stage import tap

# the case, in world mm: on the panel's outer face (x 290), overhanging the base's edge
X0, X1 = 290 * mm, 370 * mm        # its back (on the panel) and its open side (the cover's)
Y0, Y1 = -140 * mm, 20 * mm        # its front (the operator's side) and rear
Z0, Z1 = 30 * mm, 260 * mm         # its floor's underside and its top
BACK, FRONT, REAR, FLOOR, TOP_T = 8 * mm, 6 * mm, 6 * mm, 6 * mm, 4 * mm   # its walls
POCKET_R = 25 * mm                 # the pocket's corners: a third of its 72mm depth (Hubs), no cnc-inside-corner
COVER_T = 3 * mm
MAINS_V = 230 * V
# the parts' places
STOP_AT = (314 * mm, 205 * mm)     # x, z of the stop's axis in the front wall
START_AT = (314 * mm, 125 * mm)    # x, z of the start button's
INLET_AT = (312 * mm, 102 * mm)     # x, z of the inlet's cut-out in the rear wall, under the contactor and over
#                                    the pocket's R25 corner
K_AT = (-10 * mm, 177 * mm)        # y, z of the contactor's middle on its rail
STUD_AT = (-110 * mm, 95 * mm)     # y, z of the earth stud in the back
NBAR_AT = (-50 * mm, 130 * mm)     # y, z of the neutral splice on the back (fab gaps 2026-11-07)
NBAR_REMOTE_AT = (-95 * mm, 135 * mm)  # the neutral splice, the inlet remote: clear of the line splice's wires
K_X = X0 + BACK + 7.5 * mm + 30.4 * mm  # the contactor's terminals' x: its rail's top, half its 60.8mm depth
RAIL_L, RAIL_PITCH = 46 * mm, 30 * mm
# the case's four M5 into the panel's taps (y, z), counterbored inside its back
CASE_SCREWS = ((-125 * mm, 60 * mm), (-125 * mm, 240 * mm), (-20 * mm, 60 * mm), (-20 * mm, 240 * mm))
COVER_SCREWS = [xyz(y=y, z=z) for y in (Y0 + 8 * mm, Y1 - 8 * mm) for z in (Z0 + 8 * mm, Z1 - 8 * mm)]  # the corners
# the three cords' glands in its floor (y each, at GLAND_X), each cord straight down from it past the base's edge
# (GLAND_X less a cord's R29.7 bend clear of x 290) and turning under the base onto its clip there: the governor's,
# the LRS-50's, the LRS-350's, 30mm apart (an HT_MB4A's 28mm each under the base), each gland's nut clear of the
# pocket's R25 corners
GLAND_X = 350 * mm
GLANDS_AT = {"gov": -36 * mm, "psu24": -66 * mm, "psu": -96 * mm}
# the enclosure redesign: the remote configurations' glands (x, z): the control cores' in the front wall, between where
# the stop and the start were, and the inlet cord's in the rear wall, where the inlet's cut-out was; each locknut
# inside clear of the earth stud (y -110, z 95, 20mm out of the back) and of the pocket's R25 corners
CTL_GLAND_AT = (330 * mm, 165 * mm)
CORD_GLAND_AT = (330 * mm, 102 * mm)
LBAR_AT = (-60 * mm, 100 * mm)     # y, z of the line splice's openings (a remote inlet), facing +y: the cord from the
#                                    rear gland comes straight in under the contactor, its wires rise in front of it
PLACES = ("box", "remote")         # controls_at, inlet_at: in the box's wall, or on a station or plate of their own


def _rounded(w, h, r):
    """A w x h rectangle centred on its origin, its corners rounded to r (as examples/htmcnc's)."""
    a, b = w / 2, h / 2
    return (Sketch.path(start=(0 * mm, -b)).line_to((a, -b)).fillet(r).line_to((a, b)).fillet(r)
            .line_to((-a, b)).fillet(r).line_to((-a, -b)).fillet(r).close())


class MainsCase(Part):
    """The mains box's case: an 80 x 160 x 210 6061 block pocketed 72mm from its open (+x) side, walls 4 to 8mm. Its
    back's four M5 counterbored into the panel; the stop's and the start button's 22.3mm holes in its front wall; the
    inlet's cut-out and its two M3 taps in its rear wall; the cords' three glands in its floor; the rail's two M5 and
    the earth stud's M5 tapped into its back; the cover's four M3 tapped into its rim."""

    process = "cnc"
    material = "aluminium_6061"
    controls_at = "box"  # the enclosure redesign: "remote", a gland in the front wall for the control cores
    inlet_at = "box"     # "remote": a gland in the rear wall for the inlet plate's cord

    def build(self):
        dx, dy, dz = X1 - X0, Y1 - Y0, Z1 - Z0
        self.body = Box(dx, dy, dz).at((X0 + X1) / 2, (Y0 + Y1) / 2, Z0)
        py, pz = dy - FRONT - REAR, dz - FLOOR - TOP_T
        self.rim = Datum.frame(at=(X1, 0 * mm, 0 * mm), normal="+x")
        # on the rim's plane (its depth measured from it: the drawing's dimension)
        self.pocket = Extrude(_rounded(py, pz, POCKET_R).on(self.rim, offset=xyz(y=Y0 + FRONT + py / 2,
                                                                                  z=Z0 + FLOOR + pz / 2)),
                              dx - BACK, cut=True)
        self.inner_back = Datum.frame(at=(X0 + BACK, 0 * mm, 0 * mm), normal="+x")
        self.outer_back = Datum.frame(at=(X0, 0 * mm, 0 * mm), normal="-x")
        self.front_face = Datum.frame(at=(0 * mm, Y0, 0 * mm), normal="-y")
        self.floor_face = Datum.frame(at=(0 * mm, 0 * mm, Z0), normal="-z")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(y=y, z=z) for y, z in CASE_SCREWS]).through(self.inner_back)
        if self.controls_at == "remote":
            self.ctl_hole = Holes(hole.panel(GLAND_M16), at=[xyz(x=CTL_GLAND_AT[0], z=CTL_GLAND_AT[1])]
                                  ).through(self.front_face)
        else:
            self.stop_hole = Holes(hole.panel(button("XB5AS8444").panel_part),
                                   at=[xyz(x=STOP_AT[0], z=STOP_AT[1])]).through(self.front_face)
            self.start_hole = Holes(hole.panel(button("XB5AA31").panel_part),
                                    at=[xyz(x=START_AT[0], z=START_AT[1])]).through(self.front_face)
        self.rear_face = Datum.frame(at=(0 * mm, Y1, 0 * mm), normal="+y")
        if self.inlet_at == "remote":
            self.cord_hole = Holes(hole.panel(GLAND_M16), at=[xyz(x=CORD_GLAND_AT[0], z=CORD_GLAND_AT[1])]
                                   ).through(self.rear_face)
        else:
            s = inlet("SCHURTER_KD")
            cw, ch = s.cutout
            self.inlet_cut = Extrude(_rounded(ch * mm, cw * mm, 2 * mm).on(self.rear_face, offset=xyz(
                x=INLET_AT[0], z=INLET_AT[1])), REAR, cut=True)
            self.inlet_taps = Holes(*tap(M3, REAR), at=[xyz(x=INLET_AT[0], z=INLET_AT[1] + u * s.screws / 2 * mm)
                                                        for u in (-1, 1)]).through(self.rear_face)
        self.glands = Holes(hole.panel(GLAND_M16), at=[xyz(x=GLAND_X, y=y) for y in GLANDS_AT.values()]
                            ).through(self.floor_face)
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
    start button, the contactor on its rail, the earth stud, the neutral splice, and the wires between them inside it."""

    mains = MAINS_V  # a variant's line: class Mains115(MainsBox): mains = 115 * V
    fuse = "LF218_T10A"
    controls_at = "box"  # the enclosure redesign: "remote", the stop and start on a ControlStation (lib/remote.py)
    inlet_at = "box"     # "remote": the inlet on an InletPlate, its cord in through a gland in the rear wall

    def build(self):
        for name in ("controls_at", "inlet_at"):
            if getattr(self, name) not in PLACES:
                raise PartError(f"MainsBox {name} is one of {', '.join(PLACES)}, got {getattr(self, name)!r}",
                                source=caller_source())
        if self.controls_at == "box" and self.inlet_at == "box":
            self._box()
        else:
            self._remote()
        self._glands()

    def feed(self):
        """The enclosure redesign: the port the stop's feed (its 11) lands on: the line splice with a remote inlet, else
        pole 1's line side (the inlet's L lands there, as inside the box)."""
        return self.lbar.n if self.inlet_at == "remote" else self.k.l1

    def _remote(self):
        """The enclosure redesign: the case with its glands, the contactor, the stud and the splices, and the wires
        that stay inside the box when the controls or the inlet (or both) are remote. A remote inlet's cord lands on
        the line splice (`lbar`), which feeds poles 1 and 2 and the stop's feed. The cores from a station and the cord
        from a plate are the owner's (lib/remote.py)."""
        self.case = MainsCase()
        self.case.controls_at, self.case.inlet_at = self.controls_at, self.inlet_at  # external state: keyed
        self.cover = MainsCover()
        if self.inlet_at == "box":
            self.inlet = IecInlet("SCHURTER_KD", fuse=self.fuse, mains=self.mains).at(
                INLET_AT[0], Y1, INLET_AT[1], turn=90 * deg, axis="+y")
        if self.controls_at == "box":
            self.stop = MainsButton("XB5AS8444", mains=self.mains).at(STOP_AT[0], Y0, STOP_AT[1], axis="-y")
            self.start = MainsButton("XB5AA31", mains=self.mains).at(START_AT[0], Y0, START_AT[1], axis="-y")
            self.stop_head = ButtonHead("XB5AS8444").at(STOP_AT[0], Y0, STOP_AT[1], axis="-y")
            self.start_head = ButtonHead("XB5AA31").at(START_AT[0], Y0, START_AT[1], axis="-y")
        self.rail = DinRail(length=RAIL_L, pitch=RAIL_PITCH).at(X0 + BACK, K_AT[0], K_AT[1], axis="+x")
        self.k = Contactor("FINDER_22_34_230").at(X0 + BACK + 7.5 * mm, K_AT[0], K_AT[1], axis="+x")
        self.stud = EarthStud().at(X0 + BACK, STUD_AT[0], STUD_AT[1], axis="+x")
        core, tab, lug = "H07V_K_1", "FASTON_48_F", "RING_M5"
        self.nbar = Splice("WAGO_221_415", role="N").at(X0 + BACK, NBAR_REMOTE_AT[0], NBAR_REMOTE_AT[1], axis="+x")
        if self.inlet_at == "remote":
            self.lbar = Splice("WAGO_221_415", role="L").at(X0 + BACK, LBAR_AT[0], LBAR_AT[1], axis="+x",
                                                            turn=90 * deg)
            self.w_l1 = Cable(core, ends=(self.lbar.n, self.k.l1))
            self.w_l2 = Cable(core, ends=(self.lbar.n, self.k.l2))
        else:
            self.w_in = Cable(core, ends=(self.inlet.line, self.k.l1), terminals=(tab, None))
            self.w_l2 = Cable(core, ends=(self.k.l1, self.k.l2))
            self.e_in = Cable("H07V_K_25_GNYE", ends=(self.inlet.pe, self.stud.pe), terminals=(tab, lug))
            self.w_n = Cable(core, ends=(self.inlet.line, self.nbar.n), terminals=(tab, None), returns=True)
        if self.controls_at == "box":
            self.w_stop = Cable(core, ends=(self.feed(), self.stop.line))
            self.w_start = Cable(core, ends=(self.stop.load, self.start.line))
            self.w_hold = Cable(core, ends=(self.stop.load, self.k.l3))
            self.w_coil = Cable(core, ends=(self.start.load, self.k.a1))
        self.w_coil2 = Cable(core, ends=(self.k.t3, self.k.a1))
        self.w_a2 = Cable(core, ends=(self.k.a1, self.nbar.n), returns=True)

    def _box(self):
        """The open router's box (W4): the inlet, the buttons and the contactor, wired inside it."""
        self.case = MainsCase()
        self.cover = MainsCover()
        self.inlet = IecInlet("SCHURTER_KD", fuse=self.fuse, mains=self.mains).at(
            INLET_AT[0], Y1, INLET_AT[1], turn=90 * deg, axis="+y")
        self.stop = MainsButton("XB5AS8444", mains=self.mains).at(STOP_AT[0], Y0, STOP_AT[1], axis="-y")
        self.start = MainsButton("XB5AA31", mains=self.mains).at(START_AT[0], Y0, START_AT[1], axis="-y")
        # each button's head from the front, its blocks clipped on from behind: two parts, as fitted
        self.stop_head = ButtonHead("XB5AS8444").at(STOP_AT[0], Y0, STOP_AT[1], axis="-y")
        self.start_head = ButtonHead("XB5AA31").at(START_AT[0], Y0, START_AT[1], axis="-y")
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
        # fab gaps 2026-11-07: the neutral: a WAGO 221-415 on the back, the inlet's N and the coil's A2 to it (the
        # cords' blue cores from it to each supply: their neutral=)
        self.nbar = Splice("WAGO_221_415", role="N").at(X0 + BACK, NBAR_AT[0], NBAR_AT[1], axis="+x")
        self.w_n = Cable(core, ends=(self.inlet.line, self.nbar.n), terminals=(tab, None), returns=True)
        self.w_a2 = Cable(core, ends=(self.k.a1, self.nbar.n), returns=True)

    def _glands(self):
        # the cords' glands in the floor: each cord's way out (`<name>_gland.cable`, a via)
        for name, y in GLANDS_AT.items():
            setattr(self, f"{name}_gland", CableGland(wall=FLOOR).at(GLAND_X, y, Z0, axis="-z"))
            setattr(self, f"{name}_nut", GlandNut(wall=FLOOR).at(GLAND_X, y, Z0, axis="-z"))
            self.port(f"{name}_gland", getattr(self, f"{name}_gland"))
        # the enclosure redesign: the control cores' gland in the front wall, the inlet cord's in the rear wall (each
        # a way in from outside: via=[gland.out, gland.cable])
        names = ["k", "stud", "case", "cover", "stop", "start", "rail", "inlet", "nbar"]
        if self.controls_at == "remote":
            self.ctl_gland = MultiGland(wall=FRONT).at(CTL_GLAND_AT[0], Y0, CTL_GLAND_AT[1], axis="-y")
            self.ctl_nut = GlandNut(wall=FRONT).at(CTL_GLAND_AT[0], Y0, CTL_GLAND_AT[1], axis="-y")
            names = [n for n in names if n not in ("stop", "start")] + ["ctl_gland"]
        if self.inlet_at == "remote":
            self.cord_gland = CableGland(wall=REAR).at(CORD_GLAND_AT[0], Y1, CORD_GLAND_AT[1], axis="+y")
            self.cord_nut = GlandNut(wall=REAR).at(CORD_GLAND_AT[0], Y1, CORD_GLAND_AT[1], axis="+y")
            names = [n for n in names if n != "inlet"] + ["lbar", "cord_gland"]
        # what the router's cords and checks reach: the contactor's poles, the stud, the glands, the stop
        for name in names:
            self.port(name, getattr(self, name))


__all__ = ["CASE_SCREWS", "CORD_GLAND_AT", "CTL_GLAND_AT", "GLANDS_AT", "GLAND_X", "PLACES", "MainsBox", "MainsCase",
           "MainsCover"]
