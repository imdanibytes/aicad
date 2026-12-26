"""What a body's skin faces, read off its triangles for `thermal_still`: how it stands and how far air runs along it, how much of
the room each bit of it sees past the rest of the body, and where it looks at the body across a gap, how freely air gets
through.

Points are spread evenly over the skin and lines cast from them. Upright skin's length is measured in the plumb section through
the point: as far as the skin goes on, up and down, still facing that side (round a lying cylinder, from its foot to its top). Level skin's is its area over its rim, in plan and
its holes left out. Skin that ends within a few millimetres (a thread's flank, a chamfer) does not break the layer of
warm air on it (`LAYER`), so it has the whole body's. The room's share is the lines that leave the body, over
one set of directions, each counted by its cosine to the skin. A gap is the line square to the skin that meets the body
again, or, for skin that looks out between two walls of the body (a base between its fins), the line from wall to
wall (`_feet`); from its middle, lines up, down and to both sides (in the gap) find its openings, and the air's way is the one of
those that drives most air: straight through, round a corner where one end is closed (assumed: the length of both legs),
or, where there is only one opening, in and out by half the gap each (assumed). A way ends at the body's own extent, so a
gap that opens before that reads longer than it is, and hotter. Up is the
world's +z, as gravity is everywhere."""
import numpy as np

from aicad.kits.thermal.thermal_nodes import facing
from aicad.kits.thermal.thermal_still import DRIVE, StillSkin

POINTS, WAYS = 400, 128  # points over the skin; directions over the whole sphere
PLAIN = 100  # and points over a convex body's
LAYER = 5.0  # mm: how thick the warm air on open skin is, k/h at 5 W/(m²·K)
UP = np.array([0.0, 0.0, 1.0])
FLAT = 0.1  # sine of the lean from level under which a face has no way up it
LIFT = 1e-6  # mm: a line starts this far off the skin
BINS = 16  # of the room's share; gaps are kept by each doubling of their Elenbaas number
MM = 1e-3


def openings(tri: np.ndarray) -> tuple:
    """`(sees, skin)` of the closed body `tri` `(m, 3, 3)`, mm, wound outward: `(m² of skin, the share of the room it
    sees)` where that is not all of it, and its whole skin as `StillSkin`s, m² for their shares."""
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    size = np.linalg.norm(normals, axis=1)
    tri, normals, size = tri[size > 1e-9], normals[size > 1e-9], size[size > 1e-9]
    if not len(tri):
        return (), ()
    normals = normals / size[:, None]
    corners, at = np.unique(tri.reshape(-1, 3).round(6), axis=0, return_inverse=True)
    convex = _convex(corners, tri, normals)
    on, points, n, each = _spread(tri, normals, size / 2, PLAIN if convex else POINTS)
    runs = _runs(corners, at.reshape(-1, 3), normals, on, points)
    if convex:
        return (), _skins(n, runs, np.full(len(points), np.inf), each)
    room = _room(tri, points, n)
    sees = _binned(room, room < 1 - 1e-9, np.floor(room * BINS), each)
    per = _gaps(tri, corners, points, n)
    return sees, _skins(n, runs, np.where(np.isfinite(per), per, np.inf), each)


def _skins(n, runs, per, each) -> tuple:
    """The points as `StillSkin`s, those alike (to a doubling of the gap's number, a quarter of one of the length) as one."""
    faces, pull = facing(n[:, 2]), np.sqrt(np.maximum(1 - n[:, 2] ** 2, 0.0))
    pull = np.where(faces == 0, pull, 1.0)
    gap = np.where(np.isinf(per), 1e6, np.floor(np.log2(np.maximum(per, 1e-30))))
    alike = np.column_stack([faces, np.floor(4 * np.log2(runs) + 1e-6), np.floor(8 * pull - 1e-6), gap])
    _, whose = np.unique(alike, axis=0, return_inverse=True)
    whose = whose.ravel()
    return tuple(StillSkin(float(held.sum() * each), int(faces[held][0]), float(runs[held].mean()) * MM, float(pull[held].mean()),
                      float(per[held].mean())) for held in (whose == i for i in range(whose.max() + 1)))


def _runs(corners, at, normals, on, points) -> np.ndarray:
    """How far air runs along the skin at each of `points` (on the triangles `on`), mm. `at`: each triangle's corners."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    sides = np.sort(at[:, [[0, 1], [1, 2], [2, 0]]], axis=2)
    _, edge = np.unique(sides.reshape(-1, 2), axis=0, return_inverse=True)
    edge = edge.reshape(-1, 3)
    faces = facing(normals[:, 2])

    def joined(tri, edges) -> np.ndarray:
        """Which of the triangles `tri` hang together by `edges` (`(m, k)`, each one's)."""
        _, col = np.unique(edges, return_inverse=True)
        m, col = len(tri), col.ravel()
        row = np.repeat(np.arange(m), edges.shape[1])
        links = coo_matrix((np.ones(2 * len(row)), (np.r_[row, m + col], np.r_[m + col, row])), shape=(m + col.max() + 1,) * 2)
        return connected_components(links, directed=False)[1][:m]

    out = np.zeros(len(points))
    for side in (1, -1):
        level = np.flatnonzero(faces == side)
        mine = np.flatnonzero(faces[on] == side)
        if len(mine):
            groups = joined(level, edge[level])
            of = groups[np.searchsorted(level, on[mine])]
            for g in np.unique(of):
                out[mine[of == g]] = _over_rim(corners[np.unique(at[level[groups == g]]), :2])
    for i in np.flatnonzero(faces[on] == 0):
        across = np.cross(UP, normals[on[i]])
        away = corners @ across - points[i] @ across  # from the plumb plane through the point, square to the skin
        over = away >= 0
        side = np.flatnonzero(normals[:, :2] @ normals[on[i], :2] > 1e-9)
        some = over[at[side]]
        cut = side[some.any(axis=1) & ~some.all(axis=1)]
        ends = at[cut][:, [[0, 1], [1, 2], [2, 0]]]
        crossed = over[ends[..., 0]] != over[ends[..., 1]]  # two edges of each
        a, b = ends[crossed].T
        t = (away[a] / (away[a] - away[b]))[:, None]
        met = (corners[a] + t * (corners[b] - corners[a])).reshape(-1, 2, 3)
        here = np.flatnonzero(cut == on[i])
        if len(here):
            groups = joined(cut, edge[cut][crossed].reshape(-1, 2))
            out[i] = np.linalg.norm(met[:, 1] - met[:, 0], axis=1)[groups == groups[here[0]]].sum()
    whole = np.where(faces[on] == 0, np.ptp(corners[:, 2]), _over_rim(corners[:, :2]))
    return np.maximum(np.where(out < LAYER, np.maximum(out, whole), out), 1e-3)


def _over_rim(flat) -> float:
    """The area over the rim of the outline round the points `flat`, mm."""
    from scipy.spatial import ConvexHull, QhullError

    try:
        hull = ConvexHull(flat)
    except QhullError:  # all in a line
        return 0.0
    return float(hull.volume / hull.area)  # in a plane, qhull's words for its area and its rim


def _convex(corners, tri, normals) -> bool:
    tol = 1e-3 * float(np.ptp(corners, axis=0).max())
    planes = np.unique(np.column_stack([normals, (tri[:, 0] * normals).sum(axis=1)]).round(6), axis=0)
    return all(((corners @ part[:, :3].T) <= part[:, 3] + tol).all() for part in np.array_split(planes, len(planes) // 256 + 1))


def _binned(values, kept, level, each) -> tuple:
    """`(area, mean value)` for each level of the `kept` points, in order."""
    return tuple((float(at.sum() * each), float(values[at].mean()))
                 for at in (kept & (level == x) for x in np.unique(level[kept])))


def _spread(tri, normals, areas, count) -> tuple:
    """`count` points of equal shares of the skin: the triangle each is on, where, its normal, and the share, m²."""
    total = float(areas.sum())
    on = np.searchsorted(np.cumsum(areas), (np.arange(count) + 0.5) * total / count).clip(max=len(tri) - 1)
    k = np.arange(1, count + 1)[:, None]
    u, v = ((0.5 + k * np.array([[0.7548776662466927, 0.5698402909980532]])) % 1.0).T  # Roberts' R2 sequence
    over = u + v > 1
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    a, b, c = tri[on, 0], tri[on, 1], tri[on, 2]
    n = normals[on]
    return on, a + u[:, None] * (b - a) + v[:, None] * (c - a) + LIFT * n, n, total / count * MM ** 2


def _sphere() -> np.ndarray:
    k = np.arange(WAYS) + 0.5
    z, turn = 1 - 2 * k / WAYS, np.pi * (1 + 5 ** 0.5) * k
    r = np.sqrt(1 - z * z)
    return np.column_stack([r * np.cos(turn), r * np.sin(turn), z])


def _room(tri, points, n) -> np.ndarray:
    free, whole = np.zeros(len(points)), np.zeros(len(points))
    for d in _sphere():
        cosine = n @ d
        out = cosine > 1e-6
        whole[out] += cosine[out]
        free[out] += np.where(np.isinf(_cast(tri, points[out], d)), cosine[out], 0.0)
    return free / whole


def _cast(tri, points, d) -> np.ndarray:
    """How far each of `points` goes along `d` before it meets a triangle, mm; inf where it never does."""
    u = np.cross(d, np.eye(3)[int(np.argmin(np.abs(d)))])
    u = u / np.linalg.norm(u)
    v = np.cross(d, u)
    a, b, c = (np.stack([tri[:, i] @ u, tri[:, i] @ v, tri[:, i] @ d], axis=1) for i in range(3))
    p = np.stack([points @ u, points @ v, points @ d], axis=1)
    out = np.full(len(p), np.inf)
    lo, hi = np.minimum(np.minimum(a, b), c)[:, :2] - 1e-9, np.maximum(np.maximum(a, b), c)[:, :2] + 1e-9
    far = np.maximum(np.maximum(a, b), c)[:, 2]
    near = (p[:, None, 0] >= lo[None, :, 0]) & (p[:, None, 0] <= hi[None, :, 0])
    near &= (p[:, None, 1] >= lo[None, :, 1]) & (p[:, None, 1] <= hi[None, :, 1])
    near &= far[None] > p[:, None, 2]
    i, j = np.nonzero(near)
    a, b, c, p = a[j], b[j], c[j], p[i]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    with np.errstate(divide="ignore", invalid="ignore"):
        s = ((p[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1])) / det
        t = ((b[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1]) - (p[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])) / det
        w = a[:, 2] + s * (b[:, 2] - a[:, 2]) + t * (c[:, 2] - a[:, 2]) - p[:, 2]
        met = (np.abs(det) > 1e-12) & (s >= -1e-9) & (t >= -1e-9) & (s + t <= 1 + 1e-9) & (w > 0)
    np.minimum.at(out, i[met], w[met])
    return out


def _casts(tri, points, ways) -> np.ndarray:
    """`_cast` where each point has its own direction."""
    out = np.empty(len(points))
    _, first, same = np.unique(ways.round(9), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    for i, k in enumerate(first):
        out[same == i] = _cast(tri, points[same == i], ways[k])
    return out


def _tangents(n) -> tuple:
    """Two ways along skin square to `n` and to each other: as near plumb as it goes, and level."""
    along = UP - (n @ UP)[:, None] * n
    level = np.linalg.norm(along, axis=1) < FLAT
    along[level] = np.cross(n[level], np.array([1.0, 0.0, 0.0]))
    flat = np.linalg.norm(along, axis=1) < 1e-9
    along[flat] = np.array([0.0, 1.0, 0.0])
    along /= np.linalg.norm(along, axis=1)[:, None]
    beside = np.cross(n, along)
    return along, beside / np.linalg.norm(beside, axis=1)[:, None]


def _feet(tri, points, n) -> tuple:
    """Skin that looks out between two walls of its own body, as a sink's base does between its fins: `(the middle of the gap
    between them, the way across it, its width)`, inf where there is none. The walls stand at least half their gap
    high (assumed: lower ones leave the skin open)."""
    middle, across, width = points.copy(), n.copy(), np.full(len(points), np.inf)
    for way in _tangents(n):
        wide = _casts(tri, points, way) + _casts(tri, points, -way)
        some = np.flatnonzero(wide < width)
        high = points[some] + n[some] * wide[some, None] / 2
        there, back = _casts(tri, high, way[some]), _casts(tri, high, -way[some])
        walls = np.isfinite(there + back)
        some, high, there, back = some[walls], high[walls], there[walls], back[walls]
        middle[some] = high + way[some] * (there - back)[:, None] / 2
        across[some], width[some] = way[some], there + back
    return middle, across, width


def _gaps(tri, corners, points, n) -> np.ndarray:
    """Each point's Elenbaas number per K of rise; nan where its skin looks out at the room."""
    out = np.full(len(points), np.nan)
    wide = _casts(tri, points, n)
    middle = points + n * np.where(np.isfinite(wide), wide, 0.0)[:, None] / 2
    foot = np.flatnonzero(np.isinf(wide))
    n = n.copy()
    middle[foot], n[foot], wide[foot] = _feet(tri, points[foot], n[foot])
    held = np.flatnonzero(np.isfinite(wide))
    if not len(held):
        return out
    n, s, middle = n[held], wide[held], middle[held]
    along, beside = _tangents(n)
    ways, reach, opens = (along, -along, beside, -beside), [], []
    for way in ways:
        end = (way @ corners.T).max(axis=1) - (middle * way).sum(axis=1)
        met = _casts(tri, middle, way)
        opens.append(np.isinf(met))
        reach.append(np.where(opens[-1], np.maximum(end, 0.0), met))
    best = np.zeros(len(held))
    for i, j in ((0, 2), (2, 0)):  # straight through, one way of the gap and the other
        long, climb = reach[i] + reach[i + 1], np.abs(ways[i] @ UP) * (reach[i] + reach[i + 1])
        through = opens[i] & opens[i + 1]
        best = np.maximum(best, np.where(through, _drives(s, climb, long), 0.0))
        for k in (i, i + 1):  # one end closed: round the corner, or back out by half the gap
            for m in (j, j + 1):
                best = np.maximum(best, np.where(opens[k] & opens[m], _drives(s, climb, long + reach[m]), 0.0))
            best = np.maximum(best, np.where(opens[k], _drives(s / 2, climb, 2 * long), 0.0))
    out[held] = DRIVE * best * MM ** 3
    return out


def _drives(gap, climb, long) -> np.ndarray:
    """s⁴·H/L², mm³: warm air climbs the gap's own width at least, and its way is never shorter than its climb."""
    high = np.maximum(climb, gap)
    return gap ** 4 * high / np.maximum(long, high) ** 2


__all__ = ["openings"]
