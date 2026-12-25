"""OCCT-783: `BRepFilletAPI_MakeFillet` of a drafted pocket tool's floor edges at 3mm is done but invalid, though
every corner of the floor is wider than 3mm (its least radius 3.27mm); at 2mm it is valid.

What: a flanged grown body's pocket tool (`data/occt_783_tool.brep.gz`, the engine mount's pocket, saved by
`BRepTools.Write_s` before the fix): a planar outline of lines and tangent arcs (its convex corners r3.77) at x = -1,
swept 28.5mm along +x with every side drafted 1deg inward (`kits/grown/kernel/draft.py` `drafted`), `BRepCheck` valid;
every edge of its floor (the planar face at x = 27.5) filleted.
Expected: a valid solid at 3mm (the floor's convex corners are r3.77 less 28.5 tan 1deg, 3.27mm).
Actual: `IsDone` but `BRepCheck_Analyzer` invalid at 3mm; valid at 2mm.
Found: grown bodies, flanged sections (spec §5d), the cast engine mount, 2026-11-29.

Pure OCP, no aicad import (the tool is aicad's, saved by `BRepTools.Write_s`).
"""
import gzip
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from OCP.BRep import BRep_Builder
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepTools import BRepTools
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Shape

ENTRY = "OCCT-783"
GUARD = ("kits/grown/kernel/apply.py `_pocket_region` (a pocket drawn as periodic splines) and `_floor_filleted` (the fillet "
         "retried smaller), and kits/grown/kernel/flange.py `radius` (the pockets' corners widened by the draft)")
DATA = Path(__file__).parent / "data"
FLOOR_X = 27.5


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _tool():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "tool.brep"
        path.write_bytes(gzip.decompress((DATA / "occt_783_tool.brep.gz").read_bytes()))
        shape = TopoDS_Shape()
        assert BRepTools.Read_s(shape, str(path), BRep_Builder())
    return shape


def _floor(shape):
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = TopoDS.Face(explorer.Current())
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        if abs(props.CentreOfMass().X() - FLOOR_X) < 1e-6:
            return face
        explorer.Next()
    raise AssertionError("no floor")


def _filleted(shape, r: float):
    maker = BRepFilletAPI_MakeFillet(shape)
    explorer = TopExp_Explorer(_floor(shape), TopAbs_EDGE)
    while explorer.More():
        maker.Add(r, TopoDS.Edge(explorer.Current()))
        explorer.Next()
    maker.Build()
    return maker


def test_the_tool_is_valid_and_a_2mm_floor_fillet_is_too():
    tool = _tool()
    assert BRepCheck_Analyzer(tool).IsValid()
    two = _filleted(tool, 2.0)
    assert two.IsDone() and BRepCheck_Analyzer(two.Shape()).IsValid()


def test_a_3mm_floor_fillet_is_done_but_invalid():
    three = _filleted(_tool(), 3.0)
    assert three.IsDone()
    assert not BRepCheck_Analyzer(three.Shape()).IsValid(), _fixed("the 3mm fillet is valid")
