"""OCCT-055: `BRepOffsetAPI_MakeOffset`'s collapse past a face's inscribed radius is ambiguous.

What: an inward offset past the inscribed radius of a single-edge disc r10 (t 10.5) and of a 30 x 16 rectangle (its
inscribed radius 8: t 8.001), intersection joins.
Expected: one answer for one fact (the walls fill the face): done with no wires, or not done, alike.
Actual: the disc is not done; the rectangle is done with no wires.

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, \
    BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-055 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/structure/kernel/sections_solved.py:_core (both "
         "readings end empty) and the catalog entry")


def _offset(face, t):
    op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
    try:
        op.Perform(-t)
    except Exception:  # noqa: BLE001 - OCCT refuses some offsets
        return "raised"
    if not op.IsDone():
        return "not done"
    walk, wires = TopExp_Explorer(op.Shape(), TopAbs_WIRE), 0
    while walk.More():
        wires += 1
        walk.Next()
    return f"done, {wires} wires"


def test_occt_055_a_collapse_reads_two_ways():
    disc = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 10))
                                   .Edge()).Wire()
    rect = BRepBuilderAPI_MakePolygon()
    for x, y in ((-15, -8), (15, -8), (15, 8), (-15, 8)):
        rect.Add(gp_Pnt(x, y, 0))
    rect.Close()
    assert _offset(BRepBuilderAPI_MakeFace(gp_Pln(), disc).Face(), 10.5) in ("not done", "raised"), FIXED
    assert _offset(BRepBuilderAPI_MakeFace(gp_Pln(), rect.Wire()).Face(), 8.001) == "done, 0 wires", FIXED
