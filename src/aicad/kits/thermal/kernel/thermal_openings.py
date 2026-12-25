"""What a body's skin faces, read off its triangles for `thermal_still`: how much of the room each bit of it sees past the
rest of the body, and where it looks at the body across a gap, how freely air gets through.

Points are spread evenly over the skin and lines cast from them. The room's share is the lines that leave the body, over
one set of directions, each counted by its cosine to the skin. A gap is the line square to the skin that meets the body
again; from its middle, lines up, down and to both sides (in the gap) find its openings, and the air's way is the one of
those that drives most air: straight through, round a corner where one end is closed (assumed: the length of both legs),
or, where there is only one opening, in and out by half the gap each (assumed). A way ends at the body's own extent, so a
gap that opens before that reads longer than it is, and hotter. Up is the
world's +z, as gravity is everywhere."""
import numpy as np

from aicad.kits.thermal.thermal_still import DRIVE

POINTS, WAYS = 400, 128  # points over the skin; directions over the whole sphere
UP = np.array([0.0, 0.0, 1.0])
FLAT = 0.1  # sine of the lean from level under which a face has no way up it
LIFT = 1e-6  # mm: a line starts this far off the skin
BINS = 16  # of the room's share; gaps are kept by each doubling of their Elenbaas number
MM = 1e-3


def openings(tri: np.ndarray) -> tuple:
    """`(sees, gaps)` of the closed body `tri` `(m, 3, 3)`, mm, wound outward: `(m² of skin, the share of the room it
    sees)` where that is not all of it, and `(m² of skin, its gap's Elenbaas number per K)`. Both () for a convex body."""
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    size = np.linalg.norm(normals, axis=1)
    tri, normals, size = tri[size > 1e-9], normals[size > 1e-9], size[size > 1e-9]
    if not len(tri):
        return (), ()
    normals = normals / size[:, None]
    corners = np.unique(tri.reshape(-1, 3).round(6), axis=0)
    if _convex(corners, tri, normals):
        return (), ()
    points, n, each = _spread(tri, normals, size / 2)
    room = _room(tri, points, n)
    sees = _binned(room, room < 1 - 1e-9, np.floor(room * BINS), each)
    per = _gaps(tri, corners, points, n)
    there = np.isfinite(per)
    level = np.full(len(per), -np.inf)
    level[there] = np.floor(np.log2(np.maximum(per[there], 1e-30)))
    return sees, _binned(per, there, level, each)


def _convex(corners, tri, normals) -> bool:
    tol = 1e-3 * float(np.ptp(corners, axis=0).max())
    planes = np.unique(np.column_stack([normals, (tri[:, 0] * normals).sum(axis=1)]).round(6), axis=0)
    return all(((corners @ part[:, :3].T) <= part[:, 3] + tol).all() for part in np.array_split(planes, len(planes) // 256 + 1))


def _binned(values, kept, level, each) -> tuple:
    """`(area, mean value)` for each level of the `kept` points, in order."""
    return tuple((float(at.sum() * each), float(values[at].mean()))
                 for at in (kept & (level == x) for x in np.unique(level[kept])))


def _spread(tri, normals, areas) -> tuple:
    """`POINTS` points of equal shares of the skin, their normals and the share, m²."""
    total = float(areas.sum())
    on = np.searchsorted(np.cumsum(areas), (np.arange(POINTS) + 0.5) * total / POINTS).clip(max=len(tri) - 1)
    k = np.arange(1, POINTS + 1)[:, None]
    u, v = ((0.5 + k * np.array([[0.7548776662466927, 0.5698402909980532]])) % 1.0).T  # Roberts' R2 sequence
    over = u + v > 1
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    a, b, c = tri[on, 0], tri[on, 1], tri[on, 2]
    n = normals[on]
    return a + u[:, None] * (b - a) + v[:, None] * (c - a) + LIFT * n, n, total / POINTS * MM ** 2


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


def _gaps(tri, corners, points, n) -> np.ndarray:
    """Each point's Elenbaas number per K of rise; nan where its skin looks out at the room."""
    out = np.full(len(points), np.nan)
    wide = _casts(tri, points, n)
    held = np.flatnonzero(np.isfinite(wide))
    if not len(held):
        return out
    n, s = n[held], wide[held]
    middle = points[held] + n * s[:, None] / 2
    along = UP - (n @ UP)[:, None] * n
    level = np.linalg.norm(along, axis=1) < FLAT
    along[level] = np.cross(n[level], np.array([1.0, 0.0, 0.0]))
    flat = np.linalg.norm(along, axis=1) < 1e-9
    along[flat] = np.array([0.0, 1.0, 0.0])
    along /= np.linalg.norm(along, axis=1)[:, None]
    beside = np.cross(n, along)
    beside /= np.linalg.norm(beside, axis=1)[:, None]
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
