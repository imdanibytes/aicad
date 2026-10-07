"""no_interference(allow=) (M6a Task 6, spec §4, §9 criterion 3): an intended overlap passes up to its declared
volume and always reports the measured one; a printed press fit needs none, since its bore is never smaller than
its shaft."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, build, hole, mm, mm3, no_interference
from aicad.core.graph import ModelError
from aicad.core.units import UnitError

OVERLAP = math.pi * (3 ** 2 - 2.95 ** 2) * 10  # a 6mm pin in a 5.9mm bore, 10mm long: 9.346mm³


class Pin(Part):
    def build(self):
        self.body = Cylinder(3 * mm, 10 * mm)


def pressed(bore, process="none", allow=None):
    class Sleeve(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.bore = Holes(bore).through(self.body.top)

    Sleeve.process = process

    class Press(Assembly):
        def build(self):
            self.pin = Pin()
            self.sleeve = Sleeve()

        def checks(self):
            yield no_interference(self.pin, self.sleeve) if allow is None else \
                no_interference(self.pin, self.sleeve, allow=allow)

    [c] = build(Press()).checks
    return c


def test_without_allow_an_overlap_fails_as_before():
    c = pressed(5.9 * mm)
    assert not c.passed and c.measured.value == pytest.approx(OVERLAP, rel=1e-4) and "allowed" not in c.message


def test_an_overlap_within_allow_passes_reporting_its_volume():
    c = pressed(5.9 * mm, allow=10 * mm3)
    assert c.passed and c.measured.value == pytest.approx(OVERLAP, rel=1e-4)
    assert "within the allowed 10mm³" in c.message and c.expected.value == 10 * mm3


def test_an_overlap_over_allow_fails():
    c = pressed(5.9 * mm, allow=5 * mm3)
    assert not c.passed and "over the allowed 5mm³" in c.message


def test_a_printed_press_bore_passes_with_no_allow():
    c = pressed(hole.bore(6 * mm, fit="press"), "fdm")
    assert c.passed and c.measured.value == 0


def test_allow_is_a_volume():
    with pytest.raises(UnitError, match=r"expected a volume like 8\*mm3"):
        no_interference(Pin(), Pin(), allow=1 * mm)
    assert str(8 * mm3) == "8mm³"


def test_allow_with_no_overlap_says_so():
    c = pressed(hole.bore(6 * mm, fit="press"), "fdm", allow=1 * mm3)
    assert c.passed and c.message == "press.pin and press.sleeve do not overlap (allowed 1mm³)"
    assert c.measured.value == 0 and str(c.expected) == "<= 1mm³"


def test_a_negative_allow_is_refused():
    with pytest.raises(ModelError, match="0mm³ or more, got -1mm³") as err:
        no_interference(Pin(), Pin(), allow=-1 * mm3)
    assert err.value.code == "bad-check-args"
