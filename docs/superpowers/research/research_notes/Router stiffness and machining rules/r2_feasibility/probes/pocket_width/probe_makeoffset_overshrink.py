"""What does BRepOffsetAPI_MakeOffset report when an inward offset exceeds the face's inscribed radius?
A 30 x 16 rectangle (inscribed radius 8), offset by -t for t around 8, both joins: IsDone, the result's wire count
and the area of the faces built from them. Pure OCP.
Run: cd <worktree> && uv run python "<probes>/pocket_width/probe_makeoffset_overshrink.py"
"""
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.gp import gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp


def rect(w, h):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(gp_Pln(), p.Wire()).Face()


def wires(s):
    e = TopExp_Explorer(s, TopAbs_WIRE)
    out = []
    while e.More():
        out.append(TopoDS.Wire(e.Current()))
        e.Next()
    return out


def area(w):
    f = BRepBuilderAPI_MakeFace(w, True)
    if not f.IsDone():
        return None
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(f.Face(), g)
    return abs(g.Mass())


face = rect(30, 16)
for join, name in ((GeomAbs_Arc, "Arc"), (GeomAbs_Intersection, "Intersection")):
    for t in (1, 7.9, 7.999, 8.0, 8.001, 8.1, 9, 12, 20):
        try:
            op = BRepOffsetAPI_MakeOffset(face, join)
            op.Perform(-t)
            done = op.IsDone()
            ws = wires(op.Shape()) if done else []
            print(f"{name:12s} t={t:<6} done={done} wires={len(ws)} areas={[round(a, 4) if a else a for a in map(area, ws)]}")
        except Exception as ex:
            print(f"{name:12s} t={t:<6} raised {type(ex).__name__}: {ex}")
