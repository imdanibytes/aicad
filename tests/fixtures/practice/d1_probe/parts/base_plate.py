"""The base plate: a flat 124 x 136 x 6mm plate the frame screws down to, and the specimen sits on in front of it.
Printed flat on its underside (the bed face); four hexagonal nut traps cut down from the top face take M3 nuts, and the
frame's wings, laid over them, hold the nuts in: the screws go down from above. Modelled with its top face at z = 0."""
from aicad import M3, Box, Chamfer, Extrude, Holes, Length, Part, Sketch, check, hole, min_wall, mm, xyz
from parts.frame import FOOT_SCREWS

NUT_PLAY = 0.4 * mm  # the trap's across-flats over the nut's: a typical printed allowance


class BasePlate(Part):
    width: Length = 124 * mm
    depth: Length = 136 * mm
    thickness: Length = 6 * mm
    y0: Length = -80 * mm  # the plate's front edge: room in front of the frame for a specimen
    trap_depth: Length = M3.nut_h + 0.6 * mm

    def build(self):
        self.plate = Box(self.width, self.depth, self.thickness).at(0 * mm, self.y0 + self.depth / 2,
                                                                      -self.thickness)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.bottom)
        at = [xyz(x=x, y=y) for x, y in FOOT_SCREWS]
        self.screws = Holes(hole.clearance(M3), at=at).through(self.plate.top)
        self.traps = Extrude(Sketch.polygon(6, across_flats=M3.nut_af + NUT_PLAY).on(self.plate.top).at_each(at),
                             self.trap_depth, cut=True)

    def checks(self):
        yield min_wall()
        yield check("the nut trap is deeper than the nut is thick (M3: 2.4mm)", self.trap_depth > M3.nut_h)
        yield check("2mm or more of plate under each trap's floor", self.thickness - self.trap_depth >= 2 * mm)


__main_part__ = BasePlate
