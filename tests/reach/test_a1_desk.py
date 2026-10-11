"""A desk for reach (A1 spec §6, §9.2): a machine standing on feet stands on a desk, the plane under its feet; a
screw driven up from under its base is blocked by it, and passes with desk=False (driven at the bench), saying so."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Part, Pose, build, hole, mm, reach, xyz
from aicad.parts import Foot
from aicad.profile import Profile

PETG = Profile(process="fdm", material="petg")


class Base(Part):
    """A 120 x 120 x 8mm plywood board, two M3 counterbored up through it from below for the tower's inserts."""

    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(120 * mm, 120 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -8 * mm), normal="-z")
        self.up = Holes(hole.clearance(M3, seat="counterbore"), at=[xyz(x=x, y=0 * mm) for x in (-10 * mm, 10 * mm)]
                        ).through(self.under)


class Tower(Part):
    def build(self):
        self.block = Box(40 * mm, 20 * mm, 30 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x, y=0 * mm) for x in (-10 * mm, 10 * mm)]
                             ).through(self.block.bottom)


class Stand(Assembly):
    """The tower on the base, the base on four rubber feet (or none)."""

    desk = True
    feet_too = True

    def build(self):
        self.base = Base()
        self.tower = Tower()
        if self.feet_too:
            self.feet = Foot("SJ5003").at_each([Pose(x, y, -8 * mm) for x in (-50 * mm, 50 * mm)
                                                for y in (-50 * mm, 50 * mm)])

    def checks(self):
        yield reach(self.base.up, desk=self.desk)


def _reach(**attrs):
    [c] = [c for c in build(type("S", (Stand,), attrs)(), PETG).checks if c.name.startswith("reach")]
    return c


def test_a_screw_driven_up_from_under_a_base_on_feet_meets_the_desk():
    c = _reach()
    assert c.status == "fail" and c.code == "tool-blocked", c.message
    assert "is blocked by the desk under the feet" in c.message and "(1 more blocked)" in c.message, c.message
    assert c.message.endswith("fix: drive it from above, or at the bench before the machine stands "
                              "(reach(..., desk=False))"), c.message


def test_at_the_bench_it_passes_and_says_so():
    c = _reach(desk=False)
    assert c.status == "pass" and c.name == "reach(base.up) at the bench", c.name
    assert "2 screws reachable at the bench (desk=False: the desk under the feet left out)" in c.message, c.message


def test_with_no_feet_there_is_no_desk():
    c = _reach(feet_too=False)
    assert c.status == "pass" and "at the bench" not in c.message, c.message
