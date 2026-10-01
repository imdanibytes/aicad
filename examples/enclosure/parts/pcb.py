"""The circuit board of the enclosure example: 50 x 30 mm, with an M3 mounting
hole in each corner. A bought-in part: `process = "none"` and its own
material, as the fdm-enclosures guide models a board (`aicad guide
fdm-enclosures`)."""
from aicad import M3, Bolt, Box, Holes, Length, Part, clearance, mm


def corners(dx, dy):
    """Four (u, v) offsets on a dx by dy rectangle, centred."""
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"  # bought in, not printed: no printing lints
    material = "fr4"  # defined in project.toml
    width: Length = 50 * mm
    depth: Length = 30 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 43 * mm  # hole centre to hole centre
    hole_dy: Length = 23 * mm
    bolt: Bolt = M3

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(clearance(self.bolt), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # The board is fastened by its holes: the port is the hole pattern, on
        # the underside that rests on the standoffs.
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
