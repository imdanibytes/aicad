"""The mesh tier of a pair's distance (sweep speed, issue #29): between the boxes, which cost nothing and prove little,
and OCCT's exact extrema, which prove everything and cost from 0.1s to 10s a reading.

A unit's faces are triangulated once (`mesh_of`: `kernel.triangulate`'s `DEFLECTION` of chord, on a copy, so the model's
own shapes carry no triangulation of ours) and its triangles put in a tree of spheres (`_Tree`: a sphere holds a
rigid motion's image of itself, so the tree is built once and read at any pose). `closest` walks two trees at once, a pair of nodes dropped
when its spheres lie farther apart than the nearest pair of points found so far, and reads the triangles left
exactly (`tri_distance`). What it gives is a **lower bound** on the two units' distance: the triangles' distance less each mesh's `slack` (a triangle lies
within its chord error of its face, and the face within as much of its triangles). Past `clear`, the pair is apart
and OCCT is never asked (`apart`: a sweep's probes between its steps, and its steps' own readings of a pair that is
not its closest).

A mesh's error is its own (`_Tree.slack`), so its resolution follows the question asked: a unit too large for one at
the usual chord error is meshed coarser (`_meshed`), and faces that run closer than the usual slack can tell apart are
meshed finer (`finer`). A unit with a face OCCT cannot triangulate has no mesh (None): its pairs are read
without one."""
import numpy as np

from aicad.kernel.triangulate import DEFLECTION, face_triangles

TRUST = 5.0  # a mesh's `slack` over the chord error asked of it (OCCT samples a surface's deviation, never bounds it)
SLACK = TRUST * DEFLECTION  # mm: a unit's own mesh's (`mesh_of`), unless it was too large for one
MOST = 600_000  # triangles: a unit with more is meshed coarser (`_meshed`)
STEP = 5.0  # a mesh's chord error over the next finer one's (`_meshed`, `finer`)
COARSEST, FINEST = DEFLECTION * STEP, DEFLECTION / STEP**3  # mm: the chord errors a unit is meshed at
FRONTIER = 3_000_000  # node pairs at one level of `closest`'s walk: past it the walk gives up (None)
LEAF = 4  # triangles a leaf of the tree holds at most


class _Tree:
    """A unit's triangles (`tris`: (n, 3, 3), as placed; `face`: each one's face index; `reach`: each one's farthest
    vertex from its centroid) under a binary tree of spheres, as a heap: node 1 the root, a node's children 2n and
    2n + 1, the leaves the last `width`, each `LEAF` triangles of the triangles halved at their median, level by level
    (`_split_order`: so a node's triangles lie together). `centre`, `radius`: each node's sphere, which holds its
    triangles, `half`: its box's half sides about that same centre; `point`: a vertex of one of them (on the unit: its distance to another unit's is an upper bound on the
    pair's). `slack` (mm): how far the unit's faces may lie from its triangles, taken off every distance read."""

    def __init__(self, tris: np.ndarray, face: np.ndarray, slack: float = TRUST * DEFLECTION):
        n = len(tris)
        self.slack = slack
        width = 1
        while width * LEAF < n:
            width *= 2
        order = _split_order(_centroids(tris), width * LEAF)
        tris, face = tris[order], face[order]
        pad = width * LEAF - n
        if pad:  # the last triangle again: a leaf's slots are all read
            tris = np.concatenate([tris, np.repeat(tris[-1:], pad, axis=0)])
            face = np.concatenate([face, np.repeat(face[-1:], pad)])
        self.tris, self.face, self.width, self.count = tris, face, width, n
        self.reach = _reaches(tris, _centroids(tris))  # each triangle's sphere about its centroid: a move keeps it
        lo = np.empty((2 * width, 3))
        hi = np.empty((2 * width, 3))
        leaves = tris.reshape(width, LEAF * 3, 3)
        corners = [leaves[:, k] for k in range(LEAF * 3)]  # a leaf's vertices, k-th of each: elementwise, not per leaf
        lo[width:], hi[width:] = np.minimum.reduce(corners), np.maximum.reduce(corners)
        n = width // 2
        while n >= 1:  # level by level, up to the root (GitHub #69: a node at a time took a second a casting)
            lo[n:2 * n] = np.minimum(lo[2 * n:4 * n:2], lo[2 * n + 1:4 * n:2])
            hi[n:2 * n] = np.maximum(hi[2 * n:4 * n:2], hi[2 * n + 1:4 * n:2])
            n //= 2
        lo[0], hi[0] = lo[1], hi[1]
        self.centre = (lo + hi) / 2
        self.half = (hi - lo) / 2 + 1e-9  # a hair over: a move's rounding must not take a box off its triangles
        self.radius = np.linalg.norm(hi - lo, axis=1) / 2
        # a leaf's own sphere is tighter than its box's: its vertices' farthest from the centre
        mid = self.centre[width:]
        self.radius[width:] = np.sqrt(np.maximum.reduce([_square(c - mid) for c in corners]))
        self.point = np.empty((2 * width, 3))
        self.point[width:] = tris[::LEAF, 0]
        n = width // 2
        while n >= 1:
            self.point[n:2 * n] = self.point[2 * n:4 * n:2]
            n //= 2
        self.point[0] = self.point[1]


def _split_order(points: np.ndarray, slots: int) -> np.ndarray:
    """An order of `points` in which every node of the heap over `slots` places (a power of two times `LEAF`; the
    places past the points are the padding) holds a compact group: each node's points split across their longest
    side at the node's middle place, level by level, down to the leaves (GitHub #69: a Morton curve's jumps left a
    few leaves holding triangles from both ends of a shaft, 400mm apart, and those spheres met everything)."""
    n = len(points)
    columns = np.ascontiguousarray(points.T)  # (3, n): each level's extents reduced along a row, not across axes
    order = np.arange(n)
    size = slots
    while size > LEAF:
        half = size // 2
        full = n // size
        if full:  # the nodes wholly of points, all at once
            rows = order[:full * size].reshape(full, size)
            order[:full * size] = _halved(columns, rows, half).ravel()
        rest = n - full * size
        if rest > half:  # the one node the padding starts in: its first half all points
            tail = order[full * size:n].reshape(1, rest)
            order[full * size:n] = _halved(columns, tail, half).ravel()
        size = half
    return order


def _halved(columns: np.ndarray, rows: np.ndarray, half: int) -> np.ndarray:
    """`rows` (groups of indices into the points, `columns` their (3, n) coordinates) each reordered so that its first
    `half` lie on the low side of its longest extent."""
    across = rows.T  # (size, groups): a group's extent is then the elementwise max of rows, not a reduction per group
    p = columns[:, across]
    axis = np.argmax(p.max(axis=1) - p.min(axis=1), axis=0)
    key = np.take_along_axis(p, axis[None, None, :], axis=0)[0]
    return np.take_along_axis(across, np.argpartition(key, half - 1, axis=0), axis=0).T


def mesh_of(unit) -> _Tree | None:
    """`unit`'s tree of triangles (a `distance._Unit`: its faces as it measures them, so a triangle's face index is its
    place in `unit.whole`: never its pieces, which OCCT triangulates wrongly now and then, OCCT-870), made once; None
    when it has none (the module docstring)."""
    if not hasattr(unit, "_mesh"):
        unit._mesh = _meshed(unit.whole)
    return unit._mesh


def _meshed(faces: list, deflection: float = DEFLECTION) -> _Tree | None:
    """The tree of `faces`' triangles at `deflection`, or coarser where they come to more than `MOST` (its `slack` says
    how coarse); None when OCCT cannot mesh them."""
    while deflection <= COARSEST:
        tris = face_triangles(faces, MOST, deflection)  # `kernel.triangulate`: each face's triangles, outward
        if tris is not None:
            index = [np.full(len(t), i, dtype=np.int64) for i, t in enumerate(tris)]
            return _Tree(*_squarer(np.concatenate(tris), np.concatenate(index)), TRUST * deflection)
        deflection *= STEP
    return None


def finer(unit, flags: np.ndarray, tree: _Tree, slack: float) -> _Tree | None:
    """`unit`'s faces that hold a triangle of `tree` in `flags`, meshed again so that the tree's slack is at most
    `slack`: what tells a journal from its bearing, a few hundredths apart. Only the faces two units run close at are
    ever asked for, so they stay few. None past `FINEST`, or where they do not mesh."""
    deflection = DEFLECTION
    while TRUST * deflection > slack:
        deflection /= STEP
        if deflection < FINEST * (1 - 1e-9):
            return None
    index = np.unique(tree.face[flags])
    key = (deflection, index.tobytes())
    made = unit.__dict__.setdefault("_finer", {})
    if key not in made:
        found = _meshed([unit.whole[i] for i in index], deflection)
        made[key] = found if found is not None and found.slack <= slack else None
    return made[key]


BIG = 8.0  # mm: a triangle's longest edge past which it is cut
LONG = 4.0  # that edge over its shortest past which it is sliced across, not halved


def _squarer(tris: np.ndarray, face: np.ndarray) -> tuple:
    """`(tris, face)` with each triangle longer than `BIG` cut until none is: a long thin one (a cylinder's strips,
    each as long as the cylinder) sliced across, any other (a flat face's two, each as wide as the face) halved
    across its longest edge: a sphere round a strip or a face's
    half holds half the part, so the tree's spheres would prove nothing of it. The same surface, the same error."""
    done_t, done_f = [], []
    for _ in range(24):
        edges = np.linalg.norm(np.roll(tris, -1, axis=1) - tris, axis=2)  # edge i: vertex i to i + 1
        least, most = edges.min(axis=1), edges.max(axis=1)
        large = most > BIG
        done_t.append(tris[~large])
        done_f.append(face[~large])
        if not large.any():
            return np.concatenate(done_t), np.concatenate(done_f)
        thin = large & (most > LONG * least)
        large &= ~thin
        strips, of = _sliced(tris[thin], edges[thin].argmin(axis=1), np.ceil(most[thin] / BIG).astype(np.int64))
        wide, longest = tris[large], edges[large].argmax(axis=1)
        rows = np.arange(len(wide))
        a, b, c = (wide[rows, (longest + k) % 3] for k in range(3))
        m = (a + b) / 2
        tris = np.concatenate([strips, np.stack([a, m, c], axis=1), np.stack([m, b, c], axis=1)])
        face = np.concatenate([face[thin][of], face[large], face[large]])
    return np.concatenate([*done_t, tris]), np.concatenate([*done_f, face])


def _sliced(tris: np.ndarray, shortest: np.ndarray, count: np.ndarray) -> tuple:
    """Each triangle cut into `count` slices along its two long edges, parallel to its `shortest` (halving its longest
    edge instead leaves slivers thinner each time: a wire's strips came to seven times as many), and the row of
    `tris` each piece is of."""
    of = np.repeat(np.arange(len(tris)), count)
    k = np.arange(len(of)) - np.repeat(np.cumsum(count) - count, count)
    tip, b, c = (tris[of, (shortest[of] + i) % 3] for i in (2, 0, 1))
    near, far = (k / count[of])[:, None], ((k + 1) / count[of])[:, None]
    p, q, r, s = tip + near * (b - tip), tip + far * (b - tip), tip + far * (c - tip), tip + near * (c - tip)
    rest = k > 0  # the slice at the tip is a triangle, the others two each
    return np.concatenate([np.stack([p, q, r], axis=1), np.stack([p, r, s], axis=1)[rest]]), np.concatenate([of, of[rest]])


def matrix(trsf) -> tuple:
    """`trsf` (a `gp_Trsf`, None: none) as `(rotation (3, 3), translation (3,))`."""
    if trsf is None:
        return np.eye(3), np.zeros(3)
    m = np.array([[trsf.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
    return m[:, :3], m[:, 3]


def _seed(tx: _Tree, ty: _Tree, rotation: np.ndarray, shift: np.ndarray) -> float:
    """An upper bound on two trees' distance to start `closest`'s walk from: down both trees by the nearer child
    each time, to two leaves, whose triangles' distance it is."""
    nx = ny = 1
    while nx < tx.width or ny < ty.width:
        if nx < tx.width and (ny >= ty.width or tx.radius[nx] >= ty.radius[ny]):
            kids = tx.centre[2 * nx:2 * nx + 2] @ rotation.T + shift
            nx = 2 * nx + int(np.argmin(np.linalg.norm(kids - ty.centre[ny], axis=1) - tx.radius[2 * nx:2 * nx + 2]))
        else:
            here = tx.centre[nx] @ rotation.T + shift
            ny = 2 * ny + int(np.argmin(np.linalg.norm(ty.centre[2 * ny:2 * ny + 2] - here, axis=1)
                                        - ty.radius[2 * ny:2 * ny + 2]))
    ix = (nx - tx.width) * LEAF + np.repeat(np.arange(LEAF), LEAF)
    iy = (ny - ty.width) * LEAF + np.tile(np.arange(LEAF), LEAF)
    return float(tri_distance(tx.tris[ix] @ rotation.T + shift, ty.tris[iy]).min())


def closest(tx: _Tree, ty: _Tree, rotation: np.ndarray, shift: np.ndarray, band: float = 0.0,
            stop: float | None = None, enough: float = np.inf, budget: int | None = None):
    """`(distance, ix, iy, d)` of two trees' triangles, `tx`'s moved by `rotation` and `shift` into `ty`'s frame: the
    least distance between a triangle of each, and every pair of triangles (`ix`, `iy`: indices into each tree's
    `tris`; `d`: each pair's distance) within `band` of it. With `stop`, the walk ends as soon as a pair of points
    is known to lie within it, giving `(that upper bound, None, None, None)`: the caller wanted only to know the trees
    are farther apart than `stop`. With `enough`, no two nodes whose spheres are farther apart than it are walked: the
    distance given is then the least of `enough` and the triangles', a lower bound still (a caller that asks only
    whether the trees are apart, and by a little, walks none of two parts far from each other). None when the walk
    outgrows `FRONTIER`, or reads more pairs of nodes and of triangles than `budget` (a caller with a quicker way to
    its answer when the trees run close over a wide area)."""
    spent = 0
    nx, ny = np.array([1], dtype=np.int64), np.array([1], dtype=np.int64)
    best = _seed(tx, ty, rotation, shift)
    if stop is not None and best <= stop:
        return best, None, None, None
    capped = False
    leaf_x, leaf_y = [], []
    while len(nx):
        spent += len(nx)
        if budget is not None and spent > budget:
            return None
        cx = tx.centre[nx] @ rotation.T + shift
        rx, ry = tx.radius[nx], ty.radius[ny]
        lower = _norm(cx - ty.centre[ny]) - rx - ry
        # the nodes' points read only where their spheres are within reach of `best` as it stood: a point lies in its
        # sphere, so the nearest two are among those
        keep = lower <= best + band
        if keep.any():
            px, py = nx[keep], ny[keep]
            best = min(best, float(_norm(tx.point[px] @ rotation.T + shift - ty.point[py]).min()))
            if stop is not None and best <= stop:
                return best, None, None, None
            keep &= lower <= best + band
        # a sphere about a long or flat run of triangles reaches far past it, and its box does not
        held = np.flatnonzero(keep)
        lower[held] = np.maximum(lower[held], _box_gap(tx, ty, nx[held], ny[held], rotation, shift))
        keep &= lower <= best + band
        if np.isfinite(enough):
            far = keep & (lower > enough)
            capped = capped or bool(far.any())
            keep &= ~far
        nx, ny, rx, ry = nx[keep], ny[keep], rx[keep], ry[keep]
        ends_x, ends_y = nx >= tx.width, ny >= ty.width
        done = ends_x & ends_y
        if done.any():
            leaf_x.append(nx[done])
            leaf_y.append(ny[done])
            nx, ny, rx, ry, ends_x, ends_y = (a[~done] for a in (nx, ny, rx, ry, ends_x, ends_y))
        split_x = ~ends_x & (ends_y | (rx >= ry))  # the larger sphere of the two is split
        nx = np.concatenate([2 * nx[split_x], 2 * nx[split_x] + 1, nx[~split_x], nx[~split_x]])
        ny = np.concatenate([ny[split_x], ny[split_x], 2 * ny[~split_x], 2 * ny[~split_x] + 1])
        if len(nx) > FRONTIER:
            return None
    if not leaf_x:
        return (min(best, enough), None, None, None) if capped else None
    lx, ly = np.concatenate(leaf_x), np.concatenate(leaf_y)
    if budget is not None and spent + len(lx) * LEAF * LEAF > budget:
        return None
    # the leaves found before `best` fell are read again against it, nearest first, in blocks
    cx = tx.centre[lx] @ rotation.T + shift
    lower = np.linalg.norm(cx - ty.centre[ly], axis=1) - tx.radius[lx] - ty.radius[ly]
    order = np.argsort(lower, kind="stable")
    lx, ly, lower = lx[order], ly[order], lower[order]
    found_x, found_y, found_d = [], [], []
    leaves_x, leaves_y = tx.tris.reshape(tx.width, LEAF, 3, 3), ty.tris.reshape(ty.width, LEAF, 3, 3)
    block = 4096
    for start in range(0, len(lx), block):
        if lower[start] > best + band:
            break
        sel = slice(start, start + block)
        # each leaf's triangles moved once, and each triangle's own sphere first (two farther apart than `best` hold
        # no nearer pair), then the gap along the line of their centroids (any line's is a lower bound)
        xs, ys = leaves_x[lx[sel] - tx.width] @ rotation.T + shift, leaves_y[ly[sel] - ty.width]
        mx, my = _centroids(xs), _centroids(ys)
        rx = tx.reach.reshape(tx.width, LEAF)[lx[sel] - tx.width]
        ry = ty.reach.reshape(ty.width, LEAF)[ly[sel] - ty.width]
        apart = mx[:, :, None, :] - my[:, None, :, :]
        bound = np.sqrt(np.einsum("nijk,nijk->nij", apart, apart)) - rx[:, :, None] - ry[:, None, :]
        pair, i, j = np.nonzero(bound <= best + band + 1e-9)  # a hair over: a point's own sphere is no wider than it
        if not len(pair):
            continue
        ax, by = xs[pair, i], ys[pair, j]
        ix = (lx[sel][pair] - tx.width) * LEAF + i
        iy = (ly[sel][pair] - ty.width) * LEAF + j
        line = (by[:, 0] + by[:, 1] + by[:, 2] - ax[:, 0] - ax[:, 1] - ax[:, 2]) / 3
        line /= np.maximum(_norm(line), 1e-300)[:, None]
        gap = np.einsum("nki,ni->nk", by, line).min(axis=1) - np.einsum("nki,ni->nk", ax, line).max(axis=1)
        near = gap <= best + band
        if not near.any():
            continue
        ix, iy, ax, by = ix[near], iy[near], ax[near], by[near]
        d = tri_distance(ax, by)
        best = min(best, float(d.min()))
        if stop is not None and best <= stop:
            return best, None, None, None
        found_x.append(ix)
        found_y.append(iy)
        found_d.append(d)
    if capped:
        best = min(best, enough)
    if not found_d:
        return (best, None, None, None) if capped else None
    ix, iy, d = np.concatenate(found_x), np.concatenate(found_y), np.concatenate(found_d)
    keep = d <= best + band
    return best, ix[keep], iy[keep], d[keep]


WORK = 20_000_000  # pairs of nodes and triangles `none_meet` reads at most
CHUNK = 20_000  # pairs of nodes it reads at once
LEAVES = 2_000  # pairs of leaves whose triangles it reads at once


def none_meet(tx: _Tree, ty: _Tree, near, meets, work: int = WORK) -> bool:
    """Whether no triangle of `tx` meets one of `ty`, walking the two trees: `near(nx, ny)` flags the pairs of nodes
    that may hold two that do (None: it knows of two, and the walk is over), and `meets(ix, iy)` says whether any of
    the pairs of triangles (indices into each tree's `tris`) cannot be told apart. Depth first, a chunk at a time: a
    pair that runs close over a wide area is read to its end in little memory, and one that meets is done at the
    first two found. False too when it has read `work` pairs: not proved."""
    slots = np.arange(LEAF)
    left = [(np.array([1], dtype=np.int64), np.array([1], dtype=np.int64))]
    while left:
        nx, ny = left.pop()
        if len(nx) > CHUNK:
            left.append((nx[CHUNK:], ny[CHUNK:]))
            nx, ny = nx[:CHUNK], ny[:CHUNK]
        work -= len(nx)
        keep = near(nx, ny)
        if keep is None or work < 0:
            return False
        nx, ny = nx[keep], ny[keep]
        ends_x, ends_y = nx >= tx.width, ny >= ty.width
        done = ends_x & ends_y
        lx, ly = (nx[done] - tx.width) * LEAF, (ny[done] - ty.width) * LEAF
        for k in range(0, len(lx), LEAVES):
            ix, iy = np.broadcast_arrays(lx[k:k + LEAVES, None, None] + slots[:, None],
                                         ly[k:k + LEAVES, None, None] + slots)
            work -= ix.size
            if work < 0 or meets(ix.ravel(), iy.ravel()):
                return False
        nx, ny, ends_x, ends_y = (a[~done] for a in (nx, ny, ends_x, ends_y))
        split_x = ~ends_x & (ends_y | (tx.radius[nx] >= ty.radius[ny]))  # the larger sphere of the two is split
        if len(nx):
            left.append((np.concatenate([2 * nx[split_x], 2 * nx[split_x] + 1, nx[~split_x], nx[~split_x]]),
                         np.concatenate([ny[split_x], ny[split_x], 2 * ny[~split_x], 2 * ny[~split_x] + 1])))
    return True


def _box_gap(tx: _Tree, ty: _Tree, nx: np.ndarray, ny: np.ndarray, rotation: np.ndarray, shift: np.ndarray):
    """The gap between each node `nx`'s box, moved, and its node `ny`'s: a lower bound of their triangles' distance."""
    apart = np.abs(tx.centre[nx] @ rotation.T + shift - ty.centre[ny])
    return _norm(np.maximum(apart - tx.half[nx] @ np.abs(rotation).T - ty.half[ny], 0.0))


def _centroids(tris: np.ndarray) -> np.ndarray:
    """Each triangle's centroid ((..., 3, 3) to (..., 3))."""
    return (tris[..., 0, :] + tris[..., 1, :] + tris[..., 2, :]) / 3


def _reaches(tris: np.ndarray, mid: np.ndarray) -> np.ndarray:
    """Each triangle's farthest vertex from `mid` (its centroid): the radius of a sphere about it that holds it."""
    far = [np.einsum("...i,...i->...", tris[..., k, :] - mid, tris[..., k, :] - mid) for k in range(3)]
    return np.sqrt(np.maximum(np.maximum(far[0], far[1]), far[2]))


def _square(v: np.ndarray) -> np.ndarray:
    """The squared length of each row of `v` ((n, 3)), summed in order (as `np.linalg.norm` sums it)."""
    return v[:, 0] * v[:, 0] + v[:, 1] * v[:, 1] + v[:, 2] * v[:, 2]


def _norm(v: np.ndarray) -> np.ndarray:
    """The length of each row of `v` ((n, 3))."""
    return np.sqrt(np.einsum("ni,ni->n", v, v))


def _dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def _segments(p, u, q, v):
    """The squared distance between the segments `p` + s·`u` and `q` + t·`v` (s, t in [0, 1]; (..., 3) arrays)."""
    w = p - q
    a, b, c, d, e = _dot(u, u), _dot(u, v), _dot(v, v), _dot(u, w), _dot(v, w)
    tiny = 1e-18
    den = a * c - b * b
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(den > tiny * a * c + 1e-300, np.clip((b * e - c * d) / np.where(den == 0, 1, den), 0.0, 1.0), 0.0)
        t = (b * s + e) / np.where(c > tiny, c, 1)
        t = np.where(c > tiny, t, 0.0)
        s = np.where(t < 0, np.clip(-d / np.where(a > tiny, a, 1), 0.0, 1.0),
                     np.where(t > 1, np.clip((b - d) / np.where(a > tiny, a, 1), 0.0, 1.0), s))
        # the second no longer than a point (a triangle halved down to nothing): the first's nearest to it
        s = np.where(c > tiny, s, np.clip(-d / np.where(a > tiny, a, 1), 0.0, 1.0))
        s = np.where(a > tiny, s, 0.0)
        t = np.clip(t, 0.0, 1.0)
    gap = w + s[..., None] * u - t[..., None] * v
    return _dot(gap, gap)


def _point_triangle(p, a, b, c):
    """The squared distance from each point `p` to its triangle `a`, `b`, `c` ((..., 3) arrays): the point's foot on
    the triangle's plane where it falls inside, else the nearest of its edges (which `_segments` reads): so only the
    feet inside count here, the rest infinite."""
    ab, ac = b - a, c - a
    n = np.cross(ab, ac)
    nn = _dot(n, n)
    ap = p - a
    with np.errstate(divide="ignore", invalid="ignore"):
        safe = np.where(nn > 1e-300, nn, 1)
        u = _dot(np.cross(ap, ac), n) / safe  # the foot as a + u·ab + v·ac, with signs folded in below
        v = _dot(np.cross(ab, ap), n) / safe
        h = _dot(ap, n)
        inside = (nn > 1e-300) & (u >= 0) & (v >= 0) & (u + v <= 1)
        return np.where(inside, h * h / safe, np.inf)


def _pierces(p, d, a, b, c):
    """Whether each segment `p` + s·`d` (s in [0, 1]) passes through its triangle `a`, `b`, `c`."""
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    det = _dot(e1, h)
    with np.errstate(divide="ignore", invalid="ignore"):
        ok = np.abs(det) > 1e-14 * np.sqrt(_dot(e1, e1) * _dot(e2, e2) * _dot(d, d) + 1e-300)
        inv = 1.0 / np.where(ok, det, 1)
        s = p - a
        u = _dot(s, h) * inv
        q = np.cross(s, e1)
        v = _dot(d, q) * inv
        t = _dot(e2, q) * inv
    return ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)


def tri_distance(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The distance between each triangle of `a` and its triangle of `b` ((n, 3, 3) arrays), 0 where they cross: the
    least of their edges' distances (each of one against each of the other), of each vertex's from the other's face
    where its foot falls inside it, and 0 where an edge of one passes through the other."""
    ea = np.roll(a, -1, axis=1) - a  # (n, 3, 3): edge i from vertex i
    eb = np.roll(b, -1, axis=1) - b
    best = _segments(a[:, :, None, :], ea[:, :, None, :], b[:, None, :, :], eb[:, None, :, :]).min(axis=(1, 2))
    for p, t in ((a, b), (b, a)):
        d = _point_triangle(p, t[:, None, 0, :], t[:, None, 1, :], t[:, None, 2, :]).min(axis=1)
        best = np.minimum(best, d)
    crossed = np.zeros(len(a), dtype=bool)
    for p, e, t in ((a, ea, b), (b, eb, a)):
        crossed |= _pierces(p, e, t[:, None, 0, :], t[:, None, 1, :], t[:, None, 2, :]).any(axis=1)
    return np.where(crossed, 0.0, np.sqrt(np.maximum(best, 0.0)))


def _relative(tx, ty) -> tuple:
    """`(rotation, shift)` taking a unit moved by `tx` into the frame of one moved by `ty` (`gp_Trsf`s, None: none)."""
    if ty is None:
        return matrix(tx)
    back = ty.Inverted()
    return matrix(back if tx is None else back.Multiplied(tx))


ENOUGH = 0.5  # mm: `apart` proves a pair this far past `clear` at most, and walks no two nodes farther apart


WALK = 300_000  # pairs of nodes and triangles `apart` reads at most: past it the meshes do not say, and OCCT does
# (two plates a millimetre apart over their whole faces: seconds of spheres that prove nothing, against OCCT's few
# analytic faces in a millisecond; a belt's band against a bearing 85mm off is a few thousand pairs)


WORTH = 48  # faces, of the two units together, from which the mesh tier is read before OCCT's extrema


def worth(ux, uy) -> bool:
    """Whether a pair's mesh is worth reading before its exact distance: OCCT reads a few analytic faces in a
    millisecond or two, quicker than any walk of two trees; a casting's or a toothed wheel's take a second."""
    return len(ux.faces) + len(uy.faces) >= WORTH


def apart(ux, uy, tx, ty, clear: float, whole: bool = False, spent: list | None = None) -> float | None:
    """A lower bound on two units' distance, each moved (`tx`, `ty`: `gp_Trsf`s, None: as placed), when it is past
    `clear`: their triangles' distance (or `ENOUGH` past what proves them apart, when they are farther; with `whole`,
    their distance however far) less each mesh's `slack`, and neither with a point inside the other
    (`_Unit.holds`: one wholly inside the other has faces apart). None when the meshes cannot say: one has none, or
    the bound is not past `clear` (the pair is then read exactly), or the walk ran out of `WALK` (`spent`, when
    given, then gains a True: the pair runs close over a wide area, and will at its next pose too)."""
    mx, my = mesh_of(ux), mesh_of(uy)
    if mx is None or my is None:
        return None
    slack = mx.slack + my.slack
    stop = clear + slack
    found = closest(mx, my, *_relative(tx, ty), stop=stop, enough=np.inf if whole else stop + ENOUGH, budget=WALK)
    if found is None and spent is not None:
        spent.append(True)
    if found is None or found[0] <= stop:
        return None
    bound = found[0] - slack
    px = ux.points if tx is None else [p.Transformed(tx) for p in ux.points]
    py = uy.points if ty is None else [p.Transformed(ty) for p in uy.points]
    if uy.holds(px, ty) or ux.holds(py, tx):
        return None
    return bound
