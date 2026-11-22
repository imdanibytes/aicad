"""The rod's cap: the big end's lower half, forged with the rod and cut from it, tapped M8 for the rod bolts. In the
rod's own axes: below the split face (y 0)."""
from aicad import M8, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, mm

from model.dims import PIN_BORE, ROD_W
from model.rods.dims import BOLT_X, CAP_BOSS, EYE_R, SHOULDER_X, TAP_DEPTH, TAP_THREAD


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
        self.allow("hole-edge", on=self.bore, reason="the big end's bore opens at the split face by design")
        self.split_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+y")
        self.taps = Holes(hole.tapped(M8, thread_length=TAP_THREAD * mm), depth=TAP_DEPTH * mm,
                          at=[(BOLT_X * mm, 0 * mm), (-BOLT_X * mm, 0 * mm)]).through(self.split_at)
