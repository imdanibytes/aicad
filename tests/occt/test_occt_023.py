"""OCCT-023: `DraftAngle` also tilts faces joined by a smooth edge, reported as `Generated`.

A 30 x 20 x 10 box (`BRepPrimAPI_MakeBox`) with its vertical +X|+Y edge
filleted r3 (`BRepFilletAPI_MakeFillet`). `BRepOffsetAPI_DraftAngle` is
given only the +X face: neutral plane z = 0, pull +Z, 2deg.
Expected (as the API is asked): only +X tilts, or the builder refuses
because a tangent neighbour would have to follow.
Actual: it succeeds and also tilts the fillet (now a cone) and, through it,
the +Y face (normal (0, cos 2deg, sin 2deg)); `ConnectedFaces(+X)` lists 3
faces, and the faces it was not given are reported `Generated` from
themselves with an empty `Modified`, so a history walk reading `Modified`
for faces it did not draft does not see them change.

Pure OCP; aicad refuses such a draft (`faceops._refuse_spread` asks
`Generated` of every face it was not given) and creases split edges C0.
"""
import math

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-023 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/faceops.py:_refuse_spread and the catalog entry")


def explore(shape, kind, cast):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(cast(ex.Current()))
        ex.Next()
    return out


def faces(shape):
    return explore(shape, TopAbs_FACE, TopoDS.Face)


def edges(shape):
    return explore(shape, TopAbs_EDGE, TopoDS.Edge)


def plane_normal(face):
    d = BRepAdaptor_Surface(face).Plane().Axis().Direction()
    return d.X(), d.Y(), d.Z()


def side(shape, axis):
    """The planar face of `shape` at the far end of `axis` (0: x = 30, 1: y = 20)."""
    far = (30.0, 20.0)[axis]
    for f in faces(shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType().name == "GeomAbs_Plane" and abs(plane_normal(f)[axis]) > 0.9 \
                and s.Plane().Location().Coord(axis + 1) == pytest.approx(far):
            return f
    raise LookupError(axis)


def test_drafting_one_face_tilts_its_smooth_neighbours_and_reports_them_generated():
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    shared = [e for e in edges(side(box, 0)) if any(e.IsSame(x) for x in edges(side(box, 1)))]
    fillet = BRepFilletAPI_MakeFillet(box)
    fillet.Add(3.0, shared[0])
    fillet.Build()
    body = fillet.Shape()
    px, py = side(body, 0), side(body, 1)
    rounded = [f for f in faces(body) if BRepAdaptor_Surface(f).GetType().name != "GeomAbs_Plane"][0]

    op = BRepOffsetAPI_DraftAngle(body)
    op.Add(px, gp_Dir(0, 0, 1), math.radians(2), gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
    op.Build()
    assert op.AddDone() and op.IsDone()

    spread = len(op.ConnectedFaces(px)) == 3 \
        and all(len(op.Generated(f)) == 1 and len(op.Modified(f)) == 0 for f in (py, rounded))
    assert spread, FIXED
    # the face it was not given is tilted: +Y's image leans 2deg toward +Z
    tilted_py = TopoDS.Face(op.Generated(py).First())
    s, c = math.sin(math.radians(2)), math.cos(math.radians(2))
    assert plane_normal(tilted_py) == pytest.approx((0, c, s), abs=1e-9), FIXED
    assert BRepAdaptor_Surface(TopoDS.Face(op.Generated(rounded).First())).GetType().name == "GeomAbs_Cone", FIXED
