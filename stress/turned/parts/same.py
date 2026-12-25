"""One part drawn square to its axes and again turned. Nothing about it changes, so nothing said of it should."""
from aicad import (Angle, Assembly, Datum, Extrude, Force, Holes, N, Part, Sketch, deg, hole, min_wall, mm, M5)
from aicad.kits.structure import Load, Support, holds_ok

__main_part__ = None

EXPECT = {
    "Plate": dict(ok=True), "Plate -o turn=30deg": dict(ok=True), "Plate -o turn=90deg": dict(ok=True),
    "Leaning": dict(ok=True), "Leaning -o tilt=20deg": dict(ok=True, note="the same plate drawn leaning 20deg"),
    "Leaning -o tilt=90deg": dict(ok=True),
    "Pull": dict(ok=False, note="250N on a 200 long bar 20x5: 600MPa"), "Pull -o turn=37deg": dict(ok=False),
    "Pull -o force=32N": dict(ok=False, note="77MPa, over yield / 4"),
    "Pull -o force=25N": dict(ok=True, note="60MPa"), "Pull -o force=25N -o turn=37deg": dict(ok=True),
}


def cut_plate(part, at):
    c = 6 * mm
    part.body = Extrude(Sketch.rect(120 * mm, 80 * mm).on(at), 15 * mm)
    pocket = (Sketch.path(start=(-30 * mm, -15 * mm)).line_to((30 * mm, -15 * mm)).fillet(c).line_to((30 * mm, 15 * mm))
              .fillet(c).line_to((-30 * mm, 15 * mm)).fillet(c).close(fillet=c))
    part.pocket = Extrude(pocket.on(part.body.end), 10 * mm, cut=True)
    part.holes = Holes(hole.clearance(M5), at=[(x * 50 * mm, y * 30 * mm) for x in (-1, 1) for y in (-1, 1)]
                       ).through(part.body.end)


class Plate(Part):
    turn: Angle = 0 * deg

    def build(self):
        self.at_frame = Datum.frame(turn=self.turn)
        cut_plate(self, self.at_frame)

    def checks(self):
        yield min_wall()


class Leaning(Part):
    tilt: Angle = 0 * deg

    def build(self):
        import math
        a = self.tilt / (1 * deg) * math.pi / 180
        self.at_frame = Datum.frame(normal=(math.sin(a), 0, math.cos(a)))
        cut_plate(self, self.at_frame)

    def checks(self):
        yield min_wall()


class Arm(Part):
    turn: Angle = 0 * deg

    def build(self):
        self.at_frame = Datum.frame(turn=self.turn)
        self.body = Extrude(Sketch.rect(200 * mm, 20 * mm).on(self.at_frame), 5 * mm)
        self.port("root", self.body.side["-u"])
        self.port("tip", self.body.side["+u"])


class Pull(Assembly):
    turn: Angle = 0 * deg
    force: Force = 250 * N

    def build(self):
        self.arm = Arm(turn=self.turn)

    def checks(self):
        yield holds_ok(self.arm, loads=Load(self.arm.tip, (0 * N, 0 * N, -self.force)), supports=Support(self.arm.root))
