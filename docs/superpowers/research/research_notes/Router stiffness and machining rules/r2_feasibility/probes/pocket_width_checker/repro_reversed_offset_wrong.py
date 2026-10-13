"""Pure-OCP repro (checker): BRepOffsetAPI_MakeOffset of a REVERSED planar face with a round hole offsets the hole's
loop the wrong way, silently. A 20 x 20 square (or an r10 disc) with a concentric r8 round hole, the hole's circle on
an axis of -z (so MakeFace.Add takes it as a hole as given), Perform(-0.5):
  as built: the square gives loops 19 x 19 (361.0) and r8.5 (226.98): right (the hole grows by t);
  face.Reversed(): loops 19 x 19 and r7.5 (176.715): the hole SHRINKS by t. Done, two loops, no warning.
  the r10 disc (OCCT-048's own annulus): not done as built; reversed: r9.5 and r7.5 (true: r9.5 and r8.5).
So retrying Reversed() where OCCT-048 refuses (pocket_width.md §3's R cases, and its suggested sections.py guard)
can turn a refusal into wrong geometry. aicad's own F08 floor (hole circle on +z, FORWARD) reverses right
(probe_floor_orientation.py): the outcome depends on how the hole's circle is parametrised.
Run: cd <worktree> && uv run python "<probes>/pocket_width_checker/repro_reversed_offset_wrong.py"
"""
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Circle, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt


def circle_wire(r, axis_z):
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, axis_z)), r))
                                   .Edge()).Wire()


def square_wire(a):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-a, -a), (a, -a), (a, a), (-a, a)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return p.Wire()


def loops(f, join, t=0.5):
    op = BRepOffsetAPI_MakeOffset(f, join)
    op.Perform(-t)
    if not op.IsDone():
        return "NOT DONE"
    out = []
    e = TopExp_Explorer(op.Shape(), TopAbs_WIRE)
    while e.More():
        w = TopoDS.Wire(e.Current())
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(BRepBuilderAPI_MakeFace(w, True).Face(), g)
        r = None
        ee = TopExp_Explorer(w, TopAbs_EDGE)
        while ee.More():
            c = BRepAdaptor_Curve(TopoDS.Edge(ee.Current()))
            if c.GetType() == GeomAbs_Circle and c.Circle().Radius() > 1:
                r = round(c.Circle().Radius(), 3)
            ee.Next()
        out.append((round(abs(g.Mass()), 3), f"circle r{r}" if r else "polygon"))
        e.Next()
    return out


for name, outer in (("square 20", square_wire(10)), ("disc r10", circle_wire(10, 1))):
    m = BRepBuilderAPI_MakeFace(gp_Pln(), outer)
    m.Add(circle_wire(8, -1))
    f = m.Face()
    for jn, j in (("Arc", GeomAbs_Arc), ("Intersection", GeomAbs_Intersection)):
        print(f"{name} with r8 hole, {jn:12s} as built: {loops(f, j)}   reversed: {loops(TopoDS.Face(f.Reversed()), j)}"
              f"   (truth: the hole loop r8.5)")
