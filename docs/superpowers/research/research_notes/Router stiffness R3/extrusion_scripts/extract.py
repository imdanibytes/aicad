"""Extract the planar end face of an extruded solid as loops of line/arc segments (mm, centred), plus a shapely polygon."""
import math, json, sys
from OCP.STEPControl import STEPControl_Reader
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.TopoDS import TopoDS_Shape, TopoDS
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE, TopAbs_WIRE, TopAbs_REVERSED
from OCP.BRepAdaptor import BRepAdaptor_Surface, BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Line, GeomAbs_Circle
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.GCPnts import GCPnts_QuasiUniformDeflection

def load(p):
    if p.lower().endswith(('.step', '.stp')):
        r = STEPControl_Reader(); r.ReadFile(p); r.TransferRoots(); return r.OneShape()
    s = TopoDS_Shape(); BRepTools.Read_s(s, p, BRep_Builder()); return s

def end_face(s, axis):
    best = None
    e = TopExp_Explorer(s, TopAbs_FACE)
    while e.More():
        f = TopoDS.Face(e.Current()); a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Plane:
            n = a.Plane().Axis().Direction().Coord(); o = a.Plane().Location().Coord()
            if abs(abs(n[axis]) - 1) < 1e-9:
                g = GProp_GProps(); BRepGProp.SurfaceProperties_s(f, g)
                if best is None or o[axis] < best[1] - 1e-9 or (abs(o[axis]-best[1])<1e-9 and g.Mass() > best[2]):
                    best = (f, o[axis], g.Mass())
        e.Next()
    return best[0]

def to2d(p, axis):
    c = p.Coord() if hasattr(p, 'Coord') else p
    idx = [i for i in range(3) if i != axis]
    return (c[idx[0]], c[idx[1]])

def loops(f, axis, defl=0.002):
    out = []
    w = TopExp_Explorer(f, TopAbs_WIRE)
    outer = BRepTools.OuterWire_s(f)
    while w.More():
        wire = TopoDS.Wire(w.Current()); segs = []; pts = []
        we = BRepTools_WireExplorer(wire, f)
        while we.More():
            edge = we.Current(); c = BRepAdaptor_Curve(edge)
            u0, u1 = c.FirstParameter(), c.LastParameter()
            rev = edge.Orientation() == TopAbs_REVERSED
            d = GCPnts_QuasiUniformDeflection(c, defl)
            ep = [to2d(c.Value(d.Parameter(i)), axis) for i in range(1, d.NbPoints() + 1)]
            if rev: ep = ep[::-1]
            pts += ep[:-1]
            p0, p1 = ep[0], ep[-1]
            if c.GetType() == GeomAbs_Line:
                segs.append({"line": [list(p0), list(p1)]})
            elif c.GetType() == GeomAbs_Circle:
                ci = c.Circle(); cc = to2d(ci.Location(), axis); r = ci.Radius()
                pm = to2d(c.Value((u0 + u1) / 2), axis)
                ang = lambda q: math.degrees(math.atan2(q[1] - cc[1], q[0] - cc[0]))
                a0, am, a1 = ang(p0), ang(pm), ang(p1)
                # direction: ccw if going a0->am->a1 increases
                def ccw(a, b): return (b - a) % 360
                cw_dir = ccw(a0, am) > ccw(a0, a1)  # mid not between going ccw => clockwise
                segs.append({"arc": {"c": list(cc), "r": r, "a0": a0, "a1": a1, "dir": "cw" if cw_dir else "ccw"}})
            else:
                segs.append({"poly": [list(q) for q in ep]})
            we.Next()
        out.append({"outer": wire.IsSame(outer), "segs": segs, "pts": pts})
        w.Next()
    return out

if __name__ == "__main__":
    p, axis = sys.argv[1], int(sys.argv[2])
    f = end_face(load(p), axis)
    L = loops(f, axis)
    json.dump(L, open(sys.argv[3], "w"))
    print(len(L), [len(l["segs"]) for l in L])
