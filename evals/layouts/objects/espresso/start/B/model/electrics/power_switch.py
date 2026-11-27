"""The power switch: a 22mm illuminated rocker switch, 16A, in the front fascia; line and load tabs behind it. Drawn
with its origin on the panel's face, +z out of the panel; it is double insulated (plastic body)."""
from aicad import A, Box, Cylinder, Datum, Part, Power, mm

from model.electrics.dims import PANEL_T, SWITCH_NECK

BODY = (28.0, 28.0, 30.0)
RATING = 16.0


class PowerSwitch(Part):
    process = "none"      # bought
    class_ii = True       # a plastic body: double insulated, so no earth lug
    material = "abs"

    def build(self):
        self.bezel = Cylinder(16 * mm, 4 * mm)
        self.neck = Cylinder(SWITCH_NECK / 2 * mm, PANEL_T * mm).at(0 * mm, 0 * mm, -PANEL_T * mm)
        self.body = Box(BODY[0] * mm, BODY[1] * mm, BODY[2] * mm).at(0 * mm, 0 * mm, -(PANEL_T + BODY[2]) * mm)
        back = -(PANEL_T + BODY[2])
        self.line_frame = Datum.frame(at=(-7 * mm, 0 * mm, back * mm), normal="-z")
        self.load_frame = Datum.frame(at=(7 * mm, 0 * mm, back * mm), normal="-z")
        self.port("line", self.line_frame, power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                                            source="a pass-through: its contacts carry the load"))
        self.port("load", self.load_frame, power=Power.out(None, RATING * A, passes="line", ac=True,
                                                           source="the switch's rating, 16A at 250V"))
