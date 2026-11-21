"""The carriage (PETG, printed upright): four LM8UU, two per rod pressed in from either end against a 4mm lip
(hole.bore(LM8UU, fit="press", shoulder=True), each pocket 28mm: the 24mm seat and the lip they share; held without
clips), the T8 nut's body up through it, its flange under the carriage so the carriage's weight bears on it (no
load-path note), screwed by four M3 into pilots. Printed upright, the lower pockets' lips (1.7mm rings) and the
pilots' roofs (2.4mm) are short bridges, allowed on those features alone."""
from aicad import M3, Box, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.kits.mech import LM8UU, T8
from parts.frame import ROD_X


class Carriage(Part):
    def build(self):
        self.block = Box(72 * mm, 24 * mm, 52 * mm)
        at = [xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]
        self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=at).through(self.block.top)
        self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm, at=at).through(self.block.bottom)
        self.nut_bore = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.nut_pilots = Holes(hole.pilot(M3, kind="forming"), 8 * mm, at=[xyz(x=u, y=v) for u, v in T8.pattern()]
                                ).through(self.block.bottom)
        self.underside = Datum.frame(normal="-z")
        self.port("nut", self.underside)
        self.allow("potential-overhang", on=self.lower, reason="the lip under each lower pocket: a 1.7mm ring")
        self.allow("potential-overhang", on=self.nut_pilots, reason="each pilot's 2.4mm roof, a short bridge")

    def checks(self):
        yield min_wall()


__main_part__ = Carriage
