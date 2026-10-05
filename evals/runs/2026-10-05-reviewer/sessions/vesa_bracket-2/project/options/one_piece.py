"""Option B, not chosen: the whole bracket as one L milled from a solid block
of 6061: the 8mm flange forward over the monitor and the 8mm leg down the
whole drop, with the VESA holes in the leg. Kept out of parts/ so `aicad test`
does not build it; `aicad compare` takes it beside the chosen design."""
from aicad import M4, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm

from parts.vesa_bracket import WOOD_5x20


class OnePiece(Part):
    width: Length = 130 * mm
    flange: Length = 80 * mm
    drop: Length = 300 * mm  # the leg's whole height, shelf to the plate's bottom
    t: Length = 8 * mm
    inside: Length = 4 * mm

    def build(self):
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(self.t, 0 * mm))
            .line_to((self.t - self.flange, 0 * mm), key="top")
            .line_to((self.t - self.flange, -self.t), key="tip")
            .line_to((0 * mm, -self.t), key="under").fillet(self.inside)
            .line_to((0 * mm, -self.drop), key="front")
            .line_to((self.t, -self.drop), key="bottom")
            .close(key="back")
            .on(self.side_plane),
            self.width)
        mid_y = (self.t - (self.flange - self.t)) / 2
        self.shelf_holes = Holes(clearance(WOOD_5x20), at=[
            (x, -r - mid_y) for x in (-45 * mm, 45 * mm) for r in (15 * mm, 50 * mm)]).through(
            self.profile.side["top"])
        mid_z = -(self.t + self.inside + self.drop) / 2
        self.vesa_holes = Holes(clearance(M4), at=[
            (x, -z - mid_z) for x in (-50 * mm, 50 * mm) for z in (180 * mm, 280 * mm)]).through(
            self.profile.side["front"])
        self.port("shelf", self.profile.side["top"], load="up")
        self.port("screws", self.shelf_holes, hardware=WOOD_5x20)
        self.port("monitor", self.vesa_holes, hardware=M4)
        self.allow("load-on-brace", on=self.shelf, reason="hangs from its fixings, as in the chosen design")

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("buy-to-fly (a rule of thumb of mine, not the skill's): the solid block, 130 x 80 x 300mm, is at "
                    "most 4 times the part's volume",
                    130 * 80 * 300 <= 4 * (self.width / mm) * ((self.flange + self.drop - self.t) / mm) * (self.t / mm))


__main_part__ = OnePiece
