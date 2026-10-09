"""Test parts for the thread tests (G2a Tasks 4 and 5)."""
from aicad import Cylinder, Extrude, Holes, Length, Part, Sketch, Thread, hole, mm, thread

M10 = thread.metric("M10")


class Screw(Part):
    """An FDM M10 screw: a head, and 15mm of thread on its top."""

    process = "fdm"
    length: Length = 15 * mm
    bevel = False

    def build(self):
        self.head = Cylinder(8 * mm, 5 * mm)
        self.thread = Thread(M10, self.length, bevel=self.bevel).on(self.head.top)


class Rod(Part):
    """30mm of M10 alone (20 turns), machined: the basic profile."""

    process = "cnc"

    def build(self):
        self.thread = Thread(M10, 30 * mm)


class Beveled(Part):
    process = "fdm"

    def build(self):
        self.thread = Thread(M10, 15 * mm, bevel=True)


class Aside(Part):
    """A beveled thread placed .at() through a plate: its start, 5mm under the plate, is free."""

    process = "fdm"

    def build(self):
        self.plate = Extrude(Sketch.rect(20 * mm, 20 * mm), 5 * mm)
        self.thread = Thread(M10, 15 * mm, bevel=True).at(0 * mm, 0 * mm, -5 * mm)


class BeveledScrew(Screw):
    """The screw with 45deg lead-ins: its start cutter must not groove the head."""

    bevel = True


class AtHead(Part):
    """A beveled thread placed .at() on its head's top, not .on() it: its start has the head under it."""

    process = "fdm"

    def build(self):
        self.head = Cylinder(8 * mm, 5 * mm)
        self.thread = Thread(M10, 15 * mm, bevel=True).at(0 * mm, 0 * mm, 5 * mm)


class Small(Part):
    """An M4 thread: below the FDM floor."""

    process = "fdm"

    def build(self):
        self.thread = Thread(thread.metric("M4"), 10 * mm)


class Five(Part):
    process = "fdm"

    def build(self):
        self.thread = Thread(thread.metric("M5"), 10 * mm)


class Nut(Part):
    """An ISO 4032 M10 nut, printed: its hex and a tapped hole through it."""

    process = "fdm"
    thickness: Length = 8.4 * mm

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=thread.nut_hex(M10).across_flats), self.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)


class Tapped(Part):
    """A block with one tapped hole, blind or through, of `spec`, on a part of `process`."""

    process = "fdm"

    def __init__(self, spec, depth=None, **params):
        super().__init__(**params)
        self.spec, self.depth = spec, depth

    def build(self):
        self.block = Extrude(Sketch.rect(20 * mm, 20 * mm), 12 * mm)
        self.tapped = Holes(self.spec, self.depth).through(self.block.end)
