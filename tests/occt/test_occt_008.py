"""OCCT-008: thick solid returns a "valid" solid whose shells cross.

What: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` ignores the
removed face and returns a solid of two shells: the input's own surface,
unchanged, and a sealed box-shaped void that the pocket's walls run
through (distance 0 between the shells). `BRepCheck_Analyzer` and
`BOPAlgo_CheckerSI` both accept it.
Input: a 10mm box with a 4 x 4 x 2mm rectangular pocket cut into its
bottom face; the pocket's floor (z = 2) is removed, wall 1mm, join,
tolerance 1e-3.
Expected: one shell, the hollow reaching the pocket through its floor
(or a failure).
Actual: two crossing shells reported valid. On some copies of the input
the same call returns an invalid solid instead (that variation is OCCT-013),
so the test builds fresh copies until the valid one appears.

Pure OCP, no aicad imports.
"""
import OCP
from OCP.BOPAlgo import BOPAlgo_CheckerSI
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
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
COPIES = 40  # the valid outcome comes on about 4 copies in 5


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _body():
    box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    pocket = BRepPrimAPI_MakeBox(gp_Pnt(3, 3, 0), 4, 4, 2).Shape()
    (solid,) = _all(BRepAlgoAPI_Cut(box, pocket).Shape(), TopAbs_SOLID)
    return solid


def _floor(shape):
    """The pocket's floor: the horizontal planar face at z = 2."""
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().Z()) > 0.999 \
                and abs(surface.Plane().Location().Z() - 2) < 1e-9:
            return face
    raise AssertionError("no pocket floor")


def _shell(body):
    removed = List_TopoDS_Shape()
    removed.Append(_floor(body))
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -1.0, 1e-3)
    op.Build()
    return op


def _self_intersects(shape):
    args = List_TopoDS_Shape()
    args.Append(shape)
    checker = BOPAlgo_CheckerSI()
    checker.SetArguments(args)
    checker.Perform()
    return checker.HasErrors()


def test_occt_008_thick_solid_returns_a_valid_solid_whose_shells_cross():
    body, keep, outcomes = _body(), [], []
    for _ in range(COPIES):
        copy = BRepBuilderAPI_Copy(body).Shape()
        keep.append(copy)  # keep each copy alive so the next lives elsewhere in memory
        op = _shell(copy)
        if not op.IsDone():
            outcomes.append("not done")
            continue
        result = op.Shape()
        shells = _all(result, TopAbs_SHELL)
        valid = BRepCheck_Analyzer(result).IsValid()
        outcomes.append((valid, len(shells)))
        if valid and len(shells) == 2:
            distance = BRepExtrema_DistShapeShape(shells[0], shells[1])
            assert distance.IsDone()
            assert distance.Value() < 1e-6, f"the two shells are {distance.Value()}mm apart"
            assert not _self_intersects(result)
            return
    raise AssertionError(
        f"OCCT-008 appears fixed in this OCCT version ({OCP.__version__}): no copy of {COPIES} gave a valid solid of "
        f"two crossing shells (outcomes {sorted(set(map(str, outcomes)))}); re-check the guard at {GUARD} and the "
        f"catalog entry")
