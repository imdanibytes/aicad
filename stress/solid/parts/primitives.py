"""Bodies whose volume is known in closed form, chosen where a CAD kernel's cases degenerate."""
from aicad import (Box, Datum, Extrude, Fillet, HelicalSweep, Holes, Length, Part, Revolve, Shell, Sketch,
                   Spine, Sweep, deg, grid, mm)

__main_part__ = None

EXPECT = {
    "CrossBores": dict(ok=True, measure={"cross_bores.volume": (170765.0407, 1e-5)}, note="three equal bores meeting at one point"),
    "CrossBores -o relief=1mm": dict(ok=True, note="a 1mm round on the curve where the bores meet: SolidWorks does it"),
    "HornTorus": dict(ok=True, measure={"horn_torus.volume": (2467.4011, 1e-5)}, note="a circle turned about its own tangent: the hole closes to one point"),
    "RoundedCube": dict(ok=True, measure={"rounded_cube.volume": (61592.18225, 1e-5)}),
    "RoundedCube -o r=19.9mm": dict(ok=True, measure={"rounded_cube.volume": (33761.42116, 1e-5)}, note="almost a ball"),
    "RoundedCube -o r=20mm": dict(ok=True, measure={"rounded_cube.volume": (33510.32164, 1e-5)}, note="exactly a ball: a kernel may refuse, but must say so"),
    "RoundedCube -o r=21mm": dict(ok=False, note="impossible"),
    "RoundedBox": dict(ok=True, measure={"rounded_box.volume": (20958.66659, 1e-5)}, note="shelled 3mm inside a 2mm round: the inner round vanishes"),
    "RoundedBox -o r=5mm": dict(ok=True, measure={"rounded_box.volume": (19833.31820, 1e-5)}),
    "Sponge": dict(ok=True, measure={"sponge.volume": (8000, 1e-6)}, timeout=900, note="Menger sponge of order 3: 219 square bores, every face coplanar with others"),
    "Sponge2": dict(ok=True, measure={"sponge2.volume": (10800, 1e-6)}),
    "Perforated10": dict(ok=True, note="100 holes"),
    "Perforated20": dict(ok=True, note="400 holes"),
    "Perforated": dict(timeout=1500, ok=True, measure={"perforated.volume": (89657.0826, 1e-5)}, note="2500 holes"),
    "KissingBoxes": dict(ok=False, note="two boxes sharing one edge only: not a solid anyone can make"),
    "KissingCorner": dict(ok=False, note="two boxes sharing one corner only"),
    "TangentCut": dict(ok=False, note="a bore exactly tangent to the outside: zero wall"),
    "FarAway": dict(ok=True, measure={"far_away.volume": (61592.18225, 1e-5)}, note="the same cube 1km from the origin"),
    "Coil": dict(ok=True, note="pitch 5 over a 4mm wire"),
    "Coil -o pitch=3mm": dict(ok=False, note="a coil pitched under its own wire runs through itself"),
    "TightBend": dict(ok=False, note="a 10mm tube on a 3mm bend runs through itself"),
    "FigureEight": dict(ok=False, note="a tube whose path crosses itself"),
    "Hourglass": dict(ok=False, note="a half-section that touches its axis at one point: pinched to nothing"),
    "Flake": dict(ok=False, note="a 1 um thick aluminium plate: valid as a solid, impossible as a part"),
}


class CrossBores(Part):
    relief: Length = 0 * mm

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 60 * mm)
        self.z = Holes(20 * mm, until="all").through(self.body.top)
        self.x = Holes(20 * mm, until="all").through(self.body.right)
        self.y = Holes(20 * mm, until="all").through(self.body.front)
        if self.relief > 0 * mm:
            self.round = Fillet(self.relief, edges_between=(self.x.wall, self.z.wall))


def rounded_box(part, r, x=0 * mm, caps=True):
    """A 40mm cube with every edge rounded: a Fillet takes one face's edges, so the four walls' edges come from the
    sketch and the caps' from two fillets."""
    h = 20 * mm
    part.body = Extrude(Sketch.path(start=(-h, -h)).line_to((h, -h)).fillet(r).line_to((h, h)).fillet(r)
                        .line_to((-h, h)).fillet(r).close(fillet=r).at(x, 0 * mm), 2 * h)
    if caps:
        part.top_round = Fillet(r, edges_of=part.body.end)
    part.bottom_round = Fillet(r, edges_of=part.body.start)


class RoundedCube(Part):
    r: Length = 5 * mm

    def build(self):
        rounded_box(self, self.r)


class RoundedBox(Part):
    r: Length = 2 * mm

    def build(self):
        rounded_box(self, self.r, caps=False)
        self.hollow = Shell(openings=self.body.end, thickness=3 * mm)


class Sponge(Part):
    order = 3

    def build(self):
        self.body = Box(27 * mm, 27 * mm, 27 * mm)
        for k in range(1, self.order + 1):
            n, side = 3 ** (k - 1), 27 / 3 ** k
            cells = [((i - (n - 1) / 2) * 3 * side * mm, (j - (n - 1) / 2) * 3 * side * mm)
                     for i in range(n) for j in range(n) if not any((i // 3**m) % 3 == 1 and (j // 3**m) % 3 == 1 for m in range(k - 1))]
            for name, face in (("z", self.body.top), ("x", self.body.right), ("y", self.body.front)):
                self.add(f"{name}{k}", Extrude(Sketch.rect(side * mm, side * mm).on(face).at_each(cells), 27 * mm, cut=True))


class Sponge2(Sponge):
    order = 2


class Perforated(Part):
    n = 50

    def build(self):
        self.body = Box(250 * mm, 250 * mm, 2 * mm)
        self.holes = Holes(3 * mm, at=grid(self.n, self.n, 4.9 * mm, 4.9 * mm)).through(self.body.top)


class Perforated10(Perforated):
    n = 10


class Perforated20(Perforated):
    n = 20


class KissingBoxes(Part):
    def build(self):
        self.a = Box(10 * mm, 10 * mm, 10 * mm)
        self.b = Box(10 * mm, 10 * mm, 10 * mm).at(10 * mm, 10 * mm, 0 * mm)


class KissingCorner(Part):
    def build(self):
        self.a = Box(10 * mm, 10 * mm, 10 * mm)
        self.b = Box(10 * mm, 10 * mm, 10 * mm).at(10 * mm, 10 * mm, 10 * mm)


class TangentCut(Part):
    def build(self):
        self.body = Box(40 * mm, 20 * mm, 10 * mm)
        self.bore = Holes(10 * mm, until="all").through(self.body.front)


class FarAway(Part):
    def build(self):
        rounded_box(self, 5 * mm, x=1e6 * mm)


class Coil(Part):
    pitch: Length = 5 * mm

    def build(self):
        self.wire = HelicalSweep(Sketch.circle(2 * mm).at(20 * mm, 0 * mm), self.pitch, 30 * mm)


class TightBend(Part):
    def build(self):
        self.tube = Sweep(Sketch.circle(5 * mm), Spine.lines([(0 * mm, 0 * mm, 0 * mm), (50 * mm, 0 * mm, 0 * mm), (50 * mm, 50 * mm, 0 * mm)], bend=3 * mm))


class FigureEight(Part):
    def build(self):
        self.tube = Sweep(Sketch.circle(4 * mm), Spine.spline(
            [(0 * mm, 0 * mm, 0 * mm), (30 * mm, 20 * mm, 0 * mm), (60 * mm, 0 * mm, 0 * mm), (30 * mm, -20 * mm, 0 * mm), (-30 * mm, 20 * mm, 0 * mm), (-60 * mm, 0 * mm, 0 * mm), (-30 * mm, -20 * mm, 0 * mm)], closed=True))


class Hourglass(Part):
    def build(self):
        half = Sketch.path(start=(0 * mm, 0 * mm)).line_to((20 * mm, 20 * mm)).line_to((0 * mm, 20 * mm)).close()
        low = Sketch.path(start=(0 * mm, 0 * mm)).line_to((0 * mm, -20 * mm)).line_to((20 * mm, -20 * mm)).close()
        self.axis = Datum.axial("+z")
        self.top = Revolve(half.on(self.axis))
        self.low = Revolve(low.on(self.axis))


class Flake(Part):
    process = "cnc"

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 0.001 * mm)


class HornTorus(Part):
    def build(self):
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.circle(5 * mm).on(self.axis, offset=(5 * mm, 0 * mm)), offset=-5 * mm)
