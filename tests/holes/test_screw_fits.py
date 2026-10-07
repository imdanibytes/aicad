"""screw_fits (M6a Task 6, spec §4, §9 criterion 3): the through and into holes coaxial within 0.2mm, the screw
engaging at least the minimum and not bottoming out, a failure naming the stock length that fits; the grip read
from the build (Decision 16), the holes paired nearest first (Decision 17)."""
import pytest

from aicad import M3, M3_FLAT, M3_HEATSET, M4, Assembly, Box, Holes, Part, build, hole, mm, screw_fits

POINTS = [(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]


class Base(Part):
    """A 40 x 20 x 20mm block with two M3 insert holes in its top (4.2 x 6.7mm printed)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=POINTS).through(self.block.top)


def stack(screw, length, spec=None, thickness=3, shift=0 * mm, points=POINTS, swap=False):
    """The base with a `thickness` lid on it, `spec` through the lid's top at `points`, the lid moved `shift`
    along x."""
    spec = spec or hole.clearance(M3_FLAT, seat="countersink")

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, thickness * mm)
            self.screws = Holes(spec, at=points).through(self.plate.top)

    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid().at(shift, 0 * mm, 20 * mm)

        def checks(self):
            through, into = (self.base.inserts, self.lid.screws) if swap else (self.lid.screws, self.base.inserts)
            yield screw_fits(screw, length, through=through, into=into)

    return Stack()


def result_of(assembly):
    result = build(assembly)
    [c] = [c for c in result.checks if c.name.startswith("screw_fits") or c.name == "checks"]
    return c


def test_an_m3x8_flat_head_engages_5_2mm_of_the_6_7mm_insert_hole():
    c = result_of(stack(M3_FLAT, 8 * mm))
    assert c.passed, c.message
    assert c.name == "screw_fits(M3x8)" and c.measured.value == pytest.approx(5.2)
    assert c.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


def test_too_short_a_screw_fails_naming_the_stock_length_that_fits():
    c = result_of(stack(M3_FLAT, 6 * mm))
    assert not c.passed
    assert c.message == ("M3x6 engages only 3.2mm < 4.7mm (the insert's length less 1mm, aicad's judgment: its "
                         "thread runs its whole length); M3x8 engages 5.2mm in the 6.7mm insert hole")


def test_too_long_a_screw_bottoms_out():
    c = result_of(stack(M3_FLAT, 10 * mm))
    assert not c.passed
    assert c.message == ("M3x10 engages 7.2mm, deeper than the 6.7mm insert hole: it bottoms out; M3x8 engages "
                         "5.2mm in the 6.7mm insert hole")


def test_a_socket_head_bears_on_its_counterbore_floor():
    c = result_of(stack(M3, 6 * mm, hole.clearance(M3, seat="counterbore"), thickness=5))
    assert not c.passed and c.measured.value == pytest.approx(6 - (5 - 3.2))
    assert c.message.endswith("; M3x8 engages 6.2mm in the 6.7mm insert hole")


def test_holes_off_axis_fail():
    c = result_of(stack(M3_FLAT, 8 * mm, shift=0.5 * mm))
    assert not c.passed and "0.50mm off-axis" in c.message and "at most 0.2mm" in c.message


def test_each_screw_needs_one_hole_of_each():
    c = result_of(stack(M3_FLAT, 8 * mm, points=POINTS[:1]))
    assert not c.passed
    assert c.message.startswith("1 through hole (stack.lid.screws) and 2 into holes (stack.base.inserts)")


def test_a_through_hole_that_is_no_clearance_hole_is_bad_check_args():
    c = result_of(stack(M3_FLAT, 8 * mm, swap=True))
    assert c.name == "checks" and c.code == "bad-check-args" and "through= takes a Holes made from hole.clearance" \
        in c.message


def test_a_screw_of_another_thread_is_bad_check_args():
    c = result_of(stack(M4, 8 * mm))
    assert c.code == "bad-check-args" and "the through hole is for M3_FLAT, not M4" in c.message


def test_an_off_axis_failure_names_the_pair_of_holes_and_the_offset():
    c = result_of(stack(M3_FLAT, 8 * mm, shift=0.5 * mm))
    assert c.message.startswith("stack.lid.screws hole 0 at (-10mm, 0mm) and stack.base.inserts hole 0 at (-10mm, 0mm) "
                                "are 0.50mm off-axis, at most 0.2mm")
    assert c.message.endswith("line the holes up: the into hole's axis lies (-0.5, 0, 0)mm from the through hole's")
    assert c.location == pytest.approx((-10, 0, 20))


def flat_lid(face: str):
    """A 3mm lid with two M3 flat-head countersunk holes drilled through its `face`."""

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 3 * mm)
            self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=POINTS).through(
                getattr(self.plate, face))

    return Lid


def placed(lid, z):
    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.lid = lid().at(0 * mm, 0 * mm, z)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.base.inserts)

    return Stack()


def test_a_lid_whose_holes_face_away_from_the_base_fails():
    c = result_of(placed(flat_lid("bottom"), 20 * mm))
    assert not c.passed and "face opposite ways" in c.message and "hole 0 at (-10mm, 0mm)" in c.message


def test_an_into_hole_before_the_through_hole_fails():
    c = result_of(placed(flat_lid("top"), -3 * mm))
    assert not c.passed and "before the through hole" in c.message


def test_holes_of_a_grandchild_are_encapsulation():
    class Outer(Assembly):
        def build(self):
            self.inner = stack(M3_FLAT, 8 * mm)
            self.base = Base()

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.inner.lid.screws, into=self.base.inserts)

    c = next(c for c in build(Outer()).checks if c.name == "screw_fits(M3x8)" and c.path == "outer")
    assert not c.passed and c.code == "encapsulation" and "not a hole of a direct child of outer" in c.message
