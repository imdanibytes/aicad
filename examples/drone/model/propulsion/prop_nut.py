"""The nut that holds a propeller on its motor's adapter; it comes with the motor."""
from aicad import Extrude, Part, Sketch, g, mm


class PropNut(Part):
    process, material = "none", "aluminium_6061"
    weighs = 3 * g           # of the motor's 64g (assumed)
    designation = "propeller nut, M6, with the motor"

    def build(self):
        self.body = Extrude(Sketch.circle(5 * mm).on(self.origin), 7 * mm)
        self.bore = Extrude(Sketch.circle(3 * mm).on(self.body.end), 7 * mm, cut=True)
        self.port("foot", self.body.start)
