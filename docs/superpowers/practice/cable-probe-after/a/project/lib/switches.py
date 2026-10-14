"""The cable probe's own parts: a limit switch and its dog (one per axis, generic in the stage frame), and the DC
spindle's speed controller. None is in aicad.parts (no catalogue entry for a switch, a dog or a controller), so each is
this project's: the sizes are assumed, labelled where they are.

Stage frame (lib/stage.py): the travel along +x, z = 0 the rails' plane, the bed's ribs under it (z -39 to 0), the
moving plate over the carriages (z 13 to 25). A limit switch is bolted to a rib's outer side (`side` = +1 or -1 across)
with its plunger toward the end the plate arrives from; the dog hangs from the plate's underside, outside the switch,
and reaches it at the stroke end (the switch's lever is not modelled: the dog stops 2mm from its plunger end).
"""
from aicad import *
from aicad import hole
from aicad.parts import FERRULE_15, Terminal

# A snap-action switch of the Omron SS-5GL class: 19.8 x 10.2 x 6.4mm, two mounting holes 15.9 apart for M2.3 screws
# (the datasheet's numbers from memory: assumed, typical), three solder lugs at its tail end.
SW_L, SW_H, SW_T = 19.8 * mm, 10.2 * mm, 6.4 * mm
SW_HOLES = 15.9 * mm
SOLDER_3 = Terminal(name="SOLDER_3", allowance=10 * mm, rating=5.0, pins=3,
                    source="a switch's three solder lugs, 10mm of cable for the strip and the strain-relief loop "
                           "(the catalogue's 10mm per crimped end, typical); 5A is an Omron SS-5GL's rating (typical)")

LEG_T = 4 * mm              # the dog's leg
DOG_L = 12 * mm             # along the travel
DOG_DROP = 38 * mm          # from the plate's underside (z 13) down to z -25, over the switch (z -25 to -15)
SWITCH_Z = -20 * mm         # the switch's centre on the rib's side


class LimitSwitch(Part):
    """A limit switch on a rib's outer side: local y out of the rib (`side` = -1 flips it), x along the travel, the
    plunger toward `lead` * -x (the plate arrives there), the solder lugs at the other end. Its lead leaves outward
    from the lug end (a hard-wired three-core cable, tied off at its first 10mm)."""

    process = "none"
    material = "abs"
    side: Length = 1 * mm   # +1mm or -1mm: a parameter is a Length, so a side is a signed one
    exit: Length = -1 * mm  # the end the cable leaves from, along the travel: -1mm or +1mm (not `lead`: the port's)
    straight: Length = 0 * mm  # 1mm: the cable leaves the lug end along the travel, not outward from the rib's side

    def build(self):
        s = 1 if self.side > 0 * mm else -1
        ld = 1 if self.exit > 0 * mm else -1
        self.body = Box(SW_L, SW_T, SW_H).at(0 * mm, s * SW_T / 2, -SW_H / 2)
        self.outer = Datum.frame(at=(0 * mm, s * SW_T, 0 * mm), normal="+y" if s > 0 else "-y")
        self.screws = Holes(hole.clearance(M2_5), at=[xyz(x=-SW_HOLES / 2, z=0 * mm), xyz(x=SW_HOLES / 2, z=0 * mm)]
                            ).through(self.outer)
        if self.straight > 0 * mm:   # out of the lug end's face, along the travel
            self.lead_frame = Datum.frame(at=(ld * (SW_L / 2 + 1 * mm), s * SW_T / 2, 0 * mm),
                                          normal="+x" if ld > 0 else "-x")
        else:   # the lead leaves the lug end's outer corner: 3mm in from the end, 1mm off the outer face
            self.lead_frame = Datum.frame(at=(ld * (SW_L / 2 - 3 * mm), s * (SW_T + 1 * mm), 0 * mm),
                                          normal="+y" if s > 0 else "-y")
        self.port("lead", self.lead_frame, hardware=SOLDER_3)


class LimitDog(Part):
    """The dog: a 3mm foot under the plate (two M3 up into its taps) and a 4mm leg down outside the switch, `reach`
    from the stage's axis to the leg's inner face. 6061, bent or milled from 4mm plate: x `DOG_L`, the foot 16 long."""

    process = "cnc"
    material = "aluminium_6061"
    side: Length = 1 * mm
    reach: Length = 78 * mm     # the leg's inner face's |y|: the switch's outer face + 1.6mm
    inward: Length = 0 * mm     # 1mm: the foot runs inward from the leg (a narrow overhang), else outward

    def build(self):
        s = 1 if self.side > 0 * mm else -1
        self.leg = Box(DOG_L, LEG_T, DOG_DROP).at(0 * mm, s * (self.reach + LEG_T / 2), 13 * mm - DOG_DROP)
        if self.inward > 0 * mm:    # [reach - 8, reach + 4]
            foot_y, tap_y = self.reach - 2 * mm, self.reach - 4 * mm
        else:                       # [reach, reach + 12]
            foot_y, tap_y = self.reach + 6 * mm, self.reach + 6 * mm
        self.foot = Box(16 * mm, 12 * mm, 3 * mm).at(0 * mm, s * foot_y, 10 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=dx, y=s * tap_y) for dx in (-5.5 * mm, 5.5 * mm)]
                            ).through(self.under)


# The DC spindle's speed controller: a PWM controller in an aluminium case, the kind sold with the 52mm DC spindles
# (48V, 500W: 10.4A). No catalogue entry, no maker's drawing: the case's size, its two mounting ears and the terminal
# block's place are assumed. Case 60 x 90 x 27 (x, y, z) on a 3mm flange, an ear at each end (16 x 14, a diagonal pair)
# with an M4 hole: the screws go down from above into the base's taps.
CTRL_W, CTRL_L, CTRL_H = 60 * mm, 90 * mm, 30 * mm
EAR_AT = (22 * mm, 52 * mm)           # the ears' holes: (+x, -y end) and (-x, +y end)


class SpeedController(Part):
    """A PWM speed controller for a 48V DC spindle, in a 60 x 90 x 30mm aluminium case (assumed), its output terminal
    block on the back face (+y) low down: `spindle` (a ferrule, 1.5mm² `FERRULE_15`), the spindle cable's end. Two
    4mm ears on its flange, a hole in each, diagonally across (the back one on the left, the front on the right)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.flange = Box(CTRL_W, CTRL_L, 3 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.case = Box(CTRL_W, CTRL_L, CTRL_H - 3 * mm).at(0 * mm, 0 * mm, 3 * mm)
        self.ear_a = Box(16 * mm, 14 * mm, 3 * mm).at(-EAR_AT[0], (CTRL_L + 14 * mm) / 2, 0 * mm)
        self.ear_b = Box(16 * mm, 14 * mm, 3 * mm).at(EAR_AT[0], -(CTRL_L + 14 * mm) / 2, 0 * mm)
        self.flange_top = Datum.frame(at=(0 * mm, 0 * mm, 3 * mm), normal="+z")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=-EAR_AT[0], y=EAR_AT[1]), xyz(x=EAR_AT[0], y=-EAR_AT[1])]
                            ).through(self.flange_top)
        # the output terminal block's port: on the back face's right edge (the cable arrives from +y), 2mm off it
        self.out_frame = Datum.frame(at=(CTRL_W / 2 - 1.5 * mm, CTRL_L / 2 + 2 * mm, 6 * mm), normal="+y")
        self.port("spindle", self.out_frame, hardware=FERRULE_15)
