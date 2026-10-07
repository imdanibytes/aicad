"""A push-on knob for the 6mm D-shaft potentiometer (adapted from examples/knob).

Intake:
- purpose: turn a 6mm D-shaft pot through the lid (given); a printed knob that pushes onto it (given);
- plain or fancy: plain, with 18 grip ribs and a pointer groove (assumed);
- constraints: PETG, 0.4mm nozzle (given: PETG; assumed: nozzle); shaft 6mm with a 4.5mm flat (assumed flat size);
- push fit: the D bore is fit(6mm, "press"): 0.1mm tight on the diameter and the flat (assumed; calibrate [fits] press
  with a coupon). Press interference stated in checks().

Options considered: (a) a D bore printed as modelled with a set-screw: needs a nut trap and a metal screw, more parts;
(b) a plain D bore push fit (chosen: the user asked for push-on, and a D shaft already carries torque).
Print orientation: bottom (the bore's mouth) on the bed; the bore's roof is a 6mm bridge, allowed on the bore only;
0.5mm chamfer round the bed edge."""
from aicad import Chamfer, Datum, Extrude, Length, Part, Revolve, Sketch, check, fit, min_wall, mm, polar


class Knob(Part):
    radius: Length = 11 * mm  # the barrel's; the ribs stand 1mm proud
    height: Length = 15 * mm
    top_round: Length = 2 * mm
    shaft: Length = 6 * mm  # given
    flat: Length = 4.5 * mm  # assumed: across the flat
    bore_depth: Length = 9 * mm
    RIBS = 18

    def build(self):
        r, h, c = self.radius, self.height, self.top_round
        self.axial = Datum.axial("+z")
        section = (Sketch.path().line_to((r, 0 * mm)).line_to((r, h - c))
                   .arc_to((r - c, h), center=(r - c, h - c), key="round").line_to((0 * mm, h)).close())
        self.body = Revolve(section.on(self.axial))
        self.ribs = Extrude(Sketch.rect(2 * mm, 1.6 * mm).at_each(polar(self.RIBS, r)), h - c)
        bore_d = fit(self.shaft, "press")
        bore = Sketch.d_shape(bore_d, self.flat + (bore_d - self.shaft))
        self.bore = Extrude(bore.on(self.body.side[0]), self.bore_depth, cut=True)
        self.allow("potential-overhang", on=self.bore, reason="the blind bore's roof prints as a 6mm bridge")
        self.pointer = Extrude(Sketch.rect(6 * mm, 1.2 * mm).on(self.body.side[3], offset=(6.5 * mm, 0 * mm)),
                               0.6 * mm, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side[0])
        self.floor = Datum.frame(at=(0 * mm, 0 * mm, self.bore_depth), normal="-z")  # the bore's roof, n into the bore
        self.port("bore_floor", self.floor)

    def checks(self):
        yield min_wall()
        yield check("the bore stays blind, 2mm or more of roof", self.bore_depth <= self.height - 2 * mm)
        yield check("press fit: the D bore is smaller than the shaft by 0.1mm (fit press)",
                    abs(fit(self.shaft, "press") - (self.shaft - 0.1 * mm)) < 0.01 * mm)


__main_part__ = Knob
