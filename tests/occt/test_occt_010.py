"""OCCT-010: thick solid does nothing and reports success.

What: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` reports
`IsDone()` with `BRepOffset_NoError` but returns something that is not the
requested hollow:
(a) Input: a 20mm box, no face removed, wall 1mm. Expected: a refusal (a
    thick solid needs a removed face), or a closed cavity. Actual: a plain
    inward offset, an 18mm solid cube of one shell, no cavity.
(b) Input: a 20mm box with one top edge chamfered 1mm (45 degrees, legs
    1mm), the chamfer face removed, wall 1mm (the opening is narrower than
    twice the wall). Expected: a hollow, or a failure saying the opening is
    too narrow. Actual: the input comes back unchanged (same volume, same
    faces, no face Generated). With a 0.4mm wall the same opening hollows.

Pure OCP, no aicad imports.
"""
import OCP
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffset import BRepOffset_Error
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD_A = "src/aicad/kernel/ops.py:shell (the no-openings refusal)"
GUARD_B = "src/aicad/kernel/ops.py:shell (generated_any / volume 'did not hollow') and explain.py:_narrow_opening"


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _thick(body, faces, thickness):
    removed = List_TopoDS_Shape()
    for face in faces:
        removed.Append(face)
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -thickness, 1e-3)
    op.Build()
    return op


def _chamfered_box(leg):
    """A 20mm box with its top front edge (y = 0, z = 20) chamfered `leg`, and the chamfer face."""
    box = BRepPrimAPI_MakeBox(20, 20, 20).Shape()
    chamfer = BRepFilletAPI_MakeChamfer(box)
    for e in _all(box, TopAbs_EDGE):
        curve = BRepAdaptor_Curve(TopoDS.Edge(e))
        mid = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
        if abs(mid.Y()) < 1e-9 and abs(mid.Z() - 20) < 1e-9:
            chamfer.Add(leg, TopoDS.Edge(e))
    chamfer.Build()
    body = chamfer.Shape()
    sloped = [TopoDS.Face(f) for f in _all(body, TopAbs_FACE)
              if BRepAdaptor_Surface(TopoDS.Face(f)).GetType() == GeomAbs_Plane
              and abs(abs(BRepAdaptor_Surface(TopoDS.Face(f)).Plane().Axis().Direction().Y()) - 0.5 ** 0.5) < 1e-6]
    assert len(sloped) == 1
    return body, sloped[0]


def test_occt_010a_no_face_removed_returns_a_plain_offset():
    box = BRepPrimAPI_MakeBox(20, 20, 20).Shape()
    op = _thick(box, [], 1.0)
    fixed = (f"OCCT-010 appears fixed in this OCCT version ({OCP.__version__}): a thick solid with no face removed "
             f"no longer returns a plain inward offset; re-check the guard at {GUARD_A} and the catalog entry")
    assert op.IsDone(), fixed
    result = op.Shape()
    assert BRepCheck_Analyzer(result).IsValid()
    assert len(_all(result, TopAbs_SHELL)) == 1, fixed
    assert abs(_volume(result) - 18 ** 3) < 1e-6, fixed


def test_occt_010b_narrow_opening_returns_the_input_unchanged():
    body, opening = _chamfered_box(1.0)
    thin = _thick(body, [opening], 0.4)  # an opening wider than twice the wall hollows
    assert thin.IsDone() and _volume(thin.Shape()) < 0.2 * _volume(body)

    op = _thick(body, [opening], 1.0)
    fixed = (f"OCCT-010 appears fixed in this OCCT version ({OCP.__version__}): a chamfer face 1mm wide opened with "
             f"1mm walls no longer comes back unchanged and 'done'; re-check the guard at {GUARD_B} and the catalog "
             f"entry")
    assert op.IsDone(), fixed
    assert op.MakeOffset().Error() == BRepOffset_Error.BRepOffset_NoError, fixed
    result = op.Shape()
    assert BRepCheck_Analyzer(result).IsValid()
    assert abs(_volume(result) - _volume(body)) < 1e-6, fixed
    assert not any(op.Generated(f).Size() for f in _all(body, TopAbs_FACE)), fixed
    assert len(_all(result, TopAbs_FACE)) == len(_all(body, TopAbs_FACE)), fixed
