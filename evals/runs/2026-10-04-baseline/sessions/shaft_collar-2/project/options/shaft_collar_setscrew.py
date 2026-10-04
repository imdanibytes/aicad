"""Option 2 for the shaft collar (not the chosen design): a plain turned ring
with one M4 set screw (a cup-point grub screw) through its wall onto the
12mm shaft. Modelled only to compare with the split-ring clamp collar
(parts/shaft_collar.py); it lives outside parts/ so `aicad test` does not
build it. 28mm outside, 11mm wide, 6061, turned from 30mm bar; its screw's
point bears on the shaft at one spot, which marks it. Same bore fit (H7),
same edge breaks, one M4 tapped hole (3.3mm, 0.7mm pitch) drilled radially
from a small flat at +x, entry chamfered."""
from aicad import M4, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, check, fit, min_wall, mm


class SetScrewCollar(Part):
    shaft: Length = 12 * mm
    od: Length = 28 * mm
    width: Length = 11 * mm
    flat_x: Length = 12.5 * mm  # the screw's spot flat, this far from the axis
    pitch: Length = 0.7 * mm
    screw: Bolt = M4

    def build(self):
        rb = fit(self.shaft, "close") / 2
        R, h, c = self.od / 2, self.width, 0.5 * mm
        section = (Sketch.path(start=(rb + c, 0 * mm)).line_to((R - c, 0 * mm)).line_to((R, c)).line_to((R, h - c))
                   .line_to((R - c, h)).line_to((rb + c, h)).line_to((rb, h - c)).line_to((rb, c)).close())
        self.axial = Datum.axial("+z")
        self.body = Revolve(section.on(self.axial))
        self.flat_plane = Datum.frame(at=(R + 1 * mm, 0 * mm, h / 2), normal="+x")
        self.flat = Extrude(Sketch.rect(self.od, h + 2 * mm).on(self.flat_plane), R + 1 * mm - self.flat_x, cut=True)
        self.tapped = Holes(self.screw.d - self.pitch, self.flat_x).through(self.flat.end)
        self.flat_edge = Chamfer(0.3 * mm, edges_of=self.flat.end)
        self.port("thrust", self.body.side[4], load="down")
        self.port("set_screw", self.tapped, hardware=self.screw)

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("the bore is H7 on the shaft: 12.000 to 12.018mm (ISO 286)",
                    self.shaft <= fit(self.shaft, "close") <= self.shaft + 0.018 * mm)


__main_part__ = SetScrewCollar
