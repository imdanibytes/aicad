"""OCCT-057: `BRepOffsetAPI_MakeOffset` past a pinch returns valid loops that are not the face's core.

What: an inward offset (`GeomAbs_Intersection`, `Perform(-t)`) of a disc r20 with holes, where a hole's grown loop
reaches the outline's shrunk one (a pinch: the hole within 2t of the outline).
Expected: the core, the disc r20 − t less each hole grown by t (the truth, by booleans on analytic loops).
Actual, each loop's face valid under `BRepCheck_Analyzer` (unlike OCCT-053's, which cross themselves):
- (a) an obround slot hole, 12 long, r5.1, centred at (-0.5, -5.2), t 3.5: ONE loop of 438.75mm² where the core is
  418.69 (+4.8%, too stiff);
- (b) round holes r5 at (0, -13.5) and r2 at (13.5, 2.5), t 2: three loops (1017.88, 50.27 and 153.94mm²), the big
  hole's grown loop crossing the outline's (131.77 of its 153.94mm² inside it); their net, 813.67, is exactly the
  mitred offset formula's, where the core is 835.84 (-2.7%, too soft).

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-057 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/structure/kernel/sections_solved.py:_core (a "
         "holed face is read loop by loop first; the whole offset is refused at a pinch, with loops that touch, or "
         "off the exact offset area) and the catalog entry")


def _area(shape) -> float:
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, g)
    return abs(g.Mass())


def _circle(r, cx=0.0, cy=0.0, hole=False):
    axis = gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(axis, r)).Edge()).Wire()


def _slot(cx, cy, length, r, hole=False):
    a, b = cx - length / 2, cx + length / 2
    p = [gp_Pnt(a, cy - r, 0), gp_Pnt(b, cy - r, 0), gp_Pnt(b + r, cy, 0), gp_Pnt(b, cy + r, 0), gp_Pnt(a, cy + r, 0),
         gp_Pnt(a - r, cy, 0)]
    w = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(p[0], p[1]).Edge(),
                                BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p[1], p[2], p[3]).Value()).Edge(),
                                BRepBuilderAPI_MakeEdge(p[3], p[4]).Edge(),
                                BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p[4], p[5], p[0]).Value()).Edge()).Wire()
    return TopoDS.Wire(w.Reversed()) if hole else w


def _face(outer, holes):
    made = BRepBuilderAPI_MakeFace(gp_Pln(), outer)
    for h in holes:
        made.Add(h)
    return made.Face()


def _loops(face, t) -> list:
    op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
    op.Perform(-t)
    assert op.IsDone(), FIXED
    walk, out = TopExp_Explorer(op.Shape(), TopAbs_WIRE), []
    while walk.More():
        out.append(BRepBuilderAPI_MakeFace(TopoDS.Wire(walk.Current()), True).Face())
        walk.Next()
    return out


def _truth(eroded, grown) -> float:
    s = BRepBuilderAPI_MakeFace(gp_Pln(), eroded, True).Face()
    for g in grown:
        s = BRepAlgoAPI_Cut(s, BRepBuilderAPI_MakeFace(gp_Pln(), g, True).Face()).Shape()
    return _area(s)


def test_occt_057_one_valid_loop_too_big_past_a_slots_pinch():
    face = _face(_circle(20), [_slot(-0.5, -5.2, 12, 5.1, hole=True)])
    assert BRepCheck_Analyzer(face).IsValid()  # a valid input: the wrong loop is OCCT's
    loops = _loops(face, 3.5)
    truth = _truth(_circle(16.5), [_slot(-0.5, -5.2, 12, 8.6)])
    assert abs(truth - 418.69) < 0.05
    assert len(loops) == 1 and abs(_area(loops[0]) - 438.75) < 0.05, FIXED + f": {[_area(f) for f in loops]}"
    assert BRepCheck_Analyzer(loops[0]).IsValid(), FIXED + " (the wrong loop's face is now invalid)"


def test_occt_057_valid_loops_crossing_each_other_past_a_holes_pinch():
    face = _face(_circle(20), [_circle(5, 0, -13.5, hole=True), _circle(2, 13.5, 2.5, hole=True)])
    assert BRepCheck_Analyzer(face).IsValid()  # a valid input: the crossing loops are OCCT's
    loops = _loops(face, 2.0)
    truth = _truth(_circle(18), [_circle(7, 0, -13.5), _circle(4, 13.5, 2.5)])
    assert abs(truth - 835.84) < 0.05
    areas = [_area(f) for f in loops]
    assert len(loops) == 3 and all(BRepCheck_Analyzer(f).IsValid() for f in loops), FIXED + f": {areas}"
    outline, big = max(loops, key=_area), min(loops, key=lambda f: abs(_area(f) - 153.94))
    assert abs(_area(big) - 153.94) < 0.05, FIXED + f": {areas}"
    inside = _area(BRepAlgoAPI_Common(big, outline).Shape())
    assert abs(inside - 131.77) < 0.05, FIXED + f" (the grown hole now lies {inside:.2f} of 153.94 inside)"
    assert abs(sorted(areas)[2] - sorted(areas)[1] - sorted(areas)[0] - 813.67) < 0.05, FIXED + f": {areas}"
