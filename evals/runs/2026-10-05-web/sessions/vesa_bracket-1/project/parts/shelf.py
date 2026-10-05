"""The user's shelf: 18mm plywood (given), as a context part. It is not made
here: the one piece of work it needs is the four bolt holes, drilled through it
for the bracket, at the pattern the bracket's flange is tapped to."""
from aicad import M5, Bolt, Box, Holes, Length, Part, check, clearance, mm


class Shelf(Part):
    process = "none"  # the user's own board, drilled by hand
    material = "plywood"
    length: Length = 800 * mm  # assumed: along the wall
    depth: Length = 300 * mm  # assumed: front to back
    thickness: Length = 18 * mm  # given
    fix_dx: Length = 90 * mm  # the bracket's bolts, across
    fix_dy: Length = 34 * mm  # and their two rows, front to back
    pattern_y: Length = 0 * mm  # the pattern's centre from the shelf's middle, toward the back (+y)
    bolt: Bolt = M5

    def build(self):
        self.board = Box(self.length, self.depth, self.thickness)
        # on the underside: n -z, u -x, v +y; the rows sit either side of the pattern's centre
        self.holes = Holes(clearance(self.bolt), at=[
            (u, self.pattern_y + v) for u in (-self.fix_dx / 2, self.fix_dx / 2)
            for v in (-self.fix_dy / 2, self.fix_dy / 2)]).through(self.board.bottom)
        self.port("fixings", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.port("underside", self.board.bottom)

    def checks(self):
        yield check("the shelf is 18mm plywood, as given", self.thickness == 18 * mm)


__main_part__ = Shelf
