"""OCCT-082: `BRepAlgoAPI_Common` in its default (destructive) mode adds pcurves to its arguments' edges: a
boolean read only for its result changes the shapes it read.

What: an M5 cap screw (a 2.5mm shank fused to a 4.25mm head) whose head sits on a washer (a 5mm disc, 1mm thick,
with a 2.65mm bore), both moved 90mm along x, and their `Common` (the overlap a `no_interference` check measures:
none, as they only touch).
Expected: the arguments read the same after the boolean as before (it builds a new shape).
Actual: the screw's BRep gains a pcurve (13 2D curves before, 14 after: its head's bottom edge on the washer's top
face, at the washer's location), so its bytes change; with `SetNonDestructive(True)` they do not, and the overlap
is the same (0). Every argument of a destructive boolean gains such pcurves, one per other face it touches; a shape
shared by many placed copies (M6c Task 3b's shared `TShape`s) gathers those of all of them.

Pure OCP, no aicad import.
"""
import io
from importlib.metadata import PackageNotFoundError, version

from OCP.BinTools import BinTools
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.BRepTools import BRepTools
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.TopLoc import TopLoc_Location

ENTRY = "OCCT-082"
GUARD = ("tests/test_m6c_build_instancing.py `test_nothing_changes_a_shared_shape_in_place` (a shared shape's own "
         "geometry is unchanged; only these pcurves are added)")


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _cylinder(r: float, h: float, z: float = 0.0):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), r, h).Shape()


def _bytes(shape) -> bytes:
    out = io.BytesIO()
    BinTools.Write_s(shape, out)
    return out.getvalue()


def _curve2ds(shape, path) -> int:
    BRepTools.Write_s(shape, str(path))
    return int(path.read_text().split("Curve2ds ")[1].split()[0])


def _common(screw, washer, non_destructive: bool) -> float:
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(90, 0, 0))
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(screw.Moved(TopLoc_Location(shift)))
    tools.Append(washer.Moved(TopLoc_Location(shift)))
    op = BRepAlgoAPI_Common()
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.SetNonDestructive(non_destructive)
    op.Build()
    assert op.IsDone()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), props)
    return props.Mass()


def _pair():
    washer = BRepAlgoAPI_Cut(_cylinder(5, 1), _cylinder(2.65, 1)).Shape()
    screw = BRepAlgoAPI_Fuse(_cylinder(2.5, 16, -15), _cylinder(4.25, 5, 1)).Shape()  # the head's bottom at z = 1
    return screw, washer


def test_a_common_adds_a_pcurve_to_its_argument(tmp_path):
    screw, washer = _pair()
    before, curves = _bytes(screw), _curve2ds(screw, tmp_path / "before.brep")
    overlap = _common(screw, washer, non_destructive=False)
    after = _curve2ds(screw, tmp_path / "after.brep")
    assert abs(overlap) < 1e-9
    assert _bytes(screw) != before and after == curves + 1, (
        f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): a boolean leaves its arguments as they "
        f"were; re-check the catalog entry and {GUARD}")


def test_a_non_destructive_common_leaves_its_argument_as_it_was():
    screw, washer = _pair()
    before = _bytes(screw)
    assert abs(_common(screw, washer, non_destructive=True)) < 1e-9
    assert _bytes(screw) == before
