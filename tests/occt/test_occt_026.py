"""OCCT-026: `LocOpe_DPrism` rounds corners and splits a tapered circle's cone.

`LocOpe_DPrism(face, h, angle)` on planar faces in z = 0:

1. A 30 x 20 rectangle, h = 10 / cos 5deg, angle -5deg (widening).
   Expected a sharp frustum: 6 planar faces, volume 6447.649 (prismatoid).
   Actual: 10 faces (a cone rounds each of the 4 corners), volume 6445.459.
   With +5deg (narrowing) it is the sharp frustum, 5572.762.
2. A circle r = 10, angle +5deg: expected one conical side; actual 3 cones.
3. `h` runs along the slanted side: the top lies at h * cos(angle), not h.

Pure OCP; aicad does not use `LocOpe_DPrism` (its tapered prism is
`MakePrism` + one `DraftAngle`; a tapered circle is `MakeCone`).
"""
import math
from collections import Counter

import OCP
import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, \
    BRepBuilderAPI_MakeWire
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
from OCP.LocOpe import LocOpe_DPrism
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-026 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:tapered_prism (the route: MakePrism + DraftAngle, not LocOpe_DPrism) "
         "and the catalog entry")


def surface_kinds(shape):
    kinds, ex = Counter(), TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        kinds[BRepAdaptor_Surface(TopoDS.Face(ex.Current())).GetType().name] += 1
        ex.Next()
    return kinds


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def rect(w, h):
    corners = [gp_Pnt(-w / 2, -h / 2, 0), gp_Pnt(w / 2, -h / 2, 0), gp_Pnt(w / 2, h / 2, 0), gp_Pnt(-w / 2, h / 2, 0)]
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakePolygon(*corners, True).Wire()).Face()


def circle(r):
    edge = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), r)).Edge()
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(edge).Wire()).Face()


def frustum_volume(degrees, depth=10.0, w=30.0, h=20.0):
    """A sharp rectangular frustum (prismatoid): each side inset depth * tan(angle) at the top."""
    t = math.tan(math.radians(degrees))
    mid = (w - depth * t) * (h - depth * t)
    top = (w - 2 * depth * t) * (h - 2 * depth * t)
    return depth / 6 * (w * h + 4 * mid + top)


def dprism(face, degrees, depth=10.0):
    a = math.radians(degrees)
    return LocOpe_DPrism(face, depth / math.cos(a), a).Shape()


def test_a_widening_rect_has_its_corners_rounded_and_loses_volume():
    shape = dprism(rect(30, 20), -5)
    assert frustum_volume(-5) == pytest.approx(6447.649, abs=1e-3)
    rounded = surface_kinds(shape) == Counter({"GeomAbs_Plane": 6, "GeomAbs_Cone": 4}) \
        and volume(shape) == pytest.approx(6445.459, abs=1e-3)
    assert rounded, FIXED


def test_a_narrowing_rect_is_the_sharp_frustum():
    """Control."""
    shape = dprism(rect(30, 20), 5)
    assert surface_kinds(shape) == Counter({"GeomAbs_Plane": 6})
    assert volume(shape) == pytest.approx(frustum_volume(5), rel=1e-9)


def test_a_tapered_circle_side_is_three_cones():
    assert surface_kinds(dprism(circle(10), 5)) == Counter({"GeomAbs_Cone": 3, "GeomAbs_Plane": 2}), FIXED


def test_the_height_runs_along_the_slant():
    box = Bnd_Box()
    BRepBndLib.Add_s(LocOpe_DPrism(rect(30, 20), 10.0, math.radians(5)).Shape(), box, False)
    assert box.CornerMax().Z() == pytest.approx(10 * math.cos(math.radians(5)), abs=1e-6), FIXED
