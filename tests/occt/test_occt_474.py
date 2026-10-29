"""OCCT-474: `BRepFilletAPI_MakeFillet` of a widening boss's root, across the seam between a shell's inner plane and
the inside of a G2 round, is done but invalid.

What: a stadium (100 x 50, 30 high) whose top rim is rounded 11mm G2 (aicad's `Fillet(..., continuity="G2")`, a
B-spline blend curvature-continuous to the top and the side) and shelled 2mm from its open bottom
(`data/occt_474_g2_shell.brep.gz`; the inner round an offset surface of the blend). A cone (r 4.5 at the open face,
widening 1.5deg, 28.6 high: its top in the 2mm wall) at x = 37 stands under the seam between the inner top and the
inner round; fused, and its three root edges (one on the plane, two on the round) filleted r1.
Expected: a valid root fillet, as with the rim rounded G1 (`data/occt_474_g1_shell.brep.gz`: a torus and a cylinder).
Actual: done and not valid (and through aicad, with the boss grown `until` the wall, every size down to 0.01mm fails:
the drill housing moved a boss off the seam). A straight boss (a cylinder), or a cone narrowing up, fillets valid on
the same G2 shell; one wholly under the inner plane (x = 20) does too.

Pure OCP, no aicad import (the shells are aicad's, saved by `BRepTools.Write_s`).
"""
import gzip
import math
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

ENTRY = "OCCT-474"
GUARD = "the drill housing's bosses kept off the seam (`examples/drill/parts/drill.py` BOSSES)"
DATA = Path(__file__).parent / "data"
H = 28.6


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _shell(name: str):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "shell.brep"
        path.write_bytes(gzip.decompress((DATA / name).read_bytes()))
        shape = TopoDS_Shape()
        assert BRepTools.Read_s(shape, str(path), BRep_Builder())
    return shape


def _root_fillet(name: str, x: float, widening: int) -> tuple[int, bool, bool]:
    """(root edges, done, valid) for the cone at `x` fused in and its root filleted r1."""
    top = 4.5 + widening * H * math.tan(math.radians(1.5))
    cone = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(x, 0, 0), gp_Dir(0, 0, 1)), 4.5, top, H).Shape()
    body = BRepAlgoAPI_Fuse(_shell(name), cone).Shape()
    assert BRepCheck_Analyzer(body).IsValid()
    roots = []
    faces = TopExp_Explorer(body, TopAbs_FACE)
    while faces.More():
        face = TopoDS.Face(faces.Current())
        faces.Next()
        if BRepAdaptor_Surface(face).GetType() != GeomAbs_Cone:
            continue
        edges = TopExp_Explorer(face, TopAbs_EDGE)
        while edges.More():
            edge = TopoDS.Edge(edges.Current())
            edges.Next()
            if BRep_Tool.Degenerated_s(edge) or BRep_Tool.IsClosed_s(edge, face):
                continue
            if BRep_Tool.Pnt_s(TopExp.FirstVertex_s(edge)).Z() > 0.5 and not any(edge.IsSame(e) for e in roots):
                roots.append(edge)
    fillet = BRepFilletAPI_MakeFillet(body)
    for edge in roots:
        fillet.Add(1.0, edge)
    fillet.Build()
    return len(roots), fillet.IsDone(), fillet.IsDone() and BRepCheck_Analyzer(fillet.Shape()).IsValid()


def test_a_widening_boss_across_the_g2_seam_fillets_invalid():
    n, done, valid = _root_fillet("occt_474_g2_shell.brep.gz", 37.0, +1)
    assert n == 3 and done
    if valid:
        pytest.fail(_fixed("the root fillet across the seam is valid"))


@pytest.mark.parametrize("name, x, widening", [("occt_474_g1_shell.brep.gz", 37.0, +1),
                                               ("occt_474_g2_shell.brep.gz", 37.0, -1),
                                               ("occt_474_g2_shell.brep.gz", 20.0, +1)])
def test_the_g1_seam_a_narrowing_boss_and_one_off_the_seam_fillet_valid(name, x, widening):
    _, done, valid = _root_fillet(name, x, widening)
    assert done and valid
