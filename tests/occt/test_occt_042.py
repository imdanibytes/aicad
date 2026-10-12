"""OCCT-042: a glued boolean reads 0 where the shapes cross.

What: `BRepAlgoAPI_Common` of a 100 x 100 x 10 box (the plate) and a 20 x 20 x 30 box through it (corner at
(40, 40, -10)), with `SetGlue(BOPAlgo_GlueShift)`.
Expected: the 20 x 20 x 10 overlap, 4000 mm^3, as the unglued Common gives.
Actual: the glued Common reports done and returns an empty result (volume 0).
Glue's documented precondition is that the arguments only touch by coincident faces; these cross, so this
is a note (a silent wrong result when the precondition is broken), not a claimed defect.

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BOPAlgo import BOPAlgo_GlueEnum
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Pnt
from OCP.GProp import GProp_GProps

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-042 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/ops.py:_require_sound (its defect boolean is never glued) and the catalog entry")


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def test_a_glued_common_of_crossing_boxes_is_empty():
    plate = BRepPrimAPI_MakeBox(100, 100, 10).Shape()
    tool = BRepPrimAPI_MakeBox(gp_Pnt(40, 40, -10), 20, 20, 30).Shape()

    # control: unglued, the overlap is there
    assert abs(_volume(BRepAlgoAPI_Common(plate, tool).Shape()) - 4000) < 1e-6

    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(plate)
    tools.Append(tool)
    glued = BRepAlgoAPI_Common()
    glued.SetArguments(arguments)
    glued.SetTools(tools)
    glued.SetGlue(BOPAlgo_GlueEnum.BOPAlgo_GlueShift)
    glued.Build()
    assert glued.IsDone()
    volume = _volume(glued.Shape())
    assert volume == 0, FIXED + f" (glued Common now reads {volume:.3f} mm^3)"
