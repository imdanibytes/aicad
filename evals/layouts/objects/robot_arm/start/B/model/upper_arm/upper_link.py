from aicad import M3, M8, Box, Holes, Part, hole, mm, xyz

from model.dims import LU, SHAFT_D
from model.upper_arm.dims import J3_CENTRE, LINK_T

LINK_H = 46 * mm  # the links' height: clears the 42.3mm motor


class UpperLink(Part):
    """One of the upper arm's two 4mm aluminium side plates (waterjet cut), a 230 x 46mm bar with the J2 shaft's
    hole (a press fit on the rod: the link is clamped on it), the J3 shaft's clearance hole, and the J3 motor's
    pilot and slotted screw holes (used in the right plate; the left is the same part).  Placed at y = +-26."""

    process = "cut"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(LU + 30 * mm, LINK_T, LINK_H).at(LU / 2, 0 * mm, -LINK_H / 2)
        self.j2_hole = Holes(hole.bore(SHAFT_D, fit="press"), at=[xyz(x=0 * mm, z=0 * mm)]).through(self.plate.back)
        self.j3_hole = Holes(hole.clearance(M8), at=[xyz(x=LU, z=0 * mm)]).through(self.plate.back)
        self.motor_pilot = Holes(
            hole.clearance(M3, d=22 * mm + 4 * mm + 1 * mm), at=[xyz(x=LU - J3_CENTRE, z=0 * mm)]
        ).through(self.plate.back)
        self.motor_screws = Holes(
            hole.clearance(M3, slot=4 * mm, along="x"),
            at=[
                xyz(x=LU - J3_CENTRE + 15.5 * mm * sx, z=15.5 * mm * sz)
                for sx in (-1, 1)
                for sz in (-1, 1)
            ],
        ).through(self.plate.back)
