"""A body meshed on a regular grid (`gridded`): blocks of six ten-node tets, stood along the body's own faces. It does for a
body whose every face and edge follows one set of axes, straight (x, y, z) or round one line (r, θ, z): a ribbed barrel, a
stiffened panel, a tube, a channel. A block may be far longer than its wall is thick, so a thin wall takes a hundredth of
the elements a free mesh needs, whose elements are as wide as its narrowest face. Any other body is told apart (None), for
Netgen to mesh.

The faces' and edges' places along each axis are the grid's lines. Which of its blocks are the body's is counted along the
third axis: each face crossed goes in or out."""
from itertools import permutations

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad.analysis.elements import EDGES
from aicad.kernel.faces import area, faces_of
from aicad.kernel.triangulate import face_triangles

OFF = 0.02  # of the mean wall: a face or an edge this near a grid line lies on it
WAVE = 1 / 12  # of (radius times wall)^½: a round wall's waves are some 3.5 of that long
ROUND = np.pi / 6  # the most a block may turn round the axis
MOST = 600_000  # blocks: more is no saving
_OTHERS = ([1, 2], [0, 2], [0, 1])  # the two axes beside each
_FACES = ((0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2))  # a tet's, each wound to look out


class _Axes:
    """Right-handed axes, rows of `ways` from `middle`: a point's place in them, and back. `radius`: they go round the
    third way instead, (θ·radius, z, r): lengths all three, and right-handed."""

    def __init__(self, middle, ways, radius: float = 0.0):
        self.middle, self.ways, self.radius = np.asarray(middle), np.asarray(ways), radius

    def places(self, points: np.ndarray) -> np.ndarray:
        x = (points - self.middle) @ self.ways.T
        if not self.radius:
            return x
        turn = np.arctan2(x[..., 1], x[..., 0]) % (2 * np.pi)
        return np.stack([turn * self.radius, x[..., 2], np.hypot(x[..., 0], x[..., 1])], axis=-1)

    def points(self, places: np.ndarray) -> np.ndarray:
        if self.radius:
            turn = places[..., 0] / self.radius
            places = np.stack([places[..., 2] * np.cos(turn), places[..., 2] * np.sin(turn), places[..., 1]], axis=-1)
        return places @ self.ways + self.middle


def _square(way) -> np.ndarray:
    """Three right-handed ways at right angles, the last along `way`."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    side = np.cross(way, np.eye(3)[np.abs(way).argmin()])
    side /= np.linalg.norm(side)
    return np.array([side, np.cross(way, side), way])


def _axes_of(faces: list, drawn: list) -> list:
    """The axes worth trying: round the line of the widest round face, and straight along the two largest flat ones."""
    out, flat = [], []
    size = [area(f) for f in faces]
    for i in np.argsort(size)[::-1]:
        surface = BRepAdaptor_Surface(faces[i])
        if surface.GetType() == GeomAbs_Cylinder:
            if not out:
                line = surface.Cylinder().Axis()
                at, way = line.Location(), line.Direction()
                out.append(_Axes((at.X(), at.Y(), at.Z()), _square((way.X(), way.Y(), way.Z())), surface.Cylinder().Radius()))
            continue
        a, b, c = drawn[i][np.linalg.norm(np.cross(drawn[i][:, 1] - drawn[i][:, 0], drawn[i][:, 2] - drawn[i][:, 0]), axis=1).argmax()]
        n = np.cross(b - a, c - a)
        flat.append(n / np.linalg.norm(n))
    if flat:
        other = next((n for n in flat if abs(n @ flat[0]) < 1e-6), None)
        ways = _square(flat[0])
        if other is not None:
            ways = np.array([other, np.cross(flat[0], other), flat[0]])
        out.append(_Axes((0.0, 0.0, 0.0), ways))
    return out


def _unwrapped(places: np.ndarray, whole: float, off: float) -> np.ndarray:
    """Each triangle's places (k, 3, 3) with its corners on one side of the line where the turn starts again."""
    turn = places[..., 0]
    wide = turn.max(axis=1) - turn.min(axis=1) > whole / 2
    turn[wide] = np.where(turn[wide] < whole / 2, turn[wide] + whole, turn[wide])
    snapped = turn.min(axis=1) > whole - off
    turn[snapped] -= whole
    return places


def _lines(at: np.ndarray, off: float) -> np.ndarray:
    """The distinct places among `at`, those within `off` of each other one."""
    at = np.sort(at)
    group = np.concatenate([[0], np.cumsum(np.diff(at) > off)])
    return np.bincount(group, at) / np.bincount(group)


def _grid(axes: _Axes, drawn: list, off: float) -> tuple | None:
    """`(lines, in or out, owner)`: the grid's lines along each axis, which of its blocks are the body's, and for each axis
    the face on each line's block sides (-1: none); None where a face does not follow the axes."""
    whole = 2 * np.pi * axes.radius
    found, stands = [[], [], []], []
    for triangles in drawn:
        places = axes.places(triangles)
        if whole:
            if (places[..., 2] < off).any():
                return None  # it reaches the axis, where a grid has no width
            places = _unwrapped(places, whole, off)
        flat = places.reshape(-1, 3)
        spread = np.ptp(flat, axis=0)
        k = int(spread.argmin())
        if spread[k] > off:
            return None
        found[k].append(flat[:, k].mean())
        stands.append((k, flat[:, k].mean(), places))
        ends, times = np.unique(np.sort(np.concatenate([_numbered(triangles)[:, s] for s in ((0, 1), (1, 2), (2, 0))]), axis=1),
                                axis=0, return_counts=True)
        rim = ends[times == 1]
        where = np.empty((ends.max() + 1, 3))
        where[_numbered(triangles)] = places
        a, b = where[rim[:, 0]], where[rim[:, 1]]
        still = np.abs(a - b) < off
        if (still.sum(axis=1) < 2).any() and not (whole and _wraps(a, b, still, whole)):
            return None  # an edge that runs aslant
        for j in range(3):
            found[j] += [*a[still[:, j], j], *b[still[:, j], j]]
    if whole:
        found[0] = [t if t < whole - off else t - whole for t in found[0]] or [0.0]
    lines = [_lines(np.array(at), off) for at in found]
    if whole:
        lines[0] = np.append(lines[0], lines[0][0] + whole)
    if any(len(at) < 2 for at in lines):
        return None
    middle = [(at[1:] + at[:-1]) / 2 for at in lines]
    owner = [np.full((len(lines[k]), *(len(middle[a]) for a in _OTHERS[k])), -1) for k in range(3)]
    for face, (k, level, places) in enumerate(stands):
        at = np.abs(lines[k] - level).argmin()
        for shift in (0.0, whole) if whole and k else (0.0,):
            corners = places[..., _OTHERS[k]] + (shift, 0.0)
            owner[k][(at, *_under(corners, *(middle[a] for a in _OTHERS[k])))] = face
    if whole:
        owner[0][-1] = owner[0][0] = np.maximum(owner[0][0], owner[0][-1])
    inside = (np.cumsum(owner[2] >= 0, axis=0) % 2 == 1)[:-1]
    return lines, np.moveaxis(inside, 0, 2), owner


def _wraps(a, b, still, whole) -> bool:
    """Whether the edges that run aslant only cross the line where the turn starts again."""
    odd = still.sum(axis=1) < 2
    return bool((still[odd, 1:].all(axis=1)).all())


def _numbered(triangles: np.ndarray) -> np.ndarray:
    """`triangles` (k, 3, 3) as the numbers of their distinct corners."""
    return np.unique(np.round(triangles.reshape(-1, 3), 7), axis=0, return_inverse=True)[1].reshape(-1, 3)


def _under(corners: np.ndarray, across: np.ndarray, along: np.ndarray) -> tuple:
    """The columns `(i, j)` of the grid whose middles lie in the flat triangles `corners` (k, 3, 2), each once."""
    out = set()
    lo, hi = corners.min(axis=1), corners.max(axis=1)
    first = np.column_stack([np.searchsorted(across, lo[:, 0]), np.searchsorted(along, lo[:, 1])])
    last = np.column_stack([np.searchsorted(across, hi[:, 0]), np.searchsorted(along, hi[:, 1])])
    for t in np.flatnonzero((last > first).all(axis=1)):
        i, j = (g.ravel() for g in np.meshgrid(np.arange(first[t, 0], last[t, 0]), np.arange(first[t, 1], last[t, 1]), indexing="ij"))
        p = np.column_stack([across[i], along[j]])
        edge, to = np.roll(corners[t], -1, axis=0) - corners[t], p[:, None] - corners[t]
        side = edge[:, 0] * to[..., 1] - edge[:, 1] * to[..., 0]
        within = (side >= 0).all(axis=1) | (side <= 0).all(axis=1)
        out.update(zip(i[within], j[within]))
    got = np.array(sorted(out), int).reshape(-1, 2)
    return got[:, 0], got[:, 1]


def _split(lines: np.ndarray, most: float) -> tuple:
    """`lines` with each gap cut into equal steps of `most` or less: `(all lines, the first gap each step is in)`."""
    counts = np.maximum(np.ceil(np.diff(lines) / most - 1e-9).astype(int), 1)
    steps = [np.linspace(a, b, n + 1)[:-1] for a, b, n in zip(lines, lines[1:], counts)]
    return np.append(np.concatenate(steps), lines[-1]), np.repeat(np.arange(len(counts)), counts)


def _tets(inside: np.ndarray, lines: list, closed: bool) -> tuple:
    """`(places of the nodes, tets, boundary triangles, sides)`: each block of `inside` cut into six tets, all alike, so that
    neighbours share their diagonals; `closed` the first axis comes round to where it starts. A triangle's side
    is `(axis, line, block, block)`: the line it lies on and its block along the other two axes."""
    cells = np.argwhere(inside)
    ways = np.array([[np.zeros(3, int), *np.cumsum(np.eye(3, dtype=int)[list(way)], axis=0)] for way in permutations(range(3))])
    turned = np.linalg.det((ways[:, 1:] - ways[:, :1]).astype(float)) < 0
    ways[turned] = ways[turned][:, [0, 2, 1, 3]]
    ends = 2 * (cells[:, None, None] + ways).reshape(-1, 4, 3)
    a, b = np.array(EDGES).T
    nodes = np.concatenate([ends, (ends[:, a] + ends[:, b]) // 2], axis=1)
    if closed:
        nodes[..., 0] %= 2 * inside.shape[0]
    many = 2 * np.array(inside.shape) + 1
    key = (nodes[..., 0] * many[1] + nodes[..., 1]) * many[2] + nodes[..., 2]
    names, tets = np.unique(key, return_inverse=True)
    tets = tets.reshape(-1, 10)
    at = np.column_stack([names // (many[1] * many[2]), names // many[2] % many[1], names % many[2]])
    places = np.column_stack([np.interp(at[:, k], 2 * np.arange(len(lines[k])), lines[k]) for k in range(3)])
    between = {frozenset(e): 4 + i for i, e in enumerate(EDGES)}
    wound = np.array([(*f, *(between[frozenset((f[i], f[(i + 1) % 3]))] for i in range(3))) for f in _FACES])
    tris = tets[:, wound].reshape(-1, 6)
    _, first, times = np.unique(np.sort(tris[:, :3], axis=1), axis=0, return_index=True, return_counts=True)
    tris = tris[np.sort(first[times == 1])]
    lo, hi = at[tris[:, :3]].min(axis=1), at[tris[:, :3]].max(axis=1)
    axis = (hi == lo).argmax(axis=1)
    block = np.where(hi - lo > 2, np.array(inside.shape) - 1, lo // 2)  # one that comes round to the start is the last
    rows = np.arange(len(tris))
    sides = np.column_stack([axis, block[rows, axis], *block[rows[:, None], np.array(_OTHERS)[axis]].T])
    return places, tets, tris, sides


def gridded(shape, walls: float, wall: float) -> dict | None:
    """`shape` (one solid, `wall` its mean thickness, mm) on a grid of blocks `walls` times that long at most, or, round a
    line, `walls` times `WAVE` of the length its wall buckles in: `points`, `tets`, `tris` and `tri_face` as `mesher` gives
    them. None: its faces do not all follow one set of axes, or the grid would be too fine."""
    faces = faces_of(shape)
    drawn = face_triangles(faces, deflection=OFF * wall / 4)
    if drawn is None:
        return None
    for axes in _axes_of(faces, drawn):
        got = _grid(axes, drawn, OFF * wall)
        if got is None:
            continue
        lines, inside, owner = got
        size = walls * (min(wall, WAVE * (axes.radius * wall) ** 0.5) if axes.radius else wall)
        most = min(size, ROUND * axes.radius) if axes.radius else size
        fine, of = zip(_split(lines[0], most), *(_split(at, size) for at in lines[1:]))
        inside = inside[np.ix_(*of)]
        if not 0 < inside.sum() <= MOST:
            return None
        places, tets, tris, sides = _tets(inside, list(fine), bool(axes.radius))
        tri_face = np.empty(len(tris), int)
        for k, (a, b) in enumerate(_OTHERS):
            mine = sides[:, 0] == k
            line, i, j = sides[mine, 1:].T
            tri_face[mine] = owner[k][np.append(of[k], len(lines[k]) - 1)[line], of[a][i], of[b][j]]
        if (tri_face < 0).any():
            return None  # a side of a block that no face covers
        return {"points": axes.points(places), "tets": tets, "tris": tris, "tri_face": tri_face}
    return None


__all__ = ["gridded"]
