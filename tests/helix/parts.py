"""Test parts for the helical features (G2a Tasks 1 and 2)."""
import math

from aicad import Angle, Chamfer, Cylinder, Extrude, HelicalSweep, Holes, Length, Part, Sketch, deg, mm
from aicad.kits import mech

SPEC = mech.GearSpec(20, 1.5 * mm)


class Twisted(Part):
    """A 20-tooth gear's outline twisted `twist` over `width`."""

    width: Length = 8 * mm
    twist: Angle = 10 * deg

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), self.width, twist=self.twist)


class Herringbone(Part):
    """One sweep: the section turns `twist` over the first half of `width` and back over the second."""

    width: Length = 8 * mm
    twist: Angle = 5 * deg

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), self.width, twist=self.twist, herringbone=True)


class TwistedHub(Part):
    """A twisted gear with a hub on its end and a bore through both."""

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), 8 * mm, twist=10 * deg)
        self.hub = Cylinder(8 * mm, 5 * mm).on(self.teeth.end)
        self.bore = Holes(4 * mm).through(self.hub.top)


class TwistedRect(Part):
    def build(self):
        self.bar = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, twist=90 * deg)


class ChamferedTwistedRect(Part):
    def build(self):
        self.bar = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, twist=90 * deg)
        self.edge = Chamfer(0.5 * mm, edges_of=self.bar.end)


P = 1.5
H = math.sqrt(3) / 2 * P
R = 5.0
R_MINOR = R - 5 * H / 8  # D1/2, 4.188101
C = 0.2
CORE_R = R_MINOR - C
T30 = math.tan(math.radians(30))


def m10_tooth(shift: float = -C):
    """The ISO 68-1 M10x1.5 tooth (crest P/8 at the major radius, 30deg flanks down to D1/2), moved `shift` along
    u, with a 0.05mm foot below D1/2, centred on v = 0: as aicad.thread will draw it (Task 3)."""
    def half(rho):
        return P / 4 - (rho - (R - 3 * H / 8)) * T30

    foot = R_MINOR - 0.05
    pts = [(foot, -half(foot)), (R, -half(R)), (R, half(R)), (foot, half(foot))]
    path = Sketch.path(start=((pts[0][0] + shift) * mm, pts[0][1] * mm))
    for u, v in pts[1:]:
        path = path.line_to(((u + shift) * mm, v * mm))
    return path.close()


class Threaded(Part):
    """A 15mm core at D1/2 - 0.2 with the M10 tooth swept on it, turned `phase` about the axis."""

    length: Length = 15 * mm
    phase: Angle = 0 * deg

    def build(self):
        self.core = Cylinder(CORE_R * mm, self.length)
        self.thread = HelicalSweep(m10_tooth(), 1.5 * mm, self.length).at(0 * mm, 0 * mm, turn=self.phase)


class LeftThreaded(Part):
    def build(self):
        self.core = Cylinder(CORE_R * mm, 15 * mm)
        self.thread = HelicalSweep(m10_tooth(), 1.5 * mm, 15 * mm, hand="left")


class TwoStart(Part):
    def build(self):
        self.core = Cylinder(CORE_R * mm, 15 * mm)
        self.thread = HelicalSweep(m10_tooth(), 3 * mm, 15 * mm, starts=2)


class Grooved(Part):
    """An 8.4mm nut blank bored to D1 + 0.4 with the M10 groove cut from its top face."""

    def build(self):
        self.body = Cylinder(9 * mm, 8.4 * mm)
        self.bore = Extrude(Sketch.circle((R_MINOR + C) * mm).on(self.body.top), cut=True)
        self.groove = HelicalSweep(m10_tooth(+C), 1.5 * mm, 8.4 * mm, cut=True).on(self.body.top)


class Coil(Part):
    """A first feature: a 1mm wire coiled at radius 5, 4 turns (a spring's sweep, spec §1.2)."""

    def build(self):
        self.coil = HelicalSweep(Sketch.circle(0.5 * mm).at(5 * mm, 0 * mm), 3 * mm, 12 * mm)


class Stepped(Part):
    """A bolt threaded up into its head (G2a Task 2 review): the tooth runs 33mm on a 30mm core under a 7mm head,
    crossing the shoulder plane at z = 30, turned `phase`."""

    phase: Angle = 0 * deg

    def build(self):
        self.core = Cylinder(CORE_R * mm, 30 * mm)
        self.head = Cylinder(7 * mm, 5 * mm).on(self.core.top)
        self.thread = HelicalSweep(m10_tooth(), 1.5 * mm, 33 * mm).at(0 * mm, 0 * mm, turn=self.phase)


CB_R, CB_DEPTH = 4.6, 2.0


class Counterbored(Part):
    """The M10 nut blank with a 4.6mm counterbore 2mm deep cut before the groove (G2a Task 2 review): the groove
    crosses the counterbore's floor, turned `phase`."""

    phase: Angle = 0 * deg

    def build(self):
        self.body = Cylinder(9 * mm, 8.4 * mm)
        self.bore = Extrude(Sketch.circle((R_MINOR + C) * mm).on(self.body.top), cut=True)
        self.cb = Extrude(Sketch.circle(CB_R * mm).on(self.body.top), CB_DEPTH * mm, cut=True)
        self.groove = HelicalSweep(m10_tooth(+C), 1.5 * mm, 8.4 * mm, cut=True).on(self.body.top, turn=self.phase)
