"""The thermostat: a bimetal thermal cut-out clamped under the boiler's shell; it opens the element's circuit at
its setting (the brew temperature's upper limit). Drawn with its origin on the top of the disc (the boiler's side),
z up; the assembly puts it under the shell."""
from aicad import A, Cylinder, Datum, Part, Power, mm

HEIGHT = 30.0
RATING = 10.0
SET_POINT = 125.0    # deg C: the brew temperature with the steam's, a cut-out for an overheated boiler (assumed)


class Thermostat(Part):
    process = "none"      # bought
    class_ii = True       # a plastic body: double insulated, so no earth lug
    material = "pa66"

    def build(self):
        self.disc = Cylinder(12 * mm, HEIGHT * mm).at(0 * mm, 0 * mm, -HEIGHT * mm)
        self.line_frame = Datum.frame(at=(-4 * mm, 0 * mm, -HEIGHT * mm), normal="-z")
        self.load_frame = Datum.frame(at=(4 * mm, 0 * mm, -HEIGHT * mm), normal="-z")
        self.port("line", self.line_frame, power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                                            source="a pass-through: its contacts carry the load"))
        self.port("load", self.load_frame, power=Power.out(None, RATING * A, passes="line", ac=True,
                                                           source="a thermal cut-out's contacts, 10A at 250V"))
