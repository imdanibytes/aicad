from aicad import *
from aicad.kits import mech
from aicad.parts import EndMillSpec
from parts.router import Router as R0

STUB = EndMillSpec(name="STUB_1_4", shank=6.35*mm, d=6.35*mm, flute_l=9.525*mm, oal=38.1*mm, flutes=2,
                   source="assumed: a 1/4in two-flute stub end mill, 3/8in flutes, 1-1/2in overall (a catalogue size of the stub-length families; unchecked)")

class Router(R0):
    end_mill: EndMillSpec = STUB
    def checks(self):
        yield from super().checks()
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, within=0.1*mm, by=[x, y, z], name="wood")

__main_part__ = Router
