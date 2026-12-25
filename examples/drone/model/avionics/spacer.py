"""A round spacer over a board's screw."""
from aicad import Extrude, Length, Part, Sketch, mm


class Spacer(Part):
    """Nylon, for an M3 screw through it: bought by its length."""

    process, material = "none", "nylon"
    long: Length = 8 * mm

    @property
    def designation(self) -> str:
        return f"nylon spacer, M3 x 6 x {self.long.value:g}mm"

    def build(self):
        self.body = Extrude(Sketch.circle(3 * mm).on(self.origin), self.long)
        self.bore = Extrude(Sketch.circle(1.6 * mm).on(self.body.end), self.long, cut=True)
        self.port("foot", self.body.start)
        self.port("top", self.body.end)
