"""A pair proved apart over a straight pull on the mesh tier (GitHub #69, build-order speed): the build order's and
`reach(without=)`'s sweeps (`kernel.states._Travel`) move a part along a line, and walk each pair it might meet with
OCCT's exact extrema, 10 to 60ms a reading; the engine's first plan read them for ten minutes.

A pull is a pure translation, so a pair of triangles, one moved `t` along `d` for t in [t0, t1], can come within
`need` of each other only where (i) their shadows on the plane square to `d` lie within `need` (a translation along
`d` keeps each point's shadow), and (ii) their spans along `d`, the mover's slid over [t0, t1], come within `need`.
`clear` walks the two trees (`measure.triangles._Tree`) at once, each sphere of the mover's swept to a capsule over
the interval, two nodes dropped when the capsule and the other's sphere lie farther apart than `need`, and reads
the triangles left by (i) and (ii). No pair left: the two sets of faces are more than `need` less both meshes'
`SLACK` apart at every point of the pull (the walk's answer is then "clear", read without a distance). Any pair left,
two vertices that come within `need` (`_Facing.point`: the pair runs close, and no walk will prove it), or a walk
past `FRONTIER` or `EXACT`: not proved, and the pair is walked exactly as before. It never says a pair meets.

A unit's mesh is made once (`mesh`), of its shape located nowhere (shared by a pattern's instances, GitHub #74), and
kept on the unit; the faces facing along a pull
(`states._facing`) are flags on its tree (`_Facing`), kept with the mesh by the faces' indices."""
import weakref

import numpy as np
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.measure.swept import _across, _flat_within
from aicad.kernel.measure.triangles import LEAF, _meshed, _Tree
from aicad.kernel.faces import faces_of

FRONTIER = 50_000  # node pairs at one level past which `clear` gives up (not proved: walked exactly)
EXACT = 100_000  # triangle pairs, after the cheap tests, past which it gives up
BLOCK = 20_000  # triangle pairs read at once, the nearest first


class _Facing:
    """Some of a tree's faces (those facing along a pull) as flags on it: `on` per triangle slot, `some` per node
    (any triangle below it on) and `slot` per node (an `on` triangle below it, where `some`: its first vertex is the
    node's `point`). Indices, not points: a casting's tree has half a million nodes, and a unit is read along a dozen
    ways."""

    def __init__(self, tree: _Tree, index: tuple):
        self.tree = tree
        width = tree.width
        self.on = np.isin(tree.face, np.asarray(index, dtype=np.int64))
        leaves = self.on.reshape(width, LEAF)
        self.some = np.zeros(2 * width, dtype=bool)
        self.slot = np.zeros(2 * width, dtype=np.int32)
        self.some[width:] = leaves.any(axis=1)
        self.slot[width:] = np.arange(width) * LEAF + np.argmax(leaves, axis=1)
        n = width // 2
        while n >= 1:  # level by level, up to the root
            kids = np.arange(n, 2 * n)
            left, right = 2 * kids, 2 * kids + 1
            self.some[kids] = self.some[left] | self.some[right]
            self.slot[kids] = np.where(self.some[left], self.slot[left], self.slot[right])
            n //= 2

    def point(self, nodes: np.ndarray) -> np.ndarray:
        """The vertex each of `nodes` stands for (where `some`)."""
        return self.tree.tris[self.slot[nodes], 0]


class _Mesh:
    """A shape's triangles (`tree`: None when it has none, `triangles._meshed`) and its face subsets' flags."""

    def __init__(self, shape):
        self.shape = shape
        self.tree = _meshed(faces_of(shape))
        self.subsets: dict = {}

    def facing(self, index: tuple) -> _Facing | None:
        """The faces at `index` (positions in `faces_of(shape)`) as flags on the tree, None when it has none."""
        if self.tree is None:
            return None
        if index not in self.subsets:
            self.subsets[index] = _Facing(self.tree, index)
        return self.subsets[index]


# GitHub #74: each mesh by the shape it is of, located nowhere, while a unit keeps it: a pattern's instances (one
# shape, placed apart) share one, and a mesh no unit keeps any more is let go
_SHARED: "weakref.WeakValueDictionary[int, _Mesh]" = weakref.WeakValueDictionary()


def mesh(owner, shape) -> tuple:
    """`(mesh, trsf)`: the `_Mesh` of `shape` located nowhere, made once, shared by every shape that is it placed
    elsewhere (GitHub #74: a pattern's 16 valve springs keep one), and kept on `owner` (a unit, or a sweep's own body)
    while its shape is `shape`; `trsf` the `gp_Trsf` that places it as `shape`, None where `shape` is located nowhere."""
    bare = shape.Located(TopLoc_Location())
    found = owner.__dict__.get("_pulled_mesh")
    if found is None or not found.shape.IsEqual(bare):
        key = hash(bare)
        found = _SHARED.get(key)
        if found is None or not found.shape.IsEqual(bare):
            found = _SHARED[key] = _Mesh(bare)
        owner.__dict__["_pulled_mesh"] = found
    location = shape.Location()
    return found, None if location.IsIdentity() else location.Transformation()


def _segment_gap(c: np.ndarray, d: np.ndarray, t0: float, t1: float, q: np.ndarray) -> np.ndarray:
    """The distance from each point `q` to its segment `c` + t·`d`, t in [t0, t1] ((n, 3) arrays, `d` a unit vector)."""
    u = q - (c + t0 * d)
    s = np.clip(u @ d, 0.0, t1 - t0)
    return np.linalg.norm(u - s[:, None] * d, axis=1)


def _placed(points: np.ndarray, placing: tuple) -> np.ndarray:
    """`points` placed by `(rotation, shift)`; as they are where that is none (a unit as placed in the build)."""
    rotation, shift = placing
    if shift is None:
        return points
    return points @ rotation.T + shift


def _box_gap(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The distance between each two triangles' boxes ((n, 3, 2) arrays: their shadows), in the plane."""
    lo = np.maximum(b.min(axis=1) - a.max(axis=1), a.min(axis=1) - b.max(axis=1))
    return np.linalg.norm(np.maximum(lo, 0.0), axis=1)


def clear(fx: _Facing, px: tuple, fy: _Facing, py: tuple, d, t0: float, t1: float, need: float) -> bool:
    """Whether every `on` triangle of `fx` (its tree placed by `px`, `(rotation, shift)`: p -> p @ rotation.T +
    shift), moved `t` along `d` (a unit vector) for every t in [t0, t1], lies more than `need` from every `on` triangle
    of `fy` (placed by `py`): the module's docstring. False says only that it is not proved."""
    d = np.asarray(d, dtype=float)
    tx, ty = fx.tree, fy.tree
    nx, ny = np.array([1], dtype=np.int64), np.array([1], dtype=np.int64)
    leaf_x, leaf_y = [], []
    while len(nx):
        live = fx.some[nx] & fy.some[ny]
        nx, ny = nx[live], ny[live]
        # the nodes read at this level placed (only these: a casting's tree holds a few hundred thousand)
        if (_segment_gap(_placed(fx.point(nx), px), d, t0, t1, _placed(fy.point(ny), py)) <= need).any():
            return False  # two vertices come within need: not provable
        rx, ry = tx.radius[nx], ty.radius[ny]
        keep = _segment_gap(_placed(tx.centre[nx], px), d, t0, t1, _placed(ty.centre[ny], py)) - rx - ry <= need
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
            return False
    if not leaf_x:
        return True
    lx, ly = np.concatenate(leaf_x), np.concatenate(leaf_y)
    if len(lx) * LEAF * LEAF > 4 * EXACT:
        return False
    slots = np.arange(LEAF)
    ix = ((lx - tx.width) * LEAF)[:, None, None] + slots[None, :, None]
    iy = ((ly - ty.width) * LEAF)[:, None, None] + slots[None, None, :]
    ix, iy = (a.ravel() for a in np.broadcast_arrays(ix, iy))
    both = fx.on[ix] & fy.on[iy]
    ix, iy = ix[both], iy[both]
    a, b = _placed(tx.tris[ix], px), _placed(ty.tris[iy], py)
    ha, hb = a @ d, b @ d  # (n, 3): each vertex's place along the pull
    # (ii) the spans along d: some t in [t0, t1] brings them within need
    near = np.maximum(t0, hb.min(axis=1) - need - ha.max(axis=1)) <= np.minimum(t1, hb.max(axis=1) + need - ha.min(axis=1))
    if not near.any():
        return True
    basis = _across(d)
    # (i) the shadows: the pull keeps them, so two farther apart than need never come nearer; their boxes first
    sa, sb = a[near] @ basis.T, b[near] @ basis.T
    gap = _box_gap(sa, sb)
    close = gap <= need
    if not close.any():
        return True
    if close.sum() > EXACT:
        return False
    sa, sb, gap = sa[close], sb[close], gap[close]
    order = np.argsort(gap, kind="stable")
    for start in range(0, len(order), BLOCK):
        pick = order[start:start + BLOCK]
        if _flat_within(sa[pick], sb[pick], need).any():
            return False
    return True
