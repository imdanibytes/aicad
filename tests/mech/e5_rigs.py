"""E5's test rigs (`tests/mech/test_statics.py`, `test_fuzz_statics.py`): a bar swinging about a level axis, a
block on a slide, and the bar balanced by a zero-free-length extension spring (F0 = k L0, so F = k L: a spring of
rate k from a point `a` above the pivot to one `b` out along the bar balances m g r when k a b = m g r, at every
angle)."""
from aicad import Assembly, Box, Cylinder, Datum, Part, deg, mm
from aicad.core.units import N
from aicad.kits import mech
from aicad.kits.mech.kernel.virtual_work import Statics
from aicad.core.surroundings import STANDARD_GRAVITY as G
from aicad.profile import Profile

SPEC = mech.ExtensionSpec(0.6 * mm, 10 * mm, 60, initial=0.5 * N)
ZERO = mech.ExtensionSpec(0.6 * mm, 10 * mm, 60, initial=SPEC.rate.value * SPEC.free.value * N)  # F = k L


class Bar(Part):
    """A 90 x 10 x 10mm bar along +x from its pivot, its centre line on the axis, about +y there (`pivot`)."""

    material = "steel"

    def build(self):
        self.bar = Box(90 * mm, 10 * mm, 10 * mm).at(45 * mm, 0 * mm, -5 * mm)  # its centre on the axis
        self.pivot_at = Datum.frame(normal="+y")
        self.port("pivot", self.pivot_at)


class Peg(Part):
    """A Ø4 pin standing 25mm along +y from its origin, a hook port 20mm up (n +y)."""

    material = "steel"

    def build(self):
        self.pin = Cylinder(2 * mm, 25 * mm)
        self.hook_at = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.port("hook", self.hook_at)


class Block(Part):
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 10 * mm)


class Pendulum(Assembly):
    """The bar swinging -30 to 60deg about +y (positive turns its tip down; built level, at 0); a spring from a peg `a` above the pivot to
    one `b` out on the bar when `spring` (None: none); a block on a vertical slide off to one side."""

    a = 100.0
    b = 80.0
    spring = None
    lo, hi = -30.0, 60.0

    def build(self):
        self.bar = Bar()
        self.tail = Peg().at(self.b * mm, 0 * mm, 0 * mm, axis="+y")
        self.anchor = Peg().at(0 * mm, 0 * mm, self.a * mm, axis="+y")
        self.block = Block().at(300 * mm, 0 * mm, 0 * mm)
        if self.spring is not None:
            self.coil = mech.ExtensionSpring(self.spring, self.anchor.hook, self.tail.hook)
        self.swing = mech.Swing(self.bar, about=self.bar.pivot, range=(self.lo * deg, self.hi * deg), at=0 * deg,
                                carried=[self.tail])
        self.lift = mech.Slide(self.block, along="+z", range=(0 * mm, 50 * mm))


def statics(result, motions, loads=()) -> Statics:
    return Statics(result.built, motions, label="test", source=None, profile=Profile(), loads=loads)


def balancing_a(result, spec) -> float:
    """The anchor height that balances the bar with `spec` at zero free length: k a b = g (m r + m_spring b / 2), the
    bar and its tail peg's moment about the pivot and half the spring's wire at the tail."""
    from aicad.kernel.mass import MassReader

    rig = result.built.part
    reader = MassReader(result.built, Profile())
    grams, c = reader.centre([rig.bar, rig.tail])
    wire = rig.coil.own_grams()
    moment = G / 1000 * (grams * c[0] + wire * rig.b / 2)  # N·mm
    return moment / (spec.rate.value * rig.b)
