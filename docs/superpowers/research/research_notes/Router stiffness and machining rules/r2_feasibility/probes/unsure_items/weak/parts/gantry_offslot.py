"""R2 feasibility (unsure item 2): a T-nut and its bracket placed off the profile pass screw_fits, reach and
no_interference. The gantry of parts/gantry.py with the left bracket and its T-nut 222.5mm along the bottom slot's u
(+y, across the beam) instead of its v (+x, along it): both float clear of the beam, lined up with each other.

    aicad build parts/gantry_offslot.py --checks
"""
from aicad import *
from aicad.parts import Bracket, TNut

from parts.gantry import L_IN, LEG, Gantry


class OffSlot(Gantry):
    def build(self):
        super().build()

    def checks(self):
        yield screw_fits(M5, 10 * mm, through=self.br_x.holes_a, into=self.nut_x.thread)
        yield reach(self.br_x.holes_a)
        yield no_interference(self.beam, self.nut_x)
        yield no_interference(self.beam, self.br_x)


class OffSlotBuilt(OffSlot):
    def build(self):
        super().build()
        u = -(L_IN + LEG + 2.5 * mm)   # the slot's u, taken for its v (the first try's mistake)
        self.br_x = Bracket("HBLFSN5")
        joint(self.beam.slot_ny0, self.br_x.face_a, offset=(u, 0 * mm, 0 * mm), turn=90 * deg)
        self.nut_x = TNut("HNTT5-5").on(self.beam.slot_ny0, offset=(u, 0 * mm))


__main_part__ = OffSlotBuilt
