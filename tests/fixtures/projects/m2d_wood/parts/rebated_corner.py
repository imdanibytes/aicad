"""A rebated box corner, for the M2d Task 2 renders: an 18mm front with a
rebate at its end, and an 18mm side whose end sits in it, overlapping by
`wood.rebate_depth(18mm)` (9mm)."""
from aicad import Assembly, Box, Length, Part, deg, mm
from aicad.kits import wood

T = 18 * mm
DEPTH = wood.rebate_depth(T)


class Plank(Part):
    process = "none"
    material = "plywood"
    length: Length = 160 * mm

    def build(self):
        self.board = Box(self.length, T, 120 * mm)


class RebatedCorner(Assembly):
    def build(self):
        self.front = Plank()
        # the side, turned to run along y, its 18mm across x at front's -x end, its end DEPTH into front
        self.side = Plank(length=100 * mm).at(-80 * mm + T / 2, T / 2 - DEPTH + 50 * mm, 0 * mm, turn=90 * deg)
        self.corner = wood.rebate(self.front, self.side, reason="a hand-tool corner in plywood")
