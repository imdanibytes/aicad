"""The basket: a stainless filter cup in the portafilter's bore, with a field of fine holes in its floor."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

from model.portafilter.dims import BASKET_D, BORE_DEPTH

WALL = 0.8


class Basket(Part):
    process = "none"      # bought: a precision-made 58mm basket
    material = "stainless_316"

    def build(self):
        self.cup = Cylinder(BASKET_D / 2 * mm, BORE_DEPTH * mm).at(0 * mm, 0 * mm, -BORE_DEPTH * mm)
        self.cavity = Extrude(Sketch.circle((BASKET_D / 2 - WALL) * mm).on(self.cup.end), (BORE_DEPTH - WALL) * mm,
                              cut=True)
