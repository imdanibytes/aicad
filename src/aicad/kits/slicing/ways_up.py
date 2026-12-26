"""Which way up to print a part so that its supports touch it least: the ways worth slicing (`likely_ways`), told from its triangles
alone, and the turn on the bed that fits a part too long for it (`turn_to_fit`).

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math

import numpy as np
from scipy.spatial import ConvexHull

LEAN = 200  # tilted ways looked at for resin, spread evenly: about 14 degrees apart
APART = math.cos(math.radians(20))  # two ways nearer than this are one, when some are picked to slice
FLAT = 1e-3  # mm: a face this near the bed lies on it
STANDS = 0.05  # the share of its underside a filament part must lie on: on less, its supports alone would hold it


def _spread(count: int) -> np.ndarray:
    """`count` ways spread evenly over all round."""
    k = np.arange(count) + 0.5
    high, turn = 1 - 2 * k / count, math.pi * (1 + 5**0.5) * k
    flat = np.sqrt(1 - high**2)
    return np.column_stack((flat * np.cos(turn), flat * np.sin(turn), high))


def _faces_down(mesh: np.ndarray) -> np.ndarray:
    """The ways up that lay the part on one of the flats of its outer hull."""
    return np.unique((-ConvexHull(np.unique(mesh.reshape(-1, 3).round(6), axis=0)).equations[:, :3]).round(6), axis=0) + 0.0


def likely_ways(mesh: np.ndarray, resin: bool, overhang: float, clean: np.ndarray, count: int, fits, now) -> list:
    """The `count` ways up, in the axes of `mesh` (n, 3, 3), most likely to need the least support, the best first and none near another
    or `now`. Filament needs a flat to stand on; resin may lean any way. `overhang`: the degrees from upright past which a face is held;
    `clean` (n): the triangles no support may touch; `fits(way)`: whether the printer takes it."""
    normals = np.cross(mesh[:, 1] - mesh[:, 0], mesh[:, 2] - mesh[:, 0]) / 2
    area, points = np.linalg.norm(normals, axis=1), mesh.reshape(-1, 3)
    ways, steep, asked = _faces_down(mesh), math.sin(math.radians(overhang)), []
    for way in np.concatenate((ways, _spread(LEAN))) if resin else ways:
        way = way / np.linalg.norm(way)
        high = points @ way
        down, low = -(normals @ way), high.reshape(-1, 3).max(axis=1) < high.min() + FLAT
        held = (down > area * steep + 1e-9) & (resin | ~low)
        if (held & clean).any() or not resin and down[low & (down > 0)].sum() < STANDS * down[down > 0].sum():
            continue
        asked.append((round(float(down[held].sum()), 3), float(np.ptp(high)), tuple(float(v) for v in way)))
    picked = [np.asarray(now, float) / np.linalg.norm(now)]
    for _, _, way in sorted(asked):  # the least to hold up, and of alike ones the lowest
        if len(picked) > count:
            break
        if max(float(np.dot(way, p)) for p in picked) < APART and fits(way):
            picked.append(np.array(way))
    return [tuple(float(v) for v in p) for p in picked[1:]]


def turned(degrees: float) -> np.ndarray:
    """The turn about the upright by `degrees`, as a matrix."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def turn_to_fit(mesh: np.ndarray, past) -> float:
    """The degrees to turn the part on the bed: 0 where it fits as it is, else the turn, in steps of 5, with the most room; `past(size)`
    says how far a box of that size runs past what the printer reaches, below 0 where it fits."""
    points = mesh.reshape(-1, 3)
    if past(np.ptp(points, axis=0)) <= 0:
        return 0.0
    points = np.unique(points.round(6), axis=0)
    return min((float(d) for d in range(0, 180, 5)), key=lambda d: (round(past(np.ptp(points @ turned(d).T, axis=0)), 6), d))


__all__ = ["likely_ways", "turn_to_fit", "turned"]
