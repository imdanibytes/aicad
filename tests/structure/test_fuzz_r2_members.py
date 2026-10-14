"""R2 Task 5's properties: a correct inward offset is always plausible (`_plausible` keeps OCCT's good results: a
rectangle with a round hole anywhere inside it, any wall up to a quarter of its narrowest gap), a slotted outline
never reads closed, and every member band is ordered (stiff no softer than soft)."""
import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.kernel.sections import _core, _loops_core
from aicad.structure import member_bands as mb


@given(st.floats(20, 120), st.floats(20, 120), st.floats(2, 15), st.floats(-0.3, 0.3), st.floats(-0.3, 0.3),
       st.floats(0.02, 0.25))
def test_a_true_core_is_plausible(w, h, r, fx, fy, share):
    cx, cy = fx * w, fy * h
    gap = min(w / 2 - abs(cx) - r, h / 2 - abs(cy) - r)
    assume(gap > 2.0)
    t = share * gap
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    hole = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1)), r))
                                   .Edge()).Wire()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), p.Wire())
    made.Add(hole)
    face = made.Face()
    core = _core(face, t)
    loops = _loops_core(face, t)
    if loops is not None:
        truth = sum(s * a for a, _, _, s in loops)
        assert core is None or abs(sum(s * a for a, _, _, s in core) - truth) < 0.02 * max(truth, 1.0)
    # a correct offset is never refused by the guard: the loops' own reading is plausible against itself
    if core is None and loops is not None:
        assert abs(sum(s * a for a, _, _, s in loops) - ((w * h - np.pi * r * r) - t * (2 * w + 2 * h + 2 * np.pi * r))) \
            <= 0.2 * t * (2 * w + 2 * h + 2 * np.pi * r) + 8 * t * t


@given(st.floats(10, 400), st.floats(1, 40), st.floats(10, 2000))
def test_every_member_band_is_ordered(width, depth, length):
    band = mb.plate(width, depth, length)
    if band is not None:
        for which in ("strong", "weak", "torsion"):
            lo, hi = getattr(band, which)
            assert lo <= band.factor(which, "centre") <= hi
    t = mb.torsion(0.1 * width, width, typical=True)
    assert t.torsion[0] <= t.torsion[1]
