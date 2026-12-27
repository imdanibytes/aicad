"""How a part printed flat comes off its build plate: `off_the_plate`, by a hand that levers it over, or a flat screwdriver.

By hand, a part turns over the edge of its base: the push at its top is what holds the plate, spread over the base, times
half the base's narrow side over the part's height. So a low part holds where a taller one with more on the plate lets go.

The screwdriver is read as a flat blade lying on the plate, as wide and as thick as `[sla] pry_gap` is wide and high, pushed in from
outside square to an edge of the part. It is under the part where the gap's depth of its front has material over it, no
steeper than 45deg from the blade's top. The part is read as it prints: its long-lit first layers swelled by `first_layer_bevel`,
and what is over the blade filled in downward (`resin_settings.opening`), so the space drawn there must be higher than the blade."""
import math
from dataclasses import dataclass

import numpy as np
import shapely
from OCP.TopoDS import TopoDS_Shape

from aicad.core.vec import face_axes, unit
from aicad.kernel.triangulate import body_mesh
from aicad.kernel.plan_sections import joined, sections_at
from aicad.kits.resin.resin_settings import FILLS, long_lit, opening

CHORD, TURN = 0.02, 0.2  # mm, rad: the triangles cut level
LEVELS = 6  # the heights the space for the blade, and what is over it, are read at
SPACES = 9  # how many heights of that space are tried, from the blade's up to where a tall part's roof fills in no more
CLOSE = 0.02  # mm: an outline's detail, and how far the blade stays off it
STEP = 0.5  # mm: between the heights a part is read at for how tall it is over the blade
THERE = 0.1  # of the blade's front, how much of it the part is over to count there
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


class OnPlate:
    """A body as it lies on the build plate, `up` away from it: heights are over the plate, and plans in `up`'s own axes (mm)."""

    def __init__(self, shape: TopoDS_Shape, up):
        nodes, self._corners, _ = body_mesh(shape, CHORD, TURN)
        d = unit(up)
        self._frame = np.array([*face_axes(d), d])
        self.points = joined(nodes) @ self._frame.T
        self.floor = self.points[:, 2].min()
        self.height = float(self.points[:, 2].max() - self.floor)

    def outline(self, corners) -> shapely.Polygon:
        """The polygon of these points of the body's own space, in plan."""
        return shapely.Polygon((np.asarray(corners) @ self._frame.T)[:, :2])

    def sections(self, heights) -> list:
        return sections_at(self.points[self._corners], self.floor + np.asarray(heights))

    def tall(self, places, low: float, high: float) -> np.ndarray:
        """How tall the part is over each of the outlines `places`, read from `low` to `high` up: `low` where nothing is over it."""
        places = np.asarray(places)
        found, least = np.full(len(places), low), THERE * shapely.area(places)
        heights = np.arange(low + STEP / 2, min(high, self.height), STEP)
        for h, section in zip(heights, self.sections(heights)):
            found[shapely.area(shapely.intersection(places, section)) > least] = h + STEP / 2
        return found


def off_the_plate(shape: TopoDS_Shape, up, stuck: float, sla) -> Removal:
    """How `shape`, printed `up` with `stuck` mm² flat on the plate, comes off it."""
    laid = OnPlate(shape, up)
    lever = _narrow(shapely.multipoints(laid.points[laid.points[:, 2] < laid.floor + CLOSE][:, :2])) / 2
    hold = stuck * lever / laid.height
    if hold <= sla.max_hand_hold.value:
        return Removal(stuck, hold, lever, 0, 0)
    needed = math.ceil(stuck / sla.max_stuck_area.value)
    wide, _, high = (q.value for q in sla.pry_gap)
    fill, found = sla.roof_fill.value, []
    for space in np.linspace(high, high + fill, SPACES) if fill else (high,):
        for place in _under(laid, space, sla):
            if all(np.linalg.norm(place - other) >= wide for other in found):
                found.append(place)
        if len(found) >= needed:
            break
    return Removal(stuck, hold, lever, len(found), needed)


def _under(laid: OnPlate, space: float, sla) -> np.ndarray:
    """Where the blade gets under the part through a gap `space` high, high enough to stay open for it."""
    wide, deep, high = (q.value for q in sla.pry_gap)
    fill, swelled = sla.roof_fill.value, long_lit(sla)
    steps = (np.arange(LEVELS) + 0.5) / LEVELS
    beside = shapely.union_all([s.buffer(sla.first_layer_bevel.value) if space * t < swelled else s
                                for s, t in zip(laid.sections(space * steps), steps)])
    over = shapely.union_all(laid.sections(space + deep * steps))
    if beside.is_empty or over.is_empty:
        return np.empty((0, 2))
    shapely.prepare(beside)
    at, blades, fronts = _blades(beside.simplify(CLOSE), wide, deep)
    good = shapely.area(shapely.intersection(blades, beside)) < CLOSE * wide
    good[good] = shapely.area(shapely.intersection(fronts[good], over)) >= COVERED * wide * deep
    if fill and good.any():
        tall = laid.tall(fronts[good], space, high + fill * (1 + 1 / FILLS))
        good[good] = [opening(high, fill, t) <= space + CLOSE for t in tall]
    return at[good]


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
