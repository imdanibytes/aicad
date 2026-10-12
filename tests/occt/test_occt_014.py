"""OCCT-014: every loft side is a B-spline, even a planar one.

`BRepOffsetAPI_ThruSections(True, ruled)` between two parallel squares
(40 x 40 at z=0, 20 x 20 at z=30, same orientation, edges paired in
order), ruled or smooth. Each side is a flat trapezoid. Expected: the four
sides on planar surfaces (`Geom_Plane`), as the two caps are. Actual: each
side is a `Geom_BSplineSurface` whose poles are all coplanar; the volume
(28000) is right. Downstream, nothing that needs a plane (a placement, a
draft, a coplanar merge, a shell opening) accepts these faces.

Pure OCP; asserts today's behaviour, so it fails once OCCT makes planes.
"""
import math

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GeomAbs import GeomAbs_BSplineSurface, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

FIXED = (f"OCCT-014 appears fixed in this OCCT version ({OCP.__version__}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:_planar_sides and the catalog entry")


def square(side, z):
    h = side / 2
    poly = BRepBuilderAPI_MakePolygon()
    for x, y in ((-h, -h), (h, -h), (h, h), (-h, h)):
        poly.Add(gp_Pnt(x, y, z))
    poly.Close()
    return poly.Wire()


def faces(shape):
    out, it = [], TopExp_Explorer(shape, TopAbs_FACE)
    while it.More():
        out.append(TopoDS.Face(it.Current()))
        it.Next()
    return out


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def poles_off_plane(surface) -> float:
    """The largest distance of a B-spline surface's poles from the plane
    through three of its corner poles."""
    s = surface.BSpline()
    poles = [s.Pole(i, j) for i in range(1, s.NbUPoles() + 1) for j in range(1, s.NbVPoles() + 1)]
    a, b, c = s.Pole(1, 1), s.Pole(s.NbUPoles(), 1), s.Pole(1, s.NbVPoles())
    ab = (b.X() - a.X(), b.Y() - a.Y(), b.Z() - a.Z())
    ac = (c.X() - a.X(), c.Y() - a.Y(), c.Z() - a.Z())
    n = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
    k = math.sqrt(sum(x * x for x in n))
    return max(abs(sum((getattr(p, c)() - getattr(a, c)()) * x / k for c, x in zip("XYZ", n))) for p in poles)


@pytest.mark.parametrize("ruled", [True, False], ids=["ruled", "smooth"])
def test_a_square_to_square_lofts_flat_sides_are_bsplines(ruled):
    op = BRepOffsetAPI_ThruSections(True, ruled)
    op.CheckCompatibility(False)
    op.AddWire(square(40, 0))
    op.AddWire(square(20, 30))
    op.Build()
    assert op.IsDone()
    shape = op.Shape()
    assert volume(shape) == pytest.approx(28000, rel=1e-9)  # the right solid (a frustum of a pyramid)
    surfaces = [BRepAdaptor_Surface(f) for f in faces(shape)]
    kinds = sorted(s.GetType().name for s in surfaces)
    # today: 4 B-spline sides + 2 planar caps (expected: 6 planes)
    assert kinds == sorted([GeomAbs_BSplineSurface.name] * 4 + [GeomAbs_Plane.name] * 2), FIXED
    for s in surfaces:
        if s.GetType() == GeomAbs_BSplineSurface:
            assert poles_off_plane(s) < 1e-9  # each B-spline side is in fact flat
