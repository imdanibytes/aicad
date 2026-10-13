"""OCCT-012: thick solid refusals carry no cause.

What: when `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` fails on
an ordinary valid solid, `BRepOffset_MakeOffset::Error()` says only
`BRepOffset_UnknownError`, nothing about which face or what went wrong.
Input: a 20 x 20 x 10mm box fused (`BRepAlgoAPI_Fuse`) with a 10mm-tall
cylinder standing on the box's corner edge at (20, 20); the x = 0 face is
removed, join, tolerance 1e-3:
- radius 3, wall 0.5mm, the fuse result as it is (its coplanar top and
  bottom pieces left split). After `ShapeUpgrade_UnifySameDomain` the same
  call builds.
- radius 1, wall 1mm, after `ShapeUpgrade_UnifySameDomain`: the wall is as
  thick as the post is round, so the offset collapses it (a 0.5mm wall builds).
Expected: a result, or an error naming the cause (the face or edge).
Actual: not done, `Error() == BRepOffset_UnknownError`.

Each case runs in a fresh Python process: the thick solid's result depends
on the process's memory state (OCCT-013), so after other OCCT work in the same
process the thin-wall case can build. A fresh process gives the result above.

Pure OCP, no aicad imports.
"""
import json
import subprocess
import sys

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffset import BRepOffset_Error
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD = "src/aicad/kernel/ops.py:_builder_status and explain.py:explain_shell (the causes it adds)"


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _body(radius, unify):
    box = BRepPrimAPI_MakeBox(20, 20, 10).Shape()
    post = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(20, 20, 0), gp_Dir(0, 0, 1)), radius, 10).Shape()
    (solid,) = _all(BRepAlgoAPI_Fuse(box, post).Shape(), TopAbs_SOLID)
    if unify:
        merge = ShapeUpgrade_UnifySameDomain(solid, True, True, False)
        merge.Build()
        (solid,) = _all(merge.Shape(), TopAbs_SOLID)
    assert BRepCheck_Analyzer(solid).IsValid()
    return solid


def _left_face(shape):
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Plane and abs(surface.Plane().Axis().Direction().X()) > 0.999 \
                and abs(surface.Plane().Location().X()) < 1e-9:
            return face
    raise AssertionError("no left face")


def _thick(body, thickness):
    removed = List_TopoDS_Shape()
    removed.Append(_left_face(body))
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -thickness, 1e-3)
    op.Build()
    return op


CASES = {
    "split-fuse-faces": (3.0, False, 0.5, dict(unify=True)),  # the same opening and wall build once the split faces are merged
    "post-as-thin-as-the-wall": (1.0, True, 1.0, dict(thickness=0.5)),  # a thinner wall builds
}


def _run(case):
    """The case in this process: (the nearby input builds, the case's IsDone, its Error name)."""
    radius, unify, thickness, builds_with = CASES[case]
    nearby = dict(radius=radius, unify=unify, thickness=thickness) | builds_with
    near = _thick(_body(nearby["radius"], nearby["unify"]), nearby["thickness"]).IsDone()
    op = _thick(_body(radius, unify), thickness)
    return near, op.IsDone(), op.MakeOffset().Error().name


@pytest.mark.parametrize("case", list(CASES))
def test_occt_012_thick_solid_failure_says_unknown_error(case):
    # a fresh process: OCCT-013 makes the result depend on what ran before in this one
    out = subprocess.run([sys.executable, __file__, case], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    near, done, error = json.loads(out.stdout.strip().splitlines()[-1])
    assert near, f"{case}: the nearby input no longer builds"
    assert not done and error == BRepOffset_Error.BRepOffset_UnknownError.name, (
        f"OCCT-012 appears fixed in this OCCT version ({OCP.__version__}): the thick solid now gives "
        f"IsDone()={done}, Error()={error}; re-check the guard at {GUARD} and the catalog entry")


if __name__ == "__main__":
    print(json.dumps(_run(sys.argv[1])))
