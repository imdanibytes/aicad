"""The shaft collar on its 12mm steel shaft, with the pulley it stops: the
context that shows the collar doing its job, and measures the collar's bore
on the shaft. The shaft and the pulley are context parts (the user's, not
made here): the shaft is bar, the pulley a plain disc with a bore, both
only to put the collar's loads, fit and section in view.

The pulley rests on the collar's top face: the collar's `thrust` port
(`load="down"`, the pulley's push) and the pulley's `seat` (`load="up"`, the
collar's push back on it) are the same interface from either side. The
collar's bore is a slide-on fit on the shaft, 0 to 29um clear (the bore's H7
over the shaft's h6); the screw then closes the slit and grips.

The clamp screw is a bought-in DIN 7984 M4 x 14 (the collar's bill of
materials), modelled here as a plain stepped revolve so its head bears on
the counterbore's floor (the collar's `clamp_floor` port, whose load the
head puts on it): its 4mm shank is in the 3.3mm tap drill's place where the
thread is, so the screw overlaps the collar's tapped hole by design
(aicad has no threads) and no_interference is not asked of that pair."""
from aicad import Assembly, Cylinder, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, check, fit, gap, joint, mm, no_interference
from parts.shaft_collar import ShaftCollar


class Shaft(Part):
    process = "none"  # bought-in bar: not made here
    material = "steel"
    diameter: Length = 12 * mm  # given
    length: Length = 60 * mm

    def build(self):
        self.bar = Cylinder(self.diameter / 2, self.length)
        self.port("surface", self.bar.side)  # the shaft's surface, which the collar's bore is measured to


class Screw(Part):
    process = "none"  # bought in: DIN 7984 M4 x 14 low-head socket cap screw
    material = "steel"
    d: Length = 4 * mm
    length: Length = 14 * mm
    head_d: Length = 7 * mm
    head_h: Length = 2.8 * mm

    def build(self):
        self.axial = Datum.axial("+z")
        r, h = self.d / 2, self.length
        # the shank up from its tip, the head's underside (a face turned to -z), the head, back down the axis
        profile = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((r, 0 * mm), key="tip").line_to((r, h), key="shank")
                   .line_to((self.head_d / 2, h), key="underside").line_to((self.head_d / 2, h + self.head_h), key="head")
                   .line_to((0 * mm, h + self.head_h), key="top").close(key="axis"))
        self.body = Revolve(profile.on(self.axial))
        self.port("seat", self.body.side["underside"], load="up")  # the collar's counterbore pushes up on the head
        self.port("tip", self.body.side["tip"])  # the screw's tip, whose depth in the tapped hole is measured


class Pulley(Part):
    process = "none"  # context: the user's pulley
    material = "aluminium_6061"
    shaft: Length = 12 * mm
    od: Length = 40 * mm
    width: Length = 15 * mm

    def build(self):
        self.disc = Extrude(Sketch.circle(self.od / 2), self.width)
        self.bore = Holes(fit(self.shaft, "close")).through(self.disc.end)
        self.port("seat", self.disc.start, load="up")  # the collar's face pushes up on its underside


class CollarOnShaft(Assembly):
    def build(self):
        self.shaft = Shaft()
        self.collar = ShaftCollar().at(0 * mm, 0 * mm, 25 * mm)
        self.pulley = Pulley()
        self.screw = Screw()
        joint(self.collar.thrust, self.pulley.seat)
        joint(self.collar.clamp_floor, self.screw.seat)

    def checks(self):
        yield no_interference(self.collar, self.shaft)
        yield no_interference(self.pulley, self.shaft)
        yield no_interference(self.pulley, self.collar)
        yield gap(self.collar.bore, self.shaft.surface, at_most=0.01 * mm)  # the bore's 5um on the radius
        yield gap(self.pulley.seat, self.collar.thrust, at_most=0.01 * mm)  # the pulley rests on the collar
        # the screw's tip from the slit's far wall, where the tapped hole starts: 1.5 to 2 times its diameter of thread
        yield gap(self.collar.slit_wall, self.screw.tip, at_least=1.5 * self.screw.d, at_most=2 * self.screw.d)


__main_part__ = CollarOnShaft
