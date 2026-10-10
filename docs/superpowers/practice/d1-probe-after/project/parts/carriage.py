"""The carriage (PETG, printed upright): four LM8UU, two per rod pressed in from either end against a 4mm lip
(hole.bore(LM8UU, fit="press", shoulder=True), each pocket 28mm: the 24mm seat and the lip they share), the T8 nut's
body up through it with its flange under the carriage (the carriage's weight bears on it), screwed up by four M3 into
pilots. In front, a 40 x 62 x 52mm clamp block holds the microscope's 32mm tube in a slide bore (32.4mm printed), a
1.5mm slit from the bore to the front face, an M4 thumb screw (35mm, from the left) crossing the slit into a captive
M4 nut dropped in from the top through a slot (the nut 6mm in from the right face). Printed upright: the lower
pockets' lips (1.7mm rings) and the pilots' roofs (2.4mm) are short bridges, allowed on those features alone; the
tube bore and the pockets are upright round holes."""
from aicad import M3, M4, Box, Datum, Holes, Extrude, Sketch, Part, hole, min_wall, mm, xyz
from aicad.parts import LM8UU, T8
from parts.frame import ROD_X

CLAMP_HALF = 20 * mm  # half the clamp block's width
NUT_INSET = 6 * mm  # the captive nut's depth below the clamp's right face
TUBE_Y = -45 * mm  # the tube's axis: its back edge 7mm in front of the motor plate (the tube rises past it)
SCREW_Y = -67.5 * mm


class Carriage(Part):
    def build(self):
        self.block = Box(72 * mm, 24 * mm, 52 * mm)
        self.clamp = Box(40 * mm, 62 * mm, 52 * mm).at(0 * mm, -43 * mm, 0 * mm)
        at = [xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]
        self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=at).through(self.block.top)
        self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=at).through(self.block.bottom)
        self.nut_bore = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.nut_pilots = Holes(hole.pilot(M3, kind="forming"), 8 * mm, at=[xyz(x=u, y=v) for u, v in T8.pattern()]
                                ).through(self.block.bottom)
        self.tube = Holes(hole.bore(32 * mm, fit="slide"), at=[xyz(x=0 * mm, y=TUBE_Y)]).through(self.clamp.top)
        self.slit = Extrude(Sketch.rect(1.5 * mm, 16 * mm).on(self.clamp.top, offset=xyz(x=0 * mm, y=-68 * mm)),
                            52 * mm, cut=True)
        self.thumb = Holes(hole.clearance(M4), at=[xyz(y=SCREW_Y, z=26 * mm)]).through(self.clamp.left)
        self.captive = Holes(hole.nut_trap(M4, slot="+v", inset=NUT_INSET), 20 * mm, at=[xyz(y=SCREW_Y, z=26 * mm)]
                             ).through(self.clamp.right)
        self.underside = Datum.frame(normal="-z")
        self.port("nut", self.underside)
        self.allow("potential-overhang", on=self.lower, reason="the lip under each lower pocket: a 1.7mm ring")
        self.allow("potential-overhang", on=self.nut_pilots, reason="each pilot's 2.4mm roof, a short bridge")

    def checks(self):
        yield min_wall()


__main_part__ = Carriage
