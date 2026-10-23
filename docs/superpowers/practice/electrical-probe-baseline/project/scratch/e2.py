"""The router's electrics (the electrical probe): the limit switches with their brackets and trip dogs, the power
supply and the spindle's speed controller, and the terminals they carry. None of these is in `aicad.parts`
(`aicad catalog` has no switch, supply or speed controller): each bought one is a Part of this project with
`process = "none"`, its dimensions from the maker's datasheet as remembered (no datasheet could be fetched in this
probe: every such figure is marked ASSUMED and is to be checked against the part's own drawing before buying)."""
from aicad import *
from aicad import hole
from aicad.parts import Terminal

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
SHELF_T = 8 * mm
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
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M2), at=[xyz(x=-4.75 * mm, y=0 * mm), xyz(x=4.75 * mm, y=0 * mm)]).through(self.top)
        # the lever, 2.5mm off the body's face at the roller (drawn at rest), its pivot at the far end
        self.lever = Box(TIP - SW_L / 2 + SW_L - 2 * mm, LEVER_T, 3.2 * mm).at(
            s * ((TIP - SW_L / 2) / 2 - 1 * mm), -(SW_W / 2 + LEVER_T / 2 - 0.2 * mm), 0 * mm)
        self.roller = Cylinder(ROLLER_R, 3.2 * mm).at(s * 8 * mm, -ROLLER_OUT, 1 * mm)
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
    reach: Length = 34 * mm   # the shelf's length out from the rib face
    drop: Length = 28 * mm    # the leg's height under the shelf's top

    def build(self):
        self.leg = Box(self.W, self.LEG, self.drop).at(0 * mm, self.LEG / 2, -self.drop)
        self.shelf = Box(self.W, self.reach, SHELF_T).at(0 * mm, self.reach / 2, -SHELF_T)
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=-8 * mm, z=-20 * mm), xyz(x=8 * mm, z=-20 * mm)]
                            ).through(self.face)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.taps = Holes(*tap(M2, 5 * mm), at=[xyz(x=-4.75 * mm, y=SW_Y), xyz(x=4.75 * mm, y=SW_Y)]).through(self.seat)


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
