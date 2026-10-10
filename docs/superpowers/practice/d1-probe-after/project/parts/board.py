"""The control board (a bought-in 40 x 30mm FR4 stand-in) and its cover (PETG)."""
from aicad import M3, Box, Chamfer, Cylinder, Datum, Holes, Length, Part, Shell, hole, min_wall, mm, xyz
from parts.frame import BOARD_HOLES


class ControlBoard(Part):
    """A 40 x 30 x 1.6mm board (assumed: 34 x 24mm M3 holes, 6mm of components on top), built lying flat: x across
    its 40mm, y across its 30mm, components up +z."""

    process = "none"
    material = "fr4"

    def build(self):
        self.board = Box(40 * mm, 30 * mm, 1.6 * mm)
        self.holes = Holes(hole.clearance(M3, "close"), at=[xyz(x=u, y=v) for u, v in BOARD_HOLES]).through(self.board.top)
        self.components = Box(34 * mm, 24 * mm, 6 * mm).on(self.board.top)
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")


class Cover(Part):
    """The cover (PETG), printed back wall down: a 64 x 44 x 13.5mm shell open toward the frame, a boss in each
    side holding an M3 down into an insert in the frame's spine."""

    def build(self):
        self.body = Box(64 * mm, 44 * mm, 13.5 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.body.bottom)
        floor = self.cavity.inner(self.body.bottom)
        self.bosses = Cylinder(3.5 * mm, 11.5 * mm).on(floor).at_each([xyz(x=sx * 26 * mm, y=0 * mm) for sx in (-1, 1)])
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=sx * 26 * mm, y=0 * mm) for sx in (-1, 1)]).through(
            self.body.bottom)
        self.port("seat", self.cavity.rim)

    def checks(self):
        yield min_wall()


__main_part__ = Cover
