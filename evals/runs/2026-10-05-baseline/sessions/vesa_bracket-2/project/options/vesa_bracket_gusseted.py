"""Option B of the VESA bracket: the same L with two 8mm triangular gussets in
the bend, 40mm each way, at x = +-20mm (clear of the wood screws' heads at
x = +-40mm). Kept out of parts/ (aicad test builds every file there); built
only by `aicad compare`. See vesa_bracket.py, "Options considered"."""
from aicad import Datum, Extrude, Sketch, mm
from parts.bracket import VesaBracket


class GussetedBracket(VesaBracket):
    def build(self):
        super().build()
        run = 40 * mm
        t = self.thick
        for i, x in enumerate((-20 * mm, 20 * mm)):
            plane = self.add(f"gusset_plane_{i}", Datum.frame(at=(x - t / 2, 0 * mm, 0 * mm), normal="+x"))
            self.add(f"gusset_{i}", Extrude(Sketch.polygon(points=[(t, -t), (t, -t - run), (t + run, -t)]).on(plane), t))


__main_part__ = GussetedBracket
