"""A DN25 PN16 slip-on pipe flange, CNC steel (Tier 2 practice, redone in
M2b).

A 115mm plate, 16mm thick, with four 14mm bolt holes on the 85mm circle
and a 68mm raised face 2mm proud of its sealing side; a hub tapering 8deg
from 48mm at the plate to its end 20mm up (a tapered extrude); the 34mm
bore through all three, over the 33.7mm DN25 pipe; and a 1mm lead-in
chamfer where the pipe enters the hub. Dimensions recalled from EN
1092-1, as in the M1 practice part: check them before cutting steel."""
from aicad import Angle, Chamfer, Cylinder, Extrude, Holes, Length, Part, Sketch, check, deg, mm


class PipeFlange(Part):
    process = "cnc"
    material = "steel"
    outside: Length = 115 * mm  # D
    thickness: Length = 16 * mm  # b
    bolt_circle: Length = 85 * mm  # K
    bolt_hole: Length = 14 * mm  # for M12
    raised_face: Length = 68 * mm  # d1
    hub_diameter: Length = 48 * mm  # at the plate
    hub_height: Length = 20 * mm
    hub_taper: Angle = 8 * deg
    bore_diameter: Length = 34 * mm  # the 33.7mm pipe, with clearance

    def build(self):
        self.plate = Cylinder(self.outside / 2, self.thickness)
        self.face = Cylinder(self.raised_face / 2, 2 * mm).on(self.plate.bottom)  # the gasket seats here
        self.hub = Extrude(Sketch.circle(self.hub_diameter / 2).on(self.plate.top), self.hub_height, taper=self.hub_taper)
        self.bore = Holes(self.bore_diameter).through(self.hub.end)  # through the hub, the plate and the raised face
        k = self.bolt_circle / 2
        self.bolts = Holes(self.bolt_hole, at=[(k, 0 * mm), (0 * mm, k), (-k, 0 * mm), (0 * mm, -k)]).through(
            self.plate.top)
        self.lead_in = Chamfer(1 * mm, edges_between=(self.hub.end, self.bore.wall))

    def checks(self):
        yield check("the bolt holes clear the raised face", self.bolt_circle - self.bolt_hole > self.raised_face)
        yield check("the bolt holes clear the hub", self.bolt_circle - self.bolt_hole > self.hub_diameter)
        yield check("the bolt holes stay inside the plate", self.bolt_circle + self.bolt_hole < self.outside)
