"""The smallest case of #311: two links on one pin. The upper link is from z 8 to 14mm; pins of 14, 9 and 7mm start at z 0, so
the last one never reaches it. All three pass."""
import sys
from aicad import Assembly, Box, Cylinder, Holes, Length, Part, build, deg, mm
from aicad.kits import mech
class Link(Part):
    material = "aluminium_6061"
    z: Length = 0*mm
    def build(self):
        self.body = Box(100*mm, 20*mm, 6*mm).at(0*mm, 0*mm, self.z)
        self.hole = Holes(8.2*mm, at=[(-40*mm, 0*mm)]).through(self.body.top)
class Pin(Part):
    material = "aluminium_6061"
    length: Length = 14*mm
    def build(self):
        self.body = Cylinder(4*mm, self.length)
class Joint(Assembly):
    reach: Length = 14*mm
    def build(self):
        self.low = Link()
        self.high = Link(z=8*mm)
        self.pin = Pin(length=self.reach).at(-40*mm, 0*mm, 0*mm)
        self.arm = mech.Linkage(self.low, [mech.LinkPin("p", self.low, (-40, 0), self.high, (-40, 0), d=8*mm, bolt=self.pin)],
                                drive="p", range=(0*deg, 40*deg), at=0*deg, guess={self.high: (0, 0, 0*deg)})
        self.arm.place()
    def checks(self):
        yield mech.turns_ok(self, self.arm)
for r in (14, 9, 7):
    x = build(Joint(reach=r*mm), level="heavy")
    print({n.path if hasattr(n,"path") else n for n in ()} or "", r, x.ok, [(c.name, c.status, c.message[:150]) for c in x.checks], [str(d)[:200] for d in getattr(x, "diagnostics", [])])
