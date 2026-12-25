"""Flat seals (fluids round two): a washer's compression and seating stress by hand (`WasherSpec.checks`), and
`fluid.seated_ok` measured on a placed joint: a washer between two plates is compressed by what they overlap it; a
plate that stops short leaves it loose; a diaphragm's clamped rim and centre are read the same way."""
import pytest

from aicad import Assembly, Cylinder, Part, SignedLength, build, mm
from aicad.core.graph import ModelError
from aicad.kits import fluid
from aicad.profile import Profile

W = fluid.washer(24 * mm, 15 * mm, 2 * mm)


def test_by_hand():
    ok = {c.name.split(": ")[1]: c for c in W.checks(1.5 * mm, 10 * fluid.bar)}
    assert ok["compression"].ok and ok["compression"].measured == "25%" and ok["seating stress"].ok
    loose = {c.name.split(": ")[1]: c for c in W.checks(1.9 * mm, 10 * fluid.bar)}
    assert not loose["compression"].ok and "tighten" in loose["compression"].fix
    assert not loose["seating stress"].ok  # 5% of 4MPa is under 0.5 x 1MPa
    crushed = next(iter(W.checks(1.0 * mm, 10 * fluid.bar)))
    assert not crushed.ok and "more room" in crushed.fix


class Plate(Part):
    process = "turn"
    material = "brass"

    def build(self):
        self.body = Cylinder(15 * mm, 5 * mm)


class Joint(Assembly):
    gap: SignedLength = 1.5 * mm

    def build(self):
        self.a = Plate()
        self.w = fluid.SealWasher(W, 5 * mm)
        self.b = Plate().at(0 * mm, 0 * mm, 5 * mm + self.gap)

    def checks(self):
        yield fluid.seated_ok(self.w, pressure=10 * fluid.bar)


@pytest.mark.parametrize("gap, status, words", [
    (1.5, "pass", "compressed 25% to 25%"),
    (1.9, "fail", "compressed only 5%"),
    (1.2, "fail", "compressed 40%"),
    (2.5, "fail", "nothing clamps it"),
    (0.0, "fail", "compressed 100%"),  # the plates meet through it: crushed, not loose
])
def test_seated_reads_the_clamp(gap, status, words):
    [c] = build(Joint(gap=gap * mm), Profile(process="turn")).checks
    assert c.status == status and words in c.message, c.message


def test_seated_needs_a_thickness_for_a_part_without_a_spec():
    class Bare(Assembly):
        def build(self):
            self.a = Plate()

        def checks(self):
            yield fluid.seated_ok(self.a, pressure=1 * fluid.bar)

    [c] = build(Bare(), Profile(process="turn")).checks
    assert c.status == "error" or "thickness" in c.message


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.washer(10 * mm, 12 * mm, 1 * mm), "under its outside"),
    (lambda: fluid.washer(24 * mm, 15 * mm, 5 * mm), "thinner than its land"),
    (lambda: fluid.washer(24 * mm, 15 * mm, 2 * mm, material="cork"), "epdm"),
])
def test_refusals(call, words):
    with pytest.raises(fluid.SealError, match=words):
        call()


@pytest.mark.parametrize("given, words", [
    ({"thickness": 0 * mm}, "more than 0mm"),
    ({"pressure": -1 * fluid.bar}, "0 or more"),
])
def test_seated_refuses_a_seal_of_no_thickness_or_a_pressure_below_none(given, words):
    """#134: a thickness of 0 was read as the seal's drawn one, and passed."""
    with pytest.raises(ModelError, match=words):
        fluid.seated_ok(fluid.SealWasher(W, 5 * mm), **{"pressure": 1 * fluid.bar, **given})
