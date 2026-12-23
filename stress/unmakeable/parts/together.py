"""Assemblies whose parts are each fine and that can't be put together, or whose screws can't be turned."""
from aicad import (M4, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, build_order,
                   deg, hole, mm, no_interference, reach, screw_fits)
from aicad.parts import Screw

__main_part__ = None

EXPECT = {
    "TrappedBall": dict(ok=False, code="build_order", note="a 30mm ball in a one-piece cage with 20mm windows"),
    "TrappedBall -o window=34mm": dict(ok=True, note="the same cage with windows it goes through"),
    "ShelfScrew": dict(ok=False, code=("reach", "tool-blocked"), note="a screw head 15mm under a shelf: no key reaches it, and the screw can't go in"),
    "ShelfScrew -o room=150mm": dict(ok=True, note="room for the key and the screw"),
    "KeyRing": dict(ok=False, code="build_order", note="two closed one-piece rings linked like a chain: they can't be linked after they are made"),
    "Dovetail": dict(ok=True, note="a slide that goes on along its length only"),
    "Dovetail -o stop=5mm": dict(ok=False, code="build_order", note="the same with both ends closed"),
}


class Cage(Part):
    process, material = "fdm", "petg"
    window: Length = 20 * mm

    def build(self):
        wall = 5 * mm
        self.floor = Box(60 * mm, 60 * mm, wall)
        self.roof_level = Datum.offset(self.origin, 55 * mm)
        for i, (x, y) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
            self.add(f"side_{i}", Box(wall if x else 60 * mm, wall if y else 60 * mm, 60 * mm)
                     .at(x * 27.5 * mm, y * 27.5 * mm, 0 * mm))
        self.roof = Box(60 * mm, 60 * mm, wall).on(self.roof_level)
        self.x = Extrude(Sketch.rect(self.window, self.window).on(self.side_0.right, offset=(0 * mm, 0 * mm)), wall, cut=True)
        self.y = Extrude(Sketch.rect(self.window, self.window).on(self.side_2.back, offset=(0 * mm, 0 * mm)), wall, cut=True)


class Ball(Part):
    process, material = "turn", "steel"

    def build(self):
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.path(start=(0 * mm, -15 * mm)).arc_to((0 * mm, 15 * mm), center=(0 * mm, 0 * mm))
                            .close().on(self.axis))


class TrappedBall(Assembly):
    window: Length = 20 * mm

    def build(self):
        self.cage = Cage(window=self.window)
        self.ball = Ball().at(0 * mm, 0 * mm, 30 * mm)

    def checks(self):
        yield no_interference(self.cage, self.ball)
        yield build_order(self)


class Shelf(Part):
    process, material = "cnc", "aluminium_6061"
    room: Length = 15 * mm

    def build(self):
        self.foot = Box(60 * mm, 40 * mm, 8 * mm)
        self.back = Box(8 * mm, 40 * mm, self.room + 16 * mm).at(-26 * mm, 0 * mm, 0 * mm)
        self.roof = Box(60 * mm, 40 * mm, 8 * mm).at(0 * mm, 0 * mm, self.room + 8 * mm)
        self.screws = Holes(hole.clearance(M4), at=[(5 * mm, 0 * mm)]).through(self.foot.top)


class Base(Part):
    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 80 * mm, 15 * mm).at(0 * mm, 0 * mm, -15 * mm)
        self.taps = Holes(hole.tapped(M4), 12 * mm, at=[(5 * mm, 0 * mm)]).through(self.body.top)


class ShelfScrew(Assembly):
    room: Length = 15 * mm

    def build(self):
        self.base = Base()
        self.shelf = Shelf(room=self.room)
        self.screw = Screw("ISO 4762 M4", length=16 * mm).at(5 * mm, 0 * mm, 8 * mm, axis="-z")

    def checks(self):
        yield screw_fits(M4, 16 * mm, through=self.shelf.screws, into=self.base.taps)
        yield reach(self.shelf.screws)
        yield build_order(self)


class Ring(Part):
    process, material = "turn", "steel"

    def build(self):
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.circle(2 * mm).on(self.axis, offset=(12 * mm, 0 * mm)), offset=-12 * mm)


class KeyRing(Assembly):
    def build(self):
        self.a = Ring()
        self.b = Ring().at(12 * mm, 0 * mm, 0 * mm, axis="+y")

    def checks(self):
        yield no_interference(self.a, self.b)
        yield build_order(self)


class Rail(Part):
    process, material = "none", "steel"
    stop: Length = 0 * mm

    def build(self):
        tail = (Sketch.path(start=(-10 * mm, 0 * mm)).line_to((10 * mm, 0 * mm)).line_to((15 * mm, 10 * mm))
                .line_to((-15 * mm, 10 * mm)).close())
        self.bed = Box(100 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.end = Datum.frame(at=(-50 * mm, 0 * mm, 0 * mm), normal="+x", up="+z")
        self.tail = Extrude(tail.on(self.end), 100 * mm)
        if self.stop > 0 * mm:
            self.stop_a = Box(self.stop, 40 * mm, 30 * mm).at(-50 * mm - self.stop / 2, 0 * mm, -10 * mm)
            self.stop_b = Box(self.stop, 40 * mm, 30 * mm).at(50 * mm + self.stop / 2, 0 * mm, -10 * mm)


class Shoe(Part):
    process, material = "none", "brass"

    def build(self):
        slot = (Sketch.path(start=(-10.2 * mm, 0 * mm)).line_to((10.2 * mm, 0 * mm)).line_to((15.3 * mm, 10.2 * mm))
                .line_to((-15.3 * mm, 10.2 * mm)).close())
        self.body = Box(40 * mm, 40 * mm, 18 * mm)
        self.end = Datum.frame(at=(20 * mm, 0 * mm, 0 * mm), normal="+x", up="+z")
        self.slot = Extrude(slot.on(self.end), 40 * mm, cut=True)


class Dovetail(Assembly):
    stop: Length = 0 * mm

    def build(self):
        self.rail = Rail(stop=self.stop)
        self.shoe = Shoe().at(0 * mm, 0 * mm, 0.1 * mm)

    def checks(self):
        yield no_interference(self.rail, self.shoe)
        yield build_order(self)
