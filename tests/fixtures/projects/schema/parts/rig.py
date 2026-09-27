"""The schema fixture: a thin plate (a thin-wall warning), an allow that
suppresses nothing (unused-allow info), two unmated children that overlap
(a failed no_interference, a volume), and a failed custom check."""
from aicad import Box, Length, Part, check, min_wall, mm, no_interference
from parts.block import Block


class Long(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 10 * mm)


class Rig(Part):
    reach: Length = 3 * mm

    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 0.5 * mm)
        self.allow("potential-overhang", reason="printed flat")
        self.a = Block()
        self.b = Long()

    def checks(self):
        yield min_wall()
        yield no_interference(self.a, self.b)
        yield check("screw reach", self.reach >= 4 * mm, measured=self.reach, expected=">= 4mm")


__main_part__ = Rig
