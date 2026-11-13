"""The probe's plotter with its pen axis 12mm lower, flat and nested (A1 Task 10): X's pen meets Y's deck. Only the
two axes' rectangle is declared."""
from aicad import Pose, deg, mm
from aicad.kits import mech
from aicad.parts import Foot

from lib.axis import PAPER_Z, BedAxis, PenAxis, Place
from lib.controller import Controller
from lib.naxis import NBedAxis, NPenAxis
from parts.nplotter import NPlotter
from parts.plotter import BASE_T, CTL_X, CTL_Y, XO, YO, Y_PLACE, Base, Plotter

DROP = 12 * mm


def _common(self):
    self.base = Base()
    self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (-245 * mm, 211 * mm)
                                        for y in (-270 * mm, 0 * mm, 266 * mm)])
    self.ctl = Controller(self, "ctl", CTL_X, CTL_Y)


class LowFlat(Plotter):
    def build(self):
        _common(self)
        self.xa = PenAxis(self, "x", Place(XO, YO, PAPER_Z - DROP), self.x_travel, self.lift)
        self.ya = BedAxis(self, "y", Y_PLACE, self.y_travel)

    def checks(self):
        yield mech.turns_ok(self, [self.xa.slide(), self.ya.slide()])


class LowNest(NPlotter):
    def build(self):
        _common(self)
        self.x = NPenAxis(pos=self.x_travel, lift=self.lift).at(XO, YO, PAPER_Z - DROP)
        self.y = NBedAxis(pos=self.y_travel).at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns_ok(self, [self.x.travel, self.y.travel])


__main_part__ = None
