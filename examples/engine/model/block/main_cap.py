"""A main bearing cap: grey iron, sand cast and machined all over (its joint face, its sides in the block's register,
its bolt seats and, line bored with the block, its half of the main bore). Held by two M10 bolts into the bulkhead.
In the engine's axes about its own middle: the joint face at z 0, the cap below it."""
from aicad import M10, Box, Datum, Extrude, Holes, Length, Part, Sketch, hole, mm

from model.block.dims import CAP_BOLT_Y, CAP_H, CAP_SEAT_Y
from model.dims import MAIN_BORE


class MainCap(Part):
    process = "cast"
    material = "grey_iron"
    width: Length = 20 * mm

    def build(self):
        self.body = Box(self.width, 2 * CAP_SEAT_Y * mm, CAP_H * mm).at(0 * mm, 0 * mm, -CAP_H * mm)
        self.bore_at = Datum.frame(at=(self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.bore = Extrude(Sketch.circle(MAIN_BORE / 2 * mm).on(self.bore_at), self.width, cut=True)
        self.bolts = Holes(hole.clearance(M10), at=[(0 * mm, CAP_BOLT_Y * mm), (0 * mm, -CAP_BOLT_Y * mm)]
                           ).through(self.body.start)
        self.machined(self.body.start, self.body.end, self.body.side["+u"], self.body.side["-u"],
                      self.body.side["+v"], self.body.side["-v"], self.bore)
