"""W1 feasibility probe: read every cable waypoint's world frame at depth, at the built pose and at moved poses.

Machine: Root holds X (Outer) turned/placed; X holds Z (Inner) turned 90deg on its plate, and a DragChain on its bed.
Waypoints:
  z_lead     root.x.z.plate.lead      (a leaf part's frame port, 2 assembly levels down; Z's plate moves with X and Z)
  z_motor    root.x.z.bed.lead        (on Z's bed: moves with X only)
  z_mark     root.x.z.mark            (an ASSEMBLY's own Datum.frame port on Inner: should move with X only)
  lead_fwd   root.x.lead_fwd          (forwarded twice: Inner forwards plate.lead, Outer forwards z.lead_fwd)
  join       root.x.plate.join        (X's plate)
  join_fwd   root.x.join_fwd          (forwarded once)
  ch_fixed   root.x.chain.fixed       (chain's fixed bracket)
  ch_moving  root.x.chain.moving      (chain's moving bracket: goes with X's plate)
  terminal   root.board.terminal      (root's own child)
Ground truth: Root rebuilt with x_pos, z_pos params (the -o way); compared with the sweep machinery's moves on the
pose built at 0, 0.
"""
import math
import sys
import time
import types

from aicad import *
from aicad.core.part import export_gap, export_target, port_origin
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.measure import _step_moves
from aicad.kernel.units import rel, resolve
from aicad.kits import mech
from aicad.kits.mech.checks import _grid_step, _moves_at
from aicad.checks import combine
from aicad.parts import DragChain
from OCP.gp import gp_Pnt, gp_Dir


class Block(Part):
    process = "none"
    l: Length = 50 * mm
    w: Length = 50 * mm
    h: Length = 10 * mm

    def build(self):
        self.body = Box(self.l, self.w, self.h)
        self.lead_frame = Datum.frame(at=(0 * mm, self.w / 2, self.h / 2), normal="+y")
        self.port("lead", self.lead_frame)


class Inner(Assembly):
    pos: Length = 0 * mm

    def build(self):
        self.bed = Block(l=200 * mm, w=60 * mm, h=10 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.plate = Block(l=60 * mm, w=60 * mm, h=10 * mm).at(self.pos, 0 * mm, 10 * mm)
        self.slide = mech.Slide(self.plate, along="+x", range=(-40 * mm, 40 * mm), at=self.pos)
        self.mark_frame = Datum.frame(at=(0 * mm, -40 * mm, 5 * mm), normal="-y")
        self.port("mark", self.mark_frame)
        self.port("travel", self.slide)
        self.port("plate", self.plate)
        self.port("bed", self.bed)
        self.port("lead_fwd", self.plate.lead)


class Outer(Assembly):
    pos: Length = 0 * mm
    z_pos: Length = 0 * mm

    def build(self):
        self.bed = Block(l=500 * mm, w=80 * mm, h=20 * mm)
        self.plate = Block(l=120 * mm, w=120 * mm, h=10 * mm).at(self.pos, 0 * mm, 20 * mm)
        self.z = Inner(pos=self.z_pos).at(self.pos, 0 * mm, 30 * mm, turn=90 * deg)
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.pos, tray=self.bed).at(
            0 * mm, -60 * mm, 20 * mm)
        self.slide = mech.Slide(self.plate, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                carried=[self.z], chains=[self.chain])
        self.port("travel", self.slide)
        self.port("ztravel", self.z.travel)
        self.port("plate", self.plate)
        self.port("z", self.z)
        self.port("chain", self.chain)
        self.port("join_fwd", self.plate.lead)
        self.port("lead_fwd", self.z.lead_fwd)


class Root(Assembly):
    x_pos: Length = 0 * mm
    z_pos: Length = 0 * mm

    def build(self):
        self.base = Block(l=600 * mm, w=600 * mm, h=10 * mm)
        self.x = Outer(pos=self.x_pos, z_pos=self.z_pos).at(10 * mm, 50 * mm, 100 * mm, axis="-y")
        self.board = Block(l=80 * mm, w=60 * mm, h=5 * mm).at(-200 * mm, -200 * mm, 10 * mm)


def waypoints(root):
    x = root.x
    return {
        "z_lead": x.z.plate.lead,
        "z_motor": x.z.bed.lead,
        "z_mark": x.z.mark,
        "lead_fwd": x.lead_fwd,
        "join": x.plate.lead,
        "join_fwd": x.join_fwd,
        "ch_fixed": x.chain.fixed,
        "ch_moving": x.chain.moving,
        "terminal": root.board.lead,
    }


def moved(frame, trsf):
    if trsf is None:
        return tuple(frame.origin), tuple(frame.n)
    p = gp_Pnt(*frame.origin).Transformed(trsf)
    d = gp_Dir(*frame.n).Transformed(trsf)
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


def fmt(o):
    return "(" + ", ".join(f"{c:8.2f}" for c in o) + ")"


DECL = types.SimpleNamespace(label="probe", source=None)

t0 = time.perf_counter()
root = Root()
built = evaluate(root)
print(f"evaluate(root) {time.perf_counter() - t0:.2f}s")
wps = waypoints(root)

print("\n== 1. built pose: port_frame(root_built, port) at any depth ==")
for name, p in wps.items():
    try:
        f = port_frame(built, p)
        o = port_origin(p)
        print(f"  {name:10s} {fmt(f.origin)} n={fmt(f.n)}  port.owner={p.owner.path}  origin.owner={o.owner.path}")
    except Exception as e:
        print(f"  {name:10s} FAILED {type(e).__name__}: {e}")

print("\n== 2. A1: is each waypoint's part exported up to root (export_gap / resolve(named=True)) ==")
for name, p in wps.items():
    owner = port_origin(p).owner
    gap = export_gap(root, owner) if owner.owner is not root else []
    try:
        resolve(built, owner, DECL)
        ok = "resolve ok"
    except Exception as e:
        ok = f"resolve refused: {str(e)[:150]}"
    print(f"  {name:10s} owner={owner.path:22s} kind={owner.kind:9s} gap={[c for _, c in gap]}  {ok}")

xs = export_target(root.x.travel)
zs = export_target(root.x.ztravel)
print(f"\nslides: x={xs!r} frame={xs.frame.path}, z={zs!r} frame={zs.frame.path}")

poses = [(150, 40), (-150, -40), (150, -40), (-75, 20)]
truth = {}
for X, Z in poses:
    r2 = Root(x_pos=X * mm, z_pos=Z * mm)
    b2 = evaluate(r2)
    w2 = waypoints(r2)
    truth[(X, Z)] = {n: (tuple(port_frame(b2, p).origin), tuple(port_frame(b2, p).n)) for n, p in w2.items()}


def report(title, get_moves):
    print(f"\n== {title} ==")
    worst = {}
    for X, Z in poses:
        moves = get_moves(X, Z)
        for name, p in wps.items():
            f = port_frame(built, p)
            if name.startswith("ch_") and name[3:] and hasattr(moves, "rolls") and rel(built, root.x.chain) in moves.rolls:
                rigid, travel = moves.rolls[rel(built, root.x.chain)]
                o, n = moved(f, rigid)
                if name == "ch_moving":
                    o = tuple(a + b for a, b in zip(o, travel))
                via = "rolls"
            else:
                key_naive = rel(built, p.owner)
                key = rel(built, port_origin(p).owner)
                o, n = moved(f, moves.get(key))
                via = f"moves[{key}]" + ("" if key == key_naive else f" (naive key {key_naive}: {moves.get(key_naive) is not None})")
            t_o, t_n = truth[(X, Z)][name]
            err = math.dist(o, t_o)
            worst[name] = max(worst.get(name, 0.0), err)
            if err > 1e-6:
                print(f"  x={X:5d} z={Z:4d} {name:10s} MISMATCH {err:8.2f}mm  got {fmt(o)} want {fmt(t_o)}  via {via}")
        for name in wps:
            pass
    for name, w in worst.items():
        print(f"  {name:10s} worst error over poses: {w:.6f}mm")


def grid_moves(X, Z):
    _, motions = _grid_step((xs, zs), (X, Z))
    return _step_moves(built, DECL, motions)


def to_moves(X, Z):
    m = combine([xs.to(X * mm), zs.to(Z * mm)])
    return _step_moves(built, DECL, m.moves)


report("3a. turns' grid step (_grid_step -> _step_moves), waypoint keyed by port_origin(p).owner", grid_moves)
report("3b. Slide.to() combined (reach at=) -> _step_moves", to_moves)

print("\n== 4. naive reading of the chain's ports through moves.get (no rolls) ==")
for X, Z in poses[:2]:
    moves = grid_moves(X, Z)
    for name in ("ch_fixed", "ch_moving"):
        p = wps[name]
        o, _ = moved(port_frame(built, p), moves.get(rel(built, p.owner)))
        print(f"  x={X} {name}: naive {fmt(o)} vs truth {fmt(truth[(X, Z)][name][0])} err {math.dist(o, truth[(X, Z)][name][0]):.2f}mm")

print("\n== 5. keys present in a grid step's moves (assembly keys?) ==")
m = grid_moves(150, 40)
print("  ", sorted(m.keys()))
print("   rolls:", {k: (v[0] is not None, tuple(round(c, 3) for c in v[1])) for k, v in m.rolls.items()})
m2 = to_moves(150, 40)
print("  Slide.to keys:", sorted(m2.keys()))
