from aicad import Box, Datum, Extrude, Holes, Part, Sketch, hole, mm, xyz
from aicad.kits import mech

from model.dims import LU
from model.upper_arm.dims import GAP

WALL = 10 * mm  # the elbow housing's walls and the cheeks-style bearing walls: 7mm bearing and a 3mm lip


class ElbowHousing(Part):
    """The printed (PETG) fork between the links that holds the J3 shaft's two 608 bearings: two 10mm walls (the
    bearing 7mm deep from the outside, a 3mm lip inside) joined behind the axis by a web; the forearm's root turns
    in the slot between them.  Frame: origin the J2 axis, as the links."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, 1)

    def build(self):
        self.body = Box(60 * mm, GAP, 46 * mm).at(LU, 0 * mm, -23 * mm)
        self.slot_frame = Datum.frame(at=(LU + 12 * mm, 0 * mm, 30 * mm), normal="+z")
        self.slot = Extrude(Sketch.rect(60 * mm, GAP - 2 * WALL).on(self.slot_frame), 60 * mm, cut=True)
        self.seat_right = Holes(
            hole.bore(mech.B608, fit="press", shoulder=True), at=[xyz(x=LU, z=0 * mm)]
        ).through(self.body.back)
        self.seat_left = Holes(
            hole.bore(mech.B608, fit="press", shoulder=True), at=[xyz(x=LU, z=0 * mm)]
        ).through(self.body.front)
        for seat in (self.seat_right, self.seat_left):
            self.allow(
                "potential-overhang",
                on=seat,
                reason="a 608 seat printed with its axis horizontal (the housing stands as built, the slot open "
                "upward): its 22mm round roof is reamed round after printing, the usual way for a bearing seat; "
                "printed y-up one seat would face the bed",
            )
