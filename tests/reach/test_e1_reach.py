"""reach in E1 (spec §6, §9.2): without= leaves a part out of the tool's way (the cover off); at=any_of([...]) passes
a screw reachable in one position at least, and fails one blocked in every position."""
import pytest

from aicad import Assembly, any_of, build, mm, reach
from aicad.core.graph import ModelError
from aicad.kits import mech
from tests.reach.test_g2b_reach import Block, Roof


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
