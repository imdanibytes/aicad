"""OCCT-032: fused faces whose wires do not close exactly change the area.

What: fusing boxes placed a few 1e-7mm apart (from tolerance-enlarged bounds), then
`ShapeUpgrade_UnifySameDomain`, gives a merged planar face whose wire does not
close: at two corners an edge ends 3.04e-7mm from the next (vertex tolerance bridges it).
Input: a 10mm box and three 7x7x6 boxes fused on top in turn, each unified; the
merged back face (y=14.25) of the upper two, split across by Section + BRepFeat_SplitShape.
Expected: a closed wire, and split pieces whose areas sum to the face's area.
Actual: wire gaps of 3.04e-7mm; pieces sum to 84.0000024 against the face's 84.0000021.
"""

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse, BRepAlgoAPI_Section
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def _occt_version():
    try:
        from importlib.metadata import version

        return f"cadquery-ocp {version('cadquery-ocp')}"
    except Exception:  # noqa: BLE001
        return "unknown"


FIXED = ("OCCT-032 appears fixed in this OCCT version ({}): re-check the guard at "
         "tests/kernel/invariants.py:assert_pieces_cover_source (wire_gaps) and the catalog entry")

# Where each 7 x 7 x 6 box goes: as placed from the body's (tolerance-enlarged) bounds.
CORNERS = [(4.999999999999999, 7.500000049999999, 10.0000001),
           (2.9999999, 7.2500000249999985, 16.0000003),
           (2.9999998500000005, 7.2500000249999985, 22.0000006)]


def _area(shape):
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props, 1e-12)
    return props.Mass()


def _wire_gaps(face):
    """Each edge's end to the next edge's start, round each wire in order."""
    out = []
    wires = TopExp_Explorer(face, TopAbs_WIRE)
    while wires.More():
        ends = []
        edges = BRepTools_WireExplorer(TopoDS.Wire(wires.Current()), face)
        while edges.More():
            edge = edges.Current()
            if not BRep_Tool.Degenerated_s(edge):
                curve = BRepAdaptor_Curve(edge)
                a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
                ends.append((b, a) if edge.Orientation() == TopAbs_REVERSED else (a, b))
            edges.Next()
        out.extend(ends[i][1].Distance(ends[(i + 1) % len(ends)][0]) for i in range(len(ends)))
        wires.Next()
    return out


def _body():
    body = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    for corner in CORNERS:
        body = BRepAlgoAPI_Fuse(body, BRepPrimAPI_MakeBox(gp_Pnt(*corner), 7, 7, 6).Shape()).Shape()
        unify = ShapeUpgrade_UnifySameDomain(body, True, True, True)
        unify.Build()
        body = unify.Shape()
    return body


def _back(body):
    faces = TopExp_Explorer(body, TopAbs_FACE)
    while faces.More():
        face = TopoDS.Face(faces.Current())
        plane = BRepAdaptor_Surface(face).Plane()
        if abs(plane.Axis().Direction().Y()) > 0.5 and plane.Distance(gp_Pnt(6, 14.25, 22)) < 1e-6:
            return face
        faces.Next()
    raise AssertionError("no merged back face at y = 14.25")


def test_merged_face_wire_does_not_close():
    back = _back(_body())
    assert _area(back) == pytest.approx(84.0000021, abs=1e-9)  # the two 7 x 6 backs, merged
    assert max(_wire_gaps(back)) > 2e-7, FIXED.format(_occt_version())  # measured: 3.04e-7


def test_split_pieces_of_the_merged_face_do_not_sum_to_it():
    body = _body()
    back = _back(body)
    section = BRepAlgoAPI_Section(back, gp_Pln(gp_Pnt(6, 14.25, 22.0000003), gp_Dir(0, 0, 1)), False)
    section.Approximation(True)
    section.ComputePCurveOn1(True)
    section.Build()
    split = BRepFeat_SplitShape(body)
    for edge in list(section.Generated(back)):
        split.Add(TopoDS.Edge(edge), back)
    split.Build()
    pieces = [_area(piece) for piece in list(split.Modified(back))]
    assert len(pieces) == 2
    # measured: 42.0000003 + 42.0000021 = 84.0000024 against 84.0000021
    assert abs(sum(pieces) - _area(back)) > 1e-7, FIXED.format(_occt_version())
