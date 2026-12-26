"""Whether a scraper gets under a part printed flat on its build plate: `way_under`.

The scraper is a flat blade lying on the plate, as wide and as thick as `[sla] pry_gap` is wide and high, pushed in from
outside square to an edge of the part. It is under the part where the gap's depth of its front has material over it, no
steeper than 45deg from the blade's top. The part is read as it prints: its bottom layers swelled by `first_layer_bevel`."""
import numpy as np
import shapely
from OCP.TopoDS import TopoDS_Shape

from aicad.core.vec import face_axes, unit
from aicad.kernel.triangulate import body_mesh
from aicad.kernel.plan_sections import joined, sections_at

CHORD, TURN = 0.02, 0.2  # mm, rad: the triangles cut level
LEVELS = 6  # the heights the blade's thickness, and what is over it, are read at
CLOSE = 0.02  # mm: an outline's detail, and how far the blade stays off it
COVERED = 0.9  # of the blade's front, how much has the part over it: a round part's edge curves away from it


def way_under(shape: TopoDS_Shape, up, sla) -> bool:
    """Whether the blade gets under `shape`, printed `up`, anywhere round its edge."""
    wide, deep, high = (q.value for q in sla.pry_gap)
    nodes, corners, _ = body_mesh(shape, CHORD, TURN)
    d = unit(up)
    points = joined(nodes) @ np.array([*face_axes(d), d]).T
    floor, mesh = points[:, 2].min(), points[corners]
    steps = (np.arange(LEVELS) + 0.5) / LEVELS
    beside = sections_at(mesh, floor + high * steps)
    swelled = sla.bottom_layers * sla.layer_height.value
    beside = shapely.union_all([s.buffer(sla.first_layer_bevel.value) if high * t < swelled else s
                                for s, t in zip(beside, steps)])
    over = shapely.union_all(sections_at(mesh, floor + high + deep * steps))
    if beside.is_empty or over.is_empty:
        return False
    shapely.prepare(beside)
    blades, fronts = _blades(beside.simplify(CLOSE), wide, deep)
    clear = shapely.area(shapely.intersection(blades, beside)) < CLOSE * wide
    return bool((shapely.area(shapely.intersection(fronts[clear], over)) >= COVERED * wide * deep).any())


def _blades(outline, wide: float, deep: float) -> tuple:
    """`(blades, their fronts)`: a blade square to `outline` at every half of its width along it, reaching out past
    everything, and the `deep` of it at the outline."""
    low, high = np.reshape(outline.bounds, (2, 2))
    long = float(np.linalg.norm(high - low)) + wide
    at, out = [], []
    for polygon in shapely.get_parts(shapely.orient_polygons(outline)):
        ring = shapely.get_coordinates(polygon.exterior)
        for a, b in zip(ring[:-1], ring[1:]):
            size = float(np.linalg.norm(b - a))
            if size < 1e-9:
                continue
            along = (b - a) / size
            for t in (np.arange(n := int(np.ceil(2 * size / wide)) | 1) + 0.5) / n:  # an odd count: the middle is one
                at.append(a + t * (b - a))
                out.append((along[1], -along[0]))  # the material is on the left
    at, out = np.array(at), np.array(out)
    at, side = at + CLOSE * out, np.stack([-out[:, 1], out[:, 0]], axis=1) * wide / 2

    def reaching(length: float) -> np.ndarray:
        return shapely.polygons(np.stack([at - side, at + side, at + side + length * out, at - side + length * out], axis=1))
    return reaching(long), reaching(deep)
