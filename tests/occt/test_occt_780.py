"""OCCT-780: `BRepOffsetAPI_DraftAngle` of every side of a prism whose outline is a chain of lines and tangent arcs
(with a few sharp corners) is done but invalid: `BRepCheck_Analyzer` refuses the drafted solid.

What: a closed outline in z = 0 of 21 segments, lines and arcs, tangent at most joins and sharp where a boss meets the
space (the soft form of a grown main bearing cap, read back to exact segments), made a face and extruded 20mm along
+z (`BRepPrimAPI_MakePrism`); every side drafted 1deg about z = 0, pulled +z, in one `DraftAngle`.
Expected: one valid solid, every side tilted 1deg.
Actual: every `Add` is done and `Build` is done, but the result is not valid (the drafted faces do not close).
The input it was found on: grown bodies T3's main bearing cap (`Grow(form="soft")` under a cast's 1deg draft),
2026-11-28. (Its boxy form, 33 segments, is not even done.)

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-780"
GUARD = "kits/grown/kernel/draft.py `drafted` (its own ruled sides, which could go back to DraftAngle)"
TAPER = 1.0

OUTLINE = (
    ("line", (-47.0, 0.0), (-47.0, -40.0)),
    ("line", (-47.0, -40.0), (-33.0, -40.0)),
    ("line", (-33.0, -40.0), (-32.240021532, -28.408259758)),
    ("arc", (-32.240021532, -28.408259758), (-21.271555092, -23.905189977), (-25.654160637, -28.840042421), False),
    ("arc", (-21.271555092, -23.905189977), (21.471381809, -23.727194593), (0.000735034, 3.061e-06), True),
    ("arc", (21.471381809, -23.727194593), (26.889671794, -22.010386121), (25.979808961, -28.547369342), False),
    ("arc", (26.889671794, -22.010386121), (27.107922687, -22.036358295), (27.87723049, -14.641670493), True),
    ("arc", (27.107922687, -22.036358295), (33.0, -28.59828221), (26.4, -28.59828221), False),
    ("line", (33.0, -28.59828221), (33.0, -40.0)),
    ("line", (33.0, -40.0), (47.0, -40.0)),
    ("line", (47.0, -40.0), (47.0, 0.0)),
    ("line", (47.0, 0.0), (33.0, 0.0)),
    ("arc", (33.0, 0.0), (32.214629535, -0.160939916), (33.000857571, -2.000918921), True),
    ("line", (32.214629535, -0.160939916), (27.864371289, -1.985466294)),
    ("arc", (27.864371289, -1.985466294), (26.7781164, -3.454342495), (28.568592028, -3.642336157), True),
    ("arc", (26.7781164, -3.454342495), (-26.694288218, -4.051540022), (-0.0, 0.0), False),
    ("arc", (-26.694288218, -4.051540022), (-27.12832887, -3.095192323), (-28.480865505, -4.285713291), True),
    ("arc", (-27.12832887, -3.095192323), (-28.306478989, -2.49261484), (-28.4805165, -4.285929406), True),
    ("arc", (-28.306478989, -2.49261484), (-29.487476899, -2.293289882), (-27.802807685, 4.089992882), False),
    ("arc", (-29.487476899, -2.293289882), (-33.000487908, 0.0), (-27.823257636, 4.093444357), False),
    ("line", (-33.000487908, 0.0), (-47.0, 0.0)),
)


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _edge(seg):
    if seg[0] == "line":
        return BRepBuilderAPI_MakeEdge(gp_Pnt(*seg[1], 0), gp_Pnt(*seg[2], 0)).Edge()
    _, p0, p1, c, ccw = seg
    r = (math.dist(p0, c) + math.dist(p1, c)) / 2
    circ = gp_Circ(gp_Ax2(gp_Pnt(*c, 0), gp_Dir(0, 0, 1 if ccw else -1)), r)
    return BRepBuilderAPI_MakeEdge(circ, gp_Pnt(*p0, 0), gp_Pnt(*p1, 0)).Edge()


def _prism():
    maker = BRepBuilderAPI_MakeWire()
    for seg in OUTLINE:
        maker.Add(_edge(seg))
        assert maker.IsDone()
    face = BRepBuilderAPI_MakeFace(maker.Wire(), True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, 20)).Shape()


def test_the_prism_is_valid():
    assert BRepCheck_Analyzer(_prism()).IsValid()


def test_drafting_every_side_is_done_but_invalid():
    prism = _prism()
    op = BRepOffsetAPI_DraftAngle(prism)
    sides = 0
    ex = TopExp_Explorer(prism, TopAbs_FACE)
    while ex.More():
        face = TopoDS.Face(ex.Current())
        s = BRepAdaptor_Surface(face)
        if not (s.GetType() == GeomAbs_Plane and abs(s.Plane().Axis().Direction().Z()) > 0.5):
            op.Add(face, gp_Dir(0, 0, 1), math.radians(TAPER), gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
            assert op.AddDone(), "a side could not be added (a different failure from the entry's)"
            sides += 1
        ex.Next()
    assert sides == len(OUTLINE)
    op.Build()
    valid = op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid()
    assert not valid, _fixed("the drafted prism is one valid solid")
