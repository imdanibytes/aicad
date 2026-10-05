"""The bracket inside the bar it is cut from (machining-parts, stock): 6061
flat bar 127 x 63.5mm (5 x 2.5in, a stock size, typical), sawn 285mm long. The
bracket's front face and two side faces are the bar's own faces (flush with it,
not machined); 3.5mm is faced off the flange's +y end, 5mm off its top, and the
lowest 20mm is the foot the toe clamps hold, sawn off after setup 2
(parts/bracket.py has the setups). `fits()` checks the model against the bar."""
from aicad import Assembly, Box, Length, Part, gap, mm

from parts.bracket import Bracket


class Bar(Part):
    process = "none"  # the raw stock: not made here
    material = "aluminium_6061"
    width: Length = 127 * mm
    thick: Length = 63.5 * mm
    length: Length = 285 * mm

    def build(self):
        self.body = Box(self.width, self.thick, self.length)
        for name in ("front", "back", "left", "right", "top", "bottom"):
            self.port(name, getattr(self.body, name))


class StockBracket(Bracket):
    """The bracket with the faces the stock check measures against the bar's, as ports (no loads: they carry nothing)."""

    def build(self):
        super().build()
        self.port("foot", self.profile.side["foot"])
        self.port("tip", self.profile.side["tip"])
        self.port("left", self.profile.start)
        self.port("right", self.profile.end)


class BracketInStock(Assembly):
    foot: Length = 20 * mm  # the clamping foot, waste

    def build(self):
        self.bar = Bar()
        self.bracket = StockBracket().at(0 * mm, -self.bar.thick / 2, self.foot)  # front face flush with the bar's
        self.allow("load-unsupported", on=self.bracket,
                   reason="the bar is a blank: the bracket's loads act in use (parts/vesa_bracket.py)")

    def checks(self):
        # each face of the part against the bar's: flush where the bar's own face is kept, an allowance where it is faced off
        yield gap(self.bracket.monitor, self.bar.front, at_most=0.01 * mm)  # the monitor face is the bar's own face
        yield gap(self.bracket.left, self.bar.left, at_most=0.01 * mm)  # so are the two sides
        yield gap(self.bracket.right, self.bar.right, at_most=0.01 * mm)
        yield gap(self.bracket.tip, self.bar.back, at_least=1 * mm, at_most=5 * mm)  # faced off in setup 1
        yield gap(self.bracket.shelf, self.bar.top, at_least=1 * mm, at_most=6 * mm)  # faced off in setup 2
        yield gap(self.bracket.foot, self.bar.bottom, at_least=19.5 * mm, at_most=20.5 * mm)  # the toe clamps' foot


__main_part__ = BracketInStock
