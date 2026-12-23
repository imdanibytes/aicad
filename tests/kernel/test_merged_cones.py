"""Two stacked cones merged into one face: every edge on its own curve, whatever the slope (OCCT-1033)."""
import math

import pytest

from aicad import Extrude, Part, Sketch, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.kernel.tighten import edge_gap, loose_edges


class Stacked(Part):
    slope = 5.0

    def build(self):
        self.base = Extrude(Sketch.circle(40 * mm), 20 * mm, taper=self.slope * deg)
        r = 40 - 20 * math.tan(math.radians(self.slope))
        self.top = Extrude(Sketch.circle(r * mm).at(0 * mm, 0 * mm, 20 * mm), 10 * mm, taper=self.slope * deg)


@pytest.mark.parametrize("slope", [5.0, 20.0, 40.0])
def test_stacked_cones_are_one_true_cone(slope):
    part = Stacked()
    part.slope = slope
    built = evaluate(part)
    r0, r1 = 40, 40 - 30 * math.tan(math.radians(slope))
    assert len(built.body.table.faces) == 3
    assert volume(built.body.shape) == pytest.approx(math.pi * 10 * (r0 * r0 + r0 * r1 + r1 * r1), rel=1e-12)
    assert not loose_edges(built.body.shape, 1e-6)
    assert all(edge_gap(built.body.shape, e) < 1e-9 for e in loose_edges(built.body.shape, 0.0))
