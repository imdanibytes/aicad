"""The user's pegboard, as context: a hardboard sheet with the usual quarter-inch holes an inch apart.
Not made (process none); it is here so the holder's pegs can be checked against the holes they go through."""
from aicad import Box, Holes, Length, Part, inch, mm


THICKNESS = 0.125 * inch  # assumed: 1/8in hardboard (the common one)
HOLE = 0.25 * inch  # given: quarter-inch holes
PITCH = 1 * inch  # given: an inch apart
ROWS = 5  # holes up (z)


class Pegboard(Part):
    process = "none"
    material = "hardboard"
    thickness: Length = THICKNESS
    cols: int = 11  # holes across (y)
    rows: int = ROWS
    hole: Length = HOLE
    pitch: Length = PITCH

    def build(self):
        w, h = self.cols * self.pitch, self.rows * self.pitch
        # modelled as it hangs: thickness along x, its front face (+x) at x = +t/2 before it is placed
        self.sheet = Box(self.thickness, w, h)
        pts = [((i - (self.cols - 1) / 2) * self.pitch, (j - (self.rows - 1) / 2) * self.pitch)
               for i in range(self.cols) for j in range(self.rows)]
        self.holes = Holes(self.hole, at=pts).through(self.sheet.right)
        self.port("front", self.sheet.right)
        self.port("back", self.sheet.left)
        self.port("hole_walls", self.holes.wall)  # the round walls of every hole: where a peg rests


__main_part__ = Pegboard
