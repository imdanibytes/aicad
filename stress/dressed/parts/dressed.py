"""Everyday dressed-up shapes whose volume a formula gives, so a feature that is a little wrong shows."""
import math

from aicad import Angle, Box, Draft, Extrude, Fillet, Loft, Part, Revolve, Shell, Sketch, Datum, deg, mm

__main_part__ = None

T5 = math.tan(math.radians(5))
FRUSTUM = 30 / 3 * (40 ** 2 + 20 ** 2 + 40 * 20)
SMALL = 40 - 2 * 30 * T5

EXPECT = {
    "Frustum": dict(ok=True, measure={"frustum.volume": (FRUSTUM, 1e-5)}),
    "Drafted": dict(ok=True, measure={"drafted.volume": (30 / 3 * (1600 + SMALL ** 2 + 40 * SMALL), 1e-5)}),
    "Twisted": dict(ok=True, measure={"twisted.volume": (20000, 1e-3)}, note="a full turn leaves every section's area alone"),
    "Twisted -o turn=1080deg": dict(ok=False, note="three turns: refused as more than one, which it says"),
    "Tray": dict(ok=True, measure={"tray.volume": (50 ** 3 - 44 * 47 * 47, 1e-5)}, note="a shell open on two sides that meet"),
    "Elbow": dict(ok=True, measure={"elbow.volume": (100 * 2 * math.pi * 30 * 0.75, 1e-5)}, note="Pappus"),
    "Swelling": dict(ok=True, measure={"swelling.volume": (100 * 900 - (1 - math.pi / 4) * 100 * 52 / 3, 1e-3)},
                     note="one edge's round grows from 2 to 6mm: the area it takes, summed along the edge"),
    "Duct": dict(ok=True, note="square to round, then hollowed 2mm, open at both ends"),
    "Funnel": dict(ok=True, note="the duct open at its square end only"),
    "FunnelRounded": dict(ok=True, note="the funnel, its loft's edges rounded 6mm before it is hollowed"),
    "DuctRounded": dict(ok=True, note="the same with its square end's corners rounded 6mm before it is hollowed"),
}


class Frustum(Part):
    def build(self):
        self.up = Datum.offset(self.origin, 30 * mm)
        self.body = Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(20 * mm, 20 * mm).on(self.up)])


class Drafted(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 30 * mm)
        self.lean = Draft([self.body.left, self.body.right, self.body.front, self.body.back], 5 * deg, self.body.bottom)


class Twisted(Part):
    turn: Angle = 360 * deg

    def build(self):
        self.body = Extrude(Sketch.rect(20 * mm, 10 * mm), 100 * mm, twist=self.turn)


class Tray(Part):
    def build(self):
        self.body = Box(50 * mm, 50 * mm, 50 * mm)
        self.hollow = Shell([self.body.top, self.body.front], 3 * mm)


class Elbow(Part):
    def build(self):
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.rect(10 * mm, 10 * mm).on(self.axis), 270 * deg, offset=30 * mm)


class Swelling(Part):
    def build(self):
        self.body = Box(100 * mm, 30 * mm, 30 * mm)
        self.edge = Fillet((2 * mm, 6 * mm), edges_between=(self.body.top, self.body.front))


class Duct(Part):
    corner = 0

    def build(self):
        self.up = Datum.offset(self.origin, 80 * mm)
        self.body = Loft([Sketch.rect(60 * mm, 60 * mm), Sketch.circle(25 * mm).on(self.up)])
        self.dress()
        self.empty()

    def empty(self):
        self.hollow = Shell([self.body.start, self.body.end], 2 * mm)

    def dress(self):
        pass


class DuctRounded(Duct):
    def dress(self):
        self.soft = Fillet(6 * mm, edges_of=self.body.side)


class Funnel(Duct):
    def empty(self):
        self.hollow = Shell(self.body.start, 2 * mm)


class FunnelRounded(DuctRounded):
    def empty(self):
        self.hollow = Shell(self.body.start, 2 * mm)
