"""What a size, an angle and a param may be: finite everywhere (#10, #69), a `Length` param more than zero unless it is
a `SignedLength` (#68), and a quantity's own arithmetic (#93)."""
import math

import pytest

from aicad import Assembly, Box, Holes, Layup, Length, Part, SignedLength, build, check, deg, gap, mm, s, xyz
from aicad.core.graph import ModelError
from aicad.core.part import ParamError
from aicad.core.units import UnitError, require
from aicad.project import Overrides


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("east", self.body.right)
        self.port("west", self.body.left)


class Wall(Part):
    wall: Length = 2 * mm
    lift: Length = 0 * mm
    shift: SignedLength = 5 * mm

    def build(self):
        self.body = Box(self.wall, 5 * mm, 5 * mm)


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_a_size_is_finite(value):
    with pytest.raises(UnitError, match="must be a finite length") as err:
        require(value * mm, "length", "Box dx")
    assert err.value.code == "invalid-size"


@pytest.mark.parametrize("layer, kw", [(("a", 1 * mm, math.nan * mm), {}), (("a", math.inf * mm), {}),
                                       (("a", 1 * mm), {"gap": math.nan * mm})])
def test_a_layups_sizes_are_finite(layer, kw):
    arc = [(50 * math.cos(a / 5) * mm, 50 * math.sin(a / 5) * mm) for a in range(5)]
    with pytest.raises(UnitError, match="finite"):
        Layup(arc, [layer], **kw)


@pytest.mark.parametrize("value", [math.nan, math.inf])
def test_a_part_placed_nowhere_is_refused_not_passed(value):
    class Pair(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(value * mm, 0 * mm)

        def checks(self):
            yield gap(self.a.east, self.b.west)

    result = build(Pair())
    assert not result.ok
    assert "invalid-size" in {d.code for d in result.diagnostics}


def test_a_check_that_measured_nothing_fails():
    class Blind(Block):
        def checks(self):
            yield check("nothing", True, measured=math.nan * mm)

    result = build(Blind())
    assert not result.ok
    assert "not a number" in result.checks[0].message


@pytest.mark.parametrize("value", [0, -1])
def test_a_length_param_is_more_than_zero(value):
    with pytest.raises(ParamError, match="wall") as err:
        Wall(wall=value * mm)
    assert err.value.code == "invalid-size"
    with pytest.raises(ParamError):
        Wall().wall = value * mm


def test_an_override_is_held_to_the_same_rule():
    with pytest.raises(ParamError, match="wall"):
        Overrides({"wall": "0mm"}, "wall").construct(Wall)


def test_a_signed_param_and_one_whose_default_is_zero_take_any_length():
    part = Wall(lift=-2 * mm, shift=-1 * mm)
    assert part.lift == -2 * mm and part.shift == -1 * mm


def test_a_quantity_takes_a_plus_sign_and_divides_one():
    assert +(2 * mm) == 2 * mm
    assert str(1 / (2 * s)) == "0.5Hz"
    with pytest.raises(UnitError):
        1 / (3 * deg)
    with pytest.raises(UnitError):
        1 / (0 * s)


def test_holes_at_no_position_are_refused():
    with pytest.raises(ModelError, match="at") as err:
        Holes(4 * mm, at=[])
    assert err.value.code == "bad-feature-args"


def test_holes_at_one_position_twice_are_refused():
    """#76: they were drilled as one and counted as two."""
    for at in ([(0 * mm, 5 * mm), (0 * mm, 5 * mm)], [xyz(x=3 * mm, y=0 * mm), (1 * mm, 1 * mm), xyz(x=3 * mm, y=0 * mm)]):
        with pytest.raises(ModelError, match="two holes in one place are one hole") as err:
            Holes(4 * mm, at=at)
        assert err.value.code == "bad-feature-args"
