"""DN25 PN16 slip-on flange (EN 1092-1 type 01 dimensions): a revolved hub, disc
and raised face, four bolt holes on an 85mm circle, chamfers. Turned from bar,
bolt holes drilled. Raised face up, hub down."""
import math

from aicad import Chamfer, Datum, Holes, Length, Part, Revolve, Sketch, check, mm


class PipeFlange(Part):
    outer: Length = 115 * mm       # flange OD
    thickness: Length = 18 * mm    # disc thickness
    bore: Length = 34 * mm         # slides over a 33.7mm pipe
    hub: Length = 42 * mm          # hub OD
    hub_length: Length = 22 * mm   # hub below the disc
    face_d: Length = 68 * mm       # raised face OD
    face_h: Length = 2 * mm
    pcd: Length = 85 * mm          # bolt circle
    bolt_hole: Length = 14 * mm    # M12 clearance
    n_bolts = 4

    def build(self):
        ro, rb, rh, rf = self.outer / 2, self.bore / 2, self.hub / 2, self.face_d / 2
        t, hl, fh = self.thickness, self.hub_length, self.face_h
        self.axial = Datum.axial("+z")
        section = (Sketch.path((rb, -hl)).line_to((rh, -hl)).line_to((rh, 0 * mm))
                   .line_to((ro, 0 * mm), key="under").line_to((ro, t), key="rim").line_to((rf, t), key="seat")
                   .line_to((rf, t + fh)).line_to((rb, t + fh)).close())
        self.body = Revolve(section.on(self.axial))
        pts = [(self.pcd / 2 * math.cos(math.pi / 4 + i * math.pi / 2), self.pcd / 2 * math.sin(math.pi / 4 + i * math.pi / 2))
               for i in range(self.n_bolts)]
        self.bolts = Holes(self.bolt_hole, at=pts).through(self.body.side["seat"])
        self.edge = Chamfer(1 * mm, edges_of=self.body.side["rim"])

    def checks(self):
        yield check("bolt holes clear the raised face", self.pcd / 2 - self.bolt_hole / 2 > self.face_d / 2)
        yield check("bolt holes inside the rim", self.pcd / 2 + self.bolt_hole / 2 < self.outer / 2 - 5 * mm)
        yield check("bore fits the pipe", self.bore > 33.7 * mm)
        yield check("hub wall at least 3mm", (self.hub - self.bore) / 2 >= 3 * mm)


__main_part__ = PipeFlange
