from aicad import *
from aicad.kits import mech
from aicad.parts import ONSRUD_63_620, EndMillSpec
from parts.router import Router as R0

class Router(R0):
    end_mill: EndMillSpec = ONSRUD_63_620
    def checks(self):
        yield from super().checks()
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, within=0.1*mm, by=[x, y, z], name="wood")

__main_part__ = Router
