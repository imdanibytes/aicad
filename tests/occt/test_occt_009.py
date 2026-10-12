"""OCCT-009: thick solid leaves a sealed void no opening reaches.

What: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` reports success
with a valid solid of two shells: the hollow on the opened side, and a
sealed void inside the far part of the body that no removed face reaches.
Input: a dumbbell (two 10mm cubes joined along x by a 2 x 2 x 2mm neck,
`BRepAlgoAPI_Fuse`), its left face (x = 0) removed, wall 1.5mm, join,
tolerance 1e-3. The neck is no wider than twice the wall, so it stays
solid and cuts the far cube's hollow off from the opening.
Expected: a failure, or a one-shell result (a hollow open at the removed
face). With a 0.5mm wall it is one shell.
Actual: done, valid, two shells, the second a closed cavity.

Pure OCP, no aicad imports.
"""
import OCP
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD = "src/aicad/kernel/ops.py:_require_apart_shells"


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _dumbbell():
    a = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    neck = BRepPrimAPI_MakeBox(gp_Pnt(10, 4, 4), 2, 2, 2).Shape()
    b = BRepPrimAPI_MakeBox(gp_Pnt(12, 0, 0), 10, 10, 10).Shape()
    (solid,) = _all(BRepAlgoAPI_Fuse(BRepAlgoAPI_Fuse(a, neck).Shape(), b).Shape(), TopAbs_SOLID)
    return solid


def _left_face(shape):
    """The planar face at x = 0."""
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().X()) > 0.999 \
                and abs(surface.Plane().Location().X()) < 1e-9:
            return face
    raise AssertionError("no left face")


def _shell(body, thickness):
    removed = List_TopoDS_Shape()
    removed.Append(_left_face(body))
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -thickness, 1e-3)
    op.Build()
    assert op.IsDone()
    return op.Shape()


def test_occt_009_thick_solid_leaves_a_sealed_void():
    body = _dumbbell()
    thin = _shell(body, 0.5)  # the neck stays open: one shell
    assert BRepCheck_Analyzer(thin).IsValid() and len(_all(thin, TopAbs_SHELL)) == 1

    result = _shell(body, 1.5)
    assert BRepCheck_Analyzer(result).IsValid()
    shells = _all(result, TopAbs_SHELL)
    assert len(shells) == 2, (
        f"OCCT-009 appears fixed in this OCCT version ({OCP.__version__}): the 1.5mm shell has {len(shells)} "
        f"shell(s), not a sealed void; re-check the guard at {GUARD} and the catalog entry")
    distance = BRepExtrema_DistShapeShape(shells[0], shells[1])
    assert distance.IsDone() and distance.Value() > 1.0  # a sealed void, apart from the outer surface
