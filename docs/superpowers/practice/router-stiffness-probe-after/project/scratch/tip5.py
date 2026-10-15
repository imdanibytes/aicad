from aicad import *
from aicad.kits import mech
from aicad.parts import EndMillSpec, cutting_force, EndMill, Spindle
from parts.router import Router as R0

STUB = EndMillSpec(name="STUB_1_4", shank=6.35*mm, d=6.35*mm, flute_l=9.525*mm, oal=38.1*mm, flutes=2,
                   source="assumed: a 1/4in two-flute stub end mill, 3/8in flutes, 1-1/2in overall")
AL = cutting_force("aluminium_6061", EndMill(spec=STUB), fz=0.07*mm, ap=3*mm, ae=0.3*mm,
                   spindle=Spindle("DC52_500W", nose=45*mm))

class Router(R0):
    end_mill: EndMillSpec = STUB
    def checks(self):
        yield from super().checks()
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        t, w = self.x.cutter.tip, self.y.spoil
        yield mech.tip_ok(t, w, load=30*N, within=0.1*mm, by=[x, y, z], name="wood")
        yield mech.tip_ok(t, w, load=10*N, within=0.025*mm, by=[x, y, z], name="alu10")
        yield mech.tip_ok(t, w, load=AL, within=0.025*mm, by=[x, y, z], name="alucut")

__main_part__ = Router
