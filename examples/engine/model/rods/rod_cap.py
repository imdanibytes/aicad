"""The rod's cap: the big end's lower half, forged with the rod and cut from it, its bosses drilled for the rod bolts,
which go up through them into the rod's shoulders, their heads under the bosses (spot faced through the eye's
flanks). In the rod's own axes: below the split face (y 0)."""
from aicad import M8, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, mm
from model.dims import BORE_FIT, GRADES, PIN_BORE, ROD_W
from model.rods.dims import BOLT_X, CAP_BOSS, EYE_R, SHOULDER_X


class RodCap(Part):
    process = "cnc"
    material = "steel_42crmo4"

    def build(self):
        h = ROD_W / 2
        self.eye = Cylinder(EYE_R * mm, ROD_W * mm).at(0 * mm, 0 * mm, -h * mm)
        self.bosses = Box(2 * SHOULDER_X * mm, CAP_BOSS * mm, ROD_W * mm).at(0 * mm, -CAP_BOSS / 2 * mm, -h * mm)
        self.split = Extrude(Sketch.rect(2 * (EYE_R + 6) * mm, (EYE_R + 6) * mm).at(0 * mm, (EYE_R + 6) / 2 * mm, h * mm),
                             ROD_W * mm, cut=True)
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
