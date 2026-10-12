"""OCCT-029: default-accuracy `BRepGProp` volume and area are wrong on freeform faces.

What: `BRepGProp::VolumeProperties` / `SurfaceProperties` called without an
accuracy (the default Gauss rule) return wrong numbers, with no error flag,
for B-spline faces and for analytic faces trimmed by B-spline edges.
Input: a cylinder r5 h10 made exact B-spline by `BRepBuilderAPI_NurbsConvert`;
a pipe tee fused from cylinders r20 and r19.5.
Expected: pi*r^2*h = 785.398 (what the analytic cylinder and an eps of 1e-10 give).
Actual: 792.165 (0.86% high); the tee's default volume and area are 5e-5 off.
"""

import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps


def _occt_version():
    try:
        from importlib.metadata import version

        return f"cadquery-ocp {version('cadquery-ocp')}"
    except Exception:  # noqa: BLE001
        return "unknown"


FIXED = ("OCCT-029 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/faces.py:volume_props (and surface_props) and the catalog entry")


def _volume(shape, eps=None):
    props = GProp_GProps()
    if eps is None:
        BRepGProp.VolumeProperties_s(shape, props)
    else:
        BRepGProp.VolumeProperties_s(shape, props, eps)
    return props.Mass()


def _area(shape, eps=None):
    props = GProp_GProps()
    if eps is None:
        BRepGProp.SurfaceProperties_s(shape, props)
    else:
        BRepGProp.SurfaceProperties_s(shape, props, eps)
    return props.Mass()


def test_default_volume_of_a_bspline_cylinder_is_wrong():
    exact = math.pi * 5 ** 2 * 10
    nurbs = BRepBuilderAPI_NurbsConvert(BRepPrimAPI_MakeCylinder(5, 10).Shape()).Shape()
    # the converted shape is the same cylinder: asked for 1e-10, OCCT agrees with the closed form
    assert abs(_volume(nurbs, 1e-10) - exact) / exact < 1e-7
    default = _volume(nurbs)  # measured: 792.1647, 8.6e-3 high
    assert abs(default - exact) / exact > 1e-3, FIXED.format(_occt_version())


def test_default_volume_and_area_of_a_pipe_tee_are_off():
    run = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(-50, 0, 0), gp_Dir(1, 0, 0)), 20, 100).Shape()
    branch = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 19.5, 50).Shape()
    tee = BRepAlgoAPI_Fuse(run, branch).Shape()
    fine_v, fine_a = _volume(tee, 1e-12), _area(tee, 1e-12)
    # measured: 164884.110 against 164875.894, and 19282.193 against 19281.405 (both 5e-5)
    assert abs(_volume(tee) - fine_v) / fine_v > 1e-6, FIXED.format(_occt_version())
    assert abs(_area(tee) - fine_a) / fine_a > 1e-6, FIXED.format(_occt_version())
