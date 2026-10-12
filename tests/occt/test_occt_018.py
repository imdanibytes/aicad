"""OCCT-018: a nearly parallel straight edge is swept as a cylinder, not a cone.

`BRepPrimAPI_MakeRevol` of a planar quadrilateral in the XZ plane, a full
turn about the z axis: (r, z) = (0, 0), (0, 1), (1 + d, 1), (1, 0). The
outer edge, 1mm long, runs from radius 1 + d down to radius 1. Expected: it
sweeps a cone (the solid's volume is Pappus's). Actual: for d = 1e-4 or
2e-4mm (well above Precision::Confusion, 1e-7) it sweeps a cylinder, so the
valid solid has the wrong volume (6.7e-5 and 1.3e-4 relative). At d = 1e-3
the cone is built.

Pure OCP; asserts today's behaviour, so it fails once OCCT changes it.
"""
import math

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

FIXED = (f"OCCT-018 appears fixed in this OCCT version ({OCP.__version__}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:_require_true_surface and the catalog entry")

Z_AXIS = gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))


def profile(points):
    """A face in the XZ plane through (r, z) points, and its edges in
    order (edge i from point i to point i + 1)."""
    poly = BRepBuilderAPI_MakePolygon()
    for r, z in points:
        poly.Add(gp_Pnt(r, 0, z))
    poly.Close()
    edges = []
    it = TopExp_Explorer(poly.Wire(), TopAbs_EDGE)
    while it.More():
        edges.append(TopoDS.Edge(it.Current()))
        it.Next()
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face(), edges


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def pappus(points):
    """Volume of the full turn of the polygon (r, z) about z: 2 pi area x_c."""
    a = m = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        m += (x0 + x1) * c
    return abs(2 * math.pi * m / 6)


def sweep(d):
    points = [(0, 0), (0, 1), (1 + d, 1), (1, 0)]
    face, profile_edges = profile(points)
    op = BRepPrimAPI_MakeRevol(face, Z_AXIS, 2 * math.pi)
    assert op.IsDone()
    outer = profile_edges[2]  # (1 + d, 1) -> (1, 0)
    return op.Shape(), BRepAdaptor_Surface(TopoDS.Face(op.Revol().Shape(outer))).GetType(), pappus(points)


@pytest.mark.parametrize(("d", "rel"), [(1e-4, 6.67e-5), (2e-4, 1.33e-4)])
def test_an_edge_slightly_off_parallel_to_the_axis_is_swept_as_a_cylinder(d, rel):
    shape, kind, exact = sweep(d)
    assert BRepCheck_Analyzer(shape).IsValid()  # valid: nothing flags it
    # today: a cylinder and the wrong volume (expected: a cone, Pappus's volume)
    assert kind == GeomAbs_Cylinder, FIXED
    assert (volume(shape) - exact) / exact == pytest.approx(rel, rel=1e-2), FIXED


def test_control_an_edge_tilted_enough_is_swept_as_a_cone():
    shape, kind, exact = sweep(1e-3)
    assert kind == GeomAbs_Cone
    assert volume(shape) == pytest.approx(exact, rel=1e-12)
