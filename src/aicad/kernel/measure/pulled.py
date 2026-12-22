"""A pair proved apart over a straight pull on the mesh tier (GitHub #69, build-order speed): the build order's and
`reach(without=)`'s sweeps (`kernel.states._Travel`) move a part along a line, and walk each pair it might meet with
OCCT's exact extrema, 10 to 60ms a reading; the engine's first plan read them for ten minutes.

A pull is a pure translation, so a pair of triangles, one moved `t` along `d` for t in [t0, t1], can come within
`need` of each other only where (i) their shadows on the plane square to `d` lie within `need` (a translation along
`d` keeps each point's shadow), and (ii) their spans along `d`, the mover's slid over [t0, t1], come within `need`.
`clear` walks the two trees (`triangles.none_meet`) at once, each sphere of the mover's swept to a capsule over the
interval, two nodes dropped when the capsule and the other's sphere lie farther apart than `need`, and reads the
triangles left as the prisms their slide makes (`_slid_within`: (i) and (ii) at once, so a curved shell pulled
sideways off what it wraps, whose shadow lies over it, is told from one that catches), then by (i) alone. No pair
left: the two sets of faces are more than `need` less both meshes' slack apart at every point of the pull (the walk's
answer is then "clear", read without a distance). Any pair left, or two vertices that come within `need`
(`_Facing.point`: the pair runs close, and no walk will prove it): not proved, and the pair is walked exactly as
before. It never says a pair meets.

A unit's mesh is made once (`mesh`), of its shape located nowhere (shared by a pattern's instances, GitHub #74), and
kept on the unit; the faces facing along a pull
(`states._facing`) are flags on its tree (`_Facing`), kept with the mesh by the faces' indices."""
import weakref

import numpy as np
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.measure.swept import _across, _flat_within
from aicad.kernel.measure.triangles import LEAF, _meshed, _Tree, none_meet
from aicad.kernel.faces import faces_of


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


def _slid_within(a: np.ndarray, b: np.ndarray, d: np.ndarray, t0: float, t1: float, need: float) -> np.ndarray:
    """Whether each triangle of `a` slid along `d` over [t0, t1] may come within `need` of its triangle of `b` ((n, 3,
    3) arrays): no plane found that keeps them farther apart than it the whole way. The planes tried are square to
    `d`, to two ways across it and to the line between the two's middles where those come nearest (which part all but
    a few), then those two convex solids (the slid triangle is a prism) can be told apart by: square to a face or an
    edge of each."""
    middle = b.mean(axis=1) - a.mean(axis=1)
    middle -= np.clip(middle @ d, t0, t1)[:, None] * d
    fixed = np.broadcast_to(np.vstack([d, _across(d)]), (len(a), 3, 3))
    within = _planes_gap(np.concatenate([fixed, middle[:, None]], axis=1), a, b, d, t0, t1) <= need
    a, b = a[within], b[within]
    ea, eb = np.roll(a, -1, axis=1) - a, np.roll(b, -1, axis=1) - b
    ways = np.concatenate([np.cross(ea[:, :1], ea[:, 1:2]), np.cross(eb[:, :1], eb[:, 1:2]), np.cross(ea, d),
                           np.cross(eb, d), np.cross(ea[:, :, None], eb[:, None]).reshape(-1, 9, 3)], axis=1)
    within[within] = _planes_gap(ways, a, b, d, t0, t1) <= need
    return within


def _planes_gap(ways: np.ndarray, a: np.ndarray, b: np.ndarray, d: np.ndarray, t0: float, t1: float) -> np.ndarray:
    """The widest gap any of each pair's `ways` ((n, k, 3): normals of planes) shows between its triangle of `a`, slid
    along `d` over [t0, t1], and its triangle of `b`: a lower bound of the distance between them."""
    long = np.linalg.norm(ways, axis=2)
    ways = ways / np.maximum(long, 1e-300)[..., None]
    pa, pb = ways @ a.transpose(0, 2, 1), ways @ b.transpose(0, 2, 1)
    along = ways @ d
    ahead = pb.min(axis=2) - pa.max(axis=2) - np.maximum(along * t0, along * t1)
    behind = pa.min(axis=2) + np.minimum(along * t0, along * t1) - pb.max(axis=2)
    return np.where(long > 1e-12, np.maximum(ahead, behind), -np.inf).max(axis=1, initial=-np.inf)


def clear(fx: _Facing, px: tuple, fy: _Facing, py: tuple, d, t0: float, t1: float, apart: float) -> bool:
    """Whether every `on` triangle of `fx` (its tree placed by `px`, `(rotation, shift)`: p -> p @ rotation.T +
    shift), moved `t` along `d` (a unit vector) for every t in [t0, t1], lies far enough from every `on` triangle of
    `fy` (placed by `py`) for their faces to be more than `apart` apart: the module's docstring. False says only that it is not proved."""
    d = np.asarray(d, dtype=float)
    tx, ty = fx.tree, fy.tree
    basis = _across(d)
    need = apart + tx.slack + ty.slack

    def near(nx, ny):
        keep = fx.some[nx] & fy.some[ny]
        mx, my = nx[keep], ny[keep]
        # the nodes read at this level placed (only these: a casting's tree holds a few hundred thousand)
        if (_segment_gap(_placed(fx.point(mx), px), d, t0, t1, _placed(fy.point(my), py)) <= need).any():
            return None  # two vertices come within need
        gap = _segment_gap(_placed(tx.centre[mx], px), d, t0, t1, _placed(ty.centre[my], py))
        keep[keep] = gap - tx.radius[mx] - ty.radius[my] <= need
        return keep

    def meets(ix, iy) -> bool:
        both = fx.on[ix] & fy.on[iy]
        a, b = _placed(tx.tris[ix[both]], px), _placed(ty.tris[iy[both]], py)
        close = _slid_within(a, b, d, t0, t1, need)
        # the shadows themselves, for those no plane was found for: the pull keeps them
        return bool(close.any()) and bool(_flat_within(a[close] @ basis.T, b[close] @ basis.T, need).any())

    return none_meet(tx, ty, near, meets)
