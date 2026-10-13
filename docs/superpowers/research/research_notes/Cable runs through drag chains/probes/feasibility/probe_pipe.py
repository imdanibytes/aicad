"""Which OCCT pipe sweep gives a full-volume circular cable along lines + arcs (+ a chain's half ring)?"""
import math
import sys
import time

sys.path.insert(0, "/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-feasibility")
import probe_solve as ps  # noqa: E402  (runs that probe first)
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell, BRepOffsetAPI_MakePipe
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GC import GC_MakeArcOfCircle
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Pnt, gp_Ax2, gp_Dir, gp_Circ
from OCP.GeomFill import GeomFill_Trihedron
from aicad.kernel.evaluate import evaluate

print("\n\n######## probe_pipe ########")
root = ps.Root2()
built = evaluate(root)
edges = ps.cable_step(built, root.x_cable)
for e in edges:
    print("  ", e[0], " -> ".join(ps.pf.fmt(p) for p in e[1:]))
L = ps.length_of(edges)
r = 3.5


def wire_of(edges):
    w = BRepBuilderAPI_MakeWire()
    for e in edges:
        if e[0] == "line":
            if ps.norm(ps.sub(e[2], e[1])) < 1e-6:
                continue
            w.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*e[1]), gp_Pnt(*e[2])).Edge())
        else:
            w.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*e[1]), gp_Pnt(*e[2]), gp_Pnt(*e[3])).Value()).Edge())
    return w.Wire()


def profile(edges):
    p0, p1 = edges[0][1], edges[0][2]
    d = ps.unit(ps.sub(p1, p0))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(*p0), gp_Dir(*d)), r)).Edge()).Wire()


def vol(shape):
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return g.Mass()


def report(name, fn, n=20):
    try:
        t0 = time.perf_counter()
        for _ in range(n):
            s = fn()
        dt = (time.perf_counter() - t0) / n * 1000
        v = vol(s) if s is not None else float("nan")
        ok = s is not None and BRepCheck_Analyzer(s).IsValid()
        print(f"  {name:42s} {dt:6.2f}ms  volume {v:8.0f} / {math.pi * r * r * L:8.0f} ({v / (math.pi * r * r * L):.3f})  valid {ok}")
    except Exception as e:
        print(f"  {name:42s} FAILED {type(e).__name__}: {e}")


def shell(mode=None, transition=None):
    def f():
        p = BRepOffsetAPI_MakePipeShell(wire_of(edges))
        if mode == "frenet":
            p.SetMode(True)
        elif mode == "corrected":
            p.SetMode(False)
        elif mode == "discrete":
            p.SetDiscreteMode()
        if transition is not None:
            from OCP.BRepBuilderAPI import BRepBuilderAPI_TransitionMode
            p.SetTransitionMode(getattr(BRepBuilderAPI_TransitionMode, transition))
        p.Add(profile(edges))
        p.Build()
        return p.Shape() if p.IsDone() and p.MakeSolid() else None
    return f


def simple():
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    face = BRepBuilderAPI_MakeFace(profile(edges)).Face()
    m = BRepOffsetAPI_MakePipe(wire_of(edges), face)
    m.Build()
    return m.Shape()


def simple_corrected():
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    face = BRepBuilderAPI_MakeFace(profile(edges)).Face()
    m = BRepOffsetAPI_MakePipe(wire_of(edges), face, GeomFill_Trihedron.GeomFill_IsCorrectedFrenet)
    m.Build()
    return m.Shape()


report("MakePipeShell default", shell())
report("MakePipeShell Frenet", shell("frenet"))
report("MakePipeShell CorrectedFrenet", shell("corrected"))
report("MakePipeShell Discrete", shell("discrete"))
report("MakePipeShell default, RightCorner", shell(None, "BRepBuilderAPI_RightCorner"))
report("MakePipe (face) default", simple)
report("MakePipe (face) CorrectedFrenet", simple_corrected)


def per_edge():
    """one MakePipe per edge, as a compound (no fuse): what render/interference would see"""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRep import BRep_Builder
    b = BRep_Builder(); c = TopoDS_Compound(); b.MakeCompound(c)
    for e in edges:
        if e[0] == "line" and ps.norm(ps.sub(e[2], e[1])) < 1e-6:
            continue
        sub = [e]
        p0 = e[1]
        if e[0] == "line":
            d = ps.unit(ps.sub(e[2], e[1]))
        else:
            d = ps.unit(ps.sub(e[2], e[1]))  # approx; replaced below by the arc's tangent
            from OCP.GC import GC_MakeArcOfCircle as A
            crv = A(gp_Pnt(*e[1]), gp_Pnt(*e[2]), gp_Pnt(*e[3])).Value()
            from OCP.gp import gp_Vec
            pt, v = gp_Pnt(), gp_Vec()
            crv.D1(crv.FirstParameter(), pt, v)
            d = ps.unit((v.X(), v.Y(), v.Z()))
        face = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(*p0), gp_Dir(*d)), r)).Edge()).Wire()).Face()
        m = BRepOffsetAPI_MakePipe(wire_of(sub), face)
        m.Build()
        b.Add(c, m.Shape())
    return c


report("MakePipe per edge, compound", per_edge)


print("\n-- G1 path: stubs of R along each chain bracket's n, every corner filleted --")
from aicad.kernel.evaluate import port_frame as _pf
R = 35.0
ch = root.x.chain
cb = built.children["x"].children["chain"]
J = tuple(_pf(built, root.x.plate.lead).origin)
Bd = tuple(_pf(built, root.board.lead).origin)
mvf, fxf = _pf(built, ch.moving), _pf(built, ch.fixed)
M, nM = tuple(mvf.origin), tuple(mvf.n)
F, nF = tuple(fxf.origin), tuple(fxf.n)
sec = ps.chain_section(cb, ch.position.value, ch.spec.r.value, ch.spec.outer_h.value)
a = ps.filleted([J, ps.add(M, ps.mul(nM, R)), M], R)
b = ps.filleted([F, ps.add(F, ps.mul(nF, R)), Bd], R)
edges = a + sec + b
L = ps.length_of(edges)
for e in edges:
    print("  ", e[0], " -> ".join(ps.pf.fmt(p) for p in e[1:]))
report("G1: MakePipeShell default", shell())
report("G1: MakePipeShell CorrectedFrenet", shell("corrected"))
report("G1: MakePipeShell default, RightCorner", shell(None, "BRepBuilderAPI_RightCorner"))
report("G1: MakePipeShell default, RoundCorner", shell(None, "BRepBuilderAPI_RoundCorner"))
report("G1: MakePipe (face) default", simple)
report("G1: MakePipe per edge, compound", per_edge)


print("\n-- G1 path with stubs of 2R (no fillet overshoot) --")
a = ps.filleted([J, ps.add(M, ps.mul(nM, 2 * R)), M], R)
b = ps.filleted([F, ps.add(F, ps.mul(nF, 2 * R)), Bd], R)
edges = a + sec + b
bad = [e for e in edges if e[0] == "line" and ps.dot(ps.sub(e[2], e[1]), ps.sub(e[2], e[1])) > 0 and False]
L = ps.length_of(edges)
for e in edges:
    print("  ", e[0], " -> ".join(ps.pf.fmt(p) for p in e[1:]))
report("G1': MakePipeShell default", shell(), n=50)
report("G1': MakePipe (face) default", simple, n=50)
report("G1': MakePipe per edge, compound", per_edge, n=50)

from aicad.kernel.faces import faces_of
s = shell()()
print(f"\nG1' pipe: {len(edges)} spine edges -> {len(faces_of(s))} faces (one lateral face per edge + 2 caps?)")
