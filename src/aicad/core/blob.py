"""The field of a `Skin.blob` and its rings (organic shapes, 2026-10-28).

The field is the signed distance to the nearest primitive (a ball's, a capsule's, an ellipsoid's, the last the usual
first-order estimate), blended by the polynomial smooth minimum over `k` mm (two surfaces closer than `k` merge with
a neck). It is cut by `along` - 1 planes across the axis, closer at the ends (`freeform.stations`), between the
field's two extremes along it, which become the tips; each slice's outline is read as a polar curve about the
middle of the slice's inside: `around` rays, each bisected to where the field crosses zero.

numpy only (no OCP): the rings are numbers the kernel skins."""
import math

import numpy as np

GRID = 64  # samples a side of the slice grid that finds a slice's inside and its middle
RAY_STEPS = 96  # samples along a ray, before bisecting its crossing
BISECT = 40  # bisection steps (to about 1e-12 of the ray's length)


def field(parts: tuple, k: float, p: np.ndarray) -> np.ndarray:
    """The blended signed distance (mm, negative inside) at the points `p` (..., 3)."""
    d = None
    for prim in parts:
        if prim.kind == "ball":
            e = np.linalg.norm(p - np.array(prim.points[0]), axis=-1) - prim.sizes[0]
        elif prim.kind == "capsule":
            a, b = np.array(prim.points[0]), np.array(prim.points[1])
            ab = b - a
            t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-30), 0.0, 1.0)
            e = np.linalg.norm(p - (a + t[..., None] * ab), axis=-1) - prim.sizes[0]
        else:  # ellipsoid: Quilez's bound, exact on the axes
            r = np.array(prim.sizes)
            q = p - np.array(prim.points[0])
            k0 = np.linalg.norm(q / r, axis=-1)
            k1 = np.linalg.norm(q / (r * r), axis=-1)
            e = np.where(k1 > 0, k0 * (k0 - 1.0) / np.where(k1 > 0, k1, 1.0), -min(r))
        d = e if d is None else _smin(d, e, k)
    return d


def _smin(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k / 4.0


def _box(parts: tuple, k: float) -> tuple[np.ndarray, np.ndarray]:
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for prim in parts:
        reach = np.array(prim.sizes if prim.kind == "ellipsoid" else prim.sizes * 3)
        for c in prim.points:
            lo, hi = np.minimum(lo, np.array(c) - reach), np.maximum(hi, np.array(c) + reach)
    pad = k + 1e-3 * float(np.max(hi - lo))
    return lo - pad, hi + pad


def rings(parts: tuple, k: float, axis: int, around: int, along: int) -> list:
    """`along` + 1 rings across `axis` (0 x, 1 y, 2 z): a tip, the rings, a tip; each ring `around` points (mm),
    counterclockwise seen from the + end of the axis, starting on the slice's +u side. ValueError names a slice
    that is empty, in more than one piece, or not star-shaped about its middle."""
    from aicad.core.freeform import stations

    lo, hi = _box(parts, k)
    u_ax, v_ax = [(1, 2), (2, 0), (0, 1)][axis]
    gu = np.linspace(lo[u_ax], hi[u_ax], GRID)
    gv = np.linspace(lo[v_ax], hi[v_ax], GRID)
    U, V = np.meshgrid(gu, gv, indexing="ij")

    def slice_at(a: float):
        p = np.empty(U.shape + (3,))
        p[..., axis], p[..., u_ax], p[..., v_ax] = a, U, V
        return field(parts, k, p)

    # the extremes along the axis: a fine scan, then bisection on the least value over the slice
    scan = np.linspace(lo[axis], hi[axis], 241)
    least = np.array([slice_at(a).min() for a in scan])
    inside = np.nonzero(least < 0)[0]
    if not len(inside):
        raise ValueError("its field is nowhere inside: the primitives have no volume")  # builtin-ok
    first, last = inside[0], inside[-1]
    if not np.all(least[first:last + 1] < 0):
        gap = scan[first + int(np.argmax(least[first:last + 1] >= 0))]
        raise ValueError(f"it falls apart across {'xyz'[axis]} {gap:.4g}mm: the primitives do not all join; move "
                         f"them together, or raise smooth")  # builtin-ok: Skin.blob rewords it

    def extreme(out_i: int, in_i: int) -> float:
        a, b = scan[out_i], scan[in_i]  # outside, inside
        for _ in range(BISECT):
            m = (a + b) / 2
            if slice_at(m).min() < 0:
                b = m
            else:
                a = m
        return b

    a0 = extreme(max(first - 1, 0), first) if first > 0 else scan[0]
    a1 = extreme(min(last + 1, len(scan) - 1), last) if last < len(scan) - 1 else scan[-1]
    out = []
    for j, s in enumerate(stations(along)):
        a = a0 + s * (a1 - a0)
        if j in (0, along):
            out.append(None)
            continue
        out.append(_ring(parts, k, slice_at(a), a, axis, u_ax, v_ax, U, V, around, hi - lo))
    for j, a, near in ((0, a0, out[1]), (along, a1, out[-2])):  # a tip: on the axis through its neighbour's middle
        out[j] = _tip(a, axis, near)
    return out


def _middle(values: np.ndarray, U, V) -> tuple[float, float] | None:
    inside = values < 0
    if not inside.any():
        return None
    w = np.where(inside, -values, 0.0)  # weighted toward the deepest: the middle of a lens-shaped slice
    return float((U * w).sum() / w.sum()), float((V * w).sum() / w.sum())


def _tip(a: float, axis: int, near: list) -> tuple:
    """The tip at axis position `a` (the field's extreme): over the middle of the ring next to it, which the coarse
    slice grid places better than the extreme's own (nearly empty) slice."""
    p = [sum(q[c] for q in near) / len(near) for c in range(3)]
    p[axis] = a
    return tuple(p)


def _ring(parts, k, values, a, axis, u_ax, v_ax, U, V, around: int, size) -> list:
    where = f"{'xyz'[axis]} {a:.4g}mm"
    mid = _middle(values, U, V)
    if mid is None:
        raise ValueError(f"its slice at {where} is empty")  # builtin-ok: Skin.blob rewords it
    if _pieces(values < 0) > 1:
        raise ValueError(f"its slice at {where} is in more than one piece: skin each piece as its own part, or slice "
                         f"along another axis")  # builtin-ok: Skin.blob rewords it
    cu, cv = mid
    reach = float(np.linalg.norm(size)) + 1.0
    t = 2 * np.pi * np.arange(around) / around
    du, dv = np.cos(t), np.sin(t)
    steps = np.linspace(0.0, reach, RAY_STEPS)

    def at(r):  # (around, n) radii -> points
        p = np.empty(r.shape + (3,))
        p[..., axis] = a
        p[..., u_ax] = cu + r * du[:, None]
        p[..., v_ax] = cv + r * dv[:, None]
        return p

    f = field(parts, k, at(np.broadcast_to(steps, (around, RAY_STEPS))))
    if np.any(f[:, 0] >= 0):
        raise ValueError(f"its slice at {where} is not inside at its middle ({cu:.4g}, {cv:.4g}): the slice is "  # builtin-ok
                         f"a ring or a crescent, not star-shaped; slice along another axis, or split the shape")
    out_mask = f >= 0
    exit_i = np.argmax(out_mask, axis=1)  # first sample outside along each ray
    again = np.array([np.any(f[i, exit_i[i]:] < 0) for i in range(around)])
    if again.any():
        i = int(np.argmax(again))
        raise ValueError(f"its slice at {where} is not star-shaped about its middle ({cu:.4g}, {cv:.4g}): the ray at "
                         f"{math.degrees(t[i]):.0f}deg leaves and comes back in; slice along another axis, or split "
                         f"the shape")  # builtin-ok: Skin.blob rewords it
    lo_r, hi_r = steps[exit_i - 1], steps[exit_i]
    for _ in range(BISECT):
        m = (lo_r + hi_r) / 2
        inside = field(parts, k, at(m[:, None]))[:, 0] < 0
        lo_r, hi_r = np.where(inside, m, lo_r), np.where(inside, hi_r, m)
    r = (lo_r + hi_r) / 2
    pts = at(r[:, None])[:, 0]
    return [tuple(float(c) for c in p) for p in pts]


def _pieces(mask: np.ndarray) -> int:
    """Connected pieces (4-neighbour) of a boolean grid."""
    seen = np.zeros_like(mask)
    count = 0
    for start in zip(*np.nonzero(mask)):
        if seen[start]:
            continue
        count += 1
        stack = [start]
        seen[start] = True
        while stack:
            i, j = stack.pop()
            for ni, nj in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= ni < mask.shape[0] and 0 <= nj < mask.shape[1] and mask[ni, nj] and not seen[ni, nj]:
                    seen[ni, nj] = True
                    stack.append((ni, nj))
    return count
