"""The engine's gerotor as drawn (`examples/engine/model/lubrication`): the inner rotor turned with the crank and the
outer rotor at 8/9 of it, the same way round about its own axis (the engine's tied `mech.Swing`, which rides the
inner rotor: a sweep never measures the mesh), clear of each other at every pose of one whole period of the pair by
about the model's CLEAR: the lobes mesh every 45deg of the inner (40deg of the outer), but the inner's drive flats are
2-fold, so the pair as drawn repeats only every 180deg of the crank, read every 5deg (and at the mesh's quarter
points, 11.25 and 28.75, and 40.75). W2 T5 found the drawn pair overlapping as it turned (their mesh had only
ever been drawn at crank 0): the inner's flats' fill stood 0.67mm out of its four valleys near 45deg, and CLEAR taken
off along each ray left 0.008mm on the lobes' flanks; the profile is now the envelope of the lobes grown by CLEAR,
drawn through 192 points."""
from pathlib import Path

import pytest

from aicad import Assembly, apart, build, deg, mm
from tests.helpers import example_lib

ENGINE = Path(__file__).parent.parent / "examples" / "engine"
LEAST = 0.05  # mm: CLEAR (0.06) less what the spline through the profile's points gives up between them


PERIOD = 180  # deg of crank: the inner's flats' 2-fold symmetry (lcm of it and the lobes' 45deg)
CRANKS = sorted({*(float(a) for a in range(0, PERIOD + 1, 5)), 11.25, 28.75, 40.75})


@pytest.mark.parametrize("crank", CRANKS)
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
