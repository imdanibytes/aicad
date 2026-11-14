"""Trial: one caliper half's block, pocket, rotor slot and bores."""
from aicad import Datum, Extrude, Holes, Part, Sketch, mm

S = 1  # inboard: +y


class HalfTry(Part):
    def build(self):
        s = S
        self.outer = Datum.frame(at=(0 * mm, s * 27 * mm, 89 * mm), normal="-y" if s > 0 else "+y")
        self.block = Extrude(Sketch.rect(62 * mm, 50 * mm).on(self.outer), 27 * mm)
        self.joint = Datum.frame(at=(0 * mm, 0 * mm, 78.75 * mm), normal="-y" if s > 0 else "+y")
        self.pocket = Extrude(Sketch.rect(46 * mm, 37.5 * mm).on(self.joint), 7.5 * mm, cut=True)
        self.bore_a_at = Datum.frame(at=(-11 * mm, s * 7.5 * mm, 79 * mm), normal="-y" if s > 0 else "+y")
        self.bore_a = Holes(16 * mm, depth=15 * mm).through(self.bore_a_at)


__main_part__ = HalfTry
