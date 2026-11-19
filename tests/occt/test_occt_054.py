"""OCCT-054: `BRepOffsetAPI_MakeOffset` on `face.Reversed()` offsets a hole loop the wrong way.

What: a 20mm square with a concentric r8 round hole, offset inward by t 0.5 (intersection joins), as built and as
`TopoDS.Face(face.Reversed())`.
Expected: either way the outline shrinks to 19 x 19 and the hole grows to r8.5.
Actual: as built the hole loop is r8.5; reversed it is r7.5 (shrunk), so a "retry reversed" would read wrong geometry.

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Intersection
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-054 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/structure/kernel/sections_solved.py (aicad never "
         "retries an offset reversed) and the catalog entry")


def _face():
    square = BRepBuilderAPI_MakePolygon()
    for x, y in ((-10, -10), (10, -10), (10, 10), (-10, 10)):
        square.Add(gp_Pnt(x, y, 0))
    square.Close()
    hole = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, -1)), 8))
                                   .Edge()).Wire()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), square.Wire())
    made.Add(hole)
    return made.Face()


def _hole_radius(face) -> float:
    op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
    op.Perform(-0.5)
    assert op.IsDone()
    walk = TopExp_Explorer(op.Shape(), TopAbs_EDGE)
    radii = []
    while walk.More():
        c = BRepAdaptor_Curve(TopoDS.Edge(walk.Current()))
        if c.GetType() == GeomAbs_Circle:
            radii.append(c.Circle().Radius())
        walk.Next()
    assert radii
    return min(radii)


def test_occt_054_a_reversed_face_offsets_its_hole_the_wrong_way():
    f = _face()
    assert math.isclose(_hole_radius(f), 8.5, abs_tol=1e-6)
    assert math.isclose(_hole_radius(TopoDS.Face(f.Reversed())), 7.5, abs_tol=1e-6), FIXED
