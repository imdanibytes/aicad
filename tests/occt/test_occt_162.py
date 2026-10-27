"""OCCT-162: Boolean operations misread the solid `BRepOffsetAPI_MakeThickSolid::MakeThickSolidBySimple` makes of
an open freeform shell: cutting it with a box under its opening's plane leaves the material it put under that plane,
and its common with the box above returns the whole outer loft's volume, not the hollow's.

What: OCCT-160's loft (four sections at x = 0, 40, 80, 120; straight foot, interpolated spline over the top), its
first section leaning 10deg back (its plane through x = 0 at the foot), the top's edges with the two end caps filleted
6mm (every kept edge tangent), the flat bottom removed, `MakeThickSolidBySimple(shell, -2)`. The simple offset stands
the leaning nose's inner face 2 sin 10deg = 0.347mm under the floor (z = 0): a valid solid (`BRepCheck`), and a point
there, (1.5, 0, -0.1), classifies IN.
Expected: `BRepAlgoAPI_Cut(hollow, box under z = 0)` removes that sliver (the result reaches no lower than z = 0);
`BRepAlgoAPI_Common(hollow, box over z = 0)` is the hollow less it.
Actual: the cut removes 0.4mm3 and still reaches z = -0.347 (with a fuzzy value of 1e-6 to 1e-3 too, and after
`ShapeFix_Shape`); the common is 163421mm3, the solid loft's volume, where the hollow is 23117mm3. Without the fillet
the cut even adds volume. (The mouse's own shell is cut back to its floor: the misreading is not every such solid's.)
The input it was found on: the trim aicad's smooth shell makes to its opening's plane (`ops._trim_to_openings`), on
`tests/kernel/test_shell_smooth.py`'s leaning dome, 2026-10-26.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRep import BRep_Builder
from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid, BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import HArray1_gp_Pnt
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Shell

ENTRY = "OCCT-162"
GUARD = ("kernel/ops.py `_trim_to_openings` (checks the cut reaches no further than the plane; else keeps the shell as "
         "it is and says so in its `shell-smooth-offset` note)")
STATIONS = [(0, 18, 14), (40, 31, 36), (80, 30, 33), (120, 12, 12)]
TILT = math.radians(10)


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _section(i, x, hw, h):
    pts = [(hw, 0), (hw * 0.97, h * 0.45), (0, h), (-hw * 0.97, h * 0.45), (-hw, 0)]

    def point(y, v):  # the first section's plane leans back from x = 0 at the foot, v up it
        if i == 0:
            return gp_Pnt(x + v * math.sin(TILT), y, v * math.cos(TILT))
        return gp_Pnt(x, y, v)

    arr = HArray1_gp_Pnt(1, len(pts))
    for k, (y, v) in enumerate(pts, 1):
        arr.SetValue(k, point(y, v))
    interp = GeomAPI_Interpolate(arr, False, 1e-7)
    interp.Perform()
    top = BRepBuilderAPI_MakeEdge(interp.Curve()).Edge()
    foot = BRepBuilderAPI_MakeEdge(point(-hw, 0), point(hw, 0)).Edge()
    return BRepBuilderAPI_MakeWire(foot, top).Wire()


def _faces(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        out.append(TopoDS.Face(ex.Current()))
        ex.Next()
    return out


def _box(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return box


def _volume(shape) -> float:
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return g.Mass()


def _lowest(shape) -> float:
    """The shape's lowest z: its distance to a plane face at z = -10."""
    floor = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, -10), gp_Dir(0, 0, 1)), -500, 500, -500, 500).Face()
    return BRepExtrema_DistShapeShape(shape, floor).Value() - 10


def _hollow():
    loft = BRepOffsetAPI_ThruSections(True, False)
    for i, station in enumerate(STATIONS):
        loft.AddWire(_section(i, *station))
    loft.Build()
    solid = loft.Shape()
    faces = _faces(solid)
    bottom = next(f for f in faces if _box(f).CornerMax().Z() < 1e-3)
    top = max(faces, key=lambda f: _box(f).CornerMax().Z())
    top_edges = []
    ex = TopExp_Explorer(top, TopAbs_EDGE)
    while ex.More():
        top_edges.append(ex.Current())
        ex.Next()
    fillet = BRepFilletAPI_MakeFillet(solid)
    for f in faces:  # the top's edges with the two caps
        if f.IsSame(top) or f.IsSame(bottom):
            continue
        ex = TopExp_Explorer(f, TopAbs_EDGE)
        while ex.More():
            if any(ex.Current().IsSame(e) for e in top_edges):
                fillet.Add(6.0, TopoDS.Edge(ex.Current()))
            ex.Next()
    fillet.Build()
    solid = fillet.Shape()
    faces = _faces(solid)
    bottom = next(f for f in faces if _box(f).CornerMax().Z() < 1e-3)
    builder, shell = BRep_Builder(), TopoDS_Shell()
    builder.MakeShell(shell)
    for f in faces:
        if not f.IsSame(bottom):
            builder.Add(shell, f)
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidBySimple(shell, -2.0)
    op.Build()
    return op.Shape()


@pytest.fixture(scope="module")
def hollow():
    shape = _hollow()
    assert BRepCheck_Analyzer(shape).IsValid()
    assert _lowest(shape) == pytest.approx(-2 * math.sin(TILT), abs=1e-4)
    assert BRepClass3d_SolidClassifier(shape, gp_Pnt(1.5, 0, -0.1), 1e-7).State() == TopAbs_IN
    return shape


def test_the_cut_under_the_floor_leaves_the_sliver(hollow):
    under = BRepPrimAPI_MakeBox(gp_Pnt(-100, -100, -50), gp_Pnt(300, 100, 0)).Solid()
    cut = BRepAlgoAPI_Cut(hollow, under).Shape()
    assert _lowest(cut) < -0.3, _fixed("the cut removed the material under the floor")


def test_the_common_over_the_floor_is_the_whole_loft(hollow):
    over = BRepPrimAPI_MakeBox(gp_Pnt(-100, -100, 0), gp_Pnt(300, 100, 100)).Solid()
    common = BRepAlgoAPI_Common(hollow, over).Shape()
    assert _volume(common) > 5 * _volume(hollow), _fixed("the common is the hollow less the sliver")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
