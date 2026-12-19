"""A part given its mass (`weighs`, `weighs_at`) weighs exactly that wherever it is placed: its mass is the given
grams whatever its body or material, its centre the given point carried by its placement (shift and turn about z),
and an assembly's mass is its parts' sum.

    uv run pytest tests/test_fuzz_reference_parts.py --hypothesis-profile=fuzz
"""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, deg, g, mm
from aicad.kernel.mass import mass_and_centre

pytestmark = pytest.mark.fuzz

LEN = st.floats(-100, 100, allow_nan=False)


@settings(deadline=None)
@given(grams=st.floats(1, 5000), at=st.tuples(LEN, LEN, LEN), shift=st.tuples(LEN, LEN, LEN),
       turn=st.sampled_from([0, 90, 180, 270]), reference=st.booleans())
def test_a_given_mass_is_its_mass_at_its_placed_centre(grams, at, shift, turn, reference):
    class Load(Part):
        material = "steel"

        def build(self):
            self.body = Box(40 * mm, 30 * mm, 20 * mm)

    Load.reference = reference
    Load.weighs = grams * g
    Load.weighs_at = tuple(v * mm for v in at)

    class Frame(Part):
        material = "pla"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Rig(Assembly):
        def build(self):
            self.frame = Frame()
            self.load = Load().at(*(v * mm for v in shift), turn=turn * deg)

    result = build(Rig())
    assert result.ok, str(result)
    got, centre = mass_and_centre([result.built.children["load"]], result.profile)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    want = (shift[0] + c * at[0] - s * at[1], shift[1] + s * at[0] + c * at[1], shift[2] + at[2])
    assert got == pytest.approx(grams) and centre == pytest.approx(want, abs=1e-6)
    frame = mass_and_centre([result.built.children["frame"]], result.profile)[0]
    assert mass_and_centre([result.built], result.profile)[0] == pytest.approx(grams + frame)
