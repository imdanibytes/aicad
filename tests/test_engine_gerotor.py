"""The engine's gerotor as drawn (`examples/engine/model/lubrication`): the inner rotor turned with the crank and the
outer rotor at 8/9 of it, the same way round about its own axis (the engine's tied `mech.Swing`, which rides the
inner rotor: a sweep never measures the mesh), clear of each other at every pose of one mesh period (the inner's 45deg,
the outer's 40deg) by about the model's CLEAR. W2 T5 found the drawn pair overlapping as it turned (their mesh had only
ever been drawn at crank 0): the inner's flats' fill stood 0.67mm out of its four valleys near 45deg, and CLEAR taken
off along each ray left 0.008mm on the lobes' flanks; the profile is now the envelope of the lobes grown by CLEAR,
drawn through 192 points."""
from pathlib import Path

import pytest

from aicad import Assembly, apart, build, deg, mm
from tests.helpers import example_lib

ENGINE = Path(__file__).parent.parent / "examples" / "engine"
LEAST = 0.05  # mm: CLEAR (0.06) less what the spline through the profile's points gives up between them


@pytest.mark.parametrize("crank", [0.0, 5.0, 11.25, 17.5, 22.5, 28.75, 35.0, 40.75, 45.0])
def test_the_rotors_clear_each_other_through_a_mesh_period(crank):
    with example_lib(ENGINE):
        from model.lubrication.gerotor import RATIO
        from model.lubrication.pump import InnerRotor, OuterRotor

        class Pair(Assembly):
            def build(self):
                # the inner as the crank places it (its own z along the engine's x), the outer as the engine turns it
                self.inner = InnerRotor().at(0 * mm, 0 * mm, 0 * mm, turn=crank * deg, axis="+x")
                self.outer = OuterRotor(turn=RATIO * crank * deg)

            def checks(self):
                yield apart(self.inner, self.outer, LEAST * mm)

        [check] = build(Pair()).checks
    assert RATIO == pytest.approx(8 / 9)
    assert check.passed, check.message
