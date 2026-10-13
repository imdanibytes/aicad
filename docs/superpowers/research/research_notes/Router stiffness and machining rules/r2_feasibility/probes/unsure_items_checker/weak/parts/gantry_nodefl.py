"""Checker: parts/gantry.py's holds case without deflection= (the investigator says it passes only with
fixity-decides).

    aicad build parts/gantry_nodefl.py --checks
"""
from aicad import *

from parts.gantry import Gantry


class NoDefl(Gantry):
    def checks(self):
        load = Load(self.beam.slot_nx1, (0 * N, 30 * N, 0 * N), moment=(-30 * N * self.tip_h, 0 * N * m, 0 * N * m))
        yield holds(self.up_l, self.br_l, self.nut_l, self.beam, self.nut_r, self.br_r, self.up_r, loads=[load],
                    supports=[Support(self.up_l.foot, "fixed"), Support(self.up_r.foot, "fixed")])


__main_part__ = NoDefl
