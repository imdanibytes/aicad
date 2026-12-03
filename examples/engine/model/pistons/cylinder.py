"""A cylinder's moving set: its connecting rod (`RodSet`) and its piston (`PistonSet`), one sub-assembly (GitHub #44).
One class placed four times, each at its cylinder's x (`parts/engine.py`); the rod and the piston are links of the
engine's `cycle` linkage, nested here: this build places them where the cycle's solve stands them at `crank_angle`
(the engine's checks the two agree: `linkage-pose`), in the cylinder's plane (its own y and z the engine's), turned
onto the engine's x.

The pose is the in-line slider-crank's closed form (the crank about +x, its pin `throw` from +z at crank 0): the big
end on the crank pin at (-R sin a, R cos a), a = crank + throw; the rod from it to the piston, turned asin(u / L) from
+z; the piston on the bore's line (y 0) at the pin's height plus sqrt(L² - u²), unturned."""
import math

from aicad import Angle, Assembly, deg, mm
from model.dims import CRANK_R, ROD_LEN
from model.pistons.assembly import PistonSet
from model.rods.assembly import RodSet


def slider_crank(crank: float, throw: float) -> tuple:
    """`((u, v, turn), (u, v, turn))`: the rod's and the piston's poses (mm, mm, deg) in the cylinder's plane (u the
    engine's y, v its z) at crank angle `crank` (deg) for a pin `throw` (deg) from +z at crank 0."""
    a = math.radians(crank + throw)
    u, v = -CRANK_R * math.sin(a), CRANK_R * math.cos(a)
    return (u, v, math.degrees(math.asin(u / ROD_LEN))), (0.0, v + math.sqrt(ROD_LEN ** 2 - u ** 2), 0.0)


class PistonAndRod(Assembly):
    throw: Angle = 0 * deg        # its crank pin's angle from +z at crank 0 (model/dims.py's THROW)
    crank_angle: Angle = 0 * deg  # the engine's crank angle it is built at

    def build(self):
        self.rod = RodSet()
        self.piston = PistonSet()
        for link, (u, v, turn) in zip((self.rod, self.piston),
                                      slider_crank(self.crank_angle.value, self.throw.value)):
            link.at(0 * mm, u * mm, v * mm, turn=turn * deg, axis="+x")
        self.port("crown", self.piston.crown)
