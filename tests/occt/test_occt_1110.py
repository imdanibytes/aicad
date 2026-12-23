"""OCCT-1110: two bends of one radius through each other: their `Common` comes back empty, or whole, and reports success.

What: two bends of a 2.9mm rod about a 13.05mm radius, 100 and 70 degrees long, from nearly the same disc, the shorter
turned 5 degrees from the other; the shorter shifted by 0.5 to 18.5 micrometres.
Expected: they share about 79mm3 at every shift, and a cut takes that off the longer.
Actual: at most shifts the `Common` is the whole of the shorter (105mm3) or nothing, and the cut removes as much, or
adds; both are done and without an error.
Which shifts go wrong turns on rounding, so the test asks that some do.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeTorus
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps

ENTRY = "OCCT-1110"
GUARD = "kernel/nondestructive.py `_run` and kernel/equal_rounds.py"
BEND, ROD = 13.05, 1.45  # mm: the bend's radius and the rod's
SHARED = 79.0  # mm3


def occt_version() -> str:
    for name in ("cadquery-ocp-novtk", "cadquery-ocp"):
        try:
            return version(name)
        except PackageNotFoundError:
            continue
    return "unknown"


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _bend(angle: float, turn: float = 0.0, shift: float = 0.0):
    t = math.radians(turn)
    centre = gp_Pnt(BEND * (1 - math.cos(t)), shift - BEND * math.sin(t), 0)
    axes = gp_Ax2(centre, gp_Dir(0, 0, 1), gp_Dir(math.cos(t), math.sin(t), 0))
    return BRepPrimAPI_MakeTorus(axes, BEND, ROD, math.radians(angle)).Shape()


def test_some_overlaps_of_two_bends_are_lost_and_report_success():
    long = _bend(100)
    wrong = {"common": [], "cut": []}
    for k in range(1, 39, 3):
        short = _bend(70, 5, k * 5e-4)
        for name, made in (("common", BRepAlgoAPI_Common(long, short)), ("cut", BRepAlgoAPI_Cut(long, short))):
            assert made.IsDone()
            volume = _volume(made.Shape())
            shared = volume if name == "common" else _volume(long) - volume
            if abs(shared - SHARED) > 5:
                wrong[name].append(round(shared, 1))
    assert wrong["common"] and wrong["cut"], (
        f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): every overlap is about {SHARED:g}mm3; "
        f"re-check the catalog entry and {GUARD}")
