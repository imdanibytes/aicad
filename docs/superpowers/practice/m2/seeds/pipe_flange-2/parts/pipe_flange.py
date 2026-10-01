"""DN25 PN16 slip-on pipe flange (EN 1092-1 type 01 dimensions): a revolved
hub and disc with a raised face, four bolt holes on an 85mm circle, chamfers."""
from aicad import Chamfer, Datum, Holes, Length, Part, Revolve, Sketch, check, mm


class PipeFlange(Part):
    od: Length = 115 * mm  # flange outside diameter
    thickness: Length = 18 * mm  # disc thickness (raised face excluded)
    bore: Length = 34.5 * mm  # pipe OD 33.7 plus slip clearance
    hub_d: Length = 46 * mm
    hub_h: Length = 12 * mm  # hub height above the disc
    rf_d: Length = 68 * mm  # raised face diameter
    rf_h: Length = 2 * mm
    bolt_circle: Length = 85 * mm
    bolt_hole: Length = 14 * mm  # M12 clearance
    BOLTS = 4

    def build(self):
        R, t, b = self.od / 2, self.thickness, self.bore / 2
        h, rf = self.hub_d / 2, self.rf_d / 2
        self.axial = Datum.axial("+z")
        # half-section (u radius, v height): raised face at the bottom, disc, hub, back down the bore
        section = (Sketch.path((b, 0 * mm)).line_to((rf, 0 * mm)).line_to((rf, self.rf_h))
                   .line_to((R, self.rf_h)).line_to((R, self.rf_h + t))
                   .line_to((h, self.rf_h + t)).line_to((h, self.rf_h + t + self.hub_h))
                   .line_to((b, self.rf_h + t + self.hub_h)).close())
        self.body = Revolve(section.on(self.axial))
        pcd = self.bolt_circle / 2
        self.holes = Holes(self.bolt_hole, at=[(pcd * x, pcd * y) for x, y in
                           ((1, 0), (0, 1), (-1, 0), (0, -1))]).through(self.body.side[4])
        self.edge = Chamfer(1 * mm, edges_of=self.body.side[3])
        self.bore_edge = Chamfer(1 * mm, edges_of=self.body.side[7])

    def checks(self):
        yield check("bolt holes clear the raised face", (self.bolt_circle - self.bolt_hole) / 2 > self.rf_d / 2 - 0.1 * mm)
        yield check("bolt holes inside the rim", (self.bolt_circle + self.bolt_hole) / 2 < self.od / 2 - 3 * mm)


__main_part__ = PipeFlange
