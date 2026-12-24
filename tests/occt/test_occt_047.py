"""OCCT-047: `GC_MakeArcOfCircle` raises a bare `Standard_Failure` for an arc whose three points lie within
`Precision::Confusion`.

What: `GC_MakeArcOfCircle(p0, pm, p1).Value()` for the three points of a belt's wrap round a 6.366mm-radius
idler centred near (150, -12.73), 1.33e-8 rad long: (149.99999995416, y), (150.0, y), (150.00000004584, y) with
y = -6.366196723675815, 4.6e-8 apart (under Precision::Confusion, 1e-7). At this coordinate size the arc's
sagitta (~1e-16) is below double precision, so the three points are exactly collinear as stored.
Expected (documented): no circle, `IsDone()` False, and `Value()` raising `StdFail_NotDone`.
Actual: the same. This pins the documented behaviour so a change to it (a degenerate arc returned instead)
is noticed; it is a note, not a claimed defect.

Pure OCP; no aicad imports.
"""
import sys

import OCP
import pytest
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Pnt
from OCP.Standard import Standard_Failure
from OCP.StdFail import StdFail_NotDone

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-047 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kits/mech/kernel/belts.py:_spine (pieces under PIECE_TOL left out) and the catalog entry")

Y = -6.366196723675815


def test_an_arc_of_three_points_within_confusion_has_no_result():
    # control: the same wrap 100x longer (points 4.6e-6 apart) makes its arc
    wide = GC_MakeArcOfCircle(gp_Pnt(149.99999541599988, -6.366097723677343, 0), gp_Pnt(150.0, -6.366097723675814, 0),
                              gp_Pnt(150.00000458400012, -6.366097723677343, 0))
    assert wide.IsDone()

    maker = GC_MakeArcOfCircle(gp_Pnt(149.99999995416, Y, 0), gp_Pnt(150.0, Y, 0), gp_Pnt(150.00000004584, Y, 0))
    assert not maker.IsDone(), FIXED + " (the maker is now done)"
    # macOS arm64 reports the base Standard_Failure; on Linux x86_64 (OCP 8.0.1) the documented StdFail_NotDone
    with pytest.raises(Standard_Failure if sys.platform == "darwin" else StdFail_NotDone, match="no result"):
        maker.Value()
