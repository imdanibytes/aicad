"""rf.pattern(deform=True) on its own (analysis layer spec §4.1's composition, with a stand-in writer): a kit that
writes `shift[port]` in the model's axes (`tests/rf/mover_kit.py`, as the growth kit does) moves every element by
ε x where it sits; the antenna is turned (its boresight along the model's −y, its x along the model's z), so the
shifts reach it through its frame's rotation. A beam steered to θ₀ along its own x moves to sin θ₀/(1 + ε): its
phases were set for the spacing as drawn. rf imports nothing of the writer; it reads `shift` by name."""
import math

import pytest

from aicad import Assembly, build, deg, mm
from aicad.analysis import kits
from aicad.analysis.facets import FACETS
from aicad.kits import rf
from tests.rf import mover_kit

EPS = 1e-3
THETA0 = 35.0


class Small(rf.PatchArray):
    freq = 10 * rf.GHz
    elements = (12, 12)
    element = "isotropic"


class Turned(Assembly):
    def build(self):
        self.ant = Small().at(0 * mm, 0 * mm, 0 * mm, axis="-y")

    def checks(self):
        yield mover_kit.move(EPS)
        yield rf.pattern(self.ant, steer=(THETA0 * deg, 0 * deg), deform=True)
        yield rf.pattern(self.ant, steer=(THETA0 * deg, 0 * deg), name="drawn")


@pytest.fixture
def mover():
    if "shift" in FACETS:
        pytest.skip("a kit owns shift: the growth composition test covers deform=True")
    with kits.registered(mover_kit.KIT):
        yield


def test_a_uniform_expansion_moves_the_beam_through_the_antennas_own_frame(mover):
    from aicad.analysis.kernel.compose import solve

    result = build(Turned(), only=["rf"])
    by = {c.name: c for c in result.checks}
    assert by["rf.pattern(ant, 35°/0°, moved)"].status == "pass", by
    assert "moved by their shift" in by["rf.pattern(ant, 35°/0°, moved)"].message
    import re
    moved = float(re.search(r"pointing θ ([0-9.]+)°", by["rf.pattern(ant, 35°/0°, moved)"].message).group(1))
    drawn = float(re.search(r"pointing θ ([0-9.]+)°", by["drawn"].message).group(1))
    assert drawn == pytest.approx(THETA0, abs=2e-3)
    assert moved == pytest.approx(math.degrees(math.asin(math.sin(math.radians(THETA0)) / (1 + EPS))), abs=2e-3)
