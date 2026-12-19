"""reach in E1 (spec §6, §9.2): without= leaves a part out of the tool's way (the cover off); at=any_of([...]) passes
a screw reachable in one position at least, and fails one blocked in every position."""
import pytest

from aicad import M3, Assembly, Box, Holes, Part, Pose, any_of, build, hole, mm, reach, xyz
from aicad.core.graph import ModelError
from aicad.kits import mech
from tests.reach.test_reach_positions_and_holes import Block, Roof
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


class Covered(Assembly):
    """The block's M3 pilot under a roof 10mm over it, the roof on a slide along x."""

    def build(self):
        self.block = Block()
        self.cover = Roof()

    def slide(self):
        return mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm), at=0 * mm)


def _check(declare):
    class A(Covered):
        def checks(self):
            yield declare(self)

    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    return c


def test_the_cover_blocks_and_without_it_passes():
    blocked = _check(lambda a: reach(a.block.holes))
    assert not blocked.passed and "cover" in blocked.message
    off = _check(lambda a: reach(a.block.holes, without=[a.cover]))
    assert off.passed and off.name == "reach(block.holes) without cover" and "without cover" in off.message


def test_any_of_passes_when_one_position_clears_each_screw():
    c = _check(lambda a: reach(a.block.holes, at=any_of([a.slide().to(0 * mm), a.slide().to(60 * mm)])))
    assert c.passed and "each in one position at least" in c.message and "cover at 60mm" in c.message


def test_any_of_fails_a_screw_blocked_in_every_position():
    c = _check(lambda a: reach(a.block.holes, at=any_of([a.slide().to(0 * mm), a.slide().to(5 * mm)])))
    assert not c.passed and c.code == "tool-blocked" and "blocked in every position" in c.message


def test_refusals():
    a = Covered()
    a.record()
    with pytest.raises(ModelError, match="whose own screws it reaches"):
        reach(a.block.holes, without=[a.block])
    with pytest.raises(ModelError, match="takes a part"):
        reach(a.block.holes, without="cover")
    with pytest.raises(ModelError, match="two positions or more"):
        any_of([a.slide().to(0 * mm)])
    with pytest.raises(ModelError, match="takes positions"):
        any_of([1, 2])


class Pair(Part):
    """A 30 x 30 x 20 block, two M3 pilots down from its top, at x -8 and +8."""

    process = "fdm"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 20 * mm)
        self.holes = Holes(hole.pilot(M3, "forming"), at=[xyz(x=-8 * mm, y=0 * mm), xyz(x=8 * mm, y=0 * mm)]) \
            .through(self.body.top)


class Strip(Part):
    """A 10mm-wide strip 10mm over the pair's top, over its hole at x -8 as built."""

    def build(self):
        self.plate = Box(10 * mm, 40 * mm, 3 * mm).at(-8 * mm, 0 * mm, 30 * mm)


class Lid(Part):
    """A 40 x 40 plate 20mm over the pair's top, over both holes as built."""

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 40 * mm)


class Twin(Assembly):
    """The pair under a strip sliding along x (at 16mm over the hole at x +8, at 40mm clear of both) and a lid
    sliding along y (at 60mm clear of both)."""

    lid_ = False

    def build(self):
        self.pair = Pair()
        self.strip = Strip()
        if self.lid_:
            self.lid = Lid()

    def strip_slide(self):
        return mech.Slide(self.strip, along="+x", range=(0 * mm, 40 * mm), at=0 * mm)

    def lid_slide(self):
        return mech.Slide(self.lid, along="+y", range=(0 * mm, 60 * mm), at=0 * mm)


def _twin(declare, lid=False):
    class A(Twin):
        lid_ = lid

        def checks(self):
            yield declare(self)

    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    return c


def test_any_of_passes_two_screws_each_clear_in_a_different_position():
    """Hole 0 clears only with the strip moved off it, hole 1 only with the strip at 0: no one position clears both."""
    s = lambda a: a.strip_slide()  # noqa: E731
    c = _twin(lambda a: reach(a.pair.holes, at=any_of([s(a).to(0 * mm), s(a).to(16 * mm)])))
    assert c.passed, c.message
    assert c.message.startswith("2 screws reachable, each in one position at least")
    assert "a 2.5mm hex key (DIN 911)" in c.message  # the tool, as a plain reach names it
    for one in (0, 16):
        alone = _twin(lambda a: reach(a.pair.holes, at=s(a).to(one * mm)))
        assert not alone.passed


def test_any_of_names_each_positions_blocker():
    s = lambda a: a.strip_slide()  # noqa: E731
    c = _twin(lambda a: reach(a.pair.holes, at=any_of([s(a).to(0 * mm), s(a).to(1 * mm)])))
    assert not c.passed and "1 screw blocked in every position" in c.message
    # the first position's block in full, each other position's blocker by name
    assert c.message.count("a.pair.holes hole 0 at xyz(x=-8mm, y=0mm)") == 2
    assert "; at strip at 1mm: a.pair.holes hole 0 at xyz(x=-8mm, y=0mm) blocked by strip" in c.message


def test_any_of_with_without():
    s = lambda a: a.strip_slide()  # noqa: E731
    blocked = _twin(lambda a: reach(a.pair.holes, at=any_of([s(a).to(0 * mm), s(a).to(16 * mm)])), lid=True)
    # the lid over both: at 16mm hole 0 is blocked by the lid, hole 1 by the strip
    assert not blocked.passed and "at strip at 16mm: a.pair.holes hole 0 at xyz(x=-8mm, y=0mm) blocked by lid" in \
        blocked.message, blocked.message
    off = _twin(lambda a: reach(a.pair.holes, at=any_of([s(a).to(0 * mm), s(a).to(16 * mm)]), without=[a.lid]),
                lid=True)
    assert off.passed and "without lid" in off.message, off.message


def test_any_of_takes_a_list_of_positions_together():
    def declare(a):
        s, lid = a.strip_slide(), a.lid_slide()
        return reach(a.pair.holes, at=any_of([[s.to(0 * mm), lid.to(60 * mm)], [s.to(16 * mm), lid.to(60 * mm)]]))

    assert _twin(declare, lid=True).passed


def test_a_list_of_positions_with_without():
    def declare(a, off):
        return reach(a.pair.holes, at=[a.strip_slide().to(40 * mm), a.lid_slide().to(0 * mm)],
                     without=[a.lid] if off else None)

    assert not _twin(lambda a: declare(a, False), lid=True).passed
    assert _twin(lambda a: declare(a, True), lid=True).passed


class Strips(Assembly):
    """The pair under two strips, a part pattern, over both its holes."""

    def build(self):
        self.pair = Pair()
        self.strips = Strip().at_each([Pose(0 * mm, 0 * mm), Pose(16 * mm, 0 * mm)])


def test_a_part_pattern_left_out():
    class A(Strips):
        def checks(self):
            yield reach(self.pair.holes, without=[self.strips])

    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    assert c.passed and "without strips[0], strips[1]" in c.message, c.message


class Pairs(Assembly):
    def build(self):
        self.pairs = Pair().at_each([Pose(0 * mm, 0 * mm), Pose(50 * mm, 0 * mm)])


def test_without_refuses_the_pattern_holding_the_target():
    a = Pairs()
    a.record()
    with pytest.raises(ModelError, match="whose own screws it reaches"):
        reach(a.pairs[0].holes, without=[a.pairs])


def test_without_an_empty_list_leaves_nothing_out():
    a = Covered()
    a.record()
    assert reach(a.block.holes, without=[]).without == ()


def test_a_part_left_out_does_not_seat_the_head():
    """The plate the pilot's screw clamps, left out, no longer seats the head (G2b's head on the clamped part)."""
    from tests.reach.test_reach_positions_and_holes import Clamped

    class A(Clamped):
        def checks(self):
            yield reach(self.block.holes, without=[self.cover])

    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    assert c.passed and "head on" not in c.message, c.message


def test_a_position_where_the_belt_cannot_run_clears_nothing():
    """The belt cannot run with the idler 300mm in: that position clears nothing, the other clears the screw (review
    T10 minor: a broken band at one position no longer fails the check)."""
    from tests.reach.test_reach_positions_and_holes import Reached

    class Far(Reached):
        def checks(self):
            idler = mech.Slide(self.idler, along="+x", range=(-300 * mm, 0 * mm), at=0 * mm)
            yield reach(self.mount.screw, at=any_of([idler.to(-300 * mm), idler.to(0 * mm)]))

    [c] = [c for c in build(type("F", (Far,), {"x": 140})()).checks if c.name.startswith("reach")]
    assert c.passed and "1 screw reachable, each in one position at least" in c.message, c.message
    assert "at idler at -300mm: reach: " in c.message and "(clears nothing)" in c.message
