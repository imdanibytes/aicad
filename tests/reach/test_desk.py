"""A desk for reach (A1 spec §6, §9.2): a machine standing on feet stands on a desk, the plane under its feet; a
screw driven up from under its base is blocked by it, and passes with desk=False (driven at the bench), saying so."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Part, Pose, build, hole, mm, reach, xyz
from aicad.parts import Foot
from aicad.profile import Profile
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach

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
    # probe FINDINGS quick fix 4: the fix before the detail, in the first 200 characters
    assert ("fix: drive it from above, or at the bench before the machine stands (reach(..., desk=False))"
            in c.message[:200]), c.message
    assert c.message.index("fix: ") < c.message.index("reaches below the plane"), c.message


def test_at_the_bench_it_passes_and_says_so():
    c = _reach(desk=False)
    assert c.status == "pass" and c.name == "reach(base.up) at the bench", c.name
    assert "2 screws reachable at the bench (desk=False: the desk under the feet left out)" in c.message, c.message


def test_with_no_feet_there_is_no_desk():
    c = _reach(feet_too=False)
    assert c.status == "pass" and "at the bench" not in c.message, c.message


# --- A1 batch fixes (T9 minors): the desk where the machine is placed, its feet nested, at a pose; from above it does
# not block; at the bench without feet and over any_of, the message says so as the name does


def _hit(top, path):
    [c] = [c for c in build(top, PETG).checks if c.path == path and c.name.startswith("reach")]
    assert c.status == "fail" and "is blocked" in c.message and "by the desk under the feet" in c.message, c.message
    return c


def test_the_desk_is_under_the_feet_where_the_machine_is_placed():
    from aicad import deg

    class Placed(Assembly):
        def build(self):
            self.stand = Stand().at(10 * mm, 0 * mm, 50 * mm, turn=90 * deg)

    flat, placed = _hit(Stand(), "stand").location, _hit(Placed(), "placed.stand").location
    assert flat == pytest.approx((-10.0, 0.0, -38.45), abs=1e-6)
    assert placed == pytest.approx((10.0, -10.0, 11.55), abs=1e-6)  # 50mm up, turned: x -10 now y -10


def test_feet_two_levels_down_stand_the_machine_on_the_desk():
    from aicad import deg

    class Exporting(Stand):
        def build(self):
            super().build()
            self.port("base", self.base)

        def checks(self):
            return ()

    class Outer(Assembly):
        def build(self):
            self.stand = Exporting().at(0 * mm, 0 * mm, 30 * mm, turn=45 * deg)

        def checks(self):
            yield reach(self.stand.base.up)

    c = _hit(Outer(), "outer")
    assert c.location == pytest.approx((-7.0710678, -7.0710678, -8.45), abs=1e-6)


def test_at_a_pose_the_desk_stays_and_the_message_says_where():
    from aicad.kits import mech

    class Posed(Stand):
        def checks(self):
            yield reach(self.base.up, at=mech.Slide(self.tower, along="+x", range=(0 * mm, 20 * mm)).to(20 * mm))

    c = _hit(Posed(), "posed")
    assert c.location == pytest.approx((-10.0, 0.0, -38.45), abs=1e-6)
    assert "is blocked at tower at 20mm by the desk under the feet" in c.message, c.message


def test_a_screw_driven_from_above_is_not_blocked_by_the_desk():
    class Topped(Tower):
        def build(self):
            super().build()
            self.down = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)

    class Above(Stand):
        def build(self):
            self.base = Base()
            self.tower = Topped()
            self.feet = Foot("SJ5003").at_each([Pose(x, y, -8 * mm) for x in (-50 * mm, 50 * mm)
                                                for y in (-50 * mm, 50 * mm)])

        def checks(self):
            yield reach(self.tower.down)

    [c] = [c for c in build(Above(), PETG).checks if c.name.startswith("reach")]
    assert c.status == "pass" and "at the bench" not in c.message, c.message


def test_at_the_bench_without_feet_the_message_says_so_as_the_name_does():
    c = _reach(desk=False, feet_too=False)
    assert c.status == "pass" and c.name == "reach(base.up) at the bench", c.name
    assert "2 screws reachable at the bench (desk=False; nothing stands on aicad.parts.Foot, so there is no desk)" \
        in c.message, c.message


def test_any_of_at_the_bench_says_so():
    from aicad import any_of
    from aicad.kits import mech

    class Any(Stand):
        def checks(self):
            s = mech.Slide(self.tower, along="+x", range=(0 * mm, 20 * mm))
            yield reach(self.base.up, at=any_of([s.to(0 * mm), s.to(20 * mm)]), desk=False)

    [c] = [c for c in build(Any(), PETG).checks if c.name.startswith("reach")]
    assert c.status == "pass" and c.name.endswith(" at the bench"), c.name
    assert "each in one position at least at the bench (desk=False: the desk under the feet left out):" in c.message, \
        c.message
