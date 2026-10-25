"""Section hatching (M9 spec §3, ISO 128-50): a `Hatch`'s loops filled with parallel thin lines `pitch` mm apart at
`angle` degrees, by an even-odd scanline. Each line is cut where it crosses the loops' edges (an edge counts where
the line's offset lies in its half-open span, so a vertex on a line counts once) and every other piece is kept, so
the holes (the inner loops) stay clear whatever the loops' order or orientation. The lines are the ones at whole
multiples of the pitch along the normal from (0, 0), so two hatches of one angle line up across a sheet. A piece that
runs along an edge parallel to the lines (within `EPS`) is dropped: it would only double the outline. Pure: the
writers call it on sheet coordinates."""
import math
from itertools import pairwise

from aicad.drawing.model import Hatch, Seg

EPS = 1e-6  # mm: a hatch line this close to an edge parallel to it runs along that edge


def _edges(h: Hatch, d, n) -> tuple:
    """`(crossing, parallel)`: the loops' edges as `(ua, va, ub, vb)` (along and across the lines), those the lines
    cross and those parallel to them (within `EPS`)."""
    out, par = [], []
    for loop in h.loops:
        pts = list(loop)
        if len(pts) < 3:
            continue
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        for a, b in pairwise(pts):
            va, vb = a[0] * n[0] + a[1] * n[1], b[0] * n[0] + b[1] * n[1]
            e = (a[0] * d[0] + a[1] * d[1], va, b[0] * d[0] + b[1] * d[1], vb)
            if va != vb:
                out.append(e)
            if abs(va - vb) <= EPS:
                par.append(e)
    return out, par


def _along_edge(v: float, u0: float, u1: float, par) -> bool:
    """Whether the piece `u0`..`u1` of the line at `v` runs along a parallel edge (over more than `EPS`)."""
    for ua, va, ub, vb in par:
        if abs((va + vb) / 2 - v) <= EPS and min(u1, max(ua, ub)) - max(u0, min(ua, ub)) > EPS:
            return True
    return False


def lines(h: Hatch, kind: str = "thin") -> list[Seg]:
    """The hatch lines of `h` as `Seg`s of `kind`, line by line along the normal, each line's pieces in order."""
    t = math.radians(h.angle)
    d, n = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
    edges, par = _edges(h, d, n)
    if not edges or h.pitch <= 0:
        return []
    lo = min(min(e[1], e[3]) for e in edges)
    hi = max(max(e[1], e[3]) for e in edges)
    edges.sort(key=lambda e: min(e[1], e[3]))
    out = []
    for k in range(math.ceil(lo / h.pitch), math.floor(hi / h.pitch) + 1):
        v = k * h.pitch
        us = []
        for ua, va, ub, vb in edges:
            if min(va, vb) > v:
                break
            if va <= v < vb or vb <= v < va:
                us.append(ua + (v - va) * (ub - ua) / (vb - va))
        us.sort()
        for u0, u1 in zip(us[::2], us[1::2]):
            if u1 - u0 > 1e-9 and not _along_edge(v, u0, u1, par):
                out.append(Seg((u0 * d[0] + v * n[0], u0 * d[1] + v * n[1]),
                               (u1 * d[0] + v * n[0], u1 * d[1] + v * n[1]), kind))
    return out


def inside(point, loops) -> bool:
    """Whether `point` is inside `loops` by the even-odd rule (a ray to +x crossing an odd number of edges)."""
    x, y = point
    odd = False
    for loop in loops:
        pts = list(loop)
        if pts and pts[0] != pts[-1]:
            pts.append(pts[0])
        for (ax, ay), (bx, by) in pairwise(pts):
            if (ay <= y < by or by <= y < ay) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                odd = not odd
    return odd
