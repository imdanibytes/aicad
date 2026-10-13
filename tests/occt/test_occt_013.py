"""OCCT-013: thick solid result depends on where its input lives in memory.

What: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` on identical
geometry held in different objects gives different results. OCCT 8 hashes a
`TopoDS_Shape` by its `TShape` address and `BRepOffset_MakeOffset` walks
`NCollection_Map`s in hash order, so the order faces are intersected and
trimmed follows the allocator.
Input: a 10mm box with a 4 x 4 x 2mm pocket cut into its bottom; the
pocket's floor (z = 2) removed, wall 1mm, join, tolerance 1e-3; the call is
made on 80 `BRepBuilderAPI_Copy` copies (kept alive, so each lives at new
addresses). The same objects called twice give the same result.
Expected: one result for every copy.
Actual: two results, about 4 copies in 5 a valid solid of two crossing
shells (OCCT-008), the rest an invalid solid of a different volume.

Pure OCP, no aicad imports.
"""
import OCP
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD = ("src/aicad/kernel/ops.py:shell (no guard; tests/kernel/test_fuzz_ops.py::"
         "test_a_hunted_shell_does_not_depend_on_where_its_input_lives pins its inputs)")
COPIES = 80  # the rarer result comes on about 1 copy in 5: all 80 alike by chance is ~1e-7


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _body():
    box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    pocket = BRepPrimAPI_MakeBox(gp_Pnt(3, 3, 0), 4, 4, 2).Shape()
    (solid,) = _all(BRepAlgoAPI_Cut(box, pocket).Shape(), TopAbs_SOLID)
    return solid


def _floor(shape):
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().Z()) > 0.999 \
                and abs(surface.Plane().Location().Z() - 2) < 1e-9:
            return face
    raise AssertionError("no pocket floor")


def _outcome(body):
    removed = List_TopoDS_Shape()
    removed.Append(_floor(body))
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -1.0, 1e-3)
    op.Build()
    if not op.IsDone():
        return ("not done",)
    result = op.Shape()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(result, props)
    return BRepCheck_Analyzer(result).IsValid(), len(_all(result, TopAbs_SHELL)), round(props.Mass(), 3)


def test_occt_013_thick_solid_depends_on_input_addresses():
    body = _body()
    assert len({_outcome(body) for _ in range(5)}) == 1  # the same objects: one result

    keep, outcomes = [], {}
    for _ in range(COPIES):
        copy = BRepBuilderAPI_Copy(body).Shape()
        keep.append(copy)  # keep each copy alive so the next lives elsewhere in memory
        result = _outcome(copy)
        outcomes[result] = outcomes.get(result, 0) + 1
    assert len(outcomes) > 1, (
        f"OCCT-013 appears fixed in this OCCT version ({OCP.__version__}): {COPIES} copies all gave {outcomes}; "
        f"re-check the guard at {GUARD} and the catalog entry")
