"""The router's electrics (the electrical probe): the limit switches with their brackets and trip dogs, the power
supply and the spindle's speed controller, and the terminals they carry. None of these is in `aicad.parts`
(`aicad catalog` has no switch, supply or speed controller): each bought one is a Part of this project with
`process = "none"`, its dimensions from the maker's datasheet as remembered (no datasheet could be fetched in this
probe: every such figure is marked ASSUMED and is to be checked against the part's own drawing before buying)."""
from aicad import *
from aicad import hole
from dataclasses import replace

from aicad.parts import JST_XH, Terminal

# --- terminals this probe defines (aicad catalog terminal has JST_XH, ferrules with no rating, and so on) ---------
# The signal end of a limit switch's lead: a 2.8mm quick-connect tab on the switch, a JST_XH housing at the board.
SWITCH_TAB = Terminal(name="SS_TAB", allowance=12 * mm, rating=3.0, pins=3,
                      source="ASSUMED: the Omron SS-5GL2's solder/quick-connect tab, 3A at 30V DC resistive (Omron "
                             "datasheet, from memory: not fetched)")
# The 48V power path: Phoenix Contact's MSTB 2,5 pluggable pair (5.08mm), 12A, taking a 1.5mm² ferrule; one at each
# end of the supply's two runs. 12A is the figure Phoenix publishes for the series (from memory: not fetched).
MSTB_25 = Terminal(name="MSTB_2_5", allowance=15 * mm, rating=12.0, pins=2, per_core=True,
                   source="ASSUMED: Phoenix Contact MSTB 2,5/2-STF-5,08 pluggable terminal block, 12A per contact, "
                          "0.2 to 2.5mm² (Phoenix datasheet, from memory: not fetched)")




def tap(screw, thread):
    """lib/stage.py's `tap` (copied: stage.py imports this module): a blind tapped hole drilled 0.5·D past its thread."""
    return hole.tapped(screw, thread_length=thread), thread + screw.d * 0.5

# geometry shared by the bracket, the dog and the stage's arithmetic (bracket frame: y = 0 on the rib's outer face,
# +y away from the rib, z = 0 at the shelf's top, x along the rib)
SW_L, SW_W, SW_H = 19.8 * mm, 10.2 * mm, 6.4 * mm   # ASSUMED: an SS-5GL2-class body
LEVER_T = 0.8 * mm
ROLLER_R = 3 * mm
TIP = SW_L / 2 + 5 * mm            # the roller's centre past the switch's middle along its lever (x)
ROLLER_OUT = SW_W / 2 + LEVER_T + ROLLER_R - 0.4 * mm   # the roller's centre off the body's middle toward the cam (-y); the parts overlap 0.2mm
CAM_Y = 11 * mm                    # the cam's face (the dog's flag, outer face), from the rib's face
SW_Y = CAM_Y + ROLLER_OUT + ROLLER_R - 1 * mm   # the switch's middle from the rib face: the roller pressed 1mm
SHELF_T = 10 * mm
FLAG_T = 4 * mm
FLAG_L = 34 * mm
RAMP = 6 * mm                      # the cam's lead-in, along the flag
FLAG_Z0 = 1 * mm                   # the flag's lower edge over the shelf's top
FOOT = (26 * mm, 11 * mm)          # the dog's foot, along the rib and out from the rib's face (from y 0.5)


class LimitSwitch(Part):
    """An Omron SS-5GL2-class hinge-roller micro switch (ASSUMED: 19.8 x 10.2 x 6.4mm body, two Ø2.4 holes 9.5 apart
    through its 6.4mm, a hinge lever along its -y face ending in a roller 5mm past its end; no catalogue part in
    aicad). Its origin is the middle of its mounting face (z = 0, the body above it): it lies on a shelf with its long
    side along x. A cam moving along x pushes the roller toward the body (+y) and operates it. Its three tabs are on
    the body's +y face: port `term` (n +y, out toward the cable)."""

    process = "none"
    material = "abs"
    tip_x: Length = 1 * mm   # only its sign is read: the roller toward +x (the side the cam arrives from)

    def build(self):
        s = 1 if self.tip_x.value > 0 else -1
        self.body = Box(SW_L, SW_W, SW_H)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, SW_H), normal="+z")
        self.screws = Holes(hole.clearance(M2), at=[xyz(x=-4.75 * mm, y=0 * mm), xyz(x=4.75 * mm, y=0 * mm)]).through(self.top)
        # the lever, 2.5mm off the body's face at the roller (drawn at rest), its pivot at the far end
        self.lever = Box(TIP + SW_L / 2, LEVER_T, 3.2 * mm).at(
            s * (TIP - SW_L / 2) / 2, -(SW_W / 2 + LEVER_T / 2 - 0.2 * mm), 0 * mm)
        self.roller = Cylinder(ROLLER_R, 3.2 * mm).at(s * TIP, -ROLLER_OUT, 0 * mm)
        self.port("mount", self.screws, face=self.body.bottom, hardware=M2)
        self.term_frame = Datum.frame(at=(0 * mm, SW_W / 2, SW_H / 2), normal="+y")
        self.port("term", self.term_frame, hardware=SWITCH_TAB)


class SwitchBracket(Part):
    """A 6061 angle that carries a LimitSwitch beside a bed's rib: a leg on the rib's outer face (two M4 clearance
    holes into the rib's taps) and a shelf out from its top with the switch's two M2 taps. Local frame: the leg's
    rib face at y = 0, +y away from the rib, z up, x along the rib; the shelf's top at z = 0."""

    process = "cnc"
    material = "aluminium_6061"
    W = 24 * mm           # along the rib
    LEG = 6 * mm
    reach: Length = 29 * mm   # the shelf's length out from the rib face: 2mm past the switch's outer face
    drop: Length = 28 * mm    # the leg's height under the shelf's top

    def build(self):
        self.leg = Box(self.W, self.LEG, self.drop).at(0 * mm, self.LEG / 2, -self.drop)
        self.shelf = Box(self.W, self.reach, SHELF_T).at(0 * mm, self.reach / 2, -SHELF_T)
        self.face = Datum.frame(at=(0 * mm, self.LEG, 0 * mm), normal="+y")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=-8 * mm, z=-20 * mm), xyz(x=8 * mm, z=-20 * mm)]
                            ).through(self.face)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.taps = Holes(*tap(M2, 6 * mm), at=[xyz(x=-4.75 * mm, y=SW_Y), xyz(x=4.75 * mm, y=SW_Y)]).through(self.seat)
        self.allow("cnc-small-hole", on=self.taps, reason="the switch's two M2 (its Ø2.4 holes at 9.5mm are the maker's): "
                   "no larger screw fits it, and the tap is 6mm deep in 10mm of 6061")


class TripDog(Part):
    """A 6061 cam on the moving plate: a foot against the plate's underside (two M3 into its taps) and a flag
    hanging from the foot's outer edge, its outer face the cam (`CAM_Y` from the rib's face), 1mm over the shelf's top
    at its lower edge, with a lead-in ramp at its leading end. Same frame as the bracket (y from the rib's face, +y
    away), z = 0 at the plate's underside, the flag below it. `lead` the sign of x of the leading end."""

    process = "cnc"
    material = "aluminium_6061"
    lead: Length = 1 * mm   # only its sign is read
    flag_h: Length = 18 * mm   # from the plate's underside down to FLAG_Z0 over the shelf

    def build(self):
        s = 1 if self.lead.value > 0 else -1
        self.foot = Box(FOOT[0], FOOT[1], 4 * mm).at(0 * mm, 0.5 * mm + FOOT[1] / 2, -4 * mm)
        y0, y1 = CAM_Y - FLAG_T, CAM_Y
        ye = CAM_Y - 2.5 * mm      # the lead-in's far end: 1.5mm clear of the roller at rest
        h = FLAG_L / 2
        pts = [(-h, y0), (h, y0), (h, ye), (h - RAMP, y1), (-h, y1)]
        if s < 0:
            pts = [(-x, y) for x, y in reversed(pts)]
        self.flag = Extrude(Sketch.polygon(points=pts).at(0 * mm, 0 * mm, -self.flag_h), self.flag_h)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -4 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=-7 * mm, y=4.5 * mm), xyz(x=7 * mm, y=4.5 * mm)]).through(self.under)


JST_XH3 = replace(JST_XH, pins=3)   # the signal housings: a limit switch's and the spindle's PWM: JST XH, 3 pins


# --- the power path -------------------------------------------------------------------------------------------
# One 48V supply feeds the three drivers and the spindle through its speed controller. All ASSUMED (no datasheet could
# be fetched here): a Mean Well RSP-750-48 class unit, 250 x 127 x 41mm, 2.7kg, 48V 15.7A; a 48V 20A PWM DC speed
# controller of 100 x 58 x 40mm.
PSU_OUT = Terminal(name="RSP750_OUT", allowance=11 * mm, rating=15.7, pins=2, per_core=True,
                   source="ASSUMED: the RSP-750-48's output screw terminal, taken to carry the unit's own 15.7A "
                          "rating (the maker's drawing not fetched)")
SC_TERM = Terminal(name="SC20_SCREW", allowance=11 * mm, rating=20.0, pins=2, per_core=True,
                   source="ASSUMED: a 20A PWM DC speed controller's screw terminal, 20A as its listing says (no "
                          "datasheet; sellers' listings differ)")
TRAY_PWR = Terminal(name="TRAY_SCREW", allowance=11 * mm, rating=8.0, pins=2, per_core=True,
                    source="ASSUMED: a 5.08mm screw terminal on the driver supply bus, 8A (no drawing places it)")


class PowerSupply(Part):
    """The 48V supply (ASSUMED, a Mean Well RSP-750-48 class unit): 250 x 127 x 41mm, 2.7kg, lying on its 250 x 127
    face with its screw terminals on the +x end face. Origin on the middle of its underside. Four M4 tapped holes in
    the underside (ASSUMED pattern, 200 x 100) bolt it down from under its base; ports `out_a` (the speed controller's
    supply) and `out_b` (the drivers' bus) on the end face, n +x, and `mount`."""

    process = "none"
    material = "psu_assembly"
    L = 250 * mm
    W = 127 * mm
    H = 41 * mm

    def build(self):
        self.body = Box(self.L, self.W, self.H)
        self.bottom = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.holes = Holes(*tap(M4, 9 * mm), at=[xyz(x=sx * 100 * mm, y=sy * 50 * mm) for sx in (-1, 1)
                                                for sy in (-1, 1)]).through(self.bottom)
        self.port("mount", self.holes, face=self.body.bottom)
        for name, y in (("out_a", 0 * mm), ("out_b", -40 * mm)):
            setattr(self, f"{name}_frame", Datum.frame(at=(self.L / 2, y, self.H / 2), normal="+x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=PSU_OUT)


class SpeedController(Part):
    """The spindle's speed controller (ASSUMED: a 48V 20A PWM DC controller): a 100 x 58 x 40mm box on a 3mm flange
    plate 124 x 76 with four M4 clearance holes, origin on the middle of the flange's underside, its long side along
    x. Screw terminals: `supply` (from the PSU) on its -x end face, `motor` (to the spindle) and `pwm` on its +y side
    face: ports, n out of the face toward the cable."""

    process = "none"
    material = "controller_box"

    def build(self):
        self.flange = Box(124 * mm, 76 * mm, 3 * mm)
        self.body = Box(100 * mm, 58 * mm, 37 * mm).at(0 * mm, 0 * mm, 3 * mm)
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=sx * 56 * mm, y=sy * 32 * mm) for sx in (-1, 1)
                                                    for sy in (-1, 1)]).through(self.flange.top)
        self.port("mount", self.screws, face=self.flange.bottom, hardware=M4)
        for name, (x, y, n, kind) in {"supply": (-50 * mm, 0 * mm, "-x", SC_TERM),
                                      "motor": (28 * mm, -29 * mm, "-y", SC_TERM),
                                      "pwm": (4 * mm, -29 * mm, "-y", JST_XH3)}.items():
            setattr(self, f"{name}_frame", Datum.frame(at=(x, y, 22 * mm), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=kind)
