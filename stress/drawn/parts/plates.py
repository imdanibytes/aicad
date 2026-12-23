"""Two parts that differ must not get the same drawing: each pair here differs by one number the drawing has to show."""
from aicad import Box, Datum, Extrude, Fillet, Holes, Part, Sketch, mm

__main_part__ = None

EXPECT = {}


class Tilted(Part):
    """A block with a hole leaning 12 degrees from upright in x."""

    process, material = "cnc", "aluminium_6061"
    lean = 0.2126

    def build(self):
        self.body = Box(80 * mm, 50 * mm, 25 * mm)
        self.way = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal=(self.lean, 0, 1))
        self.hole = Extrude(Sketch.circle(4 * mm).on(self.way), 80 * mm, cut=True)


class TiltedMore(Tilted):
    lean = 0.2493


class Pocket(Part):
    """A pocket turned 17 degrees, off centre, with a floor and round corners."""

    process, material = "cnc", "aluminium_6061"
    deep, corner = 9, 4

    def build(self):
        self.body = Box(90 * mm, 60 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 20 * mm).on(self.body.top), self.deep * mm,
                              cut=True)
        s = self.pocket.side
        for i, (a, b) in enumerate((("+u", "+v"), ("+v", "-u"), ("-u", "-v"), ("-v", "+u"))):
            setattr(self, f"round_{i}", Fillet(self.corner * mm, edges_between=(s[a], s[b])))


class PocketDeeper(Pocket):
    deep = 9.5


class PocketCorner(Pocket):
    corner = 4.5


class TiltedHoles(Part):
    """The same leaning hole said with the hole vocabulary."""

    process, material = "cnc", "aluminium_6061"
    lean = 0.2126

    def build(self):
        self.body = Box(80 * mm, 50 * mm, 25 * mm)
        self.way = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal=(self.lean, 0, 1))
        self.hole = Holes(8 * mm, at=[(0 * mm, 0 * mm)]).through(self.way)
