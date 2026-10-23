"""OCCT-019: near-degenerate revolve inputs close the sweep or sweep nothing.

`BRepPrimAPI_MakeRevol` of planar polygons in the XZ plane about the z axis.
(a) A unit square at r 1..2, z 0..1, swept 2*pi - 5e-13 rad: expected an
open sweep with distinct start and end faces (as at 2*pi - 2e-12); actual a
closed solid, its first and last shapes one face (Precision::Angular).
(b) The rectangle r 0..10, z 0..20 with one corner moved a hair off the
axis: an edge from (1e-6, 20) to (0, 0) sweeps no face (as if on the
axis); at 3e-5 MakeRevol is not done; with the axial edge at r = 1e-7
MakeRevol raises Standard_Failure ("NCollection_Sequence::Value").

Pure OCP; asserts today's behaviour, so it fails once OCCT changes it.
"""
import math
import sys

import OCP
import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer

FIXED = ("OCCT-019 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:{} and the catalog entry").format
WHOLE_TURN_GUARD = FIXED(OCP.__version__, "revolve (WHOLE_TURN)")
NEAR_AXIS_GUARD = FIXED(OCP.__version__, "_require_on_axis / _near_axis (NEAR_AXIS)")

Z_AXIS = gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))


def profile(points):
    """A face in the XZ plane through (r, z) points, and its edges in
    order (edge i from point i to point i + 1)."""
    poly = BRepBuilderAPI_MakePolygon()
    for r, z in points:
        poly.Add(gp_Pnt(r, 0, z))
    poly.Close()
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face(), subshapes(poly.Wire(), TopAbs_EDGE)


def subshapes(shape, kind):
    out, it = [], TopExp_Explorer(shape, kind)
    while it.More():
        out.append(it.Current())
        it.Next()
    return out


SQUARE = [(1, 0), (2, 0), (2, 1), (1, 1)]


def test_a_sweep_within_precision_angular_of_a_whole_turn_is_closed():
    control = BRepPrimAPI_MakeRevol(profile(SQUARE)[0], Z_AXIS, 2 * math.pi - 2e-12)
    assert len(subshapes(control.Shape(), TopAbs_FACE)) == 6  # 4 sides + start + end
    assert not control.FirstShape().IsSame(control.LastShape())

    op = BRepPrimAPI_MakeRevol(profile(SQUARE)[0], Z_AXIS, 2 * math.pi - 5e-13)
    assert op.IsDone()
    # today: closed into a whole turn, start and end one face (expected: open, 6 faces)
    assert len(subshapes(op.Shape(), TopAbs_FACE)) == 4, WHOLE_TURN_GUARD
    assert op.FirstShape().IsSame(op.LastShape()), WHOLE_TURN_GUARD


@pytest.mark.parametrize("off", [1e-6, 1e-5])
def test_an_edge_a_hair_off_the_axis_sweeps_no_face(off):
    face, edges = profile([(0, 0), (10, 0), (10, 20), (off, 20)])
    op = BRepPrimAPI_MakeRevol(face, Z_AXIS, 2 * math.pi)
    assert op.IsDone()
    assert BRepCheck_Analyzer(op.Shape()).IsValid()
    # today: edge 3, (off, 20) -> (0, 0), not on the axis, sweeps nothing (expected: a thin cone)
    assert op.Revol().Shape(edges[3]).IsNull(), NEAR_AXIS_GUARD


def test_an_edge_3e_5_off_the_axis_fails_the_sweep():
    face, edges = profile([(0, 0), (10, 0), (10, 20), (3e-5, 20)])
    op = BRepPrimAPI_MakeRevol(face, Z_AXIS, 2 * math.pi)
    if sys.platform == "darwin":
        # today on macOS arm64: not done (expected: a solid with a thin cone face)
        assert not op.IsDone(), NEAR_AXIS_GUARD
    else:
        # Linux x86_64 (OCP 8.0.1): done and valid, as at 1e-5, with the same flaw: the near-axis edge (3e-5, 20) ->
        # (0, 0) sweeps no face (the guard stays: it is still needed here, and for macOS's not-done)
        assert op.IsDone(), NEAR_AXIS_GUARD
        assert BRepCheck_Analyzer(op.Shape()).IsValid(), NEAR_AXIS_GUARD
        assert len(subshapes(op.Shape(), TopAbs_FACE)) == 4, NEAR_AXIS_GUARD
        assert op.Revol().Shape(edges[3]).IsNull(), NEAR_AXIS_GUARD


def test_an_axial_edge_1e_7_off_the_axis_raises():
    face, _ = profile([(1e-7, 0), (10, 0), (10, 20), (1e-7, 20)])
    try:
        BRepPrimAPI_MakeRevol(face, Z_AXIS, 2 * math.pi)
    except Exception as err:  # today: Standard_Failure "NCollection_Sequence::Value"
        assert "NCollection_Sequence" in str(err), f"{NEAR_AXIS_GUARD} (it now raises {err!r})"
    else:
        pytest.fail(NEAR_AXIS_GUARD)
