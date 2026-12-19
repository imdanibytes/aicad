"""A knob for a 6mm D-shaft: the revolve idiom.

The body is a `Revolve` of its half-section, drawn on `Datum.axial("+z")`,
the plane through the z axis (u is the radius, +x; v is the height, +z; see
`aicad help frames`). The section is a `Sketch.path`: the bottom, the side,
a rounded top edge drawn with `arc_to(..., center=...)` about the round's
centre, the top, and back down the axis. Revolving it turns it about v, the
axis, so each segment becomes a face of the body: `side[0]` the bottom,
`side[1]` the barrel, `side["round"]` the rounded edge, `side[3]` the top.

Eighteen grip ribs stand on the barrel, one `polar` pattern, stopping below
the round. The bore is a D (`Sketch.d_shape`) cut up into the bottom,
sized with `fit(self.shaft, "press")` from the project's `[fits]`, and a
groove across the top marks the pointer. Printed as modelled, bottom on the
bed, with a 0.5mm chamfer round it; it follows the `designing-for-fdm` skill
(`aicad skill designing-for-fdm`). Printed face down instead (`[fdm]
print_direction = [0, 0, -1]`), the bore would need no bridge, but the
pointer groove would then be one."""
from aicad import Chamfer, Datum, Extrude, Length, Part, Revolve, Sketch, check, fit, min_wall, mm, polar


class Knob(Part):
    radius: Length = 15 * mm  # the barrel's; the ribs stand 1mm proud, so the knob is 2 * radius + 2mm across
    height: Length = 16 * mm
    top_round: Length = 2 * mm  # the radius of the rounded top edge
    shaft: Length = 6 * mm  # the D-shaft's diameter
    flat: Length = 4.5 * mm  # across its flat
    bore_depth: Length = 12 * mm
    RIBS = 18

    def build(self):
        r, h, c = self.radius, self.height, self.top_round
        self.axial = Datum.axial("+z")  # n -y, u +x (the radius), v +z (the axis)
        section = (Sketch.path().line_to((r, 0 * mm)).line_to((r, h - c))
                   .arc_to((r - c, h), center=(r - c, h - c), key="round")  # a quarter circle about its centre
                   .line_to((0 * mm, h)).close())  # segments: 0 the bottom, 1 the barrel, round, 3 the top, 4 the axis
        self.body = Revolve(section.on(self.axial))
        # each rib's rect is 2mm radially (u, turned to face out by polar) and 1.6mm round the barrel (v),
        # centred on the barrel's surface so it stands 1mm proud; the ribs stop where the round starts
        self.ribs = Extrude(Sketch.rect(2 * mm, 1.6 * mm).at_each(polar(self.RIBS, r)), h - c)
        # the bore is cut into the bottom: the bed. Its roof is a 6mm bridge, which prints without support.
        bore = Sketch.d_shape(fit(self.shaft, "press"), self.flat)  # keys: arc, flat
        self.bore = Extrude(bore.on(self.body.side[0]), self.bore_depth, cut=True)
        # its roof is a 6mm flat bridge (under the typical 10mm): allowed on the bore alone, never the whole part
        self.allow("potential-overhang", on=self.bore, reason="the blind bore's roof prints as a 6mm bridge")
        # the pointer: a groove in the top, from 5mm off the axis to 1mm short of the round
        self.pointer = Extrude(Sketch.rect(7 * mm, 1.2 * mm).on(self.body.side[3], offset=(8.5 * mm, 0 * mm)),
                               0.6 * mm, cut=True)
        # the bed edge, last, so it runs round the ribs' feet too, against the first layer's flare; it also
        # chamfers the bore's mouth, a lead-in for the shaft
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side[0])

    def checks(self):
        yield min_wall()
        yield check("the bore stays blind", self.bore_depth < self.height - 2 * mm)


__main_part__ = Knob
