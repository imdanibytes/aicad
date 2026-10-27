"""Fuzzing the thin-wall lint's freeform prefilter (`kernel.cnc_brep._near`) against the exact distance: on a
helical gear's twisted tooth faces (B-spline surfaces, the reducer's), any two faces the exact distance
(`BRepExtrema_DistShapeShape`) puts within a reach are kept, so the prefilter never drops a wall the chords would
read. Three gears (each built once, some seconds), any reach (0.3 to 6mm), any pairs of faces.

`ci` runs a few examples; the `fuzz` profile runs more:

    uv run pytest -q tests/kernel/test_fuzz_near.py --hypothesis-profile=fuzz
"""
import functools

from hypothesis import given, settings
from hypothesis import strategies as st
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad import Extrude, Part, deg, mm
from aicad.kernel import cnc_brep as B
from aicad.kernel.evaluate import evaluate
from aicad.kits import mech


class _Gear(Part):
    process = "cnc"
    material = "steel"


@functools.lru_cache(maxsize=None)
def _body(teeth: int, module: float, helix: float, width: float):
    spec = mech.GearSpec(teeth, module * mm, helix_angle=helix * deg, hand="right")

    class G(_Gear):
        def build(self):
            self.body = Extrude(mech.gear_sketch(spec), width * mm, twist=spec.twist(width * mm))

    return B.read(evaluate(G()))


GEARS = ((15, 1.5, 15.0), (19, 1.0, 20.0), (23, 2.0, 10.0))  # teeth, module, helix angle


@settings(deadline=None)
@given(st.sampled_from(GEARS), st.floats(0.3, 6.0), st.data())
def test_near_never_drops_a_pair_within_reach(gear, reach, data):
    body = _body(*gear, 10.0)
    other = [f for f in body.faces if f.kind == "other"]
    assert other, "the twisted teeth are freeform faces"
    for _ in range(6):
        fa = data.draw(st.sampled_from(other))
        fb = data.draw(st.sampled_from(body.faces))
        if fa is fb:
            continue
        exact = BRepExtrema_DistShapeShape(fa.face, fb.face).Value()
        if exact <= reach:
            assert B._near(body, fa, fb, reach), (exact, reach, fa.index, fb.index)
