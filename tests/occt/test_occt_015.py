"""OCCT-015: a turned circle's seam builds a hyperboloid.

`BRepOffsetAPI_ThruSections(True, ruled)` with `CheckCompatibility(False)`
between two coaxial circles (r=20 at z=0, r=10 at z=30), the second built
with its seam (its gp_Ax2 x direction) turned 90 degrees about the axis.
Expected: the frustum of a cone, 21991.149mm3, as with the seams aligned.
Actual: the loft joins seam vertex to seam vertex, so the side twists into
a B-spline hyperboloid of 15707.963mm3; the solid is valid and nothing
reports the twist. With `CheckCompatibility(True)` the cone is built.

Pure OCP; asserts today's behaviour, so it fails once OCCT changes it.
"""
import math

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GeomAbs import GeomAbs_BSplineSurface, GeomAbs_Cone, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

FIXED = (f"OCCT-015 appears fixed in this OCCT version ({OCP.__version__}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:_aligned_circles and the catalog entry")

FRUSTUM = math.pi * 30 / 3 * (20 ** 2 + 20 * 10 + 10 ** 2)  # 21991.149


def circle(r, z, seam_deg):
    a = math.radians(seam_deg)
    axes = gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1), gp_Dir(math.cos(a), math.sin(a), 0))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(axes, r)).Edge()).Wire()


def loft(seam_deg, ruled):
    op = BRepOffsetAPI_ThruSections(True, ruled)
    op.CheckCompatibility(False)
    op.AddWire(circle(20, 0, 0))
    op.AddWire(circle(10, 30, seam_deg))
    op.Build()
    assert op.IsDone()
    return op.Shape()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def kinds(shape):
    out, it = [], TopExp_Explorer(shape, TopAbs_FACE)
    while it.More():
        out.append(BRepAdaptor_Surface(TopoDS.Face(it.Current())).GetType().name)
        it.Next()
    return sorted(out)


@pytest.mark.parametrize("ruled", [True, False], ids=["ruled", "smooth"])
def test_a_circle_lofted_to_a_circle_with_a_turned_seam_is_a_hyperboloid(ruled):
    aligned = loft(0, ruled)  # control: the seams lined up give the cone
    assert volume(aligned) == pytest.approx(FRUSTUM, rel=1e-9)
    assert kinds(aligned) == sorted([GeomAbs_Cone.name, GeomAbs_Plane.name, GeomAbs_Plane.name])

    turned = loft(90, ruled)
    assert BRepCheck_Analyzer(turned).IsValid()  # valid: nothing flags it
    # today: a B-spline hyperboloid of 15707.963 (expected: the 21991.149 cone)
    assert volume(turned) == pytest.approx(15707.963, abs=1e-3), FIXED
    assert kinds(turned) == sorted([GeomAbs_BSplineSurface.name, GeomAbs_Plane.name, GeomAbs_Plane.name]), FIXED
