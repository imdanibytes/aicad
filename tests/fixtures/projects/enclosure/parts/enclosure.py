"""The root part: a floor with bolt holes, a lid (same file) and a board
(imported from a sibling file). Two parts are defined here, so
`__main_part__` picks the root."""
from aicad import M3, Bolt, Box, Holes, Length, Part, clearance, mate, mm
from parts.pcb import Pcb


class Lid(Part):
    thickness: Length = 2 * mm

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, self.thickness)
        self.port("underside", self.plate.bottom)


class Enclosure(Part):
    wall: Length = 2 * mm
    bolt: Bolt = M3

    def build(self):
        self.floor = Box(60 * mm, 40 * mm, self.wall)
        self.holes = Holes(clearance(self.bolt), at=[(-25 * mm, 0 * mm), (25 * mm, 0 * mm)]).through(self.floor.top)
        self.port("top", self.floor.top)
        self.lid = Lid()
        self.pcb = Pcb()
        mate(self.top, self.pcb.bottom)


__main_part__ = Enclosure
