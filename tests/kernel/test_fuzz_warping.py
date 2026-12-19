"""R3 plan Task 5's properties of the warping solve (`aicad.structure.kernel.warping.solve_section`) on random polygons with
holes (an outline notched at a corner, a rectangular hole and a round one anywhere inside it): J positive and under
the polar moment (Saint-Venant's bound: only a circle's J is its polar moment), C_w not negative, and J and C_w
invariant under a move and a mirror (the store's normalised key: the very same solve, or one a 1µm grid's snap
apart), the shear centre's offset mirrored with the face."""
import math

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform)
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.structure.kernel import warping
from aicad.structure.kernel.sections_solved import props

Z = np.array([0.0, 0.0, 1.0])


def _poly(points):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in points:
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def _face(w, h, notch, hole, at, r, rat):
    """A w x h outline less a `notch` share of its corner, less a rectangular hole (`hole` shares of w and h, its
    centre at `at` shares) and a round one (radius `r` of the least side, its centre at `rat`)."""
    nx, ny = notch * w, notch * h
    shape = _poly(((0, 0), (w, 0), (w, h - ny), (w - nx, h - ny), (w - nx, h), (0, h)))
    hw, hh = hole[0] * w, hole[1] * h
    cx, cy = at[0] * w, at[1] * h
    if hw > 0.5 and hh > 0.5:
        shape = BRepAlgoAPI_Cut(shape, _poly(((cx - hw / 2, cy - hh / 2), (cx + hw / 2, cy - hh / 2),
                                              (cx + hw / 2, cy + hh / 2), (cx - hw / 2, cy + hh / 2)))).Shape()
    rr = r * min(w, h)
    if rr > 0.5:
        e = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(rat[0] * w, rat[1] * h, 0), gp_Dir(0, 0, 1)), rr)).Edge()
        disc = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(e).Wire(), True).Face()
        shape = BRepAlgoAPI_Cut(shape, disc).Shape()
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    faces = []
    while walk.More():
        faces.append(TopoDS.Face(walk.Current()))
        walk.Next()
    return faces


def _transformed(face, tr):
    return TopoDS.Face(BRepBuilderAPI_Transform(face, tr, True).Shape())


share = st.floats(0.1, 0.9)


@given(st.floats(8, 80), st.floats(8, 80), st.floats(0.0, 0.6), st.tuples(st.floats(0, 0.3), st.floats(0, 0.3)),
       st.tuples(share, share), st.floats(0, 0.2), st.tuples(share, share), st.floats(-200, 200), st.floats(-200, 200))
def test_the_solve_is_bounded_and_invariant(w, h, notch, hole, at, r, rat, dx, dy):
    faces = _face(w, h, notch, hole, at, r, rat)
    assume(len(faces) == 1)  # a cut that splits the outline is two regions: each its own slice
    [face] = faces
    area, _, S = props(face)
    assume(area > 0.05 * w * h)
    try:
        s = warping.solve_section(face, Z, area)
    except warping.SolveFailed as e:  # rings that touch (the mesher crashes on them): refused, never meshed
        assert "a hole touches" in str(e), e
        return
    polar = float(np.trace(S))
    assert 0 < s.j < polar and s.cw >= 0
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(dx, dy, 3.0))
    moved = _transformed(face, move)
    mirror = gp_Trsf()
    mirror.SetMirror(gp_Ax2(gp_Pnt(dx, 0, 0), gp_Dir(1, 0, 0)))
    flipped = _transformed(face, mirror)
    for other, m in ((moved, (1, 1, 1)), (flipped, (-1, 1, 1))):
        o = warping.solve_section(other, Z)
        assert math.isclose(o.j, s.j, rel_tol=1e-3) and math.isclose(o.cw, s.cw, rel_tol=1e-3, abs_tol=1e-6 * s.j)
        assert np.allclose(o.shear_centre, np.multiply(m, s.shear_centre), atol=0.01 + 1e-3 * math.hypot(w, h))
