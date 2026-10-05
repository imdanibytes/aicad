"""Option 2 for the VESA bracket: the same machined L with a solid 45deg web in
the corner, the way a shelf bracket is braced (mounting-and-bracing). The web
fills the corner under the flange, 46mm along it, so it meets the flange at 52mm,
more than half of its 100mm depth; the screws have to sit behind it, so the
flange is 100mm deep and its two rows are at 58 and 88mm. Compared with
`parts/vesa_bracket.py` by `aicad compare`. It is kept out of parts/ because
its fixings check fails: with the front row 42mm from the pivot, each of two
front screws holds only 3.6 times its share (a third screw would be needed).
It is not part of the design."""
from aicad import Length, Sketch, check, mm
from parts.vesa_bracket import UnderShelf, VesaBracket


class VesaBracketBraced(VesaBracket):
    web: Length = 46 * mm  # the web's legs, along the flange and down the stem
    depth: Length = 100 * mm
    stock_d: Length = 100 * mm  # a 130 x 100mm bar: the flange is deeper
    front_row: Length = 58 * mm
    rear_row: Length = 88 * mm

    def outline(self):
        return (Sketch.path(start=(0 * mm, -self.drop))
                .line_to((self.stem_t, -self.drop), key="stem_bottom")
                .line_to((self.stem_t, -self.flange_t - self.web), key="stem_back")
                .line_to((self.stem_t + self.web, -self.flange_t), key="web")
                .line_to((self.depth, -self.flange_t), key="flange_under")
                .line_to((self.depth, 0 * mm), key="flange_end")
                .line_to((0 * mm, 0 * mm), key="shelf")
                .close(key="front"))

    def checks(self):
        yield from super().checks()
        yield check("the web meets the flange at half its depth or more from the stem (typical)",
                    self.stem_t + self.web >= self.depth / 2)


class BracedUnderShelf(UnderShelf):
    def bracket_part(self):
        return VesaBracketBraced()


__main_part__ = BracedUnderShelf
