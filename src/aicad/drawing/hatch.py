"""Section hatching (M9 spec §3, ISO 128-50): a `Hatch`'s loops filled with parallel thin lines `pitch` mm apart at
`angle` degrees, by an even-odd scanline. Each line is cut where it crosses the loops' edges (an edge counts where
the line's offset lies in its half-open span, so a vertex on a line counts once) and every other piece is kept, so
the holes (the inner loops) stay clear whatever the loops' order or orientation. The lines are the ones at whole
multiples of the pitch along the normal from (0, 0), so two hatches of one angle line up across a sheet. Pure: the
writers call it on sheet coordinates."""
import math
from itertools import pairwise

from aicad.drawing.model import Hatch, Seg


def _edges(h: Hatch, d, n) -> list:
    out = []
    for loop in h.loops:
        pts = list(loop)
        if len(pts) < 3:
            continue
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        for a, b in pairwise(pts):
            va, vb = a[0] * n[0] + a[1] * n[1], b[0] * n[0] + b[1] * n[1]
            if va != vb:
                out.append((a[0] * d[0] + a[1] * d[1], va, b[0] * d[0] + b[1] * d[1], vb))
    return out


def lines(h: Hatch, kind: str = "thin") -> list[Seg]:
    """The hatch lines of `h` as `Seg`s of `kind`, line by line along the normal, each line's pieces in order."""
    t = math.radians(h.angle)
    d, n = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
    edges = _edges(h, d, n)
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
            if u1 - u0 > 1e-9:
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
