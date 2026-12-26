"""The plain round holes of a body that a drill can make, read off its faces however they were modelled."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps

from aicad.kernel.faces import bore_of
from aicad.kernel.nondestructive import shared_volume

ONE_LINE = 1e-5  # mm: walls whose axes and radii are this near are one hole's
CLEAR = 0.02  # mm: how far inside the walls, and how far past both ends, the drill's room is looked at
HALF = 0.5  # of a turn: a wall that goes no further round is a slot's end or a rounded corner


@dataclass
class RoundBore:
    """A round hole open at both ends: `faces`, the numbers of its walls; a point `at` of its axis at one end, the `way` along it to
    the other, its `depth` and `d`."""

    faces: list
    at: np.ndarray
    way: np.ndarray
    depth: float
    d: float


def round_bores(shape, faces: list, which) -> list:
    """The `RoundBore`s whose walls are among `which` of `faces`, those of the body `shape`. A hole crossed by a slot, a keyway or a
    gap is one hole; one with a floor or a step at an end isn't here: a drill's point would cut into that."""
    out = []
    for walls in _in_line([w for w in (_wall(i, faces[i]) for i in which) if w is not None]):
        whole = _bore(shape, walls)
        for bore in [whole] if whole else [_bore(shape, some) for some in _touching(walls)]:
            if bore:
                out.append(bore)
    return out


def _wall(i: int, face):
    """`(number, axis point, way, radius, from, to, area)` of the inside of a cylinder, else None."""
    if not bore_of(face):
        return None
    c = BRepAdaptor_Surface(face).Cylinder()
    o, z = c.Axis().Location(), c.Axis().Direction()
    at, way = np.array([o.X(), o.Y(), o.Z()]), np.array([z.X(), z.Y(), z.Z()])
    v = BRepTools.UVBounds_s(face)[2:]
    if way[np.argmax(np.abs(way))] < 0:
        way, v = -way, (-v[1], -v[0])
    foot = at - (at @ way) * way  # one point for all on the line
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return i, foot, way, c.Radius(), at @ way + v[0], at @ way + v[1], props.Mass()


def _in_line(walls: list) -> list:
    out: list = []
    for w in walls:
        for group in out:
            g = group[0]
            if abs(w[3] - g[3]) < ONE_LINE and np.abs(w[1] - g[1]).max() < ONE_LINE and w[2] @ g[2] > 1 - 1e-9:
                group.append(w)
                break
        else:
            out.append([w])
    return out


def _touching(walls: list) -> list:
    """The walls of one line in runs with no gap between them."""
    out: list = []
    for w in sorted(walls, key=lambda w: w[4]):
        if out and w[4] <= max(o[5] for o in out[-1]) + ONE_LINE:
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _bore(shape, walls: list):
    _, foot, way, r, *_ = walls[0]
    runs = [(min(w[4] for w in run), max(w[5] for w in run)) for run in _touching(walls)]
    low, high = runs[0][0], max(b for _, b in runs)
    round_ = sum(w[6] for w in walls) / (2 * math.pi * r * sum(b - a for a, b in runs))
    if r <= CLEAR or round_ <= HALF + 1e-6:
        return None
    start = foot + (low - CLEAR) * way
    drill = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*way)), r - CLEAR, high - low + 2 * CLEAR).Shape()
    if shared_volume(drill, shape) > 1e-9:
        return None
    return RoundBore([w[0] for w in walls], foot + low * way, way, float(high - low), 2 * r)
