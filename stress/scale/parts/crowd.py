"""How time and memory grow with the number of parts: alike ones in a pattern, and ones that all differ."""
from aicad import Assembly, Box, Cylinder, Extrude, Holes, Length, Part, Sketch, grid, mm

__main_part__ = None

EXPECT = {
    "Pegs100": dict(ok=True), "Pegs1000": dict(ok=True, timeout=600), "Pegs4000": dict(ok=True, timeout=900),
    "Shelves30": dict(ok=True), "Shelves120": dict(ok=True, timeout=600), "Shelves480": dict(ok=True, timeout=900),
    "Pegs1000Bad": dict(ok=True, code="parts-overlap", note="one peg in a thousand driven into another: the warning must name it"),
}


class Peg(Part):
    def build(self):
        self.shank = Cylinder(2 * mm, 20 * mm)
        self.head = Cylinder(4 * mm, 3 * mm).on(self.shank.top)


class Board(Part):
    side: Length = 100 * mm
    n = 10

    def build(self):
        self.body = Box(self.side, self.side, 10 * mm)


class Pegs(Assembly):
    n, m = 10, 10

    def build(self):
        self.board = Board(side=self.m * 10 * mm)
        self.pegs = Peg().at_each([(x * mm, y * mm, 10 * mm) for x, y in self.spots()])

    def spots(self):
        return [((i - self.n / 2 + 0.5) * 10, (j - self.m / 2 + 0.5) * 10) for j in range(self.m) for i in range(self.n)]


class Pegs100(Pegs):
    pass


class Pegs250(Pegs):
    n, m = 10, 25


class Pegs500(Pegs):
    n, m = 20, 25


class Pegs1000(Pegs):
    n, m = 25, 40


class Pegs4000(Pegs):
    n, m = 50, 80


class Pegs1000Bad(Pegs1000):
    def spots(self):
        s = super().spots()
        s[617] = (s[617][0] + 5, s[617][1])
        return s


class Shelf(Part):
    """Each one a different size, so none shares another's body."""

    w: Length = 100 * mm

    def build(self):
        self.body = Box(self.w, 50 * mm, 8 * mm)
        self.slot = Extrude(Sketch.slot(self.w / 2, 10 * mm).on(self.body.top), 8 * mm, cut=True)
        self.holes = Holes(5 * mm, at=grid(2, 2, self.w - 15 * mm, 35 * mm)).through(self.body.top)


class Shelves(Assembly):
    n = 30

    def build(self):
        self.shelves = [Shelf(w=(100 + 0.1 * i) * mm).at(0 * mm, 0 * mm, 10 * i * mm) for i in range(self.n)]


class Shelves30(Shelves):
    pass


class Shelves120(Shelves):
    n = 120


class Shelves480(Shelves):
    n = 480
