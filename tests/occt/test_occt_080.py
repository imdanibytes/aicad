"""OCCT-080: `BRepMesh_IncrementalMesh` triangulates a located shape differently from its unlocated `TShape`.

What: a 40 x 30 x 20 box with a through hole (r 6.3) and a spherical pocket (r 9.1), copied
(`BRepBuilderAPI_Copy`) once as modelled and once moved by a `TopLoc_Location` (a translation, and a turn plus a
translation), each copy meshed with the same absolute deflection (0.02, angle 0.35); each face's triangulation read
in the face's own frame (`BRep_Tool.Triangulation_s`, the nodes as stored, not transformed).
Expected: the mesh of a rigidly moved shape is the unlocated mesh moved: the stored nodes and triangles equal, since
the deflection is absolute and a rigid motion keeps every distance.
Actual: the mesher works on the located geometry and stores its nodes back in the face's frame, so the stored nodes
differ in their last bits and, on the curved faces, the triangles join the nodes differently (other diagonals). A
pure translation is enough. Here the node counts agree; on other faces they do not (the slide example's wheel teeth:
the catalog entry), so the test does not require them to.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import (
    BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakeCylinder,
    BRepPrimAPI_MakeSphere,
)
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-080"
GUARD = ("src/aicad/kernel/render.py `_scene` meshes every body in its own frame (unlocated) and places the mesh "
         "with `_placed`, shared or not, so a shared mesh draws the same picture")


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _body():
    box = BRepPrimAPI_MakeBox(40.0, 30.0, 20.0).Shape()
    hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(20, 15, -1), gp_Dir(0, 0, 1)), 6.3, 30.0).Shape()
    pocket = BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, 20), 9.1).Shape()
    return BRepAlgoAPI_Cut(BRepAlgoAPI_Cut(box, hole).Shape(), pocket).Shape()


def _meshed(shape) -> list[tuple[np.ndarray, np.ndarray]]:
    """`(nodes, triangles)` of each face, as stored (the face's own frame)."""
    copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
    BRepMesh_IncrementalMesh(copy, 0.02, False, 0.35, False)
    out = []
    explorer = TopExp_Explorer(copy, TopAbs_FACE)
    while explorer.More():
        tri = BRep_Tool.Triangulation_s(TopoDS.Face(explorer.Current()), TopLoc_Location())
        out.append((np.array([tri.Node(i).Coord() for i in range(1, tri.NbNodes() + 1)]),
                    np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)])))
        explorer.Next()
    return out


def _placements():
    for k in range(1, 6):
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(123.4567 * k, -77.7 * k, 3.3))
        yield shift
        turn = gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0.3, 0.5, 1)), 0.37 * k)
        yield shift.Multiplied(turn)


def test_a_located_shape_meshes_differently_from_its_unlocated_tshape():
    body = _body()
    plain = _meshed(body)
    unlike_triangles = unlike_nodes = 0
    for trsf in _placements():
        moved = _meshed(body.Moved(TopLoc_Location(trsf)))
        assert len(moved) == len(plain)
        for (n0, t0), (n1, t1) in zip(plain, moved):
            if n0.shape != n1.shape or t0.shape != t1.shape:  # other node or triangle counts: a different mesh
                unlike_triangles += 1
                continue
            unlike_triangles += not np.array_equal(t0, t1)
            unlike_nodes += not np.array_equal(n0, n1)
            assert np.abs(n0 - n1).max() < 1e-9  # the same nodes in the same places, but for the last bits
    assert unlike_triangles or unlike_nodes, (
        f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): a located shape meshes as its TShape does; "
        f"re-check the guard at {GUARD} and the catalog entry")
    assert unlike_triangles, f"{ENTRY}: the triangles now agree, only the nodes' bits differ ({occt_version()})"
