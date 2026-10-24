"""The router's homing hardware (the electrical probe): a switch bracket, a dog, and the numbers that place them.

One limit switch a stage, an Omron D2HW roller lever on a slotted bracket against the bed's rib outer face, its lever
lying along the travel and pointing back toward -x (the plate's end faces it, head-on); a dog, a small 6061 block
under the moving plate's overhang beside the rib, whose +x face presses the roller. All in the stage's frame (x the
travel, y across, z up out of the rails' plane), so X, Y and Z get the same parts and the same check.

The geometry (stage mm): y0 = -(rail_y + 14) is the rib's outer face; the bracket's inner face on it, 5mm thick,
z -12 to 12 (the plate's underside is at 13); the switch on its outer face, its mount axis at z 2; the dog from the
plate's underside (z 13) down to z -10, 8 wide beyond the bracket's face. The lever's tip, 16.5mm from the mount axis
(D2HW_ROLLER's fp), is pressed to 15.2mm (its op) by the dog's +x face: the switch's mount axis x_m is where the plate's
travel end puts the dog's face, plus the lever: x_m = end + 1 + d0 + dog_l/2 + 15.2 (the trip 1mm past the end).
"""
from aicad import *
from aicad import hole


BRACKET_T = 5 * mm
BRACKET_L = 36 * mm
BRACKET_Z0, BRACKET_Z1 = -12 * mm, 12 * mm      # under the plate's underside (13)
SWITCH_Z = 2 * mm                               # the switch's mount axis over the rails' plane
SCREW_DZ = 6.5 * mm                             # the D2HW's M3 and its post, 13 apart
FIX_DX = 12 * mm                                # the bracket's two M3 into the bed's side, ± this along x
FIX_Z = -6 * mm                                 # ... at this z (inside the rib, under its rail screws' 8mm)
SLOT = 3 * mm                                   # the bracket's slots along x: its adjustment
DOG_L, DOG_W = 20 * mm, 8 * mm                  # the dog along x and across
DOG_Z0 = -8 * mm                                # its bottom
DOG_GAP = 0.6 * mm                              # off the bracket's outer face
DOG_SCREW_DX = 5.5 * mm
RIB_HALF = 14 * mm                              # lib/stage.py's RIB_W / 2: the rib's half width
PLATE_UNDER = 13 * mm                           # CARRIAGE_TOP: the plate's underside


class SwitchBracket(Part):
    """The switch's bracket: 36 x 5 x 24 6061, its inner face on the bed's rib outer face. Two M3 counterbored from
    its outer face through slots along x (3mm free: the switch is set along the travel at assembly, the fab pack's
    note) into the bed's side taps; the switch's M3 tapped into it and its 3mm post in a round hole beside it."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        h = BRACKET_Z1 - BRACKET_Z0
        self.body = Box(BRACKET_L, BRACKET_T, h)
        self.fix = Holes(hole.clearance(M3, seat="counterbore", slot=SLOT, along="x"),
                         at=[xyz(x=sx * FIX_DX, z=FIX_Z - BRACKET_Z0) for sx in (-1, 1)]).through(self.body.front)
        z_mid = SWITCH_Z - BRACKET_Z0
        self.screw = Holes(hole.tapped(M3, thread_length=3.5 * mm), BRACKET_T, at=[xyz(x=0 * mm, z=z_mid - SCREW_DZ)]
                           ).through(self.body.front)
        self.post = Holes(hole.clearance(M3, d=3.1 * mm), 2 * mm, at=[xyz(x=0 * mm, z=z_mid + SCREW_DZ)]
                          ).through(self.body.front)
        self.port("seat", self.screw)
        self.port("post_seat", self.post)


class HomeDog(Part):
    """The dog: a 16 x 8 x 23 6061 block under the moving plate, two M3 from below into the plate's underside; its +x
    face presses the roller (a flat: the head-on lever's)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(DOG_L, DOG_W, PLATE_UNDER - DOG_Z0)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=sx * DOG_SCREW_DX, y=0 * mm) for sx in (-1, 1)]).through(self.body.bottom)


def switch_x(end: Length, d0: Length) -> Length:
    """The switch's mount axis along the travel for a trip 1mm past `end`, a dog `d0` along the plate: see the docstring."""
    return end + 1 * mm + d0 + DOG_L / 2 + 15.2 * mm


def rib_outer(rail_y: Length) -> Length:
    return -(rail_y + RIB_HALF)
