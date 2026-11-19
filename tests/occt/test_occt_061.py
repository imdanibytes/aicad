"""OCCT-061: `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)` past a dumbbell's neck, on its plane turned over,
is done with ONE self-crossing loop.

What: a dumbbell outline (two 15 x 16 lobes joined by a 2mm neck 20 long: `DUMBBELL` below, counter-clockwise about
+z), laid on the plane through the origin with normal -z (`BRepBuilderAPI_MakeFace(gp_Pln(origin, -z), wire, True)`,
as aicad's `_loop_offset` laid an outline again "turned over" before R2 fix C3): a valid FORWARD face of 520mm².
Offset inward (`Perform(-t)`) past the neck (t over 1).
Expected: the two lobes each shrunk to (15 − 2t) x (16 − 2t): 302.08mm² in all at t 1.6, 264 at t 2; or not done,
as on the plane with normal +z (OCCT-036: the dumbbell never mitres there).
Actual: done, ONE wire, whose face fails `BRepCheck_Analyzer` (it crosses itself), of 274.24mm² at t 1.6 and 216.0
at t 2 (-9.2%, -18.2%). The same wire on +z is not done; `GeomAbs_Arc` on the turned plane gives the two lobes, each
valid (151.26mm², their reflex corners rounded). Found by the R2 fix C2 re-review (`.superpowers/sdd/probes/c2rr/
turned_db.py`): `_loop_offset` took that loop, checking only that its area fell, so a dumbbell with a hole read its
core 19.8% soft at t 2 (fix-C2-rereview I1).

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-061 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/structure/kernel/sections_solved.py:_loop_offset "
         "(a loop is offset only short of its necks, `_necked`, never laid turned over, and its one loop taken only "
         "valid and at the exact offset area) and the catalog entry")

DUMBBELL = [(-25, -8), (-10, -8), (-10, -1), (10, -1), (10, -8), (25, -8), (25, 8), (10, 8), (10, 1), (-10, 1),
            (-10, 8), (-25, 8)]


def _area(shape) -> float:
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, g)
    return abs(g.Mass())


def _face(normal_z: float):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in DUMBBELL:
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 0, normal_z)), p.Wire(), True).Face()


def _loops(face, t, join=GeomAbs_Intersection):
    op = BRepOffsetAPI_MakeOffset(face, join)
    op.Perform(-t)
    if not op.IsDone():
        return None
    walk, out = TopExp_Explorer(op.Shape(), TopAbs_WIRE), []
    while walk.More():
        out.append(BRepBuilderAPI_MakeFace(TopoDS.Wire(walk.Current()), True).Face())
        walk.Next()
    return out


def test_occt_061_a_dumbbell_turned_over_offsets_past_its_neck_into_one_self_crossing_loop():
    turned = _face(-1.0)
    assert BRepCheck_Analyzer(turned).IsValid() and abs(_area(turned) - 520.0) < 1e-6  # a valid input
    assert _loops(_face(1.0), 1.6) is None  # control: on +z not done (OCCT-036)
    lobes = _loops(turned, 1.6, GeomAbs_Arc)  # control: the round-cornered offset is the two lobes
    assert len(lobes) == 2 and all(BRepCheck_Analyzer(f).IsValid() and abs(_area(f) - 151.263) < 1e-3
                                   for f in lobes), [_area(f) for f in lobes]
    for t, wrong, lobes in ((1.6, 274.24, 302.08), (2.0, 216.0, 264.0)):
        loops = _loops(turned, t)
        assert loops is not None, FIXED + f" (t {t}: now not done)"
        assert len(loops) == 1, FIXED + f" (t {t}: {[_area(f) for f in loops]})"
        assert not BRepCheck_Analyzer(loops[0]).IsValid(), FIXED + f" (t {t}: its loop is now valid)"
        assert abs(_area(loops[0]) - wrong) < 0.01, FIXED + f" (t {t}: {_area(loops[0]):.3f}, the lobes {lobes})"
