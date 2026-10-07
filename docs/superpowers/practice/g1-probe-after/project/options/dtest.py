"""Does a 5mm D-shaft (flat 4.5mm across) fit the bore the example draws? A probe, not a design."""
from aicad import Assembly, Extrude, Part, Sketch, fit, mm, no_interference, check


class Hub(Part):
    def build(self):
        self.disc = Extrude(Sketch.circle(8 * mm), 6 * mm)
        self.bore = Extrude(Sketch.d_shape(fit(5 * mm, "clearance"), 4.5 * mm + (fit(5 * mm, "clearance") - 5 * mm)).on(self.disc.end), cut=True)


class Shaft(Part):
    def build(self):
        self.rod = Extrude(Sketch.d_shape(5 * mm, 4.5 * mm), 10 * mm)


class T(Assembly):
    def build(self):
        self.hub = Hub()
        self.shaft = Shaft()

    def checks(self):
        yield no_interference(self.hub, self.shaft)


__main_part__ = T
