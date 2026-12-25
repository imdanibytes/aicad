"""What a printed part weighs (#332): its slicer fills it with solid walls, solid skins and a sparse core, so its
matter is its body's less what the core leaves out. The core is found as a slicer finds it, layer by layer on the
body's triangles: a layer's section less the walls round every outline of it (`[fdm] walls` x the nozzle), where the
layers a skin's thickness above and below it are solid too (`[fdm] skin`). For filament printing alone
(`aicad.process.Process.extruded`): a sintered or a resin part is solid."""
from functools import lru_cache

import numpy as np
import shapely
from OCP.gp import gp_Pnt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from aicad.kernel.faces import FaceKey, volume_props
from aicad.kernel.integrals import Properties
from aicad.kernel.triangulate import body_mesh
from aicad.process import print_direction_of, printer_settings, process_of, processes

CHORD, TURN = 0.05, 0.35  # mm, rad: the triangles sliced
JOIN = 1e-3  # mm: two faces' mesh points on the edge they share
UPRIGHT = 1e-6  # the most a triangle's unit normal leans up or down for the layers it crosses to be alike
LAYERS = 400  # the most layers a body is sliced into; a taller one's are thicker than the printer's


def matter(node, profile):
    """The volume properties of what `node`'s placed body is made of (world): the body's own, or a filament print's
    less what its infill leaves out of its core."""
    solid = volume_props(node.body.shape)
    if not processes()[process_of(node.part, profile).value].extruded:
        return solid
    fdm = printer_settings(profile)
    if fdm.infill == 1:
        return solid
    core = _core(FaceKey((node.local_body or node.body).shape), tuple(print_direction_of(node.part, profile).value),
                 fdm.walls * fdm.nozzle.value, fdm.skin.value, fdm.layer_height.value)
    if core is None:
        return solid
    return _less(solid, _placed(core, node.placement if node.local_body else None), 1 - fdm.infill)


def _less(solid, core: Properties, share: float) -> Properties:
    """`solid` with `share` of `core` taken out of it."""
    c = solid.CentreOfMass()
    at, mat = np.array([c.X(), c.Y(), c.Z()]), solid.MatrixOfInertia()
    inertia = np.array([[mat.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    size, out = solid.Mass() - share * core.size, share * core.size
    centre = (solid.Mass() * at - out * core.centre) / size
    second = np.trace(inertia) / 2 * np.eye(3) - inertia + solid.Mass() * np.outer(at - centre, at - centre)
    off = core.centre - centre
    return Properties(size, centre, second - share * core.second - out * np.outer(off, off))


def _placed(core: Properties, trsf) -> Properties:
    if trsf is None:
        return core
    p = gp_Pnt(*map(float, core.centre)).Transformed(trsf)
    turn = np.array([[trsf.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    return Properties(core.size, np.array([p.X(), p.Y(), p.Z()]), turn @ core.second @ turn.T)


@lru_cache(maxsize=256)
def _core(key: FaceKey, up: tuple, wall: float, skin: float, layer: float) -> Properties | None:
    """The part of a body (`key`'s shape) that its slicer fills sparsely, printed along `up`; None where there is none."""
    nodes, corners, _ = body_mesh(key.face, CHORD, TURN)
    across = _axes(np.asarray(up, float))
    nodes = _joined(nodes) @ across.T
    low, high = nodes[:, 2].min(), nodes[:, 2].max()
    count = int(min(LAYERS, max(1, np.ceil((high - low) / layer))))
    step = (high - low) / count
    heights = low + (np.arange(count) + 0.5) * step
    sections = _sections(nodes[corners], heights)
    deep = round(skin / step)
    size, first, second = 0.0, np.zeros(3), np.zeros((3, 3))
    seen = moments = None
    for i in range(deep, count - deep):
        near = {id(s): s for s in [sections[i], *sections[i - deep:i + deep + 1]]}  # itself, then those its skins need
        if [*near] != seen:
            seen, core = [*near], sections[i].buffer(-wall, quad_segs=4)
            for section in [*near.values()][1:]:
                if not section.covers(core):
                    core = core.intersection(section)
            moments = _moments(core)
        a, m, s = moments
        z = heights[i]
        size += a * step
        first += np.array([*m, a * z]) * step
        second[:2, :2] += s * step
        second[:2, 2] += m * z * step
        second[2, :2] += m * z * step
        second[2, 2] += a * (z * z + step * step / 12) * step
    if size <= 0:
        return None
    centre = first / size
    second -= size * np.outer(centre, centre)
    return Properties(size, centre @ across, across.T @ second @ across)


def _axes(up: np.ndarray) -> np.ndarray:
    """The rows of a right-handed frame whose third is `up`."""
    n = up / np.linalg.norm(up)
    u = np.cross(n, np.eye(3)[np.argmin(np.abs(n))])
    u /= np.linalg.norm(u)
    return np.array([u, np.cross(n, u), n])


def _joined(nodes: np.ndarray) -> np.ndarray:
    """`nodes` with those within `JOIN` of one another made one point: each face brings its own of a shared edge."""
    pairs = cKDTree(nodes).query_pairs(JOIN, output_type="ndarray")
    links = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(nodes),) * 2)
    _, group = connected_components(links, directed=False)
    _, first = np.unique(group, return_index=True)
    return nodes[first][group]


def _sections(triangles: np.ndarray, heights: np.ndarray) -> list:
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


def _moments(region) -> tuple[float, np.ndarray, np.ndarray]:
    """A plane region's area, first moments and second moments about the origin (Green's theorem on its outlines)."""
    area, first, second = 0.0, np.zeros(2), np.zeros((2, 2))
    for polygon in shapely.get_parts(region):
        if polygon.geom_type != "Polygon":
            continue
        polygon = shapely.geometry.polygon.orient(polygon)
        for ring in (polygon.exterior, *polygon.interiors):
            p = shapely.get_coordinates(ring)
            a, b = p[:-1], p[1:]
            w = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
            area += w.sum() / 2
            first += (w[:, None] * (a + b)).sum(axis=0) / 6
            both = a + b
            second += (np.einsum("n,ni,nj->ij", w, both, both) + np.einsum("n,ni,nj->ij", w, a, a)
                       + np.einsum("n,ni,nj->ij", w, b, b)) / 24
    return area, first, second
