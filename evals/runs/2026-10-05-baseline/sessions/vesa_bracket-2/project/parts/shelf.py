"""The shelf the bracket hangs from, as a plywood board: a context part (a
wall, a stud or a shelf modelled only to show where the object goes), not made.
18mm plywood (given); 600 x 300mm is assumed."""
from aicad import Box, Length, Part, mm


class Shelf(Part):
    process = "none"
    material = "plywood"
    width: Length = 600 * mm
    depth: Length = 300 * mm
    thick: Length = 18 * mm  # given

    def build(self):
        self.board = Box(self.width, self.depth, self.thick)
        self.port("underside", self.board.bottom)  # the bracket hangs from here (a context part: no load stated)

    def checks(self):
        yield from ()


__main_part__ = Shelf
