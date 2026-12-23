"""The fridge's bodies. x across it, y from the door to the back, z up; mm. The cabinet stands on z = 0, its door's
inside at y = 0."""
from aicad import Box, Cylinder, Extrude, Fillet, Part, Sketch, Spine, Sweep, mm
from refrigeration import Coil, Compressor

WIDE, DEEP, HIGH = 600, 560, 850
WALL = 50  # of foam
BAY_DEEP, BAY_HIGH = 230, 210  # the compressor's place, low at the back


class Cabinet(Part):
    """The foamed cabinet, skins and all, as one body."""

    material = "pu_foam"
    process = "none"

    def build(self):
        self.body = Box(WIDE * mm, DEEP * mm, HIGH * mm).at(0 * mm, DEEP / 2 * mm, 0 * mm)
        tall = HIGH - BAY_HIGH - 2 * WALL
        self.inside = Extrude(Sketch.rect((WIDE - 2 * WALL) * mm, tall * mm).on(
            self.body.front, offset=(0 * mm, (BAY_HIGH + WALL + tall / 2 - HIGH / 2) * mm)), (DEEP - WALL) * mm, cut=True)
        self.bay = Extrude(Sketch.rect((WIDE - 40) * mm, BAY_HIGH * mm).on(
            self.body.back, offset=(0 * mm, (BAY_HIGH - HIGH) / 2 * mm)), BAY_DEEP * mm, cut=True)


class DoorPanel(Part):
    material = "pu_foam"
    process = "none"

    def build(self):
        self.body = Box(WIDE * mm, 55 * mm, (HIGH - 10) * mm)
        self.handle = Box(24 * mm, 30 * mm, 300 * mm).at((WIDE / 2 - 50) * mm, -42.5 * mm, 380 * mm)


class Shelf(Part):
    material = "stainless_302"
    process = "none"

    def build(self):
        self.body = Box(496 * mm, 380 * mm, 4 * mm)


def serpentine(wide: float, high: float, rows: int) -> list:
    """Up the back in `rows` level runs, from the bottom left."""
    out = []
    for k in range(rows):
        z, ends = high * k / (rows - 1), (-wide / 2, wide / 2)
        out += [(x * mm, 0 * mm, z * mm) for x in (ends if k % 2 == 0 else ends[::-1])]
    return out


class Evaporator(Coil):
    """A tube on a plate, on the inside's back wall."""

    material = "aluminium_6061"
    process = "none"

    def build(self):
        self.plate = Box(440 * mm, 3 * mm, 400 * mm).at(0 * mm, 3.5 * mm, 0 * mm)
        self.tube = Sweep(Sketch.circle(4 * mm), Spine.lines(
            [(x, y, z + 30 * mm) for x, y, z in serpentine(380, 340, 8)], bend=20 * mm))
        self.circuit()


class Condenser(Coil):
    """A bare tube up the outside of the back."""

    material = "steel"
    process = "none"
    passes = 30.0

    def build(self):
        self.tube = Sweep(Sketch.circle(3 * mm), Spine.lines(serpentine(500, 540, 16), bend=16 * mm))
        self.circuit()


class HermeticCompressor(Compressor):
    """The compressor's can, solid here: its weight stands for the pump and the motor in it."""

    material = "steel"
    process = "none"

    def build(self):
        self.can = Cylinder(60 * mm, 110 * mm).at(0 * mm, 0 * mm, 12 * mm)
        self.dome = Fillet(35 * mm, edges_of=self.can.top)
        self.foot = Box(190 * mm, 110 * mm, 12 * mm)
        self.circuit()


