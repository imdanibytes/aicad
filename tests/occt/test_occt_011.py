"""OCCT-011: thick solid cannot open certain faces.

What: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` cannot open a
planar face that runs tangentially into a fillet, at any wall thickness.
Input: a 20mm box with all twelve edges filleted 2mm
(`BRepFilletAPI_MakeFillet`); its top face (z = 20, tangent to the blends
around it) is removed; walls 0.5, 1 and 3mm, join, tolerance 1e-3.
Expected: a valid one-shell hollow open at the top (the walls are thinner
than the box and, at 0.5 and 1mm, than the 2mm blends).
Actual: every call reports `IsDone()`; at 0.5 and 1mm the result is an
invalid solid of two shells, at 3mm the input comes back unchanged.

Pure OCP, no aicad imports.
"""
import OCP
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD = "src/aicad/kernel/explain.py:explain_shell (the tangent-opening cause) and ops.py:_require_whole_faces"


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _rounded_box():
    box = BRepPrimAPI_MakeBox(20, 20, 20).Shape()
    fillet = BRepFilletAPI_MakeFillet(box)
    for e in _all(box, TopAbs_EDGE):
        fillet.Add(2.0, TopoDS.Edge(e))
    fillet.Build()
    assert fillet.IsDone()
    return fillet.Shape()


def _top(shape):
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().Z()) > 0.999 \
                and abs(surface.Plane().Location().Z() - 20) < 1e-9:
            return face
    raise AssertionError("no top face")


def _is_a_hollow(body, result):
    """A valid single solid of one shell, smaller than the body."""
    return (BRepCheck_Analyzer(result).IsValid() and len(_all(result, TopAbs_SOLID)) == 1
            and len(_all(result, TopAbs_SHELL)) == 1 and _volume(result) < _volume(body) - 1.0)


def test_occt_011_thick_solid_cannot_open_a_face_tangent_to_a_fillet():
    body = _rounded_box()
    top = _top(body)
    outcomes = {}
    for thickness in (0.5, 1.0, 3.0):
        removed = List_TopoDS_Shape()
        removed.Append(top)
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(body, removed, -thickness, 1e-3)
        op.Build()
        outcomes[thickness] = op.IsDone() and _is_a_hollow(body, op.Shape())
    assert not any(outcomes.values()), (
        f"OCCT-011 appears fixed in this OCCT version ({OCP.__version__}): the rounded box's top opened at "
        f"{[t for t, ok in outcomes.items() if ok]}mm; re-check the guard at {GUARD} and the catalog entry")
