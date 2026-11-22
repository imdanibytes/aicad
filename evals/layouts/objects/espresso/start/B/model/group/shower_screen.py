"""The shower screen: a thin stainless disc with a field of small holes that spreads the water over the coffee."""
from aicad import Extrude, Holes, Part, Sketch, mm, polar

from model.group.dims import SCREEN_D, SCREEN_T


class ShowerScreen(Part):
    process = "cut"       # laser cut from stainless sheet
    material = "stainless_316"

    def build(self):
        self.disc = Extrude(Sketch.circle(SCREEN_D / 2 * mm), SCREEN_T * mm)
        self.holes = Holes(1.3 * mm, SCREEN_T * mm, at=[xyz for ring in (polar(6, 6 * mm), polar(12, 12 * mm),
                                                                          polar(18, 18 * mm), polar(24, 24 * mm))
                                                         for xyz in ring]).through(self.disc.end)
