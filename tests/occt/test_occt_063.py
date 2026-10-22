"""OCCT-063: `BRepAlgoAPI_Common` of a solid turned by a rotation with ~1e-215 entries and a plane loses the section's
hole.

What: a 20 x 10 x 10 box with a Ø2 hole through it along z, placed by `BRepBuilderAPI_Transform` with
`gp_Trsf.SetRotation(gp_Quaternion(0, 1, ε, ε))` (normalised: a half turn about y), cut by the plane z = -5 with
`BRepAlgoAPI_Common`, as aicad's `slice_regions` slices a member.
Expected: one face of two wires, 200 - π = 196.8584mm², for any ε.
Actual: with ε 1e-300 to 1e-200 (2.0244e-215 drawn by R2 fix H1's fuzz run) one wire and 200mm²: the hole is gone.
ε 0, 1e-100 and 1e-20 are right. The moved solid is valid and whole either way, so the loss is the boolean's.

Pure OCP, no aicad import; no crash, so it runs in pytest's process. The test passes while OCCT still loses the hole.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Ax2, gp_Dir, gp_Pln, gp_Pnt, gp_Quaternion, gp_Trsf

ENTRY = "OCCT-063"
GUARD = "none (unreached): tests/structure/test_fuzz_r2_members.py rounds its quaternion components"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _section(eps: float) -> tuple[int, float]:
    """`(wires, area mm²)` of the turned holed box's section at z = -5."""
    body = BRepAlgoAPI_Cut(BRepPrimAPI_MakeBox(gp_Pnt(-10, -5, 0), 20, 10, 10).Shape(),
                           BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(-4, 0, -1), gp_Dir(0, 0, 1)), 1.0, 12).Shape()).Shape()
    q = gp_Quaternion(0.0, 1.0, eps, eps)
    q.Normalize()
    trsf = gp_Trsf()
    trsf.SetRotation(q)
    moved = BRepBuilderAPI_Transform(body, trsf, True).Shape()
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, -5), gp_Dir(0, 0, 1)), -1e4, 1e4, -1e4, 1e4).Face()
    cut = BRepAlgoAPI_Common(moved, plane).Shape()
    wires, explorer = 0, TopExp_Explorer(cut, TopAbs_WIRE)
    while explorer.More():
        wires += 1
        explorer.Next()
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(cut, props)
    return wires, props.Mass()


def test_a_section_of_a_solid_turned_with_denormal_entries_loses_its_hole():
    for eps in (0.0, 1e-100):  # controls
        wires, area = _section(eps)
        assert wires == 2 and area == pytest.approx(196.8584, abs=1e-3), (eps, wires, area)
    for eps in (2.0244243953881359e-215, 1e-300):
        wires, area = _section(eps)
        fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check {GUARD} and the catalog "
                 f"entry (ε {eps}: {wires} wires, {area:.4f}mm²)")
        assert wires == 1 and area == pytest.approx(200.0, abs=1e-3), fixed
