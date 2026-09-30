"""A control knob with a D-shaft bore (Tier 1 practice, redone in M2b).

The body is revolved from its half-section, drawn on a vertical plane
through the axis: a 30mm barrel, 16mm tall, with a 1mm chamfer round the
top. Eighteen grip ribs run the barrel's height below the chamfer, one polar
pattern with each rib centred on the barrel's surface and turned to face
out. The bore is the M2a D-flat cut into the bottom (a 6mm shaft with its
flat at 4.5mm), and a groove across the top marks the pointer."""
from aicad import Datum, Extrude, Length, Part, Revolve, Sketch, check, min_wall, mm, polar


class ControlKnob(Part):
    radius: Length = 15 * mm
    height: Length = 16 * mm
    chamfer: Length = 1 * mm
    RIBS = 18
    bore_depth: Length = 12 * mm

    def build(self):
        r, h, c = self.radius, self.height, self.chamfer
        self.axial = Datum.frame(normal="-y")  # u +x (radius), v +z (height): the half-section's plane
        # edges: 0 the bottom, 1 the barrel, 2 the chamfer, 3 the top, 4 on the axis (no face)
        self.body = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (r, 0 * mm), (r, h - c), (r - c, h),
                                                   (0 * mm, h)]).on(self.axial))
        # each rib's rect is 2mm radially (u, turned to face out by polar), centred on the barrel's surface so
        # it stands 1mm proud, and 1.6mm wide round the barrel (v); the ribs stop where the chamfer starts
        self.ribs = Extrude(Sketch.rect(2 * mm, 1.6 * mm).at_each(polar(self.RIBS, r)), h - c)
        # printed as modelled, bore down: the bore's roof is a 6mm bridge, not an overhang that needs support
        self.allow("potential-overhang", reason="the blind bore's 6mm roof prints as a short bridge")
        self.bore = Extrude(Sketch.d_shape(6 * mm, 4.5 * mm).on(self.body.side[0]), self.bore_depth, cut=True)
        # the pointer: a groove in the top, from 5mm off the axis to 2mm short of the chamfer
        self.pointer = Extrude(Sketch.rect(7 * mm, 1.2 * mm).on(self.body.side[3], offset=(8.5 * mm, 0 * mm)),
                               0.6 * mm, cut=True)

    def checks(self):
        yield min_wall()
        yield check("the bore stays blind", self.bore_depth < self.height)
