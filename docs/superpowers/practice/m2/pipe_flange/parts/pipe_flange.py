"""A DN25 PN16 weld-neck pipe flange (EN 1092-1 type 11 dimensions, typical values).

A turned body: one Revolve of the half-section about the z axis (hub, disc,
raised face), four bolt holes drilled on the bolt circle, chamfers on the turned
edges. Sealing face up (+z); the hub runs down from the disc's back."""
import math

from aicad import Chamfer, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, build, check, deg, mm


class PipeFlange(Part):
    outer_d: Length = 115 * mm
    bore_d: Length = 28 * mm  # the pipe's inside, welded to the neck
    hub_d: Length = 46 * mm  # neck diameter at the weld end
    hub_length: Length = 17 * mm  # hub, below the disc's back face
    thickness: Length = 18 * mm  # the disc
    raised_d: Length = 68 * mm
    raised_h: Length = 2 * mm
    bolt_circle: Length = 85 * mm
    bolt_hole: Length = 14 * mm  # for M12
    bolt_count: int = 4

    def build(self):
        self.axial = Datum.axial("+z")  # u the radius, v the height
        r, R, h = self.bore_d / 2, self.outer_d / 2, self.thickness
        hub, rf = self.hub_d / 2, self.raised_d / 2
        profile = (Sketch.path((r, -self.hub_length))
                   .line_to((hub, -self.hub_length), key="neck_end")
                   .line_to((hub, 0 * mm), key="hub")
                   .line_to((R, 0 * mm), key="back")
                   .line_to((R, h), key="rim")
                   .line_to((rf, h), key="face")
                   .line_to((rf, h + self.raised_h), key="raised_edge")
                   .line_to((r, h + self.raised_h), key="seal")
                   .close())
        self.body = Revolve(profile.on(self.axial))
        pcd = self.bolt_circle / 2
        pts = [(pcd * math.cos(2 * math.pi * (i + 0.5) / self.bolt_count),
                pcd * math.sin(2 * math.pi * (i + 0.5) / self.bolt_count)) for i in range(self.bolt_count)]
        self.bolts = Holes(self.bolt_hole, at=pts).through(self.body.side["face"])
        self.rim_chamfer = Chamfer(1 * mm, edges_between=(self.body.side["rim"], self.body.side["face"]))
        self.weld_bevel = Chamfer(2 * mm, edges_between=(self.body.side["neck_end"], self.body.side["hub"]))

    def checks(self):
        yield check("bolt holes inside the disc rim", (self.bolt_circle + self.bolt_hole) / 2 < self.outer_d / 2)
        yield check("bolt holes outside the raised face", (self.bolt_circle - self.bolt_hole) / 2 > self.raised_d / 2)
        yield check("bolt holes clear the hub", (self.bolt_circle - self.bolt_hole) / 2 > self.hub_d / 2)
        yield check("DN25 PN16: 4 bolts on 85mm circle", self.bolt_count == 4 and self.bolt_circle == 85 * mm)


if __name__ == "__main__":
    print(build(PipeFlange()))
