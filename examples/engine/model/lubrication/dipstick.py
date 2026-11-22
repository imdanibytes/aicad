"""The dipstick and its tube: an 8mm steel tube down the intake side past the block's skirt, bent in through the
sump's wall under the oil's level, and the dipstick (a 4mm rod with a handle) in it. In the engine's axes."""
from aicad import Cylinder, Part, Sketch, Spine, Sweep, mm

from model.lubrication.dims import DIPSTICK_X
from model.lubrication.sump import DIP_Z, WALL_Y

TUBE_Y = 104.0          # outside the skirt's 92.5 and the block's side bosses
TUBE_TOP = 40.0
TUBE_END_Y = WALL_Y - 12.0   # its end inside the sump
BEND = 20.0


def path(top=TUBE_TOP, end=TUBE_END_Y) -> list:
    return [(DIPSTICK_X * mm, TUBE_Y * mm, top * mm), (DIPSTICK_X * mm, TUBE_Y * mm, DIP_Z * mm),
            (DIPSTICK_X * mm, end * mm, DIP_Z * mm)]


class DipstickTube(Part):
    process = "none"
    material = "steel"

    def build(self):
        spine = Spine.lines(path(), bend=BEND * mm)
        self.tube = Sweep(Sketch.circle(5 * mm), spine)
        self.bore = Sweep(Sketch.circle(4 * mm), spine, cut=True)

    @property
    def designation(self) -> str:
        return "dipstick tube, Ø10 x 1 steel"


class Dipstick(Part):
    process = "none"
    material = "steel"

    def build(self):
        spine = Spine.lines(path(TUBE_TOP + 1.0, TUBE_END_Y + 4.0), bend=BEND * mm)
        self.rod = Sweep(Sketch.circle(2 * mm), spine)
        self.handle = Cylinder(10 * mm, 12 * mm).at(DIPSTICK_X * mm, TUBE_Y * mm, (TUBE_TOP + 1.0) * mm)

    @property
    def designation(self) -> str:
        return "dipstick"
