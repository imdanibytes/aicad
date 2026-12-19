"""A knob for a 6mm D-shaft: revolved body, 18 grip ribs, a D bore with a press fit, a pointer mark."""
from aicad import Chamfer, Datum, Extrude, Length, Part, Revolve, Sketch, check, fit, min_wall, mm, polar


class Knob(Part):
    radius: Length = 15 * mm
    height: Length = 16 * mm
    top_round: Length = 2 * mm
    shaft: Length = 6 * mm
    flat: Length = 5.5 * mm  # across the flat of a 6mm D-shaft
    bore_depth: Length = 12 * mm
    RIBS = 18

    def build(self):
        r, h, c = self.radius, self.height, self.top_round
        self.axial = Datum.axial("+z")
        section = (Sketch.path().line_to((r, 0 * mm)).line_to((r, h - c))
                   .arc_to((r - c, h), center=(r - c, h - c), key="round")
                   .line_to((0 * mm, h)).close())
        self.body = Revolve(section.on(self.axial))
        self.ribs = Extrude(Sketch.rect(2 * mm, 1.6 * mm).at_each(polar(self.RIBS, r)), h - c)
        self.allow("potential-overhang", reason="the blind bore's roof prints as a short bridge")
        bore = Sketch.d_shape(fit(self.shaft, "press"), self.flat)
        self.bore = Extrude(bore.on(self.body.side[0]), self.bore_depth, cut=True)
        self.pointer = Extrude(Sketch.rect(7 * mm, 1.2 * mm).on(self.body.side[3], offset=(8.5 * mm, 0 * mm)),
                               0.6 * mm, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side[0])

    def checks(self):
        yield min_wall()
        yield check("the bore stays blind", self.bore_depth < self.height - 2 * mm)
        yield check("the pointer leaves the top solid", 0.6 * mm < self.height - self.bore_depth)
        yield check("the bore leaves a wall round it", self.radius - self.shaft / 2 >= 1.2 * mm)


__main_part__ = Knob
