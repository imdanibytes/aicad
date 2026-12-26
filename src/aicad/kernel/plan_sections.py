"""A body cut level at one height after another, from its triangles: `sections_at`, what a slicer cuts a print into, worked out
apart from any slicer; `joined` makes one point of the mesh points faces share, which it needs."""
import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

JOIN = 1e-3  # mm: two faces' mesh points on the edge they share
UPRIGHT = 1e-6  # the most a triangle's unit normal leans up or down for the layers it crosses to be alike


def joined(nodes: np.ndarray) -> np.ndarray:
    """`nodes` with those within `JOIN` of one another made one point: each face brings its own of a shared edge."""
    pairs = cKDTree(nodes).query_pairs(JOIN, output_type="ndarray")
    links = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(nodes),) * 2)
    _, group = connected_components(links, directed=False)
    _, first = np.unique(group, return_index=True)
    return nodes[first][group]


def sections_at(triangles: np.ndarray, heights: np.ndarray) -> list:
    """The body's section at each of `heights`, a polygon with its holes: the one object for the heights between which
    the body goes straight up."""
    by_height = np.take_along_axis(triangles, np.argsort(triangles[:, :, 2], axis=1, kind="stable")[:, :, None], axis=1)
    z = by_height[:, :, 2]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    upright = np.abs(normals[:, 2]) <= UPRIGHT * np.linalg.norm(normals, axis=1)
    found, before = [], None
    for h in heights:
        met = (z[:, 0] < h) & (z[:, 2] >= h)
        if before is not None and np.array_equal(met, before) and upright[met].all():
            found.append(found[-1])
            continue
        before = met
        a, b, c = np.moveaxis(by_height[met], 1, 0)
        below = (b[:, 2] < h)[:, None]
        ends = np.stack([_crossing(a, c, h), _crossing(np.where(below, b, a), np.where(below, c, b), h)], axis=1)
        ends = ends[(ends[:, 0] != ends[:, 1]).any(axis=1)]
        found.append(shapely.build_area(shapely.multilinestrings(ends)) if len(ends) else shapely.Polygon())
    return found


def _crossing(low: np.ndarray, high: np.ndarray, h: float) -> np.ndarray:
    """Where the lines from `low` to `high` pass height `h`, in plan: just the end itself where it lies at `h`, as every
    triangle that shares it must say the same."""
    t = ((h - low[:, 2]) / (high[:, 2] - low[:, 2]))[:, None]
    return (1 - t) * low[:, :2] + t * high[:, :2]


__all__ = ["joined", "sections_at"]
