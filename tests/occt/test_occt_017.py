"""OCCT-017: keyed edge pairing: compatibility shifts starts, and a twist is not reported.

`BRepOffsetAPI_ThruSections(True, True)` (ruled) between a 40 x 40 square
at z=0 and a 20 x 20 square at z=30 turned 150 degrees, both wires drawn
from the matching corner. With `CheckCompatibility(False)` edge i is
joined to edge i: a twisted solid of 13071.797mm3 that `BRepAlgoAPI_Check`
passes (nothing reports the twist). With `CheckCompatibility(True)` OCCT
shifts the second wire's start and re-pairs the edges: the 30-degree loft,
26928.203mm3, so the caller's edge pairing is silently changed. Square to
circle needs the check: without it the loft is invalid.

Pure OCP; asserts today's behaviour, so it fails once OCCT changes it.
"""
import math

import OCP
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Check
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

FIXED = (f"OCCT-017 appears fixed in this OCCT version ({OCP.__version__}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:_thru (with _section_wires, _require_paired) and the catalog entry")


def square(side, z, turn_deg=0.0):
    a, h = math.radians(turn_deg), side / 2
    poly = BRepBuilderAPI_MakePolygon()
    for x, y in ((-h, -h), (h, -h), (h, h), (-h, h)):
        poly.Add(gp_Pnt(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z))
    poly.Close()
    return poly.Wire()


def circle(r, z):
    axes = gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(axes, r)).Edge()).Wire()


def loft(wires, compat):
    op = BRepOffsetAPI_ThruSections(True, True)
    op.CheckCompatibility(compat)
    for wire in wires:
        op.AddWire(wire)
    op.Build()
    assert op.IsDone()
    return op.Shape()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def test_compatibility_re_pairs_a_turned_square_and_the_check_passes_the_twist():
    wires = [square(40, 0), square(20, 30, 150)]
    keyed = loft(wires, compat=False)
    assert volume(keyed) == pytest.approx(13071.797, abs=1e-3)  # edge i to edge i: twisted 150 degrees
    # today: the twisted solid passes BRepAlgoAPI_Check (no report of the twist)
    assert BRepAlgoAPI_Check(keyed).IsValid(), FIXED
    # today: the compatibility check shifts the second wire's start (the 30-degree loft)
    shifted = loft([square(40, 0), square(20, 30, 150)], compat=True)
    assert volume(shifted) == pytest.approx(26928.203, abs=1e-3), FIXED


def test_a_square_to_circle_loft_without_the_compatibility_check_is_invalid():
    # today: invalid without the check (and valid with it)
    assert not BRepCheck_Analyzer(loft([square(40, 0), circle(10, 30)], compat=False)).IsValid(), FIXED
    assert BRepCheck_Analyzer(loft([square(40, 0), circle(10, 30)], compat=True)).IsValid()
