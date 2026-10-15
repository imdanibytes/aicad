"""Fuzzing `screw_fits` into a tap run through its part (R2 fix G1): over random plate and lid thicknesses and stock
screws, judged by an oracle from the stack's own numbers, never the check's:

- the engagement reported is min(length - lid, plate): never more thread than the plate holds;
- the screw passes iff that is at least 1·d (Nord-Lock's steel figure, the tapped hole's least): a longer screw never
  makes up for a thin plate;
- its tip is said to stand out of the far face, by length - lid - plate, iff it does;
- a short-engagement fix (under 2·d in 6061) never offers more engagement than the plate holds, nor a deeper tap.

The bug it pins: before, the whole of length - lid was engaged in a through tap (fix-F-report's "M5x20 engages
13.5mm" in a 12mm plate)."""
import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import M4, M5, M6, Assembly, Box, Holes, Part, build, hole, mm, screw_fits
from aicad.hole.checks import STOCK_MM

POINTS = [(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]
OFFERED = r"M\d+x[\d.]+ (?:in a [a-z ]+(?:\(\d+mm\) )?)?engages ([\d.]+)mm"  # a fix's screw and what it engages


def stack(screw, length, plate, lid):
    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(40 * mm, 20 * mm, plate * mm)
            self.taps = Holes(hole.tapped(screw), at=POINTS).through(self.slab.top)

    class Lid(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(40 * mm, 20 * mm, lid * mm)
            self.screws = Holes(hole.clearance(screw), at=POINTS).through(self.slab.top)

    class Stack(Assembly):
        def build(self):
            self.plate = Plate()
            self.lid = Lid().at(0 * mm, 0 * mm, plate * mm)

        def checks(self):
            yield screw_fits(screw, length * mm, through=self.lid.screws, into=self.plate.taps)

    [c] = [c for c in build(Stack()).checks if c.name.startswith("screw_fits")]
    return c


@given(screw=st.sampled_from([M4, M5, M6]), length=st.sampled_from([n for n in STOCK_MM if n >= 8]),
       plate=st.sampled_from([3.0, 4.5, 6.0, 8.0, 10.0, 12.0, 15.0, 20.0]),
       lid=st.sampled_from([2.0, 3.0, 5.0, 6.5, 8.0]))
def test_a_through_tap_holds_at_most_its_plate(screw, length, plate, lid):
    raw = length - lid
    if raw <= 0.5:
        return
    c = stack(screw, length, plate, lid)
    engaged, d = min(raw, plate), screw.d.value
    assert c.measured.value == pytest.approx(engaged, abs=1e-6), (c.message, engaged)
    assert c.passed == (engaged >= d - 1e-6), c.message
    stands = raw - plate
    said = re.search(r"its tip ([\d.]+)mm out of its far face", c.message.split("; short-engagement")[0])
    if c.passed:
        assert (said is not None) == (stands > 1e-6), c.message
        if said:
            assert float(said[1]) == pytest.approx(stands, abs=0.051), c.message
    if c.warns == "short-engagement":
        fix = c.message.split("; short-engagement")[1]
        offered = [float(x) for x in re.findall(OFFERED, fix)]
        assert all(x <= plate + 1e-6 for x in offered), (fix, plate)
        assert "deeper tap" not in fix, fix
