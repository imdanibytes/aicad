"""A cylinder's moving set: its connecting rod (`RodSet`) and its piston (`PistonSet`), one sub-assembly (GitHub #44).
One class placed four times, each at its cylinder's x (`parts/engine.py`); the rod and the piston are links of the
engine's `cycle` linkage, nested here: this build places them where the cycle's solve stands them at `crank_angle`
(the engine's checks the two agree: `linkage-pose`), in the cylinder's plane (its own y and z the engine's), turned
onto the engine's x.

The pose is the kit's in-line slider-crank (`mech.slider_crank`, the one copy of its closed form; the crank about +x,
its pin `throw` from +z at crank 0, the bore along the plane's v: the engine's z): the big end on the crank pin, the
rod turned from +z toward the piston, the piston on the bore's line (y 0), unturned."""
from aicad import Angle, Assembly, deg, mm
from aicad.kits import mech
from model.dims import CRANK_R, ROD_LEN
from model.pistons.assembly import PistonSet
from model.rods.assembly import RodSet


class PistonAndRod(Assembly):
    throw: Angle = 0 * deg        # its crank pin's angle from +z at crank 0 (model/dims.py's THROW)
    crank_angle: Angle = 0 * deg  # the engine's crank angle it is built at

    def build(self):
        self.rod = RodSet()
        self.piston = PistonSet()
        for link, (u, v, turn) in zip((self.rod, self.piston), mech.slider_crank(
                self.crank_angle, crank=CRANK_R * mm, rod=ROD_LEN * mm, along=(0, 1), throw=self.throw)):
            link.at(0 * mm, u * mm, v * mm, turn=turn * deg, axis="+x")
        self.port("crown", self.piston.crown)
