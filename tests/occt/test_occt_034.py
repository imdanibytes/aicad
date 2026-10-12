"""OCCT-034: the chamfer builder makes left-handed planes.

What: `BRepFilletAPI_MakeChamfer` builds most chamfer faces on a `Geom_Plane`
whose `gp_Ax3` is indirect (left-handed), so the surface normal (X x Y) is
opposite to the plane's `Axis()`. A reader taking `Axis()`, flipped for a
REVERSED face, as the face's outward normal gets an inward one for each.
Input: a 10mm `MakeBox`, each of its 12 edges chamfered 1mm on its own; the
chamfer face as it lies in the result.
Expected: right-handed planes, as `MakeBox` gives every one of its faces.
Actual: 8 of the 12 chamfer faces are on indirect planes; for each, the axis
(orientation applied) points into the box, while the face's true normal
(`BRepGProp_Face::Normal`) points out.
"""
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCP.BRepGProp import BRepGProp, BRepGProp_Face
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = ("OCCT-034 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/faces.py:plane_normal and the catalog entry")


def unique(shape, kind, cast):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        s = cast(ex.Current())
        if not any(s.IsSame(o) for o in out):
            out.append(s)
        ex.Next()
    return out


def axis_and_true_normal(face, centre):
    """(the plane's axis flipped for a REVERSED face, the face's outward normal), each dotted
    with the direction from the box's centre to the face's centroid."""
    surface = BRepAdaptor_Surface(face)
    axis = gp_Vec(surface.Plane().Axis().Direction())
    if face.Orientation() == TopAbs_REVERSED:
        axis.Reverse()
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    outward = gp_Vec(centre, props.CentreOfMass())
    p, normal = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal((surface.FirstUParameter() + surface.LastUParameter()) / 2,
                                (surface.FirstVParameter() + surface.LastVParameter()) / 2, p, normal)
    return axis.Dot(outward), normal.Dot(outward)


def test_chamfer_faces_lie_on_left_handed_planes():
    box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    centre = gp_Pnt(5, 5, 5)
    assert all(BRepAdaptor_Surface(f).Plane().Position().Direct() for f in unique(box, TopAbs_FACE, TopoDS.Face))
    indirect = []
    for edge in unique(box, TopAbs_EDGE, TopoDS.Edge):
        chamfer = BRepFilletAPI_MakeChamfer(box)
        chamfer.Add(1.0, edge)
        chamfer.Build()
        assert chamfer.IsDone()
        [made] = list(chamfer.Generated(edge))
        [face] = [f for f in unique(chamfer.Shape(), TopAbs_FACE, TopoDS.Face) if f.IsSame(made)]
        if not BRepAdaptor_Surface(face).Plane().Position().Direct():
            indirect.append(axis_and_true_normal(face, centre))
    # measured: 8 of 12 indirect
    assert indirect, FIXED.format(occt_version())
    # for each, the true normal points out and the plane's axis (orientation applied) in
    assert all(axis < 0 < normal for axis, normal in indirect), indirect
