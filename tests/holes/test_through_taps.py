"""R2 fix G1 (fix-F-report's concern, an M6a bug): a screw into a tapped hole run through its part engages at most the
part's own thickness along the hole, and says when its tip stands out of the far face. Before, `screw_fits` read the
whole of `length - grip` as engaged (its into hole has no depth), and short-engagement's fix offered "an M5x20
engages 13.5mm" in a 12mm plate, or a deeper tap (`thread_length=14*mm`) that the plate can't hold and the through
hole's own check refuses (fix F's m1)."""
import pytest

from aicad import M5, Assembly, Box, Holes, Part, build, hole, mm, screw_fits

POINTS = [(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]


def fit(length, plate=12, lid=3, into=None, depth=None):
    """A `lid`mm plate with M5 clearance holes (the head on its top) over a `plate`mm 6061 plate with `into` M5 taps
    (through, unless `depth`), both machined."""
    spec = into or hole.tapped(M5)

    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(40 * mm, 20 * mm, plate * mm)
            args = (spec,) if depth is None else (spec, depth * mm)
            self.taps = Holes(*args, at=POINTS).through(self.slab.top)

    class Lid(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(40 * mm, 20 * mm, lid * mm)
            self.screws = Holes(hole.clearance(M5), at=POINTS).through(self.slab.top)

    class Stack(Assembly):
        def build(self):
            self.plate = Plate()
            self.lid = Lid().at(0 * mm, 0 * mm, plate * mm)

        def checks(self):
            yield screw_fits(M5, length * mm, through=self.lid.screws, into=self.plate.taps)

    [c] = [c for c in build(Stack()).checks if c.name.startswith("screw_fits")]
    return c


def test_a_screw_longer_than_a_through_tap_engages_the_plate_and_stands_out_of_it():
    c = fit(16)  # 13mm past the lid's 3, in a 12mm plate
    assert c.passed and c.warns is None, c.message
    assert c.measured.value == pytest.approx(12.0), c.measured
    assert c.message.startswith("M5x16 engages 12.0mm, all of the tapped hole (stack.plate is 12mm thick along it), "
                                "its tip 1.0mm out of its far face (needs 5mm), coaxial within 0.00mm"), c.message


def test_a_screw_within_a_through_tap_reads_as_before():
    c = fit(12)  # 9mm: short of 2·d, inside the plate
    assert c.passed and c.measured.value == pytest.approx(9.0)
    assert c.message.startswith("M5x12 engages 9.0mm in the tapped hole (needs 5mm)"), c.message


def test_short_engagements_fix_through_a_plate_engages_at_most_the_plate_and_says_the_tip_stands_out():
    c = fit(12, lid=6.5)  # 5.5mm (1.1·d): the router's beds' M5x12 before fix F
    assert c.warns == "short-engagement", c.message
    assert ": an M5x20 engages 12.0mm, its tip 1.5mm out of the far face, or allow('short-engagement'" in c.message, \
        c.message
    assert "13.5mm" not in c.message


def test_a_deeper_tap_the_plate_cant_hold_is_never_offered():
    """The router's foot brackets' M5x12 into a 10mm thread drilled 12.5mm in the 12mm base: a 14mm thread doesn't
    fit in 12mm (fix F's m1 refuses a through tap's thread longer than its hole), so the fix is the tap run through
    the plate, the screw's tip standing out of it."""
    c = fit(12, lid=3, into=hole.tapped(M5, thread_length=10 * mm), depth=12.5)
    assert c.warns == "short-engagement", c.message
    assert "thread_length=14" not in c.message and "thread_length=13" not in c.message, c.message
    assert (": an M5x16 in a tap run through the part (12mm) engages 12.0mm, its tip 1.0mm out of the far face "
            "(hole.tapped(M5) through), or allow('short-engagement'") in c.message, c.message


def test_a_deeper_tap_that_fits_in_the_plate_is_still_offered():
    c = fit(10, plate=20, lid=3, into=hole.tapped(M5, thread_length=8 * mm), depth=10.5)
    assert c.warns == "short-engagement", c.message
    assert "an M5x16 in a deeper tap engages 13.0mm (hole.tapped(M5, thread_length=13*mm))" in c.message, c.message


def test_a_through_tap_in_a_plate_thinner_than_the_least_engagement_fails_whatever_the_length():
    c = fit(10, plate=4)  # 7mm past the lid, in 4mm of plate: under 1·d
    assert not c.passed, c.message
    assert c.message.startswith("M5x10 engages at most 4.0mm: stack.plate is 4mm thick along the tapped hole, under "
                                "the 5mm of thread M5 needs (Nord-Lock: 1·d in steel)"), c.message
    assert "no screw length fixes that: a thicker part or a boss round the hole, or a nut behind it" in c.message
