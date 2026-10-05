"""Option 2 of the bracket (see parts/vesa_bracket.py): a thin 5mm web with a
gusset rib behind it, in the corner between web and flange, the shape of a
shelf bracket's brace (mounting-and-bracing). Compared with the chosen
bracket in `aicad compare`; it is kept out of parts/ because it is not the
design: machined, the rib makes two pockets with 19mm vertical inside corners
(a third of their 56mm depth) and a deeper job."""
from aicad import Datum, Extrude, Length, Sketch, mm

from parts.bracket import VesaBracket


class VesaBracketGusset(VesaBracket):
    web_t: Length = 5 * mm
    rib_t: Length = 8 * mm  # the gusset's thickness, across
    rib_run: Length = 40 * mm  # along the flange, from the web's back
    rib_rise: Length = 60 * mm  # down the web, from the flange

    def build(self):
        super().build()
        y_back = -self.depth / 2 + self.web_t  # the web's back face
        self.rib_plane = Datum.frame(at=(-self.rib_t / 2, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z
        # a triangle in the corner under the flange (z = -flange_t), clockwise seen from +x, so counterclockwise in (u, v) is listed down the web first
        self.gusset = Extrude(Sketch.polygon(points=[
            (y_back, -self.flange_t), (y_back, -self.flange_t - self.rib_rise),
            (y_back + self.rib_run, -self.flange_t)]).on(self.rib_plane), self.rib_t)


__main_part__ = VesaBracketGusset
