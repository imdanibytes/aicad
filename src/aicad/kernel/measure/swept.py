"""A rigid pair proved apart over a stretch of a sweep, or all of it, by its own relative motion on the mesh tier's
trees (`measure.triangles`; sweep speed, issue #29). The sweep's older bound moves every point of both units at the unit's
fastest (`sweep._pair_scale`), so a rod's eye 1.5mm round its pin, which only turns about that pin, was bisected
thousands of times. Here the pair is seen from one of its units (`Relative`: the other's poses in its frame, read
from the sweep at `FINE` points a step and wherever it is asked), and each sphere of the other's tree is bounded by
how far its own points move there:

- **the path bound**: a sphere's points move no farther from where they are at an interval's middle than its centre's
  path to either end plus its radius times the turn (`Relative.reach`: chords between the poses read, `MARGIN` over, as
  `mech.Linkage.rates` reads a link's rate). Two spheres farther apart than that, less their radii, never meet in the
  interval;
- **the envelope bound**, when the relative motion is a turn about one axis or a shift along one line throughout
  (`Relative.kind`: a journal in its bearing, a carriage on its rail, whatever else moves around them): a turn keeps
  each point's distance from the axis and its place along it, a shift its place across the line, so two shapes apart
  in those coordinates are apart at every pose, for the whole sweep at once (`mech.Spin`'s revolved envelope, for
  any pair).

`Kept` finds the triangles of each unit the envelope bound cannot keep apart from the other's (none: the pair is
clear for the whole sweep); `apart_over` walks the two trees for those alone with the path bound, down to the
triangles, and says whether every pair of them is proved apart over an interval. A pair it cannot prove is bisected
and read as before; it never says a pair touches."""
import math

import numpy as np

from aicad.kernel.measure import triangles
from aicad.kernel.measure.triangles import LEAF, SLACK, _Tree, tri_distance

FINE = 16  # poses read between two steps of a sweep for a pair's relative motion
MARGIN = 1.25  # a path read as chords between poses is taken this many times over (`mech.linkage.RATE_MARGIN`)
SAME = 1e-7  # mm, and rad: two poses this close are one; an axis or a line this true is one
FRONTIER = 60_000  # node pairs at one level past which `apart_over` gives up (not proved: the pair is bisected)
EXACT = 400_000  # triangle pairs past which it gives up
CROSSING = 5_000_000  # pairs of nodes and triangles `Kept._crossing` reads at most
BATCH = 1024  # pairs of leaves `Kept._crossing` reads at once


def _turn(rotation: np.ndarray) -> float:
    """The angle (rad) a rotation matrix turns by."""
    return math.acos(max(-1.0, min(1.0, (float(np.trace(rotation)) - 1.0) / 2.0)))


class Relative:
    """One unit's poses in the other's frame over a sweep: `at(t)` gives `(rotation, shift)` taking the first unit's
    points as placed to where they are at t, seen from the second as placed (`pose(t)`: the sweep's `(tx, ty)` there).
    `kind` is what the poses at the steps and `FINE` points between show of the whole sweep: `"fixed"` (the two move
    as one), `"turn"` (about the line `origin`, `axis`, both in the second's frame), `"slide"` (along `axis`) or
    `"free"`."""

    def __init__(self, pose, ts):
        self._pose, self._memo = pose, {}
        grid = [ts[0]]
        for a, b in zip(ts, ts[1:]):
            grid += [a + (b - a) * k / FINE for k in range(1, FINE)] + [b]
        self.grid = np.array(grid)
        self.kind, self.origin, self.axis = self._classify()

    def at(self, t: float) -> tuple:
        hit = self._memo.get(t)
        if hit is None:
            hit = self._memo[t] = triangles._relative(*self._pose(t))
        return hit

    def _classify(self) -> tuple:
        r0, s0 = self.at(float(self.grid[0]))
        steps = []  # each pose as a move from the first: (rotation, shift)
        for t in self.grid[1:]:
            r, s = self.at(float(t))
            e = r @ r0.T
            steps.append((e, s - e @ s0))
        turns = [_turn(e) for e, _ in steps]
        shifts = [float(np.linalg.norm(d)) for _, d in steps]
        if max(turns) <= SAME and max(shifts) <= SAME:
            return "fixed", None, None
        if max(turns) <= SAME:  # a shift along one line
            k = int(np.argmax(shifts))
            line = steps[k][1] / shifts[k]
            if all(float(np.linalg.norm(d - (d @ line) * line)) <= SAME for _, d in steps):
                return "slide", None, line
            return "free", None, None
        # a turn about one axis: the axis of the pose turned most (but not a half turn, whose axis is read badly)
        usable = [k for k, a in enumerate(turns) if SAME < a < math.pi - 1e-3]
        if not usable:
            return "free", None, None
        k = max(usable, key=lambda k: math.sin(turns[k]))
        e, d = steps[k]
        axis = np.array([e[2, 1] - e[1, 2], e[0, 2] - e[2, 0], e[1, 0] - e[0, 1]])
        axis /= np.linalg.norm(axis)
        if abs(float(d @ axis)) > SAME:
            return "free", None, None
        # a point the turn keeps: (I - e) o = d, the least one (across the axis)
        origin = np.linalg.lstsq(np.eye(3) - e, d, rcond=None)[0]
        origin = origin - (origin @ axis) * axis
        far = 1.0 + float(np.linalg.norm(origin))
        for e, d in steps:
            if float(np.linalg.norm(e @ axis - axis)) > SAME or float(np.linalg.norm(e @ origin + d - origin)) > SAME * far:
                return "free", None, None
        return "turn", origin, axis

    def reach(self, t0: float, t1: float, centre: np.ndarray, radius: np.ndarray) -> np.ndarray:
        """How far the points of each sphere (`centre`: (n, 3), where it is at the interval's middle, in the second's
        frame; `radius`: (n,)) get from there over [t0, t1], at most: the centre's path to either end, as chords
        through the poses read (the ends, the middle and the grid's between), plus the radius times the turn along
        it, `MARGIN` over."""
        tm = (t0 + t1) / 2
        rm, sm = self.at(tm)
        inside = self.grid[(self.grid > t0) & (self.grid < t1)]
        most = np.zeros(len(centre))
        for side in (sorted({t0, *(float(t) for t in inside if t < tm)}, reverse=True),
                     sorted({*(float(t) for t in inside if t > tm), t1})):
            path = np.zeros(len(centre))
            turn = 0.0
            here, r_here = centre, rm
            for t in side:
                r, s = self.at(t)
                e = r @ rm.T  # from the middle's pose to t's
                there = centre @ e.T + (s - e @ sm)
                path += np.linalg.norm(there - here, axis=1)
                turn += _turn(r @ r_here.T)
                here, r_here = there, r
            most = np.maximum(most, path + radius * turn)
        return MARGIN * most


def _round(points: np.ndarray, origin: np.ndarray, axis: np.ndarray) -> tuple:
    """`(rho, z, across)`: each point's distance from the line `origin`, `axis`, its place along it, and its vector
    across it."""
    off = points - origin
    z = off @ axis
    across = off - z[..., None] * axis
    return np.linalg.norm(across, axis=-1), z, across


def _ring(tris: np.ndarray, origin: np.ndarray, axis: np.ndarray) -> np.ndarray:
    """Each triangle's `(least rho, most rho, least z, most z)` about the line: the box of its revolved envelope in
    the half-plane through the axis. Its least distance from the axis is its edges' (each a segment seen along the
    axis), or 0 when the axis passes through it."""
    rho, z, across = _round(tris, origin, axis)
    nxt = np.roll(across, -1, axis=1)
    edge = nxt - across
    length = np.einsum("...i,...i->...", edge, edge)
    along = np.clip(-np.einsum("...i,...i->...", across, edge) / np.where(length > 1e-300, length, 1), 0.0, 1.0)
    foot = across + along[..., None] * edge
    least = np.linalg.norm(foot, axis=-1).min(axis=1)
    side = np.cross(across, nxt) @ axis
    through = (side >= 0).all(axis=1) | (side <= 0).all(axis=1)
    through &= np.abs(side).sum(axis=1) > 1e-12  # a triangle seen edge on holds the axis only at an edge: its foot
    least = np.where(through, 0.0, least)
    return np.stack([least, rho.max(axis=1), z.min(axis=1), z.max(axis=1)], axis=1)


def _boxes_apart(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The distance between each two boxes `(lo0, hi0, lo1, hi1)` of `a` and `b`, in the plane."""
    d0 = np.maximum(np.maximum(a[:, 0] - b[:, 1], b[:, 0] - a[:, 1]), 0.0)
    d1 = np.maximum(np.maximum(a[:, 2] - b[:, 3], b[:, 2] - a[:, 3]), 0.0)
    return np.hypot(d0, d1)


GRID = 1536  # cells along the longer side of an envelope's raster
CELL = 0.25  # mm: its cells are no finer


class Kept:
    """A pair's trees with what its relative motion keeps (`Relative.kind`). About a turn's axis a triangle keeps its
    ring (`_ring`: its box in distance from the axis and place along it); across a slide's line, its shadow's box on
    the plane square to it. Two triangles whose boxes there are apart never meet, at any pose. Each unit's boxes are
    drawn on one raster of that plane, and a triangle is `open` when its box, grown by `need` (and a cell), reaches a
    cell the other unit's boxes cover: only two open triangles can ever come within `need`, so `open_x` and `open_y`
    (per triangle) and `some_x`, `some_y` (per node: any open triangle below it) leave the walk only those. With no
    such motion (`kind` None) a triangle is open when the one unit's sweep through the other brings it near one of
    the other's (`_swept_open`). The first unit's are read at one pose (any: the motion keeps them), in the second's
    frame."""

    def __init__(self, tx: _Tree, ty: _Tree, relative: Relative, need: float):
        self.tx, self.ty, self.relative, self.need = tx, ty, relative, need
        self.kind = relative.kind if relative.kind in ("turn", "slide") else None
        if self.kind is None:
            self.open_x, self.open_y = _swept_open(tx, ty, relative, need)
        else:
            rotation, shift = relative.at(float(relative.grid[0]))
            moved = tx.tris @ rotation.T + shift
            if self.kind == "turn":
                self.box_x = _ring(moved, relative.origin, relative.axis)
                self.box_y = _ring(ty.tris, relative.origin, relative.axis)
            else:
                basis = _across(relative.axis)
                self.box_x, self.box_y = _shadow(moved, basis), _shadow(ty.tris, basis)
            self.open_x, self.open_y = _open(self.box_x, self.box_y, need)
            if self.open_x.any() and self.open_y.any():
                if self.kind == "slide":
                    self._shadows = (moved @ basis.T, ty.tris @ basis.T)
                self.open_x, self.open_y = self._crossing()
        self.some_x, self.some_y = _below(tx, self.open_x), _below(ty, self.open_y)
        self.clear = not self.open_x.any() or not self.open_y.any()  # apart at every pose, by the envelopes alone

    def triangles(self, ix: np.ndarray, iy: np.ndarray) -> np.ndarray:
        """Whether each two triangles may come within `need` at some pose: both open, their boxes within it (a
        slide's: their shadows themselves)."""
        both = self.open_x[ix] & self.open_y[iy]
        if self.kind is not None:
            both[both] = _boxes_apart(self.box_x[ix[both]], self.box_y[iy[both]]) <= self.need
        if self.kind == "slide" and both.any():
            both[both] = _flat_within(self._shadows[0][ix[both]], self._shadows[1][iy[both]], self.need)
        return both

    def _crossing(self) -> tuple:
        """The raster's open triangles read again, each against the other unit's open ones: those whose boxes lie
        within `need` of one (the raster grows a box by a cell too), a slide's by their shadows themselves, not the
        shadows' boxes (a disc's fan of triangles has boxes past its rim). Found by a walk of the two trees in what
        the motion keeps (a sphere's shadow across a slide's line, or its points' distances from a turn's axis and
        places along it, lie in a disc of its radius)."""
        tx, ty = self.tx, self.ty
        some_x, some_y = _below(tx, self.open_x), _below(ty, self.open_y)
        rotation, shift = self.relative.at(float(self.relative.grid[0]))
        if self.kind == "slide":
            basis = _across(self.relative.axis)
            cx, cy = (tx.centre @ rotation.T + shift) @ basis.T, ty.centre @ basis.T
        else:
            o, a = self.relative.origin, self.relative.axis
            cx = np.stack(_round(tx.centre @ rotation.T + shift, o, a)[:2], axis=1)
            cy = np.stack(_round(ty.centre, o, a)[:2], axis=1)
        nx, ny = np.array([1], dtype=np.int64), np.array([1], dtype=np.int64)
        open_x, open_y = np.zeros_like(self.open_x), np.zeros_like(self.open_y)
        slots = np.arange(LEAF)
        spent = 0
        while len(nx):
            spent += len(nx)
            if spent > CROSSING:  # two plates face to face: all of both open, and the boxes' answer stands
                return self.open_x, self.open_y
            rx, ry = tx.radius[nx], ty.radius[ny]
            keep = (np.linalg.norm(cx[nx] - cy[ny], axis=1) - rx - ry <= self.need) & some_x[nx] & some_y[ny]
            nx, ny, rx, ry = nx[keep], ny[keep], rx[keep], ry[keep]
            ends_x, ends_y = nx >= tx.width, ny >= ty.width
            done = ends_x & ends_y
            if done.any():
                spent += int(done.sum()) * LEAF * LEAF
                if spent > CROSSING:
                    return self.open_x, self.open_y
                lx, ly = nx[done], ny[done]
                for start in range(0, len(lx), BATCH):  # in batches: a pair whose two are both open by now is skipped
                    ix = ((lx[start:start + BATCH] - tx.width) * LEAF)[:, None, None] + slots[None, :, None]
                    iy = ((ly[start:start + BATCH] - ty.width) * LEAF)[:, None, None] + slots[None, None, :]
                    ix, iy = (a.ravel() for a in np.broadcast_arrays(ix, iy))
                    both = self.open_x[ix] & self.open_y[iy] & ~(open_x[ix] & open_y[iy])
                    both[both] = _boxes_apart(self.box_x[ix[both]], self.box_y[iy[both]]) <= self.need
                    if self.kind == "slide":
                        both[both] = _flat_within(self._shadows[0][ix[both]], self._shadows[1][iy[both]], self.need)
                    open_x[ix[both]] = True
                    open_y[iy[both]] = True
                nx, ny, rx, ry, ends_x, ends_y = (a[~done] for a in (nx, ny, rx, ry, ends_x, ends_y))
            split_x = ~ends_x & (ends_y | (rx >= ry))
            nx = np.concatenate([2 * nx[split_x], 2 * nx[split_x] + 1, nx[~split_x], nx[~split_x]])
            ny = np.concatenate([ny[split_x], ny[split_x], 2 * ny[~split_x], 2 * ny[~split_x] + 1])
        return open_x, open_y


def _flat_within(a: np.ndarray, b: np.ndarray, need: float) -> np.ndarray:
    """Whether each two triangles in the plane ((n, 3, 2) arrays) lie within `need` of each other, as
    their distance in space (`triangles.tri_distance`, at z = 0) says, read in the plane: two triangles apart are
    nearest at a vertex of one (to an edge of the other), and two that overlap have an edge of each crossing or a
    vertex of one inside the other."""
    ea, eb = np.roll(a, -1, axis=1) - a, np.roll(b, -1, axis=1) - b  # edge i from vertex i
    reach = need * need
    near = (_vertex_edge(a, b, eb) <= reach) | (_vertex_edge(b, a, ea) <= reach)
    rest = ~near
    if rest.any():
        near[rest] = _overlap(a[rest], ea[rest], b[rest], eb[rest])
    return near


def _cross2(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]


def _vertex_edge(p: np.ndarray, q: np.ndarray, e: np.ndarray) -> np.ndarray:
    """The least squared distance from a vertex of each `p` to an edge of its `q` (`q` + s·`e`, s in [0, 1])."""
    w = p[:, :, None, :] - q[:, None, :, :]  # (n, vertex, edge, 2)
    long = np.einsum("nki,nki->nk", e, e)[:, None, :]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(long > 0, np.clip(np.einsum("nvki,nki->nvk", w, e) / np.where(long > 0, long, 1), 0.0, 1.0), 0.0)
    gap = w - s[..., None] * e[:, None, :, :]
    return np.einsum("nvki,nvki->nvk", gap, gap).min(axis=(1, 2))


def _overlap(a: np.ndarray, ea: np.ndarray, b: np.ndarray, eb: np.ndarray) -> np.ndarray:
    """Whether each two triangles in the plane overlap: an edge of each crossing, or a vertex of one inside the other
    (one wholly inside the other)."""
    r, s = ea[:, :, None, :], eb[:, None, :, :]
    w = b[:, None, :, :] - a[:, :, None, :]
    den = _cross2(r, s)
    with np.errstate(divide="ignore", invalid="ignore"):
        t, u = _cross2(w, s) / den, _cross2(w, r) / den
    crossed = ((den != 0) & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1)).any(axis=(1, 2))
    return crossed | _inside(b, a, ea) | _inside(a, b, eb)


def _inside(p: np.ndarray, q: np.ndarray, e: np.ndarray) -> np.ndarray:
    """Whether a vertex of each `p` lies inside its triangle `q` (edges `e`), which has an area."""
    side = _cross2(e[:, None, :, :], p[:, :, None, :] - q[:, None, :, :])  # (n, vertex, edge)
    area = _cross2(e[:, 0], e[:, 1]) != 0
    return area & (((side >= 0).all(axis=2)) | ((side <= 0).all(axis=2))).any(axis=1)


def _across(axis: np.ndarray) -> np.ndarray:
    """Two unit directions square to `axis` and to each other, as rows."""
    seed = np.eye(3)[int(np.argmin(np.abs(axis)))]
    e1 = np.cross(axis, seed)
    e1 /= np.linalg.norm(e1)
    return np.array([e1, np.cross(axis, e1)])


def _shadow(tris: np.ndarray, basis: np.ndarray) -> np.ndarray:
    """Each triangle's box `(lo0, hi0, lo1, hi1)` in the plane of `basis`' two directions."""
    flat = tris @ basis.T
    return np.stack([flat[..., 0].min(axis=1), flat[..., 0].max(axis=1),
                     flat[..., 1].min(axis=1), flat[..., 1].max(axis=1)], axis=1)


def _open(bx: np.ndarray, by: np.ndarray, need: float) -> tuple:
    """`(open_x, open_y)`: the boxes of each set that reach, grown by `need` and a cell, a raster cell one of the
    other set's covers. Two boxes within `need` of each other are both open."""
    lo = np.minimum(bx[:, [0, 2]].min(axis=0), by[:, [0, 2]].min(axis=0))
    hi = np.maximum(bx[:, [1, 3]].max(axis=0), by[:, [1, 3]].max(axis=0))
    cell = max(CELL, float((hi - lo).max()) / GRID)
    shape = np.floor((hi - lo) / cell).astype(int) + 2
    grow = need + cell

    def cells(b, pad):
        i0 = np.clip(np.floor((b[:, 0] - pad - lo[0]) / cell).astype(int), 0, shape[0] - 1)
        i1 = np.clip(np.floor((b[:, 1] + pad - lo[0]) / cell).astype(int), 0, shape[0] - 1)
        j0 = np.clip(np.floor((b[:, 2] - pad - lo[1]) / cell).astype(int), 0, shape[1] - 1)
        j1 = np.clip(np.floor((b[:, 3] + pad - lo[1]) / cell).astype(int), 0, shape[1] - 1)
        return i0, i1, j0, j1

    def covered(b):  # the summed table of the cells the boxes cover: any box over a cell range is one lookup
        i0, i1, j0, j1 = cells(b, 0.0)
        mark = np.zeros((shape[0] + 1, shape[1] + 1))
        np.add.at(mark, (i0, j0), 1)
        np.add.at(mark, (i1 + 1, j0), -1)
        np.add.at(mark, (i0, j1 + 1), -1)
        np.add.at(mark, (i1 + 1, j1 + 1), 1)
        on = (mark.cumsum(axis=0).cumsum(axis=1)[:-1, :-1] > 0.5).astype(np.int64)
        table = np.zeros((shape[0] + 1, shape[1] + 1), dtype=np.int64)
        table[1:, 1:] = on.cumsum(axis=0).cumsum(axis=1)
        return table

    def reaches(b, table):
        i0, i1, j0, j1 = cells(b, grow)
        return table[i1 + 1, j1 + 1] - table[i0, j1 + 1] - table[i1 + 1, j0] + table[i0, j0] > 0

    return reaches(bx, covered(by)), reaches(by, covered(bx))


STEP = 2.0  # mm: a free motion's sweep is read at poses no point of the mover travels farther than this between
POSES = 6000  # poses at most: a longer sweep is read at wider steps (its triangles kept open farther from it)
ROOM = 2.0  # mm: the cells of a free motion's grid are no finer
CELLS = 160  # cells along the longest side of that grid
BLOCK = 2_000_000  # spheres read at once (a pose's, times the poses)
SPHERES = 40_000_000  # triangles times poses past which a leaf's triangles are read as one sphere


def _table(on: np.ndarray) -> np.ndarray:
    """The summed table of a 3D grid of flags: any flag in a box of cells is eight lookups (`_any`)."""
    table = np.zeros(tuple(n + 1 for n in on.shape), dtype=np.int64)
    table[1:, 1:, 1:] = on.astype(np.int64).cumsum(axis=0).cumsum(axis=1).cumsum(axis=2)
    return table


def _any(table: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Whether any cell from `lo` to `hi` ((..., 3) indices, both ends in) has its flag set."""
    a0, a1, a2 = lo[..., 0], lo[..., 1], lo[..., 2]
    b0, b1, b2 = hi[..., 0] + 1, hi[..., 1] + 1, hi[..., 2] + 1
    return (table[b0, b1, b2] - table[a0, b1, b2] - table[b0, a1, b2] - table[b0, b1, a2]
            + table[a0, a1, b2] + table[a0, b1, a2] + table[b0, a1, a2] - table[a0, a1, a2]) > 0


def _swept_open(tx: _Tree, ty: _Tree, relative: Relative, need: float) -> tuple:
    """`(open_x, open_y)` of a pair on a free motion (neither a turn nor a slide: a rod seen from the block): the
    triangles of each that come within `need` of one of the other's at some pose, and some more, never fewer. The
    unit with fewer triangles is swept through the other, as placed: read at poses (`_sweep`), each of its
    triangles a sphere there, grown by `need` and by half its travel between two poses, `MARGIN` over (where its
    points can be between them). First at the sweep's own poses (`Relative.grid`): a pair that passes nowhere near
    is done. Then, where it was near, at poses spaced so that no point travels more than `STEP` between two (a rigid
    move's farthest-moved point of a box is a corner of it)."""
    swap = tx.count > ty.count
    mover, static = (ty, tx) if swap else (tx, ty)
    corners = mover.centre[1] + (np.array(list(np.ndindex(2, 2, 2))) * 2.0 - 1.0) * mover.radius[1]

    def placed(t: float) -> tuple:  # the mover's points in the static's frame: p -> p @ a.T + b
        rotation, shift = relative.at(t)
        return (rotation.T, -rotation.T @ shift) if swap else (rotation, shift)

    def travel(p, q) -> float:
        return float(np.linalg.norm((corners @ p[0].T + p[1]) - (corners @ q[0].T + q[1]), axis=1).max())

    grid = _Grid(static)
    ts = [float(t) for t in relative.grid]
    poses = [placed(t) for t in ts]
    gaps = [travel(p, q) for p, q in zip(poses, poses[1:])]
    open_m, open_s, near = _sweep(mover, grid, poses, need + MARGIN * max(gaps, default=0.0) / 2)
    if near.any() and max(gaps, default=0.0) > STEP:
        # finer, between the poses it was near at: a pose it is near at lies next to one of those
        spans = [k for k in range(len(gaps)) if near[k] or near[k + 1]]
        scale = max(1.0, sum(math.ceil(gaps[k] / STEP) for k in spans) / POSES)
        fine, most = [], 0.0
        for k in spans:
            n = max(1, math.ceil(gaps[k] / (STEP * scale)))
            run = [placed(ts[k] + (ts[k + 1] - ts[k]) * i / n) for i in range(n + 1)]
            most = max(most, max(travel(p, q) for p, q in zip(run, run[1:])))
            fine += run
        open_m, open_s, _ = _sweep(mover, grid, fine, need + MARGIN * most / 2)
    return (open_s, open_m) if swap else (open_m, open_s)


class _Grid:
    """A tree's triangles, as placed, on a grid of cells: `table`, the summed table of the cells a triangle's box
    covers."""

    def __init__(self, tree: _Tree):
        self.tree = tree
        self.tri_lo, self.tri_hi = tree.tris.min(axis=1), tree.tris.max(axis=1)
        self.lo, self.hi = self.tri_lo.min(axis=0), self.tri_hi.max(axis=0)
        self.cell = max(ROOM, float((self.hi - self.lo).max()) / CELLS)
        self.shape = np.floor((self.hi - self.lo) / self.cell).astype(int) + 1
        covered = np.zeros(tuple(self.shape + 1), dtype=np.int32)
        a, b = self.cells(self.tri_lo), self.cells(self.tri_hi) + 1
        for corner in np.ndindex(2, 2, 2):
            at = np.where(np.array(corner, dtype=bool), b, a)
            np.add.at(covered, (at[:, 0], at[:, 1], at[:, 2]), -1 if sum(corner) % 2 else 1)
        self.table = _table(covered.cumsum(axis=0).cumsum(axis=1).cumsum(axis=2)[:-1, :-1, :-1] > 0)

    def cells(self, points: np.ndarray) -> np.ndarray:
        """The cell of each point, one off the grid its nearest."""
        return np.clip(np.floor((points - self.lo) / self.cell).astype(np.int64), 0, self.shape - 1)


def _sweep(mover: _Tree, grid: _Grid, poses: list, reach: float) -> tuple:
    """`(open_m, open_s, near)`: the mover's triangles whose sphere's box, grown by `reach`, reaches a cell of `grid`
    one of its triangles covers, at one of `poses` (each `(a, b)`: the mover's points p there are p @ a.T + b); the
    grid's triangles whose boxes, grown as much, reach a cell that holds such a sphere's centre; and the poses at
    which any does. Down the mover's tree (its spheres, level by level), so a rod that passes nowhere near a bolt
    reads a handful of spheres."""
    turn, shift = np.array([p[0] for p in poses]), np.array([p[1] for p in poses])
    lo, hi, cell = grid.lo, grid.hi, grid.cell

    def moved(centre: np.ndarray, pick: np.ndarray) -> np.ndarray:
        return np.einsum("ni,pji->pnj", centre, turn[pick]) + shift[pick][:, None, :]

    def near(centre: np.ndarray, radius: np.ndarray, at: np.ndarray) -> np.ndarray:
        """(poses of `at`, spheres): whether each sphere's box reaches a covered cell there (one off the grid: none)."""
        out = np.zeros((len(at), len(centre)), dtype=bool)
        block = max(1, BLOCK // max(1, len(centre)))
        grow = (radius + reach)[None, :, None]
        for start in range(0, len(at), block):
            there = moved(centre, at[start:start + block])
            inside = ((there + grow >= lo) & (there - grow <= hi)).all(axis=2)
            out[start:start + block] = inside & _any(grid.table, grid.cells(there - grow), grid.cells(there + grow))
        return out

    alive, at = np.array([1], dtype=np.int64), np.arange(len(poses))
    while len(alive) and len(at):
        hit = near(mover.centre[alive], mover.radius[alive], at)
        alive, at = alive[hit.any(axis=0)], at[hit.any(axis=1)]
        if not len(alive) or alive[0] >= mover.width:
            break
        alive = np.sort(np.concatenate([2 * alive, 2 * alive + 1]))
    open_m, open_s = np.zeros(len(mover.tris), dtype=bool), np.zeros(len(grid.tree.tris), dtype=bool)
    was = np.zeros(len(poses), dtype=bool)
    if not len(alive) or not len(at):
        return open_m, open_s, was
    was[at] = True
    index = (((alive - mover.width) * LEAF)[:, None] + np.arange(LEAF)[None, :])
    if index.size * len(at) <= SPHERES:  # each triangle its own sphere
        index = index.reshape(-1, 1)
        tris = mover.tris[index[:, 0]]
        centre = tris.mean(axis=1)
        radius = np.linalg.norm(tris - centre[:, None, :], axis=2).max(axis=1)
    else:  # too many to read one by one: a leaf's triangles as one, its sphere theirs
        centre, radius = mover.centre[alive], mover.radius[alive]
    hit = near(centre, radius, at)
    open_m[index[hit.any(axis=0)].ravel()] = True
    held = np.zeros(tuple(grid.shape), dtype=bool)  # the cells that hold an open sphere's centre at a pose it is near
    most = float(radius.max()) + reach
    block = max(1, BLOCK // max(1, len(centre)))
    for start in range(0, len(at), block):
        where = moved(centre, at[start:start + block])[hit[start:start + block]]
        where = grid.cells(where[((where >= lo - most) & (where <= hi + most)).all(axis=1)])
        held[where[:, 0], where[:, 1], where[:, 2]] = True
    # a centre off the grid is held at the grid's edge (`cells`): nearer the grid's triangles, never farther
    open_s = _any(_table(held), grid.cells(grid.tri_lo - most), grid.cells(grid.tri_hi + most))
    return open_m, open_s, was


def _below(tree: _Tree, flags: np.ndarray) -> np.ndarray:
    """Per node of `tree`: whether any triangle below it has its flag set."""
    out = np.zeros(2 * tree.width, dtype=bool)
    out[tree.width:] = flags.reshape(tree.width, LEAF).any(axis=1)
    for node in range(tree.width - 1, 0, -1):
        out[node] = out[2 * node] or out[2 * node + 1]
    return out


def apart_over(envelope: Kept, t0: float, t1: float) -> bool:
    """Whether the pair is proved more than the envelope's `need` apart on its meshes (so more than `clear` in
    truth) at every pose over [t0, t1]: every two triangles that the envelopes leave open are farther apart at the
    interval's middle than the first's points move in it. False says only that it is not proved."""
    if envelope.clear:
        return True
    tx, ty, relative, need = envelope.tx, envelope.ty, envelope.relative, envelope.need
    rotation, shift = relative.at((t0 + t1) / 2)
    nx, ny = np.array([1], dtype=np.int64), np.array([1], dtype=np.int64)
    leaf_x, leaf_y, leaf_m = [], [], []
    while len(nx):
        rx, ry = tx.radius[nx], ty.radius[ny]
        cx = tx.centre[nx] @ rotation.T + shift
        moved = relative.reach(t0, t1, cx, rx)
        keep = np.linalg.norm(cx - ty.centre[ny], axis=1) - rx - ry - moved <= need
        nx, ny, rx, ry, moved = nx[keep], ny[keep], rx[keep], ry[keep], moved[keep]
        ends_x, ends_y = nx >= tx.width, ny >= ty.width
        done = ends_x & ends_y
        if done.any():
            leaf_x.append(nx[done])
            leaf_y.append(ny[done])
            leaf_m.append(moved[done])
            nx, ny, rx, ry, ends_x, ends_y = (a[~done] for a in (nx, ny, rx, ry, ends_x, ends_y))
        split_x = ~ends_x & (ends_y | (rx >= ry))
        nx = np.concatenate([2 * nx[split_x], 2 * nx[split_x] + 1, nx[~split_x], nx[~split_x]])
        ny = np.concatenate([ny[split_x], ny[split_x], 2 * ny[~split_x], 2 * ny[~split_x] + 1])
        live = envelope.some_x[nx] & envelope.some_y[ny]
        nx, ny = nx[live], ny[live]
        if len(nx) > FRONTIER:
            return False
    if not leaf_x:
        return True
    lx, ly, moved = np.concatenate(leaf_x), np.concatenate(leaf_y), np.concatenate(leaf_m)
    if len(lx) * LEAF * LEAF > EXACT:
        return False
    slots = np.arange(LEAF)
    ix = ((lx - tx.width) * LEAF)[:, None, None] + slots[None, :, None]
    iy = ((ly - ty.width) * LEAF)[:, None, None] + slots[None, None, :]
    reach = np.broadcast_to(moved[:, None, None], (len(lx), LEAF, LEAF)).ravel()
    ix, iy = (a.ravel() for a in np.broadcast_arrays(ix, iy))
    live = envelope.triangles(ix, iy)
    ix, iy, reach = ix[live], iy[live], reach[live]
    if not len(ix):
        return True
    return bool((tri_distance(tx.tris[ix] @ rotation.T + shift, ty.tris[iy]) - reach > need).all())
