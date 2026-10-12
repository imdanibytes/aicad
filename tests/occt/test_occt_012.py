"""OCCT-012: thick solid refusals carry no cause.

What: when `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` fails on
an ordinary valid solid, `BRepOffset_MakeOffset::Error()` says only
`BRepOffset_UnknownError`, nothing about which face or what went wrong.
Input: a 20 x 20 x 10mm box fused (`BRepAlgoAPI_Fuse`) with a 10mm-tall
cylinder standing on the box's corner edge at (20, 20); the x = 0 face is
removed, join, tolerance 1e-3:
- radius 3, wall 0.5mm, the fuse result as it is (its coplanar top and
  bottom pieces left split). After `ShapeUpgrade_UnifySameDomain` the same
  call builds.
- radius 1, wall 1mm, after `ShapeUpgrade_UnifySameDomain`: the wall is as
  thick as the post is round, so the offset collapses it (a 0.5mm wall builds).
Expected: a result, or an error naming the cause (the face or edge).
Actual: not done, `Error() == BRepOffset_UnknownError`.

Pure OCP, no aicad imports.
"""
import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffset import BRepOffset_Error
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD = "src/aicad/kernel/ops.py:_builder_status and explain.py:explain_shell (the causes it adds)"


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _body(radius, unify):
    box = BRepPrimAPI_MakeBox(20, 20, 10).Shape()
    post = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(20, 20, 0), gp_Dir(0, 0, 1)), radius, 10).Shape()
    (solid,) = _all(BRepAlgoAPI_Fuse(box, post).Shape(), TopAbs_SOLID)
    if unify:
        merge = ShapeUpgrade_UnifySameDomain(solid, True, True, False)
        merge.Build()
        (solid,) = _all(merge.Shape(), TopAbs_SOLID)
    assert BRepCheck_Analyzer(solid).IsValid()
    return solid


def _left_face(shape):
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().X()) > 0.999 \
                and abs(surface.Plane().Location().X()) < 1e-9:
            return face
    raise AssertionError("no left face")


def _thick(body, thickness):
    removed = List_TopoDS_Shape()
    removed.Append(_left_face(body))
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -thickness, 1e-3)
    op.Build()
    return op


@pytest.mark.parametrize("radius, unify, thickness, builds_with", [
    (3.0, False, 0.5, dict(unify=True)),  # the same opening and wall build once the split faces are merged
    (1.0, True, 1.0, dict(thickness=0.5)),  # a thinner wall builds
], ids=["split-fuse-faces", "post-as-thin-as-the-wall"])
def test_occt_012_thick_solid_failure_says_unknown_error(radius, unify, thickness, builds_with):
    nearby = dict(radius=radius, unify=unify, thickness=thickness) | builds_with
    assert _thick(_body(nearby["radius"], nearby["unify"]), nearby["thickness"]).IsDone()

    op = _thick(_body(radius, unify), thickness)
    error = op.MakeOffset().Error()
    assert not op.IsDone() and error == BRepOffset_Error.BRepOffset_UnknownError, (
        f"OCCT-012 appears fixed in this OCCT version ({OCP.__version__}): the thick solid now gives "
        f"IsDone()={op.IsDone()}, Error()={error}; re-check the guard at {GUARD} and the catalog entry")
