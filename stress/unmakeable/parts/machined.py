"""Parts that are valid solids and can't be made the way they say. Each has a twin that can."""
from aicad import Box, Cylinder, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, mm

__main_part__ = None

EXPECT = {
    "SealedCavity": dict(ok=False, note="a cavity no tool can enter"),
    "SquarePocket": dict(ok=False, note="a pocket with sharp inside corners"),
    "WalledHole": dict(ok=False, note="a hole in a U-channel's inner wall, drilled from inside a 60mm wide channel: a 6mm drill and its chuck are 110 long"),
    "WalledHole -o gap=200mm": dict(ok=True, note="the same with room for a drill and its chuck"),
    "SkatingDrill": dict(ok=False, note="a 3mm hole entering a face 65deg off square: the drill skates"),
    "TallFin": dict(ok=False, note="a fin 1mm thick and 80 tall: over 0.8mm, but it can't be milled at 80:1"),
    "TallFin -o tall=5mm": dict(ok=True, note="the same fin 5 tall"),
    "Ball": dict(ok=False, note="a milled ball: nothing to clamp and no flat to index from"),
    "Doorknob": dict(ok=True, note="a 40mm ball on a 20mm stem: a ball-nose cutter mills it in three setups"),
    "Whisker": dict(ok=False, note="a turned bar d3 x 300: length 100 times its diameter, it whips"),
    "Whisker -o length=9mm": dict(ok=True, note="3 diameters long"),
    "Eccentric": dict(ok=False, note="a turned part with a bore 5mm off its axis"),
    "Giant": dict(ok=False, note="a 9m milled plate: no machine, no stock"),
    "UndersideSlot": dict(ok=False, note="a 60mm wide T-slot under a 4mm mouth: no cutter passes the mouth"),
}


class SealedCavity(Part):
    def build(self):
        self.half = Datum.axial("+z")
        ring = (Sketch.path(start=(10 * mm, 0 * mm)).line_to((40 * mm, 0 * mm)).line_to((40 * mm, 40 * mm))
                .line_to((10 * mm, 40 * mm)).line_to((10 * mm, 30 * mm)).line_to((30 * mm, 30 * mm))
                .line_to((30 * mm, 10 * mm)).line_to((10 * mm, 10 * mm)).close())
        self.body = Revolve(ring.on(self.half))
        self.core = Cylinder(10 * mm, 10 * mm)
        self.roof = Cylinder(10 * mm, 10 * mm).at(0 * mm, 0 * mm, 30 * mm)


class SquarePocket(Part):
    def build(self):
        self.body = Box(60 * mm, 60 * mm, 20 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 40 * mm).on(self.body.top), 10 * mm, cut=True)


class WalledHole(Part):
    gap: Length = 60 * mm

    def build(self):
        self.body = Box(self.gap + 40 * mm, 40 * mm, 60 * mm)
        self.channel = Extrude(Sketch.rect(self.gap, 40 * mm).on(self.body.top), 50 * mm, cut=True)
        self.inner = Datum.frame(at=(-self.gap / 2, 0 * mm, 20 * mm), normal="+x")
        self.hole = Holes(6 * mm, 12 * mm).through(self.inner)


class SkatingDrill(Part):
    def build(self):
        self.body = Box(60 * mm, 40 * mm, 30 * mm)
        self.slant = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal=(0.906, 0, 0.4226))
        self.hole = Holes(3 * mm).through(self.slant)


class TallFin(Part):
    tall: Length = 80 * mm

    def build(self):
        self.base = Box(60 * mm, 40 * mm, 10 * mm)
        self.fin = Box(60 * mm, 1 * mm, self.tall).on(self.base.top)


class Ball(Part):
    def build(self):
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.path(start=(0 * mm, -20 * mm)).arc_to((0 * mm, 20 * mm), center=(0 * mm, 0 * mm))
                            .close().on(self.axis))


class Doorknob(Ball):
    def build(self):
        super().build()
        self.stem = Cylinder(10 * mm, 60 * mm).at(0 * mm, 0 * mm, -60 * mm)


class Whisker(Part):
    process = "turn"
    length: Length = 300 * mm

    def build(self):
        self.body = Cylinder(1.5 * mm, self.length)


class Eccentric(Part):
    process = "turn"

    def build(self):
        self.body = Cylinder(20 * mm, 30 * mm)
        self.bore = Holes(10 * mm, at=[(5 * mm, 0 * mm)]).through(self.body.top)


class Giant(Part):
    def build(self):
        self.body = Box(9000 * mm, 3000 * mm, 20 * mm)


class UndersideSlot(Part):
    def build(self):
        self.body = Box(100 * mm, 40 * mm, 60 * mm)
        self.mouth = Extrude(Sketch.rect(4 * mm, 40 * mm).on(self.body.top), 20 * mm, cut=True)
        self.under = Extrude(Sketch.rect(60 * mm, 10 * mm).on(self.body.front, offset=(0 * mm, 5 * mm)), 40 * mm, cut=True)
