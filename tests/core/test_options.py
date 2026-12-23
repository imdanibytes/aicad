"""Params that are a choice (`aicad.core.options`), and a table of a part's sizes (`aicad.core.part_sizes`)."""
import pytest

from aicad import Box, Choice, Count, Flag, Holes, Length, Part, build_variants, mm, variant
from aicad.core.graph import ModelError
from aicad.core.part import ParamError
from aicad.project import OverrideError, Overrides


class Bar(Part):
    long: Length = 100 * mm
    holes: Count = 4
    drain: Flag = False
    feet: Choice("none", "pair") = "none"
    VARIANTS = {"small": {}, "large": {"long": 160 * mm, "holes": 6, "drain": True}, "broken": {"holes": 40}}

    def build(self):
        self.bar = Box(self.long, 20 * mm, 10 * mm)
        pitch = 16 * mm
        self.row = Holes(5 * mm, at=[((i - (self.holes - 1) / 2) * pitch, 0 * mm) for i in range(self.holes)]
                         ).through(self.bar.top)
        if self.drain:
            self.spill = Holes(3 * mm, at=[(0 * mm, 7 * mm)]).through(self.bar.top)


@pytest.mark.parametrize("wrong", [{"holes": -1}, {"holes": True}, {"holes": 2.0}, {"drain": 1}, {"feet": "four"}])
def test_a_value_it_does_not_take_is_refused(wrong):
    with pytest.raises(ParamError, match="takes "):
        Bar(**wrong)


def test_an_override_reads_each():
    part = Overrides({"holes": "6", "drain": "yes", "feet": "Pair"}, "bar").construct(Bar)
    assert (part.holes, part.drain, part.feet) == (6, True, "pair")
    with pytest.raises(OverrideError, match="expected a whole number"):
        Overrides({"holes": "6.5"}, "bar").construct(Bar)


def test_every_variant_is_built_and_the_broken_one_says_so():
    built = build_variants(Bar)
    assert {name: result.ok for name, result in built.items()} == {"small": True, "large": True, "broken": False}


def test_an_unknown_variant_is_refused():
    with pytest.raises(ModelError, match="small, large, broken"):
        variant(Bar, "huge")
