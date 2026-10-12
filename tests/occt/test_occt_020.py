"""OCCT-020: `MakeRevol.Generated` is incomplete at 360 degrees.

`BRepPrimAPI_MakeRevol` of the rectangle r 0..10, z 0..20 in the XZ plane
(one edge on the axis) a full turn about the z axis: a cylinder of 3
faces. Expected: `Generated(edge)` names the face each profile edge swept,
as it does at 90 degrees. Actual: for the two edges square to the axis
(they sweep the end discs) `Generated` is empty and `IsDeleted` is True,
though both discs are faces of the solid (`Revol().Shape(edge)` names
them). Same for a tube's annuli. Also: a triangle touching the axis at one
vertex sweeps a cone that MakeRevol rebuilds, so `Revol().Shape(edge)` is
not a face of the result.

Pure OCP; asserts today's behaviour, so it fails once OCCT changes it.
"""
import math

import OCP
import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer

FIXED = (f"OCCT-020 appears fixed in this OCCT version ({OCP.__version__}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:revolve and the catalog entry")

Z_AXIS = gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))


def subshapes(shape, kind):
    out, it = [], TopExp_Explorer(shape, kind)
    while it.More():
        out.append(it.Current())
        it.Next()
    return out


def profile(points):
    """A face in the XZ plane through (r, z) points, and its edges in
    order (edge i from point i to point i + 1)."""
    poly = BRepBuilderAPI_MakePolygon()
    for r, z in points:
        poly.Add(gp_Pnt(r, 0, z))
    poly.Close()
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face(), subshapes(poly.Wire(), TopAbs_EDGE)


def in_solid(face, solid):
    return any(face.IsSame(f) for f in subshapes(solid, TopAbs_FACE))


# edge 0 bottom (square to the axis), 1 outer, 2 top (square), 3 on the axis / inner
RECT_ON_AXIS = [(0, 0), (10, 0), (10, 20), (0, 20)]
TUBE = [(5, 0), (10, 0), (10, 20), (5, 20)]


@pytest.mark.parametrize(("points", "generated_360"), [(RECT_ON_AXIS, [0, 1, 0, 0]), (TUBE, [0, 1, 0, 1])],
                         ids=["rect-on-axis", "tube"])
def test_generated_misses_the_end_faces_at_360(points, generated_360):
    face, edges = profile(points)
    quarter = BRepPrimAPI_MakeRevol(face, Z_AXIS, math.pi / 2)
    assert [quarter.Generated(e).Size() for e in edges][:3] == [1, 1, 1]  # control: complete at 90 degrees

    op = BRepPrimAPI_MakeRevol(face, Z_AXIS, 2 * math.pi)
    assert op.IsDone()
    solid = op.Shape()
    for k in (0, 2):  # the end discs (annuli) are in the solid, and the sweep names them
        assert in_solid(op.Revol().Shape(edges[k]), solid)
    # today: Generated names nothing for them and IsDeleted says they went (expected: 1 face each, not deleted)
    assert [op.Generated(e).Size() for e in edges] == generated_360, FIXED
    assert op.IsDeleted(edges[0]) and op.IsDeleted(edges[2]), FIXED


@pytest.mark.parametrize("angle", [2 * math.pi, math.pi / 2], ids=["360", "90"])
def test_a_cone_with_its_apex_on_the_axis_is_rebuilt_outside_the_sweep(angle):
    # a triangle touching the axis at (0, 0.5); edge 2 runs from that vertex
    face, edges = profile([(1.8660254037844386, 0.0), (0.8660254037844386, -1.0), (0.0, 0.5)])
    op = BRepPrimAPI_MakeRevol(face, Z_AXIS, angle)
    assert op.IsDone()
    solid = op.Shape()
    assert all(in_solid(op.Revol().Shape(e), solid) for e in edges[:2])
    # today: the apex edge's swept face is not the solid's; its image is only in Generated
    assert not in_solid(op.Revol().Shape(edges[2]), solid), FIXED
    images = list(op.Generated(edges[2]))
    assert len(images) == 1 and in_solid(images[0], solid)
