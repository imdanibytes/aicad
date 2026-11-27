"""The top cover: a stainless sheet with the opening the tank lifts out through."""
from aicad import Extrude, Part, Sketch, mm, xyz

from model.dims import D, SHEET, TANK_D, TANK_W, TANK_Y, W


class TopCover(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        self.sheet = Extrude(Sketch.rect(W * mm, D * mm), SHEET * mm)
        # the tank's opening: the tank's outside and a millimetre each side
        self.opening = Extrude(Sketch.rect((TANK_W + 2) * mm, (TANK_D + 2) * mm).on(
            self.sheet.end, offset=xyz(x=0 * mm, y=TANK_Y * mm)), SHEET * mm, cut=True)
