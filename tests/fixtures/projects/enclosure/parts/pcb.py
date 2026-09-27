"""A circuit board: the child part that lives in its own file."""
from aicad import Box, Length, Part, mm


class Pcb(Part):
    thickness: Length = 1.6 * mm

    def build(self):
        self.board = Box(40 * mm, 25 * mm, self.thickness)
        self.port("bottom", self.board.bottom)
