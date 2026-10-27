"""OCCT-190: `BRepExtrema_ShapeProximity::IsDone()` is false when the two shapes are apart, so a caller that reads
"not done" as "could not tell" keeps every pair.

What: two meshed 10mm boxes 5mm apart along x (`BRepMesh_IncrementalMesh`, 0.02mm), `BRepExtrema_ShapeProximity` at
tolerances 0.1, 1 and 4mm (under the gap) and 6mm (over it).
Expected: `Perform()` finishes either way: `IsDone()` true, the overlap lists empty under the gap and full over it.
Actual: under the gap `IsDone()` is false with both lists empty; over it, true with the faces listed (5 of the first
box's, 6 of the second's). The thin-wall prefilter's first draft read false as "near", kept 1666 of the reducer's
2487 tooth-face pairs where 67 are within the line, and ran the exact distance on each.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_ShapeProximity
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

ENTRY = "OCCT-190"
GUARD = ("kernel/cnc_brep.py `_near` (reads a sampled lower bound of the distance, not ShapeProximity; a caller of "
         "ShapeProximity reads the overlap lists, never IsDone)")


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _boxes():
    a = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 10, 10, 10).Shape()
    b = BRepPrimAPI_MakeBox(gp_Pnt(15, 0, 0), 10, 10, 10).Shape()
    for s in (a, b):
        BRepMesh_IncrementalMesh(s, 0.02, False, 0.3, True)
    return a, b


def _proximity(a, b, tol):
    prox = BRepExtrema_ShapeProximity(a, b, tol)
    prox.Perform()
    return prox


def test_the_boxes_are_5mm_apart():
    a, b = _boxes()
    assert abs(BRepExtrema_DistShapeShape(a, b).Value() - 5.0) < 1e-9


def test_apart_it_is_not_done():
    a, b = _boxes()
    for tol in (0.1, 1.0, 4.0):
        prox = _proximity(a, b, tol)
        assert prox.OverlapSubShapes1().Size() == 0 and prox.OverlapSubShapes2().Size() == 0
        assert not prox.IsDone(), _fixed(f"IsDone() is true with no overlap at tolerance {tol}mm")


def test_within_the_tolerance_it_is_done_and_lists_the_faces():
    a, b = _boxes()
    prox = _proximity(a, b, 6.0)
    assert prox.IsDone()
    assert prox.OverlapSubShapes1().Size() == 5 and prox.OverlapSubShapes2().Size() == 6
