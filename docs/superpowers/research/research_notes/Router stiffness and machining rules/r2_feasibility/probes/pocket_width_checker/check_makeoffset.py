"""Checker (pure OCP): re-derive the pocket_width MakeOffset claims independently, reading the result's LOOPS (centre,
radius / extent) rather than only their areas, so a done-but-wrong result shows.

Run: cd <worktree> && uv run python "<probes>/pocket_width_checker/check_makeoffset.py"
"""
import math

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection, GeomAbs_Circle
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE, TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt


def circle(r, cx=0.0, cy=0.0, axis=1):
    c = gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, axis)), r)
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(c).Edge()).Wire()


def rect(w, h, cx=0.0, cy=0.0, cw=False):
    pts = [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    if cw:
        pts = pts[::-1]
    p = BRepBuilderAPI_MakePolygon()
    for x, y in pts:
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


def loops(shape):
    out = []
    e = TopExp_Explorer(shape, TopAbs_WIRE)
    while e.More():
        w = TopoDS.Wire(e.Current())
        mf = BRepBuilderAPI_MakeFace(w, True)
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(mf.Face(), g)
        b = Bnd_Box()
        BRepBndLib.AddOptimal_s(w, b, False, False)
        lo, hi = b.CornerMin(), b.CornerMax()
        # single-circle loops: report the radius
        ee = TopExp_Explorer(w, TopAbs_EDGE)
        radii = []
        while ee.More():
            c = BRepAdaptor_Curve(TopoDS.Edge(ee.Current()))
            if c.GetType() == GeomAbs_Circle:
                radii.append(round(c.Circle().Radius(), 4))
            ee.Next()
        out.append(dict(area=round(abs(g.Mass()), 3), x=(round(lo.X(), 3), round(hi.X(), 3)),
                        y=(round(lo.Y(), 3), round(hi.Y(), 3)), radii=sorted(set(radii))))
        e.Next()
    return out


def run(f, join, t):
    op = BRepOffsetAPI_MakeOffset(f, join)
    try:
        op.Perform(-t)
    except Exception as ex:  # noqa: BLE001
        return f"raised {type(ex).__name__}"
    if not op.IsDone():
        return "NOT DONE"
    return f"done {loops(op.Shape())}"


J = (("Arc", GeomAbs_Arc), ("Int", GeomAbs_Intersection))

print("== OCCT-048 annulus r10/r8 (hole circle axis -z), t=0.5; truth: loops r9.5 and r8.5")
f = face(circle(10), circle(8, axis=-1))
fr = TopoDS.Face(f.Reversed())
for jn, j in J:
    print(" as built", jn, run(f, j, 0.5))
    print(" reversed", jn, run(fr, j, 0.5))
for t in (0.2, 0.5, 0.8):
    print(f" reversed Arc t={t}", run(fr, GeomAbs_Arc, t), f"  truth r{10 - t} / r{8 + t}")

print("== F08-like annulus r20/r10, t=0.5; truth: r19.5 and r10.5")
f = face(circle(20), circle(10, axis=-1))
fr = TopoDS.Face(f.Reversed())
for jn, j in J:
    print(" as built", jn, run(f, j, 0.5))
    print(" reversed", jn, run(fr, j, 0.5))

print("== annulus r10/r6 (wider), t=0.5; truth r9.5 / r6.5")
f = face(circle(10), circle(6, axis=-1))
fr = TopoDS.Face(f.Reversed())
for jn, j in J:
    print(" as built", jn, run(f, j, 0.5))
    print(" reversed", jn, run(fr, j, 0.5))

print("== case F disc r20, 4x4 hole at (3,2), t=0.5; truth: r19.5 disc (1194.59) less 5x5 hole x 0.5..5.5, y -0.5..4.5")
f = face(circle(20), rect(4, 4, 3, 2, cw=True))
fr = TopoDS.Face(f.Reversed())
for jn, j in J:
    print(" as built", jn, run(f, j, 0.5))
    print(" reversed", jn, run(fr, j, 0.5))

print("== case G: polygonal holes, Intersection, t=0.5")
for name, ff in (("centred 10x10 in 40x30", face(rect(40, 30), rect(10, 10, cw=True))),
                 ("off-centre 4x4 at (12,8)", face(rect(40, 30), rect(4, 4, 12, 8, cw=True))),
                 ("4x4 in a disc r20 at (0,0)", face(circle(20), rect(4, 4, cw=True)))):
    print(" ", name, "Int:", run(ff, GeomAbs_Intersection, 0.5), "| Arc:", run(ff, GeomAbs_Arc, 0.5))

print("== case A: disc r10 vs rect 30x16 past collapse")
print(" disc t=10.001 Arc", run(face(circle(10)), GeomAbs_Arc, 10.001))
print(" rect t=8.001 Arc", run(face(rect(30, 16)), GeomAbs_Arc, 8.001))
# disc made of 2 arcs
from OCP.GC import GC_MakeArcOfCircle
c = gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 10)
a1 = BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(c, 0.0, math.pi, True).Value()).Edge()
a2 = BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(c, math.pi, 2 * math.pi, True).Value()).Edge()
w2 = BRepBuilderAPI_MakeWire(a1, a2).Wire()
print(" 2-arc disc t=10.001 Arc", run(face(w2), GeomAbs_Arc, 10.001))

print("== case H: disc r20, r10 hole at (5,0); pinch at t=2.5; truth for 2.5<t<7.5 is a crescent")
f = face(circle(20), circle(10, 5, 0, axis=-1))
for t in (2.4, 2.6, 4.0, 7.0):
    print(f" t={t} Arc", run(f, GeomAbs_Arc, t), "| Int", run(f, GeomAbs_Intersection, t))
# the crescent's true area at t: disc r(20-t) minus disc r(10+t) at (5,0)
def lens_minus(R, r, d):
    # area of disc R minus its overlap with disc r at distance d
    if d >= R + r:
        return math.pi * R * R
    if d <= abs(R - r):
        return max(0.0, math.pi * R * R - math.pi * min(R, r) ** 2)
    a = r * r * math.acos((d * d + r * r - R * R) / (2 * d * r)) + R * R * math.acos((d * d + R * R - r * r) / (2 * d * R)) \
        - 0.5 * math.sqrt((-d + r + R) * (d + r - R) * (d - r + R) * (d + r + R))
    return math.pi * R * R - a
for t in (2.6, 4.0, 7.0):
    print(f"  true crescent area t={t}: {lens_minus(20 - t, 10 + t, 5):.3f}")
