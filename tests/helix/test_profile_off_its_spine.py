"""OCCT-044 (G2a Task 7): `MakePipeShell` sweeps a lone profile from the spine point nearest it, so a HelicalSweep
profile drawn a turn or more up the axis (a worm's thread centred on its mid-length) swept from the wrong turn and its
per-turn pieces failed to sew. The kernel lifts each spine to the profile's centroid: the same screw motion."""
import pytest

from aicad import Extrude, HelicalSweep, Part, Sketch, mm
from aicad.kernel import helix
from aicad.kernel.evaluate import evaluate
from aicad.kernel.explain import bounds
from aicad.kernel.faces import is_valid, solids_of


def _coil(v: float):
    class Coil(Part):
        def build(self):
            self.core = Extrude(Sketch.circle(5 * mm), 30 * mm)
            self.coil = HelicalSweep(Sketch.circle(0.6 * mm).at(5.3 * mm, v * mm), 4.712 * mm, 30 * mm)

    return Coil()


@pytest.mark.parametrize("v", [0.0, 5.0, 15.0, -12.0])
@pytest.mark.parametrize("whole", [False, True])
def test_a_profile_anywhere_along_the_axis_sweeps_inside_the_body(v, whole, monkeypatch):
    """Per turn (the default) and swept whole (`WHOLE_FIRST`): before the fix, 5mm and up failed (the turns did not
    sew; swept whole, the tool missed the body)."""
    monkeypatch.setattr(helix, "WHOLE_FIRST", whole)
    part = _coil(v)
    built = evaluate(part)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    zs = [bounds(k.face) for k in built.faces(part.coil.flank)]
    assert min(b[2] for b in zs) == pytest.approx(0.01, abs=1e-6) and max(b[5] for b in zs) == pytest.approx(
        29.99, abs=1e-6)
