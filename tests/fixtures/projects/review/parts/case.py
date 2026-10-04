"""A fixture for aicad review's webs (1e Decision 35): a case whose floor has two 3mm screw holes 1.4mm
apart, a web no lint sees (thin-wall compares flat faces only), and a lid on its rim. The case's rim
states a load; the lid's seat does not."""
from aicad import Assembly, Box, Holes, Length, Part, Shell, joint, mm


class Case(Part):
    wall: Length = 2.4 * mm

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.cavity = Shell(self.body.top, self.wall)
        self.holes = Holes(3 * mm, at=[(-2.2 * mm, 0 * mm), (2.2 * mm, 0 * mm)]).through(self.body.bottom)
        self.port("rim", self.cavity.rim, load=(0, 0, -1))


class Lid(Part):
    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 3 * mm)
        self.port("seat", self.plate.top)


class Housing(Assembly):
    def build(self):
        self.case = Case()
        self.lid = Lid()
        joint(self.case.rim, self.lid.seat)


__main_part__ = Housing
