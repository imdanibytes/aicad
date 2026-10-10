"""OCCT-046 (D1 Task 2 fix round 1): a D-shaft section extruded on the end of a round shaft of its own diameter
fuses to one valid solid. The fuse's coplanar-face merge joined the D's arc face to the shaft's side (one cylinder)
into an invalid face, and in doing so changed the union it then fell back to, in place: the guard read that union
as having lost the whole tool ("the fuse lost part of the tool"). `ops.fuse` now merges a copy. A knob and a
potentiometer, as an agent draws them."""
import math

import pytest

from aicad import Box, Cylinder, Extrude, Part, Sketch, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, is_valid, solids_of, volume_props


class Knob(Part):
    def build(self):
        self.cap = Cylinder(10 * mm, 8 * mm)
        self.stem = Extrude(Sketch.circle(3 * mm).on(self.cap.top), 6 * mm)
        self.d_end = Extrude(Sketch.d_shape(6 * mm, 4.5 * mm).on(self.stem.end), 10 * mm)


class Pot(Part):
    def build(self):
        self.body = Box(16 * mm, 16 * mm, 9 * mm)
        self.shaft = Extrude(Sketch.circle(3 * mm).on(self.body.top), 5 * mm)
        self.d_end = Extrude(Sketch.d_shape(6 * mm, 4.5 * mm).on(self.shaft.end), 10 * mm)


@pytest.mark.parametrize("part, base", [(Knob(), math.pi * 100 * 8 + math.pi * 9 * 6),
                                        (Pot(), 16 * 16 * 9 + math.pi * 9 * 5)], ids=["knob", "pot"])
def test_a_d_on_a_round_end_of_its_diameter_fuses(part, base):
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1
    r, flat = 3.0, 4.5 - 3.0  # the D: a Ø6 circle less the segment beyond 1.5mm from its axis
    segment = r * r * math.acos(flat / r) - flat * math.sqrt(r * r - flat * flat)
    d_area = math.pi * r * r - segment
    assert volume_props(body).Mass() == pytest.approx(base + d_area * 10, rel=1e-6)
    assert round(bounds(body)[5] - bounds(body)[2], 6) == (8 + 6 + 10 if isinstance(part, Knob) else 9 + 5 + 10)
