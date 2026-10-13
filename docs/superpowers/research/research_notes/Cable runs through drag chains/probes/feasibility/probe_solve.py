"""W1 probe 2: a Cable-like `solved_by_owner` child read at the solve stage (evaluate's _belt_steps), one in the root
reading ports two levels down and a chain's brackets, one declared inside X (moved with X afterwards); and a pipe sweep
of a circle along a filleted polyline plus a chain section, timed."""
import math
import sys
import time

sys.path.insert(0, "/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-feasibility")

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Pnt, gp_Ax2, gp_Dir, gp_Circ
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

import aicad.kernel.belts as kb
from aicad import *
from aicad.core.part import port_origin
from aicad.kernel.evaluate import Built, evaluate, port_frame
from aicad.kernel.tagged import TaggedShape
from aicad.refs.tags import TagTable
from aicad.kernel.units import rel

import probe_frames as pf  # the machine (re-runs that probe's prints: fine)

SEEN = []


class FakeCable(Part):
    process = "none"
    solved_by_owner = True

    def __init__(self, ends, via=(), od=7.0, R=35.0):
        super().__init__()
        object.__setattr__(self, "_ends", ends)
        object.__setattr__(self, "_via", via)
        object.__setattr__(self, "_od", od)
        object.__setattr__(self, "_R", R)

    def build(self):
        pass


def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def mul(a, s): return tuple(x * s for x in a)
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(a): return math.sqrt(dot(a, a))
def unit(a): n = norm(a); return mul(a, 1 / n)


def filleted(points, R):
    """Edges (('line', p0, p1) | ('arc', p0, mid, p1)) of a polyline with each interior corner filleted at R."""
    out, start = [], points[0]
    for i in range(1, len(points) - 1):
        a, b = unit(sub(points[i], points[i - 1])), unit(sub(points[i + 1], points[i]))
        cosang = max(-1.0, min(1.0, dot(a, b)))
        th = math.acos(cosang)
        if th < 1e-9:
            continue
        t = R * math.tan(th / 2)
        p0, p1 = sub(points[i], mul(a, t)), add(points[i], mul(b, t))
        bis = unit(sub(b, a))
        c = add(points[i], mul(bis, R / math.cos(th / 2)))
        mid = add(c, mul(unit(sub(points[i], c)), R))
        out.append(("line", start, p0))
        out.append(("arc", p0, mid, p1))
        start = p1
    out.append(("line", start, points[-1]))
    return out


def chain_section(chain_built, q, r, h):
    """The chain's neutral line in world: moving end -> upper run -> half ring -> lower run -> fixed end."""
    chain = chain_built.part
    b = chain.bend(q * mm).value
    loc = [(q, 0, h / 2 + 2 * r), (b, 0, h / 2 + 2 * r), (b + r, 0, h / 2 + r), (b, 0, h / 2), (0, 0, h / 2)]
    w = [chain_built.to_world(p) for p in loc]
    return [("line", w[0], w[1]), ("arc", w[1], w[2], w[3]), ("line", w[3], w[4])]


def pipe(edges, od):
    wire = BRepBuilderAPI_MakeWire()
    for e in edges:
        if e[0] == "line":
            if norm(sub(e[2], e[1])) < 1e-6:
                continue
            wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*e[1]), gp_Pnt(*e[2])).Edge())
        else:
            wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*e[1]), gp_Pnt(*e[2]), gp_Pnt(*e[3])).Value()).Edge())
    first = edges[0]
    p0, p1 = first[1], first[2]
    d = unit(sub(p1, p0))
    circ = gp_Circ(gp_Ax2(gp_Pnt(*p0), gp_Dir(*d)), od / 2)
    prof = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circ).Edge()).Wire()
    ps = BRepOffsetAPI_MakePipeShell(wire.Wire())
    ps.Add(prof)
    ps.Build()
    ok = ps.IsDone() and ps.MakeSolid()
    return ps.Shape() if ok else None


def length_of(edges):
    L = 0.0
    for e in edges:
        if e[0] == "line":
            L += norm(sub(e[2], e[1]))
        else:
            # arc through three points: radius and angle
            a, m, b = e[1], e[2], e[3]
            chord = norm(sub(b, a))
            # circumradius
            ab, am, mb = norm(sub(b, a)), norm(sub(m, a)), norm(sub(b, m))
            s = (ab + am + mb) / 2
            area = math.sqrt(max(s * (s - ab) * (s - am) * (s - mb), 0))
            Rr = ab * am * mb / (4 * area)
            ang = 2 * math.asin(min(1.0, am / (2 * Rr))) + 2 * math.asin(min(1.0, mb / (2 * Rr)))
            L += Rr * ang
    return L


def cable_step(built, cable):
    pts = []
    for p in cable._ends[:1]:
        pts.append(tuple(port_frame(built, p).origin))
    chain_edges = None
    for v in cable._via:
        if isinstance(v, Part):  # a DragChain: enter at its moving end, leave at its fixed end
            cb = built.children.get(v.name) or next(c for c in _walk(built) if c.part is v)
            mv, fx = tuple(port_frame(built, v.moving).origin), tuple(port_frame(built, v.fixed).origin)
            pts.append(mv)
            chain_edges = (len(pts), chain_section(cb, v.position.value, v.spec.r.value, v.spec.outer_h.value), fx)
        else:
            pts.append(tuple(port_frame(built, v).origin))
    pts_after = [tuple(port_frame(built, cable._ends[1]).origin)]
    if chain_edges is None:
        edges = filleted(pts + pts_after, cable._R)
    else:
        k, sec, fx = chain_edges
        edges = filleted(pts, cable._R) + sec + filleted([fx] + pts_after, cable._R)
    SEEN.append((cable.path, built.part.path, pts, pts_after, length_of(edges)))
    shape = pipe(edges, cable._od)
    built.children[cable.name] = Built(cable, TaggedShape(shape, TagTable({})) if shape is not None else None)
    return edges


def _walk(b):
    for c in b.children.values():
        yield c
        yield from _walk(c)


_orig = kb.band_step


def band_step(built, belt):
    if isinstance(belt, FakeCable):
        return cable_step(built, belt)
    return _orig(built, belt)


kb.band_step = band_step


class Outer2(pf.Outer):
    def build(self):
        super().build()
        # a cable declared inside X: Z's lead (two levels down from here: z.plate) to X's plate junction
        self.z_lead = FakeCable(ends=(self.z.plate.lead, self.plate.lead), od=5.0, R=25.0)


class Root2(pf.Root):
    def build(self):
        self.base = pf.Block(l=600 * mm, w=600 * mm, h=10 * mm)
        self.x = Outer2(pos=self.x_pos, z_pos=self.z_pos).at(10 * mm, 50 * mm, 100 * mm, axis="-y")
        self.board = pf.Block(l=80 * mm, w=60 * mm, h=5 * mm).at(-200 * mm, -200 * mm, 10 * mm)
        # root's cable: X's plate junction -> X's chain (moving -> fixed) -> the board's terminal
        self.x_cable = FakeCable(ends=(self.x.plate.lead, self.board.lead), via=[self.x.chain], od=7.0, R=35.0)


print("\n\n######## probe_solve ########")
for X in (0, 150):
    SEEN.clear()
    root = Root2(x_pos=X * mm)
    t0 = time.perf_counter()
    built = evaluate(root)
    print(f"\nx_pos={X}: evaluate {time.perf_counter() - t0:.3f}s")
    for path, where, pts, after, L in SEEN:
        print(f"  solved {path} in {where}'s frame: first {pf.fmt(pts[0])} last {pf.fmt(after[-1])} length {L:.2f}mm")
    # the cable declared in X: where is its body now, in the root's frame, vs the root-level port frames?
    zl = built.children["x"].children["z_lead"]
    from aicad.kernel.faces import bounds
    xmin, ymin, zmin, xmax, ymax, zmax = bounds(zl.body.shape)
    a = port_frame(built, root.x.z.plate.lead).origin
    b = port_frame(built, root.x.plate.lead).origin
    print(f"  x.z_lead body box ({xmin:.1f},{ymin:.1f},{zmin:.1f})-({xmax:.1f},{ymax:.1f},{zmax:.1f}); its ends in root "
          f"frame {pf.fmt(a)} {pf.fmt(b)} (box should hold both, ±od/2)")
    xc = built.children["x_cable"].body
    print(f"  x_cable body valid: {xc is not None and BRepCheck_Analyzer(xc.shape).IsValid()}")
    if xc is not None:
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(xc.shape, props)
        L = SEEN[-1][4]
        print(f"  x_cable volume {props.Mass():.0f}mm3 vs pi r^2 L {math.pi * 3.5 ** 2 * L:.0f}mm3 (L {L:.1f}mm)")

# timing: the root cable's sweep alone, repeated
edges = None
root = Root2()
built = evaluate(root)
cab = root.x_cable
n = 30
t0 = time.perf_counter()
for _ in range(n):
    shape = None
    kb.band_step(built, cab)
dt = (time.perf_counter() - t0) / n
print(f"\ncable_step (frames + fillets + chain section + pipe sweep, ~7 edges): {dt * 1000:.2f}ms per solve")
