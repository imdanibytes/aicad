"""F1 §5: must X's carriages go on before the uprights? A probe in the root's flat view: everything off but the base,
Y, the left upright and X's bed, rails, carriages and right upright (x.mplate); then a carriage taken off (a) with
both uprights on, (b) with x.mplate off, (c) on X alone (X's own view, x.mplate on). Each a `greedy.try_off` step.

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/carriage_probe.py"
"""
import time

import common
import greedy
from aicad.kernel.units import units

res = common.router()
root = res.built
ctx = greedy.Ctx(root, res.profile, desk=False)
allk = set(units(root))
keep = {k for k in allk if k == "base" or k.startswith("y.") or k == "left"
        or k in ("x.bed", "x.rails[0]", "x.rails[1]", "x.mplate") or k.startswith("x.carriages")}
for label, extra_off in (("both uprights on", set()), ("x.mplate (right upright) off", {"x.mplate"}),
                         ("left upright off", {"left"})):
    left = frozenset(allk - keep) | extra_off
    t = time.perf_counter()
    ok, gone, why, blk = greedy.try_off(ctx, None, left, keys={"x.carriages[0]"})
    print(f"root, {label}: x.carriages[0] {'comes off' if ok else 'STUCK'}: {why} [{', '.join(blk)}] "
          f"({time.perf_counter() - t:.1f}s; {common.load()})")
x = root.children["x"]
cx = greedy.Ctx(x, res.profile, desk=False)
xall = set(units(x))
xkeep = {"bed", "rails[0]", "rails[1]", "mplate"} | {k for k in xall if k.startswith("carriages")}
t = time.perf_counter()
ok, gone, why, blk = greedy.try_off(cx, None, frozenset(xall - xkeep), keys={"carriages[0]"})
print(f"X alone on the bench, mplate on: carriages[0] {'comes off' if ok else 'STUCK'}: {why} [{', '.join(blk)}] "
      f"({time.perf_counter() - t:.1f}s; {common.load()})")

# every one of the six axes, in X's own frame, for carriages[0] with only X's bed, rails and right upright on
from aicad.kernel import states as S

left = frozenset(xall - xkeep - {"carriages[0]"}) | {k for k in xall if k.startswith("carriages") and k != "carriages[0]"}
_, bodies = S._scene_bodies(x, cx.decl, None, left)
mine = [b for b in bodies if b.key == "carriages[0]"]
others = [b for b in bodies if b.key != "carriages[0]"]
for v in S.SIX:
    d = S._turn(v, x.placement)
    hit = S._sweep(mine, others, d, S._extent(mine, d) + S.CLEAR)
    print(f"  X's carriages[0] along {S._local_way(x, d)}: " +
          ("clear" if hit is None else f"blocked by {hit[2].key} after {hit[0]:.1f}mm"))
c = x.children["carriages[0]"]
for k in ("rails[0]", "rails[1]"):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    print(f"  distance carriages[0] to {k}: {BRepExtrema_DistShapeShape(c.body.shape, x.children[k].body.shape).Value():.3f}mm")
print("  x.placement turns X's axes:", [tuple(round(c, 3) for c in S._turn(v, x.placement)) for v in S.SIX[:3]])
for d in ((1.0, 0, 0), (-1.0, 0, 0), (0, 1.0, 0), (0, -1.0, 0), (0, 0, 1.0), (0, 0, -1.0)):
    hit = S._sweep(mine, others, d, S._extent(mine, d) + S.CLEAR)
    print(f"  world {d}: " + ("clear" if hit is None else f"blocked by {hit[2].key} after {hit[0]:.1f}mm"))

# the slide off the rail's end: travel until the carriage's box is past the rail's (not its own extent + CLEAR)
print("root view, the carriage slid until clear of its rail's end (both uprights on, then each off):")
for label, extra in (("both uprights on", set()), ("x.mplate off", {"x.mplate"}), ("left off", {"left"})):
    lft = frozenset(allk - keep) | extra | {k for k in allk if k.startswith("x.carriages") and k != "x.carriages[0]"}
    _, bodies = S._scene_bodies(root, ctx.decl, None, lft)
    mine = [b for b in bodies if b.key == "x.carriages[0]"]
    others = [b for b in bodies if b.key != "x.carriages[0]"]
    rail = next(b for b in bodies if b.key == "x.rails[1]")
    cb, rb = common.box(mine[0].shape), common.box(rail.shape)
    for d, need in (((1.0, 0, 0), rb[3] - cb[0] + S.CLEAR), ((-1.0, 0, 0), cb[3] - rb[0] + S.CLEAR)):
        hit = S._sweep(mine, others, d, need)
        print(f"  {label}: along world {d[0]:+.0f}x for {need:.0f}mm: " +
              ("clear" if hit is None else f"blocked by {hit[2].key} after {hit[0]:.1f}mm"))
