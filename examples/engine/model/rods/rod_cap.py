"""The rod's cap: the big end's lower half, forged with the rod and cut from it (its sides lean as the dies draw
off: `both_dies`), its faces, split and seats machined, its bosses drilled for the rod bolts,
which go up through them into the rod's shoulders, their heads under the bosses (spot faced through the eye's
flanks). In the rod's own axes: below the split face (y 0)."""
import math

from aicad import M8, Datum, Extrude, Holes, Part, Sketch, hole, mm
from model.dims import BORE_FIT, GRADES, PIN_BORE, ROD_W
from model.rods.dims import BOLT_X, CAP_BOSS, EYE_R, SHOULDER_X, STOCK, both_dies


def outline():
    """The cap at the parting plane: the bosses, proud of the split and of the bolts' seats, and the eye below them."""
    seat = CAP_BOSS + STOCK
    return (Sketch.path(start=(0 * mm, STOCK * mm)).line_to((SHOULDER_X * mm, STOCK * mm)).line_to((SHOULDER_X * mm, -seat * mm))
            .line_to((math.sqrt(EYE_R ** 2 - seat ** 2) * mm, -seat * mm))
            .arc_to((0 * mm, -EYE_R * mm), center=(0 * mm, 0 * mm), ccw=False).mirror("v"))


class RodCap(Part):
    process = "forge"
    material = "steel_42crmo4"

    def build(self):
        h = ROD_W / 2
        both_dies(self, "body", outline)
        self.split = Extrude(Sketch.rect(2 * (EYE_R + 6) * mm, 10 * mm).at(0 * mm, 5 * mm, h * mm), ROD_W * mm, cut=True)
        self.bore_at = Datum.frame(at=(0 * mm, 0 * mm, h * mm), normal="+z")
        self.bore = Holes(PIN_BORE * mm).through(self.bore_at)
        self.fit(self.bore, BORE_FIT, grades=GRADES)  # honed with its rod
        self.allow("hole-edge", on=self.bore, reason="the big end's bore opens at the split face by design")
        # the bolts' seats: spot faces up to the bosses' underside through the eye's flanks (as the rod's were)
        w, c = SHOULDER_X - 21.5 + 1, (SHOULDER_X + 21.5) / 2 + 0.5
        self.seats = Extrude(Sketch.rect(w * mm, 20 * mm).at(c * mm, -(CAP_BOSS + 10) * mm, h * mm), ROD_W * mm,
                             cut=True)
        self.seats_b = Extrude(Sketch.rect(w * mm, 20 * mm).at(-c * mm, -(CAP_BOSS + 10) * mm, h * mm), ROD_W * mm,
                               cut=True)
        self.bottom_at = Datum.frame(at=(0 * mm, -CAP_BOSS * mm, 0 * mm), normal="-y")
        self.bolt_holes = Holes(hole.clearance(M8), at=[(BOLT_X * mm, 0 * mm), (-BOLT_X * mm, 0 * mm)]
                                ).through(self.bottom_at)
        self.machined(self.body_a.end, self.body_b.end, self.split, self.seats, self.seats_b)
