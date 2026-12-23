"""A passing sweep's joints (`RigidSweep.joints`, `kernel.thread_travel`): a pin reaches both its links and is the diameter it says (#310,
#311), and a nut stays on its screw over the whole travel (#312). Expected values are counted by hand from each
model's lengths."""
import pytest

from aicad import (Assembly, Box, Cylinder, Datum, Holes, Length, Part, SignedLength, Thread, build, check, deg, hole,
                   mm, thread)
from aicad.kits import mech


class Link(Part):
    """A 6mm plate from z 0, bored at its origin."""

    process = "cnc"
    material = "steel"
    bore: Length = 5.2 * mm
    off: SignedLength = 0 * mm  # where along the link the bore is

    def build(self):
        self.bar = Box(50 * mm, 14 * mm, 6 * mm).at(18 * mm, 0 * mm, 0 * mm)
        self.at_origin = Datum.frame(at=(self.off, 0 * mm, 0 * mm), normal="-z")
        self.hole = Holes(self.bore).through(self.at_origin)


class Rod(Part):
    process = "turn"
    material = "steel"
    d: Length = 5 * mm
    length: Length = 14 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, self.length)


class Bush(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(6 * mm, 6 * mm)
        self.bore = Holes(5.2 * mm).through(self.body.bottom)


class Hinge(Assembly):
    """Two links, z 0 to 6 and 7 to 13, on one pin from z 0: it needs 13mm to fill both."""

    length: Length = 13 * mm
    typed = None
    bushed = False
    off = 0.0

    def build(self):
        self.low = Link()
        self.high = Link(bore=12 * mm if self.bushed else 5.2 * mm, off=self.off * mm).at(0 * mm, 0 * mm, 7 * mm)
        self.pin = Rod(length=self.length)
        bolt = [self.pin]
        if self.bushed:  # a bush in the upper link, round the pin
            self.bush = Bush().at(0 * mm, 0 * mm, 7 * mm)
            bolt.append(self.bush)
        self.lk = mech.Linkage(self.low, [mech.LinkPin("p", self.low, (0, 0), self.high, (0, 0), d=self.typed,
                                                       bolt=bolt)],
                               drive="p", range=(0 * deg, 60 * deg), name="swing")

    def checks(self):
        yield mech.turns_ok(self, self.lk)


def _turns(model):
    return next(c for c in build(model).checks if c.name.startswith("turns("))


def _hinge(typed=None, bushed=False, off=0.0, **params):
    kind = type("Hinge", (Hinge,), {"typed": typed, "bushed": bushed, "off": off, "__module__": __name__})
    return _turns(kind(**params))


def test_a_pin_through_both_links_passes_and_says_nothing():
    got = _hinge()
    assert got.passed and "pins:" not in got.message, got.message


def test_a_pin_that_stops_short_of_its_second_link_fails():
    got = _hinge(length=6.5 * mm)
    assert not got.passed and "passes through both low's 6mm hole and high's 6mm" in got.message, got.message


def test_a_pin_short_of_a_link_bored_elsewhere_fails():
    got = _hinge(length=6.2 * mm, off=20.0)
    assert not got.passed and "passes through both low's 6mm hole and high," in got.message, got.message


@pytest.mark.parametrize("length, filled, ok", [(9.2, 2.2, False), (9.6, 2.6, True)])
def test_a_pin_fills_half_its_diameter_of_each_link(length, filled, ok):
    """Half of min(6, 5) = 2.5mm."""
    got = _hinge(length=length * mm)
    assert got.passed is ok and f"{filled:g}" in got.message and "high's 6mm" in got.message, got.message


def test_a_diameter_the_bolt_does_not_have_is_refused():
    assert _hinge(typed=5 * mm).passed
    got = _hinge(typed=10 * mm)
    assert not got.passed and "d=10mm" in got.message and "is Ø5mm there" in got.message, got.message


def test_a_bush_round_the_pin_is_not_the_pin():
    """A pin that stops under the upper link's bush leaves the two apart, though each hole is filled."""
    assert _hinge(typed=5 * mm, bushed=True).passed
    got = _hinge(bushed=True, length=6.5 * mm)
    assert got.passed is False, got.message


class Clip(Part):
    """A ring at z -1 to 0, its eye narrower than the pin it keeps in."""

    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(6 * mm, 1 * mm).at(0 * mm, 0 * mm, -1 * mm)
        self.eye = Holes(4 * mm).through(self.body.bottom)


class Kept(Assembly):
    def build(self):
        self.plate = Link()
        self.clip = Clip()


class Clipped(Assembly):
    """A link that carries the clip that keeps its pin in: a piston and its circlips."""

    length: Length = 13 * mm

    def build(self):
        self.low = Kept()
        self.high = Link().at(0 * mm, 0 * mm, 7 * mm)
        self.pin = Rod(length=self.length)
        self.lk = mech.Linkage(self.low, [mech.LinkPin("p", self.low, (0, 0), self.high, (0, 0), bolt=self.pin)],
                               drive="p", range=(0 * deg, 60 * deg), name="swing")

    def checks(self):
        yield mech.turns_ok(self, self.lk)


def test_the_eye_of_a_circlip_is_not_the_pins_hole():
    got = _turns(Clipped())
    assert got.passed, got.message
    got = _turns(Clipped(length=6.5 * mm))
    assert not got.passed and "passes through both low's 6mm hole and high's 6mm" in got.message, got.message


class Screw(Part):
    process = "turn"
    material = "steel"
    length: Length = 60 * mm

    def build(self):
        self.head = Cylinder(8 * mm, 5 * mm).at(0 * mm, 0 * mm, -5 * mm)
        self.thread = Thread(thread.trapezoidal("Tr10x2"), self.length).on(self.head.top)


class Nut(Part):
    """20mm of thread, z 0 to 20."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 20 * mm)
        self.tap_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.tapped = Holes(hole.tapped(thread.trapezoidal("Tr10x2")), depth=20 * mm).through(self.tap_at)


class Jack(Assembly):
    """The nut's near face runs from 10 to 45 along a screw of 60: 20mm engaged to 40, 15 at 45."""

    length: Length = 60 * mm
    end: Length = 45 * mm
    listed = False

    def build(self):
        self.screw = Screw(length=self.length)
        self.nut = Nut().at(0 * mm, 0 * mm, 10 * mm)
        self.other = Nut().at(100 * mm, 0 * mm, 10 * mm)

    def checks(self):
        slide = mech.Slide(self.nut, along="+z", range=(10 * mm, self.end), at=10 * mm, rides=[self.screw])
        cross = mech.Slide(self.other, along="+x", range=(100 * mm, 110 * mm), at=100 * mm)
        yield mech.turns_ok(self, [slide, cross] if self.listed else slide)
        got = thread.engaged(self.screw.thread, self.nut.tapped, over=slide)
        yield check("engaged", True, measured=got)
        yield check("as built", True, measured=thread.engaged(self.screw.thread, self.nut.tapped))


class JackOfTwo(Jack):
    listed = True


@pytest.mark.parametrize("kind, length, left", [(Jack, 60, 15.0), (Jack, 54, 9.0), (JackOfTwo, 40, 0.0)])
def test_a_nut_stays_on_its_screw_over_the_travel(kind, length, left):
    """The screw's end at `length`, the nut's near face at 45 there: length - 45 engaged, at least Tr10's 10mm."""
    result = build(kind(length=length * mm))
    by = {c.name: c for c in result.checks}
    got = next(c for c in result.checks if c.name.startswith("turns("))
    assert got.passed is (left >= 10), got.message
    assert (f"{left:.4g}mm of thread" if got.passed else f"{left:.2f}mm of Tr10x2 thread") in got.message, got.message
    assert by["engaged"].measured.value == pytest.approx(left, abs=0.05)
    assert by["as built"].measured.value == pytest.approx(20, abs=0.05)
