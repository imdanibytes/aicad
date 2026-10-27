"""OCCT-271: `BRepOffsetAPI_MakePipeShell` through several sections bulges between two equal sections.

What: a 300mm straight spine along z, corrected Frenet, circle sections `Add(wire, vertex, False, False)`: r11 at 0
and 200mm, r9 at 260 and 300mm.
Expected (what aicad wants of `Sweep(sections=)`): r11 held to 200mm, then blended to r9: 105118mm³.
Actual: one smooth law through the four sections overshoots: 14.7mm at 100mm, 143649mm³. A two-section piece
(200 to 260mm) blends linearly: 10.0mm at 230mm, the control.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeVertex, BRepBuilderAPI_MakeWire
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

ENTRY = "OCCT-271"
GUARD = "kernel/sweeps.py `sweep` (a piece per pair of sections, sewn)"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _pipe(sections, a, b):
    spine = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Pnt(0, 0, a), gp_Pnt(0, 0, b)).Edge()).Wire()
    op = BRepOffsetAPI_MakePipeShell(spine)
    op.SetMode(False)
    for z, r in sections:
        edge = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), r)).Edge()
        op.Add(BRepBuilderAPI_MakeWire(edge).Wire(), BRepBuilderAPI_MakeVertex(gp_Pnt(0, 0, z)).Vertex(), False,
               False)
    op.Build()
    op.MakeSolid()
    return op.Shape()


def _radius(shape, z) -> float:
    section = BRepAlgoAPI_Section(shape, gp_Pln(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)))
    section.Build()
    box = Bnd_Box()
    BRepBndLib.Add_s(section.Shape(), box)
    return box.CornerMax().X()


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def test_four_sections_bulge_between_the_equal_two():
    shape = _pipe([(0, 11), (200, 11), (260, 9), (300, 9)], 0, 300)
    if abs(_radius(shape, 100) - 11) < 0.05:
        pytest.fail(_fixed("the r11 sections are held at r11 between them"))
    assert _radius(shape, 100) == pytest.approx(14.744, abs=0.01)
    assert _volume(shape) == pytest.approx(143649, abs=5)
    assert math.pi * (121 * 200 + 60 * (121 + 99 + 81) / 3 + 81 * 40) == pytest.approx(105117.69, abs=0.01)


def test_two_sections_blend_linearly():
    shape = _pipe([(200, 11), (260, 9)], 200, 260)
    assert _radius(shape, 230) == pytest.approx(10.0, abs=0.01)
