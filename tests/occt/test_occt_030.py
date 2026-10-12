"""OCCT-030: `BRepAlgoAPI_Common` of a thin slab with a body returns empty.

What: the Common of a 1e-3mm-thick circular slab with a solid comes back empty
although the slab plainly overlaps the solid.
Input: a 10mm box, a hexagon prism (corner radius 2.5) fused on its y=10 face, a
through r3 cylinder cut along y; the slab is an r2 cylinder 1e-3 thick standing
on the prism's slanted side (its seam pointing along +y), reaching back over the box.
Expected: a small positive volume (a point inside the slab classifies IN the body).
Actual: volume 0; with OCCT's default seam direction, the whole slab's volume instead.
"""

import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_IN


def _occt_version():
    try:
        from importlib.metadata import version

        return f"cadquery-ocp {version('cadquery-ocp')}"
    except Exception:  # noqa: BLE001
        return "unknown"


FIXED = ("OCCT-030 appears fixed in this OCCT version ({}): re-check the guard at "
         "tests/kernel/invariants.py:material_over (and material_over_opening) and the catalog entry")

C = math.sqrt(3) / 2
ORIGIN = (6.082531754730549, 11.5, 3.125)  # the slab's centre, on the prism's slanted side
N = (0.5, 0.0, -C)  # that side's outward normal


def _volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _body():
    body = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    poly = BRepBuilderAPI_MakePolygon()
    for k in range(6):
        a = math.radians(-30 + 60 * k)
        poly.Add(gp_Pnt(5 - 2.5 * math.cos(a), 10, 5 + 2.5 * math.sin(a)))
    poly.Close()
    prism = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), gp_Vec(0, 3, 0)).Shape()
    body = BRepAlgoAPI_Fuse(body, prism).Shape()
    pocket = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(3.75, 0, 5.15625), gp_Dir(0, 1, 0)), 3, 13).Shape()
    return BRepAlgoAPI_Cut(body, pocket).Shape()


def _slab(thickness, x_dir=None):
    ax = gp_Ax2(gp_Pnt(*ORIGIN), gp_Dir(*N), gp_Dir(*x_dir)) if x_dir else gp_Ax2(gp_Pnt(*ORIGIN), gp_Dir(*N))
    return BRepPrimAPI_MakeCylinder(ax, 2, thickness).Shape()


def test_common_of_a_thin_slab_with_the_body_is_empty():
    body = _body()
    # a point inside the slab (1.9mm from its axis toward -y, half its thickness out), inside the box
    p = gp_Pnt(ORIGIN[0] + 0.5e-3 * N[0], ORIGIN[1] - 1.9, ORIGIN[2] + 0.5e-3 * N[2])
    assert BRepClass3d_SolidClassifier(body, p, 1e-7).State() == TopAbs_IN  # so the Common is not empty
    assert _volume(BRepAlgoAPI_Common(body, _slab(1e-2, (0, 1, 0))).Shape()) > 0  # a thicker slab overlaps
    common = _volume(BRepAlgoAPI_Common(body, _slab(1e-3, (0, 1, 0))).Shape())  # measured: 0.0
    assert common < 1e-12, FIXED.format(_occt_version())


def test_with_the_default_seam_the_common_is_the_whole_slab():
    """Only the slab's part with y < 10 (a circular segment, area 0.907mm2) can lie in the
    body; OCCT returns the volume of the whole slab (pi * 4 * 1e-3 = 0.01257)."""
    body = _body()
    common = _volume(BRepAlgoAPI_Common(body, _slab(1e-3)).Shape())  # measured: 0.012566
    segment = 4 * math.acos(0.75) - 1.5 * math.sqrt(1.75)  # the circle's part beyond y = 10
    assert common > 2 * segment * 1e-3, FIXED.format(_occt_version())
