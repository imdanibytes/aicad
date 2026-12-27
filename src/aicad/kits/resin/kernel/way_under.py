"""How a part printed flat comes off its build plate: `off_the_plate`, by a hand that levers it over, or a flat screwdriver.

By hand, a part turns over the edge of its base: the push at its top is what holds the plate, spread over the base, times
half the base's narrow side over the part's height. So a low part holds where a taller one with more on the plate lets go.

The screwdriver is read as a flat blade lying on the plate, as wide and as thick as `[sla] pry_gap` is wide and high, pushed in from
outside square to an edge of the part. It is under the part where the gap's depth of its front has material over it, no
steeper than 45deg from the blade's top. The part is read as it prints: its long-lit first layers swelled by `first_layer_bevel`."""
import math
from dataclasses import dataclass

import numpy as np
import shapely
from OCP.TopoDS import TopoDS_Shape

from aicad.core.vec import face_axes, unit
from aicad.kernel.triangulate import body_mesh
from aicad.kits.resin.resin_settings import long_lit
from aicad.kernel.plan_sections import joined, sections_at

CHORD, TURN = 0.02, 0.2  # mm, rad: the triangles cut level
LEVELS = 6  # the heights the blade's thickness, and what is over it, are read at
CLOSE = 0.02  # mm: an outline's detail, and how far the blade stays off it
COVERED = 0.9  # of the blade's front, how much has the part over it: a round part's edge curves away from it


@dataclass(frozen=True)
class Removal:
    """How a part comes off: the `stuck` area on the plate (mm²), the `hold` a hand levers against (mm², the module
    docstring), its `lever`, half the base's narrow side (mm), and how many `places` the blade gets under it, a blade's width
    apart or more, of the `needed`: none where a hand does it."""

    stuck: float
    hold: float
    lever: float
    places: int
    needed: int

    @property
    def by_hand(self) -> bool:
        return self.needed == 0


def off_the_plate(shape: TopoDS_Shape, up, stuck: float, sla) -> Removal:
    """How `shape`, printed `up` with `stuck` mm² flat on the plate, comes off it."""
    wide, deep, high = (q.value for q in sla.pry_gap)
    nodes, corners, _ = body_mesh(shape, CHORD, TURN)
    d = unit(up)
    points = joined(nodes) @ np.array([*face_axes(d), d]).T
    floor, mesh = points[:, 2].min(), points[corners]
    lever = _narrow(shapely.multipoints(points[points[:, 2] < floor + CLOSE][:, :2])) / 2
    hold = stuck * lever / float(points[:, 2].max() - floor)
    if hold <= sla.max_hand_hold.value:
        return Removal(stuck, hold, lever, 0, 0)
    needed = math.ceil(stuck / sla.max_stuck_area.value)
    steps = (np.arange(LEVELS) + 0.5) / LEVELS
    beside = sections_at(mesh, floor + high * steps)
    swelled = long_lit(sla)
    beside = shapely.union_all([s.buffer(sla.first_layer_bevel.value) if high * t < swelled else s
                                for s, t in zip(beside, steps)])
    over = shapely.union_all(sections_at(mesh, floor + high + deep * steps))
    if beside.is_empty or over.is_empty:
        return Removal(stuck, hold, lever, 0, needed)
    shapely.prepare(beside)
    at, blades, fronts = _blades(beside.simplify(CLOSE), wide, deep)
    clear = shapely.area(shapely.intersection(blades, beside)) < CLOSE * wide
    under = shapely.area(shapely.intersection(fronts[clear], over)) >= COVERED * wide * deep
    found: list = []
    for place in at[clear][under]:
        if all(np.linalg.norm(place - other) >= wide for other in found):
            found.append(place)
    return Removal(stuck, hold, lever, len(found), needed)


def _narrow(base) -> float:
    """The shorter side of the smallest rectangle round `base`."""
    corners = shapely.get_coordinates(shapely.minimum_rotated_rectangle(base))
    return float(np.linalg.norm(np.diff(corners[:3], axis=0), axis=1).min())


def _blades(outline, wide: float, deep: float) -> tuple:
    """`(their places, blades, their fronts)`: a blade square to `outline` at every half of its width along it, reaching out past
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
    return at, reaching(long), reaching(deep)
