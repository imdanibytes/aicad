"""The oil pressure switch: a bought 0.3 bar warning-lamp switch, M12x1.5 into the gallery boss, a 24mm hex and its
insulated body with one spade terminal. Its own axes: the hex's seating face at z 0, the thread along -z (into the
block), the body along +z."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

THREAD_D = 12.0
THREAD_L = 10.0
HEX_AF = 24.0
HEX_H = 8.0


class OilPressureSwitch(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.spigot = Cylinder(THREAD_D / 2 * mm, THREAD_L * mm).at(0 * mm, 0 * mm, -THREAD_L * mm)
        self.hex = Extrude(Sketch.polygon(6, across_flats=HEX_AF * mm), HEX_H * mm)
        self.body = Cylinder(10 * mm, 16 * mm).at(0 * mm, 0 * mm, HEX_H * mm)
        self.terminal = Cylinder(3 * mm, 8 * mm).at(0 * mm, 0 * mm, (HEX_H + 16) * mm)
        self.port("seat", self.hex.start)

    @property
    def designation(self) -> str:
        return "oil pressure switch, M12x1.5, 0.3 bar, normally closed, one 6.3mm spade"
