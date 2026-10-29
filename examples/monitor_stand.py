"""A desk stand for a monitor on VESA 100, written as the steps a person would say: make a base; attach a rail to
the base through its left holes; make a head to VESA MIS-D 100 with a boss extruded up to the pad's back face;
attach the head to the rail's front, near its top.

Each step is one line of the stand's `build()`: a part made, then `attach()`ed to what holds it. The rail goes on
the base by its two hole patterns (the holes land on the holes); the head goes on the rail's front by faces, its
place given in the rail's own axes, so no one works out a coordinate in the stand's. Every part is milled 6061.

    uv run aicad build examples/monitor_stand.py
    uv run python examples/monitor_stand.py"""
from aicad import (M4, M5, Assembly, Box, Datum, Extrude, Holes, Length, Part, Sketch, attach, build, clearance, deg,
                   hole, mm, xyz)
from aicad.cards import vesa

VESA = vesa.MIS_D(100)  # four M4 on a 100mm square: displays 12 to 22.9in


class Base(Part):
    """The base plate, the rail's two M5 taps on its left."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.plate = Box(300 * mm, 220 * mm, 12 * mm)
        self.left_holes = Holes(hole.tapped(M5), at=[xyz(x=-110 * mm, y=y) for y in (-15 * mm, 15 * mm)]).through(
            self.plate.top)
        self.port("left_holes", self.left_holes, hardware=M5)
        self.port("seat", self.plate.top, load="down")  # the rail stands on it


class Rail(Part):
    """The upright: a 40 x 60mm bar, two M5 clearance holes up into its foot."""

    process, material = "cnc", "aluminium_6061"
    height: Length = 350 * mm

    def build(self):
        self.bar = Box(40 * mm, 60 * mm, self.height)
        self.foot = Holes(clearance(M5), 20 * mm, at=[(0 * mm, y) for y in (-15 * mm, 15 * mm)]).through(
            self.bar.bottom)
        self.port("foot", self.foot, hardware=M5)
        self.port("bottom", self.bar.bottom, load="up")  # it stands on the base


class Head(Part):
    """The VESA head: the bracket's pad, its four M4 holes, and a boss behind it, extruded from a plane 30mm behind
    the pad up to the pad's back face; the boss's back goes on the rail."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.pad = Extrude(VESA.pad_outline(), VESA.plate)
        self.holes = Holes(VESA.hole, at=VESA.pattern()).through(self.pad.start)
        self.follows(VESA, pad=self.pad.start, holes=self.holes, screw_seat=self.pad.end)
        self.behind = Datum.frame(at=(0 * mm, 0 * mm, VESA.plate + 30 * mm), normal="-z")
        self.boss = Extrude(Sketch.rect(40 * mm, 60 * mm).on(self.behind), until=self.pad.end)
        self.port("back", self.boss.start)


class MonitorStand(Assembly):
    def build(self):
        # 1. make a base
        self.base = Base()
        # 2. attach a rail to the base through its left holes
        self.rail = Rail()
        attach(self.rail.foot, to=self.base.left_holes, turn=0 * deg)
        # 3. make the VESA head, and attach it to the rail's front, 60mm under its top
        self.head = Head()
        attach(self.head.back, to=self.rail.facing("-y"), at=xyz(x=0 * mm, z=self.rail.height - 60 * mm))


__main_part__ = MonitorStand

if __name__ == "__main__":
    print(build(MonitorStand()))
