"""Where a drilled hole starts (the `cnc-hole-entry` lint, and a leaning hole's place on its drawing): how far the
face its drill meets leans from square, and what stands in the drill's way behind it. Both are read on the finished body, by lines along the hole's axis.

Beside the bore, eight lines cross the material the drill goes through: the face each one enters by is a piece of the
face the drill meets, and the median of their normals is that face's direction there (a cross hole through a bar's middle
meets it square, one off its middle does not, and a flat whose edge the bore's own edge runs over is still the flat). Down the bore, the axis and eight lines just inside its wall cross
whatever stands behind the mouth. A hole that comes out may be drilled from either end, and is read from the better."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.kernel.cnc_brep import normal_at

BESIDE = 0.25  # mm: the lines beside the bore run this far outside its wall, in the material
WITHIN = 0.9  # and the ones down the drill at this x its radius
ROUND = 8  # lines round the axis
TOUCH = 1e-3  # mm


@dataclass(frozen=True)
class DrillStart:
    """One hole's start from one end: the `tilt` (deg) of the face the drill meets, the free length behind it
    (`room`, mm; inf with nothing there, 0 where the hole never comes out) and the `point` it starts at."""

    tilt: float
    room: float
    point: tuple


def _material(rays, point, direction) -> list:
    """`[(in, out, face in, face out)]`: the material along the whole line through `point`, by distance from it."""
    back = 1e4
    start = tuple(p - back * d for p, d in zip(point, direction))
    found = [(t - back, f) for t, f in rays.crossings(start, direction)]
    return [(a[0], b[0], a[1], b[1]) for a, b in zip(found, found[1:])
            if rays.inside(tuple(p + (a[0] + b[0]) / 2 * d for p, d in zip(point, direction)))]


def entries(rays, axis, r: float, depth: float | None) -> list[DrillStart]:
    """The `DrillStart` from the hole's mouth and, where it comes out (`depth` None), from its far end: `axis` a `HoleAxis`
    of radius `r`."""
    turns = [2 * math.pi * k / ROUND for k in range(ROUND)]
    end = math.inf if depth is None else depth
    beside = [[m for m in _material(rays, axis.at(0, r + BESIDE, t), axis.direction)
               if m[1] > TOUCH and m[0] < end - TOUCH] for t in turns]
    down = [_material(rays, axis.at(0, WITHIN * r * k, t), axis.direction)
            for k, t in ((0, 0.0), *((1, t) for t in turns))]
    if not any(beside):
        return []
    near = _entry(axis, r, 1, [m[0][::2] if m else None for m in beside], down, turns)
    if depth is not None:
        return [near]
    return [near, _entry(axis, r, -1, [m[-1][1::2] if m else None for m in beside], down, turns)]


def _median(normals) -> np.ndarray:
    """The point the least far from all of `normals` in sum (Weiszfeld's steps from their mean): the direction most of
    them share, where a mean is turned by the few that differ, and the middle one of a round face's."""
    if not normals:
        return np.zeros(3)
    n = np.array(normals, float)
    at = n.mean(axis=0)
    for _ in range(100):
        weight = 1 / np.maximum(np.linalg.norm(n - at, axis=1), 1e-9)
        at = (weight[:, None] * n).sum(axis=0) / weight.sum()
    return at


def _entry(axis, r, way, starts, down, turns) -> DrillStart:
    """The start from the mouth (`way` 1) or from the far end (-1): `starts` the `(distance, face)` each line beside
    the bore goes in by (None where it meets nothing), `down` the material along the axis, then along each of
    `turns`."""
    normals = [normal_at(s[1], axis.at(s[0], r + BESIDE, t)) for s, t in zip(starts, turns) if s]
    face = _median([n for n in normals if n is not None])
    size = float(np.linalg.norm(face))
    lean = -way * float(face @ np.array(axis.direction)) / size if size > 1e-9 else 1.0
    mouth = way * float(np.median([s[0] for s in starts if s]))
    room = math.inf
    for line, start in zip(down, (None, *starts)):
        level = way * start[0] if start else mouth  # where the drill meets the part, on this line
        for a, b, *_ in line:
            lo, hi = sorted((way * a, way * b))
            if hi <= level + TOUCH:
                room = min(room, level - hi)  # it stands behind the mouth
            elif lo < level - 2 * r or ((hi <= TOUCH if way == 1 else a > -TOUCH) and hi - lo > 2 * r):
                # closed over: from the far end by the metal left between it and the mouth (a drilling that ends in a
                # cross drilling); a sliver a leaning face leaves in the mouth is the drill's to cut
                room = 0.0
    return DrillStart(math.degrees(math.acos(max(-1.0, min(1.0, lean)))), max(room, 0.0), axis.at(way * mouth))
