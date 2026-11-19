"""OCCT-070: `HLRBRep_HLRToShape` gives a cylinder's silhouette on its seam as a sharp edge, not an outline.

What: a cylinder r=10, h=20 on Z, its seam at +X (the default `gp_Ax2`), seen along +Y by `HLRBRep_Algo`
(projector toward -Y, X right).
Expected: its two silhouettes, x=-10 and x=+10, in `OutLineVCompound`; `VCompound` (the sharp edges) holds no
vertical line (the seam is a smooth join, which a turned seam toward the viewer shows: it is left out).
Actual: `OutLineVCompound` holds x=-10 only; the x=+10 silhouette comes out in `VCompound`, the seam edge's place.
Turned so the seam faces the viewer (its X direction -Y), both silhouettes are outlines and the seam is not drawn.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.GeomAbs import GeomAbs_Line
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-070"
GUARD = "src/aicad/drawing/kernel/drawing_views.py project: outline and visible lines are drawn alike, nothing reads the kind"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _verticals(compound) -> list:
    out = []
    if compound.IsNull():
        return out
    ex = TopExp_Explorer(compound, TopAbs_EDGE)
    while ex.More():
        c = BRepAdaptor_Curve(TopoDS.Edge(ex.Current()))
        a, b = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
        if c.GetType() == GeomAbs_Line and abs(a.X() - b.X()) < 1e-9:
            out.append(round(a.X(), 6))
        ex.Next()
    return sorted(out)


def _hlr(ax2):
    algo = HLRBRep_Algo()
    algo.Add(BRepPrimAPI_MakeCylinder(ax2, 10.0, 20.0).Shape())
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, -1, 0), gp_Dir(1, 0, 0))))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)
    return _verticals(h.VCompound()), _verticals(h.OutLineVCompound())


def test_a_silhouette_on_the_seam_comes_out_sharp():
    sharp, outline = _hlr(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
    fixed = sharp == [] and outline == [-10.0, 10.0]
    assert not fixed, f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check {GUARD}"
    assert (sharp, outline) == ([10.0], [-10.0])
    # the seam toward the viewer: both silhouettes are outlines, the seam is not drawn
    assert _hlr(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(0, -1, 0))) == ([], [-10.0, 10.0])
