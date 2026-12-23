"""Interference and fit through exports (A1 spec §4): screw_fits on an exported part's holes, gap on its ports,
threads_mate on its thread and tapped hole, each measured where the sub-assembly places it (turned too), and
reading as the same check inside the sub-assembly does."""
import math

from aicad import M3_FLAT, Assembly, Box, Part, build, deg, fits, gap, mm, no_interference, screw_fits, threads_mate
import pytest
from aicad.core.graph import ModelError
from aicad.profile import Profile
from tests.holes.test_screw_fits import stack
from tests.threads.test_mate import Clamp


STACK = type(stack(M3_FLAT, 8 * mm))  # the M3x8 flat head in its insert, as tests/holes/test_screw_fits.py builds it


def _exporting(cls, *names):
    """An assembly of class `cls` that exports its children `names`."""
    class Exporting(cls):
        def build(self):
            super().build()
            for name in names:
                self.port(name, getattr(self, name))

    return Exporting()


def test_screw_fits_through_an_exported_lid_reads_as_inside_its_stack():
    class Outer(Assembly):
        def build(self):
            self.inner = _exporting(STACK, "lid", "base").at(50 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.inner.lid.screws, into=self.inner.base.inserts)

    checks = build(Outer()).checks
    [mine] = [c for c in checks if c.path == "outer" and c.name.startswith("screw_fits")]
    [theirs] = [c for c in checks if c.path == "outer.inner" and c.name.startswith("screw_fits")]
    assert mine.passed and mine.message == theirs.message, mine.message
    assert mine.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


class Slab(Part):
    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 4 * mm)
        self.port("top", self.plate.top)
        self.port("bottom", self.plate.bottom)


class Shelf(Assembly):
    """Two slabs 6mm apart (z 0 to 4, 10 to 14), both exported."""

    def build(self):
        self.low = Slab()
        self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)
        self.port("low", self.low)
        self.port("high", self.high)


def test_gap_between_an_exported_parts_ports():
    class Outer(Assembly):
        def build(self):
            self.shelf = Shelf().at(0 * mm, 0 * mm, 30 * mm, turn=90 * deg)

        def checks(self):
            yield gap(self.shelf.low.top, self.shelf.high.bottom, at_least=5 * mm, at_most=7 * mm)

    [c] = [c for c in build(Outer()).checks if c.name.startswith("gap")]
    assert c.passed and c.measured.value == 6.0 and c.name == "gap(shelf.low.top, shelf.high.bottom)", c.name


def test_threads_mate_through_an_exported_screw_and_nut():
    class Outer(Assembly):
        def build(self):
            self.clamp = _exporting(Clamp, "screw", "nut").at(20 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield threads_mate(self.clamp.screw.thread, self.clamp.nut.tapped)

    [c] = [c for c in build(Outer(), Profile(process="fdm")).checks
           if c.path == "outer" and c.name.startswith("threads_mate")]
    assert c.status == "pass" and c.name == "threads_mate(clamp.screw.thread, clamp.nut.tapped)", c.message
    assert "M10x1.5: coaxial within 0.00mm, engaged 8.4mm" in c.message


class Case(Part):
    """A part with a child board, checking the board against itself."""

    def build(self):
        self.shell = Box(40 * mm, 40 * mm, 10 * mm)
        self.board = Slab().at(0 * mm, 0 * mm, 20 * mm)

    def checks(self):
        yield no_interference(self.board, self)
        yield fits(self.board, self)


def test_a_part_naming_itself_in_a_check_reads_its_own_name_below_the_root():
    """A1 batch (T2-I1): a non-root part's self-reference keeps its name, as at the root."""

    class Shelf2(Assembly):
        def build(self):
            self.case = Case()

    for top, path in ((Case(), "case"), (Shelf2(), "shelf2.case")):
        names = sorted(c.name for c in build(top).checks if c.path == path)
        assert names == ["fits(board, case)", "no_interference(board, case)"], names


# A1 batch fixes (T3 minors): refusals of gap and threads_mate at depth; a pattern's instances, a hole-pattern port
# and a frame end through exports; a part's own holes and a sibling's, refused alike at the root and below it.


def test_gap_on_an_unexported_part_is_refused_naming_the_port():
    class Closed(Shelf):
        def build(self):
            self.low = Slab()
            self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)

    class Outer(Assembly):
        def build(self):
            self.shelf = Closed()

        def checks(self):
            yield gap(self.shelf.low.top, self.shelf.high.bottom, at_least=5 * mm)

    [c] = [c for c in build(Outer()).checks if c.path == "outer"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'add self.port("low", self.low) in Closed.build()' in c.message, c.message


def test_threads_mate_on_an_unexported_screw_is_refused_naming_the_port():
    class Outer(Assembly):
        def build(self):
            self.clamp = Clamp()

        def checks(self):
            yield threads_mate(self.clamp.screw.thread, self.clamp.nut.tapped)

    [c] = [c for c in build(Outer(), Profile(process="fdm")).checks if c.path == "outer"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'add self.port("screw", self.screw) in Clamp.build()' in c.message, c.message


class Rack(Assembly):
    """Two slabs as a pattern (z 0 to 4, 10 to 14), exported."""

    def build(self):
        from aicad import Pose

        self.slabs = Slab().at_each([Pose(0 * mm, 0 * mm, z * mm) for z in (0, 10)])
        self.port("slabs", self.slabs)


def test_gap_between_a_pattern_exports_instances():
    class Outer(Assembly):
        def build(self):
            self.rack = Rack().at(0 * mm, 0 * mm, 30 * mm, turn=90 * deg)

        def checks(self):
            yield gap(self.rack.slabs[0].top, self.rack.slabs[1].bottom, at_least=5 * mm, at_most=7 * mm)

    [c] = [c for c in build(Outer()).checks if c.name.startswith("gap")]
    assert c.passed and c.measured.value == pytest.approx(6.0), c.message
    assert c.name == "gap(rack.slabs[0].top, rack.slabs[1].bottom)", c.name


class Framed(Slab):
    """A slab with a frame 2mm up its middle, normal +z."""

    def build(self):
        from aicad import Datum

        super().build()
        self.mid = Datum.frame(at=(0 * mm, 0 * mm, 2 * mm), normal="+z")
        self.port("middle", self.mid)


def test_gap_from_an_exported_parts_frame():
    class Racked(Shelf):
        def build(self):
            self.low = Framed()
            self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)
            self.port("low", self.low)
            self.port("high", self.high)

    class Outer(Assembly):
        def build(self):
            self.shelf = Racked().at(0 * mm, 0 * mm, 30 * mm, turn=90 * deg)

        def checks(self):
            yield gap(self.shelf.low.middle, self.shelf.high.bottom, at_least=7 * mm, at_most=9 * mm)

    [c] = [c for c in build(Outer()).checks if c.name.startswith("gap")]
    assert c.passed and c.measured.value == pytest.approx(8.0), c.message


def test_screw_fits_through_an_exported_patterns_instance():
    from aicad import Pose
    from tests.holes.test_screw_fits import Base

    lid = type(stack(M3_FLAT, 8 * mm).record().lid)

    class Inner(Assembly):
        def build(self):
            self.base = Base()
            self.lids = lid().at_each([Pose(0 * mm, 0 * mm, 20 * mm)])
            self.port("lids", self.lids)
            self.port("base", self.base)

    class Outer(Assembly):
        def build(self):
            self.inner = Inner().at(50 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.inner.lids[0].screws, into=self.inner.base.inserts)

    [c] = [c for c in build(Outer()).checks if c.path == "outer"]
    assert c.passed and c.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within " \
                                     "0.00mm", c.message


def test_a_parts_own_holes_are_refused_alike_at_the_root_and_below_it():
    from aicad import Holes, hole
    from tests.holes.test_screw_fits import POINTS, Base

    class Own(Base):
        def build(self):
            super().build()
            self.screws = Holes(hole.clearance(M3_FLAT), at=POINTS).through(self.block.bottom)

        def checks(self):
            yield screw_fits(M3_FLAT, 8 * mm, through=self.screws, into=self.inserts)

    class Holder(Assembly):
        def build(self):
            self.lid = Own()

    [root] = [c for c in build(Own()).checks if c.name.startswith("screw_fits")]
    [below] = [c for c in build(Holder()).checks if c.name.startswith("screw_fits")]
    assert root.status == below.status == "fail" and root.code == below.code == "encapsulation", below.message
    assert "is not a hole of a direct child of" in below.message, below.message


def test_a_siblings_feature_is_refused_with_the_checks_own_advice():
    class Side(Assembly):
        def build(self):
            self.slab = Slab().at(0 * mm, 50 * mm, 0 * mm)

        def checks(self):
            yield threads_mate(self.owner.clamp.screw.thread, self.owner.clamp.nut.tapped)

    class Outer(Assembly):
        def build(self):
            self.clamp = Clamp()
            self.side = Side()

    [c] = [c for c in build(Outer(), Profile(process="fdm")).checks if c.path == "outer.side"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert "is not a feature of a direct child of outer.side" in c.message, c.message


@pytest.mark.parametrize("turn", [0, 30])
@pytest.mark.parametrize("at, open_, words", [
    ((0, 0), (), None),  # between the channel's walls and its back
    ((0, 0), None, "toward +y"),
    ((40, 0), (), "leaves the bounding box"),
])
def test_a_part_is_inside_with_walls_both_sides_along_two_axes(turn, at, open_, words):
    """#49: a U of two side walls and a back, open to its front (+y) and top. A block between them is inside only with
    the front named open; the reading is in the U's own axes, however it stands."""

    class U(Part):
        def build(self):
            self.back = Box(40 * mm, 4 * mm, 20 * mm).at(0 * mm, -18 * mm, 0 * mm)
            self.left = Box(4 * mm, 36 * mm, 20 * mm).at(-18 * mm, 0 * mm, 0 * mm)
            self.right = Box(4 * mm, 36 * mm, 20 * mm).at(18 * mm, 0 * mm, 0 * mm)

    class Block(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Bay(Assembly):
        def build(self):
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            self.u = U().at(0 * mm, 0 * mm, 0 * mm, turn=turn * deg)
            self.block = Block().at((at[0] * c - at[1] * s) * mm, (at[0] * s + at[1] * c) * mm, 5 * mm,
                                    turn=turn * deg)

        def checks(self):
            yield fits(self.block, inside=self.u, open=() if open_ is None else ("+y",))

    (check,) = [c for c in build(Bay()).checks if c.name.startswith("fits")]
    assert check.passed is (words is None), check.message
    assert words is None or words in check.message, check.message


def test_fits_refuses_an_open_side_that_is_none():
    with pytest.raises(ModelError, match="fits open"):
        fits(Box, Box, open=("front",))
