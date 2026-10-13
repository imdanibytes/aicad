"""Pure-OCP repro: where BRepOffsetAPI_MakeOffset(face, join).Perform(-t) (an inward 2D offset of a planar face) is
not done, beyond OCCT-048's concentric hole.

Cases (all in the XY plane, mm):
  A  a disc r10: t below, at and past the radius (does the offset collapse to an empty result, as a rectangle's
     does, or report not done?);
  B  a 40 x 30 rectangle with an r5 round hole at (8, 3) (off centre): small t, both joins;
  C  the same hole at (0, 0) (centred: OCCT-048's shape class, mixed loop types);
  D  a 40 x 30 rectangle with a 16 x 10 rectangular hole at (8, 3) (off centre);
  E  a 30 x 16 rectangle (the control: past its inscribed radius 8 the result is done and empty);
  F  a disc r20 with a 4 x 4 square hole at (3, 2): GeomAbs_Intersection reports done with ONE wire (an arc of the
     outline and five lines cutting across to the hole, area 391.79 at t = 0.5) where the region is the r19.5 disc
     (1194.59) less the grown 5 x 5 hole: a silently wrong result;
  G  any polygonal hole with GeomAbs_Intersection (centred or not, a rectangle, a triangle, a rotated square, two
     holes; a rectangle or a triangle outline): not done at any t (OCCT-048 is not about concentricity there);
  H  a disc r20 with an r10 hole 5 off centre (gaps 5 and 15): past the pinch (t > 2.5) the true region is a
     crescent until t = 7.5, but GeomAbs_Arc reports done with NO wires (silently empty) and GeomAbs_Intersection
     done with one loop whose area grows with t (376, 879, 959 at t = 2.6, 4, 7: wrong).
  R  orientation: OCCT-048's annulus, its square ring (Intersection), D, G2 and F, each also as face.Reversed() with
     the same -t: every one is done and correct reversed (the refusals and F's wrong loop go); the disc past its
     radius (A) stays not done.
Prints IsDone, the wire count, and the area of the loops built from the result.

Run: cd <worktree> && uv run python "<probes>/pocket_width/repro_makeoffset_refusals.py"
"""
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt


def circle(r, cx=0.0, cy=0.0, hole=False):
    c = gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1)), r)
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(c).Edge()).Wire()


def rect(w, h, cx=0.0, cy=0.0, hole=False):
    pts = [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    p = BRepBuilderAPI_MakePolygon()
    for x, y in (pts[::-1] if hole else pts):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return p.Wire()


def poly(pts, hole=False):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in (pts[::-1] if hole else pts):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return p.Wire()


def face(outer, *holes):
    m = BRepBuilderAPI_MakeFace(gp_Pln(), outer)
    for h in holes:
        m.Add(h)
    f = m.Face()
    assert BRepCheck_Analyzer(f).IsValid()
    return f


def result(f, join, t):
    op = BRepOffsetAPI_MakeOffset(f, join)
    try:
        op.Perform(-t)
    except Exception as ex:  # noqa: BLE001
        return f"raised {type(ex).__name__}"
    if not op.IsDone():
        return "NOT DONE"
    e = TopExp_Explorer(op.Shape(), TopAbs_WIRE)
    areas = []
    while e.More():
        mf = BRepBuilderAPI_MakeFace(TopoDS.Wire(e.Current()), True)
        if mf.IsDone():
            g = GProp_GProps()
            BRepGProp.SurfaceProperties_s(mf.Face(), g)
            areas.append(round(abs(g.Mass()), 3))
        e.Next()
    return f"done, {len(areas)} wires, loop areas {areas}"


CASES = {
    "A disc r10": (face(circle(10)), (0.001, 1, 5, 9.9, 9.999, 10.001, 10.5, 12)),
    "B rect 40x30, r5 hole at (8,3)": (face(rect(40, 30), circle(5, 8, 3, hole=True)), (0.001, 0.5, 1, 2, 5)),
    "C rect 40x30, r5 hole at (0,0)": (face(rect(40, 30), circle(5, hole=True)), (0.001, 0.5, 1, 2, 5)),
    "D rect 40x30, 16x10 hole at (8,3)": (face(rect(40, 30), rect(16, 10, 8, 3, hole=True)), (0.001, 0.5, 1, 2)),
    "E rect 30x16": (face(rect(30, 16)), (0.001, 7.999, 8.001, 12)),
    "F disc r20, 4x4 hole at (3,2)": (face(circle(20), rect(4, 4, 3, 2, hole=True)), (0.1, 0.5, 1.0)),
    "G1 rect 40x30, 4x4 hole at (12,8)": (face(rect(40, 30), rect(4, 4, 12, 8, hole=True)), (0.5,)),
    "G2 rect 40x30, triangle hole": (face(rect(40, 30), poly([(0, 0), (6, 0), (0, 5)], hole=True)), (0.5,)),
    "G3 triangle outline, 2x2 hole": (face(poly([(-20, -15), (20, -15), (0, 15)]), rect(2, 2, 0, -5, hole=True)),
                                      (0.5,)),
    "H disc r20, r10 hole at (5,0)": (face(circle(20), circle(10, 5, 0, hole=True)), (1.0, 2.4, 2.6, 4.0, 7.0, 7.6)),
}

REVERSED = {
    "R1 OCCT-048 annulus r10/r8": (face(circle(10), circle(8, hole=True)), 0.5),
    "R2 OCCT-048 square ring 20/18": (face(rect(20, 20), rect(18, 18, hole=True)), 0.5),
    "R3 = D rect 40x30, 16x10 hole at (8,3)": (face(rect(40, 30), rect(16, 10, 8, 3, hole=True)), 0.5),
    "R4 = G2 rect 40x30, triangle hole": (face(rect(40, 30), poly([(0, 0), (6, 0), (0, 5)], hole=True)), 0.5),
    "R5 = F disc r20, 4x4 hole at (3,2)": (face(circle(20), rect(4, 4, 3, 2, hole=True)), 0.5),
    "R6 = A disc r10 past its radius": (face(circle(10)), 10.5),
}

if __name__ == "__main__":
    from OCP.TopoDS import TopoDS as _T
    for name, (f, ts) in CASES.items():
        for jn, join in (("Arc", GeomAbs_Arc), ("Intersection", GeomAbs_Intersection)):
            for t in ts:
                print(f"{name:36s} {jn:12s} t={t:<7} {result(f, join, t)}")
    for name, (f, t) in REVERSED.items():
        fr = _T.Face(f.Reversed())
        for jn, join in (("Arc", GeomAbs_Arc), ("Intersection", GeomAbs_Intersection)):
            print(f"{name:40s} {jn:12s} t={t:<5} as built: {result(f, join, t):45s} reversed: {result(fr, join, t)}")
