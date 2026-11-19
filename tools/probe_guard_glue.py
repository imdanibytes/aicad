"""Probe (performance review round 2, 2026-10-08, OCCT-042): does a glued
defect boolean ever read a defect differently from an unglued one?

The boolean guard (`ops._require_sound`) reads a result's defect as a boolean
of the result and the tool: a cut's Common(after, tool), a fuse's
Cut(tool, after). OCCT's glue option (`BOPAlgo_GlueShift`) intersects such a
pair ~6x faster. This probe injects random defects and reads each one glued
and unglued; a MISS is a defect glue reads at or under the noise that the
unglued boolean reads above it (the guard's noise as `_require_sound` computes
it). Per family: random bodies (box, cylinder, filleted box) and tools (box,
cylinder, tilted box), a sound Cut or Fuse result, then one injected defect
(an island, a slab, a sliver, a membrane, a body face, a perturbed tool, a
cut that returned the body unchanged, stopped short, or applied one tool of
two; the same for fuse).

    uv run python tools/quiet.py tools/probe_guard_glue.py --seed 20261008
    uv run python tools/quiet.py tools/probe_guard_glue.py --seed 20261008 --only cut/short:7

`--only FAMILY:INDEX` replays one case, `--per-family K` sets the cases per
family (100), `--out DIR` writes the rows and misses there as JSON lines
(`rows-<seed>.jsonl`, `misses-<seed>.jsonl`); without it no file is written.
It prints the per-family table, and a total, either way.

Found on 2026-10-08, OCCT 8.0.1, seed 20261008: 1543 cases, 57 skipped (a
boolean that did not finish), 1354 real defects, glue missed 436 (exactly 0
where unglued reads the defect), 0 glued booleans that failed, and 3 (fuse/perturbed) where glue read above
the noise what unglued read under it (harmless: the guard would read those again). Every family
whose defect faces cross the tool's missed (cut/perturbed 95, cut/unchanged
99, cut/short 99, cut/one_of_two 100, fuse/perturbed 38, fuse/notch 5); every
family whose defect faces lie on or inside the tool's was exact. The rule:
glue is exact only where the defect's faces lie on or inside the tool's; it
reads 0 where they cross (OCCT documents glue for shapes that meet only by
coincidence). So the guard never uses it.
"""
import argparse
import json
import math
import os
import random
import time
from collections import defaultdict
from contextlib import nullcontext

from OCP.Bnd import Bnd_Box
from OCP.BOPAlgo import BOPAlgo_GlueEnum
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_EDGE, TopAbs_IN
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.kernel import ops
from aicad.kernel import op_guards

V = op_guards._guard_volume


class Skip(Exception):
    pass


def logu(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def common(a, b):
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        raise Skip("common failed")
    return op.Shape()


def cut(a, b):
    op = BRepAlgoAPI_Cut(a, b)
    if not op.IsDone():
        raise Skip("cut failed")
    return op.Shape()


def fuse(a, b):
    op = BRepAlgoAPI_Fuse(a, b)
    if not op.IsDone():
        raise Skip("fuse failed")
    return op.Shape()


def mkbox(x, y, z, dx, dy, dz):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), dx, dy, dz).Shape()


def mkcyl(cx, cy, z0, r, h, axis=(0, 0, 1)):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(cx, cy, z0), gp_Dir(*axis)), r, h).Shape()


def transformed(shape, trsf):
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def bounds(shape):
    return op_guards._box(shape, optimal=True)


def inside(shape, p):
    c = BRepClass3d_SolidClassifier(shape, gp_Pnt(*p), 1e-7)
    return c.State() == TopAbs_IN


def random_point_in(rng, shape, tries=200):
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    for _ in range(tries):
        p = (rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(z0, z1))
        if inside(shape, p):
            return p
    raise Skip("no interior point")


def unit(rng):
    while True:
        v = [rng.gauss(0, 1) for _ in range(3)]
        n = math.sqrt(sum(c * c for c in v))
        if n > 1e-6:
            return [c / n for c in v]


# ---------------------------------------------------------------- bodies

L = 40.0


def make_body(rng):
    kind = rng.choice(["box", "fillet", "cylinder"])
    H = rng.uniform(5, 15)
    if kind == "box":
        shape = mkbox(0, 0, 0, L, L, H)
    elif kind == "fillet":
        rf = rng.uniform(1, min(4, H / 2 - 0.2))
        base = mkbox(0, 0, 0, L, L, H)
        mf = BRepFilletAPI_MakeFillet(base)
        ex = TopExp_Explorer(base, TopAbs_EDGE)
        while ex.More():
            mf.Add(rf, TopoDS.Edge(ex.Current()))
            ex.Next()
        mf.Build()
        if not mf.IsDone():
            raise Skip("fillet failed")
        shape = mf.Shape()
    else:
        shape = mkcyl(L / 2, L / 2, 0, L / 2, H)
    return kind, H, shape


def tool_centre(rng, body_kind, edge):
    if not edge:
        return rng.uniform(10, 30), rng.uniform(10, 30)
    if body_kind == "cylinder":
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(16, 22)
        return L / 2 + r * math.cos(a), L / 2 + r * math.sin(a)
    side = rng.choice([-1, 1])
    near = rng.uniform(-2, 4) if side < 0 else rng.uniform(36, 42)
    return (near, rng.uniform(8, 32)) if rng.random() < 0.5 else (rng.uniform(8, 32), near)


# ---------------------------------------------------------------- tools
# A tool: dict(kind, shape, layer(t, eps) -> shape of a layer of thickness t along one wall,
# inside the tool when eps == 0, shifted outward by eps (into the wall's material) when eps > 0).


def make_tool(rng, body_kind, H, mode):
    """mode: 'through' or 'blind' (cut), 'boss' (fuse: crosses the body's top face)."""
    kind = rng.choice(["box", "cylinder", "rotbox"])
    edge = rng.random() < 0.3
    cx, cy = tool_centre(rng, body_kind, edge)
    if mode == "through":
        zb, zt = -1.0, H + 1.0
    elif mode == "blind":
        zb, zt = H - rng.uniform(1, H - 1), H + 1.0
    else:
        zb, zt = H - rng.uniform(0.5, 3), H + rng.uniform(1, 8)
    info = dict(kind=kind, edge=edge, cx=cx, cy=cy, zb=zb, zt=zt)
    if kind == "cylinder":
        r = rng.uniform(1, 6)
        info["r"] = r
        shape = mkcyl(cx, cy, zb, r, zt - zb)

        def layer(t, eps, r=r):
            outer = mkcyl(cx, cy, zb, r + eps, zt - zb)
            ri = r + eps - t
            return outer if ri <= 1e-6 else cut(outer, mkcyl(cx, cy, zb, ri, zt - zb))
        return info, shape, layer
    w, d = rng.uniform(2, 10), rng.uniform(2, 10)
    if kind == "box":
        n, xd, tilt, spin = (0, 0, 1), (1, 0, 0), 0.0, 0.0
    else:
        tilt = rng.uniform(0, math.radians(20))
        spin = rng.uniform(0, 2 * math.pi)
        az = rng.uniform(0, 2 * math.pi)
        n = (math.sin(tilt) * math.cos(az), math.sin(tilt) * math.sin(az), math.cos(tilt))
        # x direction: horizontal-ish, perpendicular to n
        hx = (math.cos(spin), math.sin(spin), 0.0)
        dot = sum(a * b for a, b in zip(hx, n))
        xd = tuple(a - dot * b for a, b in zip(hx, n))
        m = math.sqrt(sum(c * c for c in xd))
        xd = tuple(c / m for c in xd)
    yd = (n[1] * xd[2] - n[2] * xd[1], n[2] * xd[0] - n[0] * xd[2], n[0] * xd[1] - n[1] * xd[0])
    margin = (w + d) * math.sin(tilt) + 0.5
    zb2 = zb - (margin if mode == "through" else 0.0)
    h = (zt - zb2) / math.cos(tilt) + margin
    o = tuple(c - w / 2 * a - d / 2 * b for c, a, b in zip((cx, cy, zb2), xd, yd))
    info.update(w=w, d=d, tilt=tilt, spin=spin, n=n)

    def frame(shift=0.0):
        p = tuple(c - shift * a for c, a in zip(o, xd))
        return gp_Ax2(gp_Pnt(*p), gp_Dir(*n), gp_Dir(*xd))

    shape = BRepPrimAPI_MakeBox(frame(), w, d, h).Shape()

    def layer(t, eps):
        return BRepPrimAPI_MakeBox(frame(eps), t, d, h).Shape()
    return info, shape, layer


def perturb(rng, shape):
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    trsf = gp_Trsf()
    how = rng.choice(["shift", "rotate"])
    if how == "shift":
        delta = logu(rng, 1e-5, 1.0)
        u = unit(rng)
        trsf.SetTranslation(gp_Vec(*[delta * k for k in u]))
        return transformed(shape, trsf), dict(how=how, delta=delta, u=u)
    theta = logu(rng, 1e-6, 0.1)
    u = unit(rng)
    trsf.SetRotation(gp_Ax1(gp_Pnt(*c), gp_Dir(*u)), theta)
    return transformed(shape, trsf), dict(how=how, theta=theta, u=u)


def island(rng, region, scale):
    """A small box or sphere strictly inside `region`."""
    s = scale
    for _ in range(12):
        p = random_point_in(rng, region)
        if rng.random() < 0.5:
            isl = mkbox(p[0] - s / 2, p[1] - s / 2, p[2] - s / 2, s, s, s)
        else:
            isl = BRepPrimAPI_MakeSphere(gp_Pnt(*p), s / 2).Shape()
        vi = V(isl)
        if abs(V(common(isl, region)) - vi) <= 1e-9 * max(vi, 1e-12) + 1e-15:
            return isl, dict(p=p, s=s)
        s /= 2
    raise Skip("no island fits")


def patch_box(rng, region, s):
    p = random_point_in(rng, region)
    return mkbox(p[0] - s / 2, p[1] - s / 2, p[2] - s / 2, s, s, s), dict(p=p, s=s)


# ---------------------------------------------------------------- families
# each returns (op_class, a, b, noise, params): the defect boolean exactly as `_defect_volume` gets it.


def noise_for(tool, material):
    effect_noise = op_guards._noise(V(tool))
    return op_guards._noise(material) if material > effect_noise else effect_noise


def cut_setup(rng, mode=None):
    bk, H, B = make_body(rng)
    mode = mode or rng.choice(["through", "blind"])
    info, T, layer = make_tool(rng, bk, H, mode)
    TB = common(B, T)
    material = V(TB)
    noise = noise_for(T, material)
    if material <= op_guards._noise(V(T)):
        raise Skip("tool misses body")
    R = cut(B, T)
    return dict(body=bk, H=H, mode=mode, tool=info), B, T, layer, TB, R, noise


def cut_case(params, T, bad, noise):
    return BRepAlgoAPI_Common, bad, T, noise, params


def fam_cut_island(rng):
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    isl, ip = island(rng, TB, logu(rng, 1e-3, 3))
    p["island"] = ip
    return cut_case(p, T, fuse(R, isl), noise)


def fam_cut_slab(rng):
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    t = logu(rng, 1e-3, 3)
    x0, y0, z0, x1, y1, z1 = bounds(TB)
    zz = rng.uniform(max(z0, 0), min(z1, p["H"]) - min(t, 0.5 * (z1 - z0)))
    crossing = rng.random() < 0.5
    ext = 3.0 if crossing else 0.0
    # a strip across the tool region in x or y, at height zz
    if rng.random() < 0.5:
        ya = rng.uniform(y0, y1)
        yb = min(y1 + ext, ya + rng.uniform(0.2, y1 - y0 + 3))
        slab = mkbox(x0 - ext, ya, zz, (x1 - x0) + 2 * ext, max(yb - ya, 1e-3), t)
    else:
        xa = rng.uniform(x0, x1)
        xb = min(x1 + ext, xa + rng.uniform(0.2, x1 - x0 + 3))
        slab = mkbox(xa, y0 - ext, zz, max(xb - xa, 1e-3), (y1 - y0) + 2 * ext, t)
    D = common(slab, B) if crossing else common(slab, TB)
    p.update(t=t, z=zz, crossing=crossing)
    if V(D) <= 0:
        raise Skip("empty slab")
    return cut_case(p, T, fuse(R, D), noise)


def fam_cut_sliver(rng):
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    t = logu(rng, 1e-3, 1.0)
    eps = 0.0 if rng.random() < 0.5 else rng.choice([-1, 1]) * logu(rng, 1e-7, 1e-3)
    D = common(layer(t, eps), B)
    p.update(t=t, eps=eps)
    if V(D) <= 0:
        raise Skip("empty sliver")
    return cut_case(p, T, fuse(R, D), noise)


def fam_cut_membrane(rng):
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    t = logu(rng, 1e-3, 2.0)
    x0, y0, z0, x1, y1, z1 = bounds(TB)
    zz = rng.uniform(max(z0, 0) + 1e-3, min(z1, p["H"]) - t - 1e-3) if min(z1, p["H"]) - t - 1e-3 > max(z0, 0) + 1e-3 \
        else max(z0, 0)
    slab = mkbox(-10, -10, zz, L + 20, L + 20, t)
    D = common(slab, TB)
    p.update(t=t, z=zz)
    if V(D) <= 0:
        raise Skip("empty membrane")
    return cut_case(p, T, fuse(R, D), noise)


def fam_cut_bodyface(rng):
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    t = logu(rng, 1e-3, 2.0)
    H = p["H"]
    where = "bottom" if p["mode"] == "through" else "top"
    zz = 0.0 if where == "bottom" else H - t
    full = rng.random() < 0.5
    if full:
        slab = mkbox(-10, -10, zz, L + 20, L + 20, t)
    else:
        x0, y0, _, x1, y1, _ = bounds(TB)
        s = logu(rng, 1e-2, 3)
        px, py = rng.uniform(x0, x1), rng.uniform(y0, y1)
        slab = mkbox(px - s / 2, py - s / 2, zz, s, s, t)
    if p["body"] == "cylinder" and p["tool"]["edge"] and rng.random() < 0.5:
        where = "rim"
        slab = cut(mkcyl(L / 2, L / 2, -1, L / 2 + 1, H + 2), mkcyl(L / 2, L / 2, -1, L / 2 - t, H + 2))
    D = common(slab, TB)
    p.update(t=t, where=where, full=full)
    if V(D) <= 0:
        raise Skip("empty face defect")
    return cut_case(p, T, fuse(R, D), noise)


def fam_cut_perturbed(rng):
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    T2, pp = perturb(rng, T)
    p["perturb"] = pp
    return cut_case(p, T, cut(B, T2), noise)


def fuse_setup(rng):
    bk, H, B = make_body(rng)
    info, T, layer = make_tool(rng, bk, H, "boss")
    A = cut(T, B)
    material = V(A)
    if material <= op_guards._noise(V(T)):
        raise Skip("tool adds nothing")
    noise = noise_for(T, material)
    R = fuse(B, T)
    return dict(body=bk, H=H, mode="boss", tool=info), B, T, layer, A, R, noise


def fuse_case(params, T, bad, noise):
    return BRepAlgoAPI_Cut, T, bad, noise, params


def fam_fuse_void(rng):
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    isl, ip = island(rng, A, logu(rng, 1e-3, 3))
    p["void"] = ip
    return fuse_case(p, T, cut(R, isl), noise)


def fam_fuse_toolwall(rng):
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    t = logu(rng, 1e-3, 1.0)
    V0 = common(layer(t, 0.0), A)
    full = rng.random() < 0.4
    if not full:
        pb, pp = patch_box(rng, V0, logu(rng, 1e-2, 4))
        V0 = common(V0, pb)
        p["patch"] = pp
    p.update(t=t, full=full)
    if V(V0) <= 0:
        raise Skip("empty wall void")
    return fuse_case(p, T, cut(R, V0), noise)


def fam_fuse_bodyface(rng):
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    t = logu(rng, 1e-3, 1.0)
    H = p["H"]
    full = rng.random() < 0.4
    if full:
        slab = mkbox(-10, -10, H, L + 20, L + 20, t)
    else:
        x0, y0, _, x1, y1, _ = bounds(A)
        s = logu(rng, 1e-2, 3)
        px, py = rng.uniform(x0, x1), rng.uniform(y0, y1)
        slab = mkbox(px - s / 2, py - s / 2, H, s, s, t)
    Vd = common(slab, A)
    p.update(t=t, full=full)
    if V(Vd) <= 0:
        raise Skip("empty face void")
    return fuse_case(p, T, cut(R, Vd), noise)


def fam_fuse_notch(rng):
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    t = logu(rng, 1e-3, 2.0)
    lay = layer(t, t * rng.uniform(0.1, 0.9))
    pb, pp = patch_box(rng, common(lay, A), logu(rng, 1e-2, 4)) if rng.random() < 0.7 else (None, None)
    N = lay if pb is None else common(lay, pb)
    p.update(t=t, patch=pp)
    if V(common(N, A)) <= 0:
        raise Skip("empty notch")
    return fuse_case(p, T, cut(R, N), noise)


def fam_fuse_perturbed(rng):
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    T2, pp = perturb(rng, T)
    p["perturb"] = pp
    return fuse_case(p, T, fuse(B, T2), noise)


def fam_cut_unchanged(rng):
    """The cut returned the body unchanged (the material check sees material > noise)."""
    p, B, T, layer, TB, R, noise = cut_setup(rng)
    return cut_case(p, T, B, noise)


def fam_cut_short(rng):
    """The cut stopped part way: a pocket floor inside the tool, the body's far face crossing it."""
    p, B, T, layer, TB, R, noise = cut_setup(rng, mode="through")
    x0, y0, z0, x1, y1, z1 = bounds(TB)
    zc = z0 + (z1 - z0) * rng.uniform(0.02, 0.98)
    if rng.random() < 0.3:
        zc = z0 + logu(rng, 1e-4, 0.1)
    short = common(T, mkbox(-50, -50, zc, L + 100, L + 100, 100))
    p["zc"] = zc
    return cut_case(p, T, cut(B, short), noise)


def fam_cut_one_of_two(rng):
    """A compound of two apart tools, one of them not applied."""
    p, B, T, layer, TB, R, noise = cut_setup(rng, mode="through")
    x0, y0, z0, x1, y1, z1 = bounds(T)
    s = rng.uniform(1, 4)
    T2 = mkcyl(5 if (x0 + x1) / 2 > L / 2 else L - 5, 5 if (y0 + y1) / 2 > L / 2 else L - 5, -1, s, p["H"] + 2)
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    c = TopoDS_Compound()
    bb = BRep_Builder()
    bb.MakeCompound(c)
    bb.Add(c, T)
    bb.Add(c, T2)
    if V(common(T, T2)) > 0:
        raise Skip("tools overlap")
    skip_first = rng.random() < 0.5
    after = cut(B, T2 if skip_first else T)
    material = V(common(B, c))
    noise = noise_for(c, material)
    p.update(second_r=s, skipped="first" if skip_first else "second")
    return cut_case(p, c, after, noise)


def fam_fuse_unchanged(rng):
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    return fuse_case(p, T, B, noise)


def fam_fuse_short(rng):
    """Part of the tool fused: the tool cut off at a height, its stump inside the tool."""
    p, B, T, layer, A, R, noise = fuse_setup(rng)
    x0, y0, z0, x1, y1, z1 = bounds(T)
    zc = p["H"] + (z1 - p["H"]) * rng.uniform(0.02, 0.98)
    if rng.random() < 0.3:
        zc = z1 - logu(rng, 1e-4, 0.1)
    p["zc"] = zc
    return fuse_case(p, T, fuse(B, common(T, mkbox(-50, -50, -50, L + 100, L + 100, zc + 50))), noise)


FAMILIES = {
    "cut/island": fam_cut_island,
    "cut/slab": fam_cut_slab,
    "cut/sliver": fam_cut_sliver,
    "cut/membrane": fam_cut_membrane,
    "cut/bodyface": fam_cut_bodyface,
    "cut/perturbed": fam_cut_perturbed,
    "fuse/void": fam_fuse_void,
    "fuse/toolwall": fam_fuse_toolwall,
    "fuse/bodyface": fam_fuse_bodyface,
    "fuse/notch": fam_fuse_notch,
    "fuse/perturbed": fam_fuse_perturbed,
    "cut/unchanged": fam_cut_unchanged,
    "cut/short": fam_cut_short,
    "cut/one_of_two": fam_cut_one_of_two,
    "fuse/unchanged": fam_fuse_unchanged,
    "fuse/short": fam_fuse_short,
}


def glued_boolean(op_class, a, b):
    """`op_class` (`BRepAlgoAPI_Common` or `BRepAlgoAPI_Cut`) of `a` and `b`, glued, built."""
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(a)
    tools.Append(b)
    op = op_class()
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.SetGlue(BOPAlgo_GlueEnum.BOPAlgo_GlueShift)
    op.Build()
    return op


def read(op_class, a, b):
    start = time.perf_counter()
    try:
        op = glued_boolean(op_class, a, b)
        glued = V(op.Shape()) if op.IsDone() else None
        gerr = None if op.IsDone() else "not done"
    except Exception as err:  # builtin-ok: probe records a raising glued boolean
        glued, gerr = None, f"raised {type(err).__name__}: {err}"
    gs = time.perf_counter() - start
    start = time.perf_counter()
    op = op_class(a, b)
    unglued = V(op.Shape()) if op.IsDone() else None
    us = time.perf_counter() - start
    return glued, gerr, gs, unglued, us


def run_case(seed, fam, i):
    rng = random.Random(f"{seed}:{fam}:{i}")
    op_class, a, b, noise, params = FAMILIES[fam](rng)
    glued, gerr, gs, unglued, us = read(op_class, a, b)
    miss = glued is not None and unglued is not None and glued <= noise < unglued
    return dict(family=fam, i=i, seed=seed, params=params, noise=noise, glued=glued, unglued=unglued,
                glued_err=gerr, glued_s=gs, unglued_s=us, miss=miss,
                above=unglued is not None and unglued > noise)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--per-family", type=int, default=100)
    ap.add_argument("--only", default=None)
    ap.add_argument("--out", default=None, help="write the rows and misses to this directory as JSON lines")
    args = ap.parse_args()
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(10 ** 6)
    print(f"seed {seed}", flush=True)
    if args.only:
        fam, i = args.only.rsplit(":", 1)
        print(json.dumps(run_case(seed, fam, int(i)), indent=1, default=str))
        return
    rows_path = os.path.join(args.out, f"rows-{seed}.jsonl") if args.out else None
    miss_path = os.path.join(args.out, f"misses-{seed}.jsonl") if args.out else None
    stats = defaultdict(lambda: dict(cases=0, skipped=0, above=0, misses=0, glue_err=0, unglued_err=0,
                                     glued_above_unglued_below=0, rel=0.0, gs=0.0, us=0.0))
    t0 = time.perf_counter()
    with open(rows_path, "w") if rows_path else nullcontext() as rows:
        for fam in FAMILIES:
            for i in range(args.per_family):
                st = stats[fam]
                try:
                    row = run_case(seed, fam, i)
                except Skip:
                    st["skipped"] += 1
                    continue
                if rows is not None:
                    rows.write(json.dumps(row, default=str) + "\n")
                    rows.flush()
                st["cases"] += 1
                st["gs"] += row["glued_s"]
                st["us"] += row["unglued_s"]
                st["above"] += row["above"]
                if row["glued"] is None:
                    st["glue_err"] += 1
                if row["unglued"] is None:
                    st["unglued_err"] += 1
                if row["glued"] is not None and row["unglued"] is not None:
                    st["rel"] = max(st["rel"], abs(row["glued"] - row["unglued"]) / max(row["unglued"], row["noise"]))
                    if row["glued"] > row["noise"] >= row["unglued"]:
                        st["glued_above_unglued_below"] += 1
                if row["miss"]:
                    st["misses"] += 1
                    if miss_path:
                        with open(miss_path, "a") as m:
                            m.write(json.dumps(row, default=str) + "\n")
                    print("MISS", json.dumps(row, default=str), flush=True)
            print(f"  {fam} done ({time.perf_counter() - t0:.0f}s)", flush=True)
    print(f"\nseed {seed}" + (f"; rows {rows_path}" if rows_path else ""))
    hdr = f"{'family':16} {'cases':>5} {'skip':>4} {'>noise':>6} {'misses':>6} {'g-err':>5} {'g>n>=u':>6} " \
          f"{'max rel|g-u|':>12} {'glued s':>8} {'unglued s':>9}"
    print(hdr)
    tot = defaultdict(float)
    for fam, st in stats.items():
        print(f"{fam:16} {st['cases']:5d} {st['skipped']:4d} {st['above']:6d} {st['misses']:6d} {st['glue_err']:5d} "
              f"{st['glued_above_unglued_below']:6d} {st['rel']:12.3g} {st['gs']:8.2f} {st['us']:9.2f}")
        for k in ("cases", "skipped", "above", "misses", "glue_err", "glued_above_unglued_below", "gs", "us"):
            tot[k] += st[k]
        tot["rel"] = max(tot["rel"], st["rel"])
    print(f"{'TOTAL':16} {int(tot['cases']):5d} {int(tot['skipped']):4d} {int(tot['above']):6d} "
          f"{int(tot['misses']):6d} {int(tot['glue_err']):5d} {int(tot['glued_above_unglued_below']):6d} "
          f"{tot['rel']:12.3g} {tot['gs']:8.2f} {tot['us']:9.2f}")
    print(f"wall {time.perf_counter() - t0:.0f}s")


if __name__ == "__main__":
    main()
