"""OCCT-870: `ShapeUpgrade_ShapeDivideArea` of a cylinder's side with a tilted-floor notch cut in its end returns an
invalid piece (`BRepCheck_Analyzer`) where a split crosses the notch's floor, and `BRepMesh_IncrementalMesh` covers
that piece with triangles many times its area.

What: a cylinder r200, 10 high, its side cut at 90deg from one end by a 3mm wide box with a floor 5mm up, tilted 20deg
(so the floor's edge on the side is an arc of an ellipse); the side divided into pieces of a quarter of its area, one
split falling through the notch; each piece copied and meshed at deflection
0.02mm (meshed in place it comes out right).
Expected: valid pieces, each meshed to its own area (3137mm2).
Actual: the pieces' areas are right, but one beside the notch is not valid and its mesh is 32,108mm2.
Found: the standing fan's front guard (16 spokes met by a rim), whose bad pieces read clear parts as touching (#256),
2026-12-22.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
from OCP.GProp import GProp_GProps
from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideArea
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-870"
GUARD = "kernel/measure/triangles.py `mesh_of` (whole faces meshed, never the pieces)"
R, H = 200.0, 10.0


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _faces(shape) -> list:
    found, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        found.append(TopoDS.Face(explorer.Current()))
        explorer.Next()
    return found


def _area(face) -> float:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props.Mass()


def _mesh_area(face) -> float:
    face = TopoDS.Face(BRepBuilderAPI_Copy(face, False, False).Shape())
    BRepMesh_IncrementalMesh(face, 0.02, False, 0.35, False)
    mesh, total = BRep_Tool.Triangulation_s(face, TopLoc_Location()), 0.0
    for k in range(1, mesh.NbTriangles() + 1):
        a, b, c = (mesh.Node(i) for i in mesh.Triangle(k).Get())
        total += a.Distance(b) * a.Distance(c) * math.sin(_angle(a, b, c)) / 2
    return total


def _angle(a, b, c) -> float:
    p, q, r = a.Distance(b), a.Distance(c), b.Distance(c)
    return math.acos(max(-1.0, min(1.0, (p * p + q * q - r * r) / (2 * p * q)))) if p * q > 0 else 0.0


def _notched_side():
    tilt, turn = gp_Trsf(), gp_Trsf()
    tilt.SetRotation(gp_Ax1(gp_Pnt(R, 0, H / 2), gp_Dir(0, 1, 0)), math.radians(20))
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.pi / 2)
    box = BRepPrimAPI_MakeBox(gp_Pnt(R - 1, -1.5, H / 2), 31, 3, 50).Shape()
    cut = BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(R, H).Shape(),
                          box.Located(TopLoc_Location(turn.Multiplied(tilt)))).Shape()
    return max((f for f in _faces(cut) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder), key=_area)


def test_a_divided_notched_cylinder_has_an_invalid_piece_meshed_far_past_its_area():
    side = _notched_side()
    assert BRepCheck_Analyzer(side).IsValid(), "the undivided face is sound"
    divide = ShapeUpgrade_ShapeDivideArea(side)
    divide.MaxArea = 2 * math.pi * R * H / 4
    assert divide.Perform()
    pieces = _faces(divide.Result())
    assert abs(sum(map(_area, pieces)) - _area(side)) < 0.01, "the pieces' own areas are right"
    bad = [p for p in pieces if not BRepCheck_Analyzer(p).IsValid()]
    worst = max((_mesh_area(p) / _area(p) for p in pieces))
    assert bad and worst > 2, (
        f"{ENTRY} appears fixed in {occt_version()}: {len(bad)} invalid pieces, the worst meshed to {worst:.3f} of its "
        f"area. Re-check {GUARD} and update docs/occt-issues.md.")
