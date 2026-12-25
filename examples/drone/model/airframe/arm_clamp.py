"""Half of the clamp that holds an arm between the plates: two make one, face to face round the tube."""
from aicad import M3, Datum, Extrude, Holes, Part, Sketch, hole, mm, xyz
from model.dims import CLAMP_IN, CLAMP_OUT, CLAMP_SCREWS, CLAMP_W, GAP, SPLIT, TUBE_OD


class ArmClamp(Part):
    """The lower half, its groove upward; the upper one is the same part turned over. Tightening the plates' screws closes
    the two on the tube before they touch each other."""

    def build(self):
        length = CLAMP_OUT - CLAMP_IN
        self.floor = Datum.frame(at=((CLAMP_IN + length / 2) * mm, 0 * mm, -GAP / 2 * mm))
        self.block = Extrude(Sketch.rect(length * mm, CLAMP_W * mm).on(self.floor), (GAP / 2 - SPLIT) * mm)
        self.end = Datum.frame(at=(CLAMP_OUT * mm, 0 * mm, 0 * mm), normal="+x")
        self.groove = Extrude(Sketch.circle(TUBE_OD / 2 * mm).on(self.end), length * mm, cut=True)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=y * mm) for x, y in CLAMP_SCREWS]).through(self.block.start)
        self.port("plate", self.block.start)  # the plate it lies on
