"""Small toleranced parts for the gdt kit's tests."""
from aicad import Assembly, Box, Cylinder, Holes, Length, Part, hole, mm, relate
from aicad.kits import gdt


class Base(Part):
    """A plate with a bore square to its top, two holes placed from both, and an end."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.b = Box(100 * mm, 60 * mm, 20 * mm)
        self.h = Holes(hole.bore(20 * mm, fit="slide"), depth=15 * mm).through(self.b.top)
        self.pins = Holes(hole.bore(6 * mm, fit="slide"), at=[(30 * mm, 10 * mm), (-30 * mm, 10 * mm)]).through(self.b.top)
        self.fit(self.h, "H7")
        self.fit(self.pins, "H8")
        gdt.datum(self, "A", self.b.top)
        gdt.perpendicular(self, self.h, 0.02 * mm, "A")
        gdt.datum(self, "B", self.h)
        gdt.position(self, self.pins, 0.1 * mm, "A", "B", mmc=True)
        gdt.profile(self, self.b.right, 0.1 * mm, "A", "B")


class Plug(Part):
    """A flanged plug for `Base`'s bore."""

    process, material = "cnc", "aluminium_6061"
    band: Length = 0.05 * mm

    def build(self):
        self.f = Cylinder(20 * mm, 8 * mm)
        self.s = Cylinder(10 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.fit(self.s, "g6")
        gdt.datum(self, "A", self.f.bottom)
        gdt.perpendicular(self, self.s, 0.01 * mm, "A")
        gdt.datum(self, "B", self.s)
        gdt.profile(self, self.f.top, self.band, "A")
        gdt.position(self, self.f.side, 0.04 * mm, "A", "B")


class Shaft(Part):
    """A shaft measured from its two seats as one datum: a common datum, a shifted zone, form and run-out."""

    process, material = "cnc", "steel"

    def build(self):
        self.a = Cylinder(10 * mm, 20 * mm)
        self.mid = Cylinder(15 * mm, 30 * mm).on(self.a.top)
        self.c = Cylinder(10 * mm, 20 * mm).on(self.mid.top)
        self.fit(self.a, "k6")
        self.fit(self.c, "g6")
        gdt.datum(self, "A", self.a)
        gdt.datum(self, "B", self.c)
        gdt.datum(self, "C", self.mid.bottom)
        gdt.position(self, self.a, 0.005 * mm, "A-B")
        gdt.perpendicular(self, self.mid.bottom, 0.01 * mm, "A-B")
        gdt.profile(self, self.mid.top, 0.05 * mm, "A-B", "C", shift=-0.02 * mm)
        gdt.runout(self, self.mid, 0.02 * mm, "A-B")
        gdt.flat(self, self.mid.top, 0.004 * mm)
        gdt.cylindrical(self, self.a, 0.003 * mm)


class Rig(Assembly):
    """The plug in the base, resting on its flange, and two shafts beside them, one turned on its side."""

    band: Length = 0.05 * mm

    def build(self):
        self.base = Base()
        self.plug = Plug(band=self.band).at(0 * mm, 0 * mm, 20 * mm)
        self.shafts = [Shaft().at(200 * mm, 0 * mm, 0 * mm), Shaft().at(300 * mm, 0 * mm, 40 * mm, axis="+y")]
        relate(self.plug.f.bottom, self.base.b.top, "rests")
        relate(self.plug.s, self.base.h, "slides")
