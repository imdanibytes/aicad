"""A control knob with a D-shaft bore (a 6mm shaft with its flat at
4.5mm) as a press fit, and a pointer pip on top (Tier 1 practice, redone
in M2a: the bore is one `Sketch.d_shape` cut, where only a round hole was
possible)."""
from aicad import Cylinder, Extrude, Length, Part, Sketch, check, min_wall, mm


class Knob(Part):
    process = "fdm"
    material = "pla"
    diameter: Length = 30 * mm
    height: Length = 16 * mm
    bore_depth: Length = 12 * mm

    def build(self):
        self.body = Cylinder(self.diameter / 2, self.height)
        self.bore = Extrude(Sketch.d_shape(6 * mm, 4.5 * mm).on(self.body.bottom), self.bore_depth, cut=True)
        self.pointer = Cylinder(1.25 * mm, 1 * mm).on(self.body.top, offset=(self.diameter / 2 - 3 * mm, 0 * mm))

    def checks(self):
        yield min_wall()
        yield check("the bore stays blind", self.bore_depth < self.height)
