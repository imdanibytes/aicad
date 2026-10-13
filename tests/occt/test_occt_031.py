"""OCCT-031: loose bounding boxes overshoot after a boolean.

What: `BRepBndLib::Add` (the default, non-optimal box) of a boolean's result
reaches past the solid by much more than its tolerance, because it bounds the
poles of the new B-spline intersection edges.
Input: an r20 cylinder along Z (z -50..50) cut by an r7 cylinder along Y
through it (a cross bore).
Expected: a box that holds the shape, within its tolerance (about 1e-7) of
the shape's own extent (`AddOptimal`: y up to 20).
Actual: the loose box reaches y = 20.0116, 0.0116mm past the material.
"""
from importlib.metadata import PackageNotFoundError, version

from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = ("OCCT-031 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/ops.py:_require_within (and _box) and the catalog entry")


def y_max(shape, optimal: bool) -> float:
    box = Bnd_Box()
    if optimal:
        BRepBndLib.AddOptimal_s(shape, box, False, False)
    else:
        BRepBndLib.Add_s(shape, box, False)
    return box.CornerMax().Y()


def test_a_cross_bores_loose_box_overshoots_the_cylinder():
    run = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -50), gp_Dir(0, 0, 1)), 20, 100).Shape()
    bore = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 50, 0), gp_Dir(0, -1, 0)), 7, 100).Shape()
    cut = BRepAlgoAPI_Cut(run, bore).Shape()
    assert abs(y_max(run, False) - 20) < 1e-6  # the cylinder alone: tight
    assert abs(y_max(cut, True) - 20) < 1e-6  # the cut's own extent: still 20
    # measured: 20.011570, the intersection edges' poles
    assert y_max(cut, False) - 20 > 1e-3, FIXED.format(occt_version())
