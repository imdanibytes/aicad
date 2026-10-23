"""Scratch: where does each axis hit a hard stop? An extended slide over the built router, turns on it alone."""
from aicad import *
from aicad.kits import mech
from parts.router import Router


class _S(Router):
    lim_y: Length = 160 * mm
    lim_x: Length = 160 * mm
    lim_z: Length = 50 * mm

    def build(self):
        super().build()
        if self.WHICH == "y":
            self.ey = mech.Slide(self.y.plate, along="+y", range=(-self.lim_y, self.lim_y), at=0 * mm,
                                 carried=[self.y.carriages, self.y.nut, self.y.spoil])
        elif self.WHICH == "x":
            self.ex = mech.Slide(self.x.plate, along="+x", range=(-self.lim_x, self.lim_x), at=0 * mm,
                                 carried=[self.x.carriages, self.x.nut, self.x.z, self.x.riser, self.x.mast],
                                 chains=[self.x.chain])

    def checks(self):
        if self.WHICH == "y":
            yield mech.turns(self, self.ey)
        elif self.WHICH == "x":
            yield mech.turns(self, self.ex)


class StopsY(_S):
    WHICH = "y"


class StopsX(_S):
    WHICH = "x"


__main_part__ = StopsY
