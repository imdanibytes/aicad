"""Readings across a whole face or part, not at its nearest point: `across(a, b)`, how much of one face set lies
across from another and how far the farthest of that is (`gap(at_most=)`), and `closed_sides(x, inside)`, which sides of a part another has material beyond
(`fits`). Both read points spread over the shape's own triangles (`kernel.triangulate`), split to an eighth of its
size."""
from typing import NamedTuple

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.gp import gp_Pnt

from aicad.core.directions import DIRECTIONS
from aicad.kernel.cnc_brep import normal_at
from aicad.kernel.faces import faces_of
from aicad.kernel.measure.distance import _solutions
from aicad.kernel.triangulate import ANGLE, DEFLECTION, body_mesh

SHARE = 8  # a shape's triangles are split to this share of its size
CLOSER = 5  # times the triangles round the farthest point are split again
ON = 1e-6  # mm: a point this close to a face lies on it
FACING = 0.5 ** 0.5  # two normals opposed to 45deg face each other
STRAIGHT = 1e-3  # rad: a line this near a face's normal runs straight ahead of it
LINES = 256  # lines cast a side, each for an equal part of what faces it


def _split(triangles, longest: float):
    """`(m, 3, 3)` triangles, each split in four until no side is over `longest`."""
    done = []
    while len(triangles):
        long = np.linalg.norm(triangles - np.roll(triangles, 1, axis=1), axis=2).max(axis=1) > longest
        done.append(triangles[~long])
        triangles = _quarters(triangles[long])
    return np.concatenate(done)


def _quarters(triangles):
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    return np.concatenate([np.stack(t, axis=1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])


def _spread(shape):
    """`shape`'s triangles, split to `SHARE` of its size."""
    nodes, corners, _ = body_mesh(shape, DEFLECTION, ANGLE)
    return _split(nodes[corners], max(float(np.linalg.norm(np.ptp(nodes, axis=0))) / SHARE, DEFLECTION))


def vertex_at(p):
    return BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, p))).Vertex()


class Across(NamedTuple):
    """What of one face set lies across from another: its `share` by area, and of that the point farthest from the
    other (`distance`, `p`, and `q` nearest it on the other); None where none of it does."""

    share: float
    distance: float | None = None
    p: tuple | None = None
    q: tuple | None = None


def across(a, b, either: bool = False) -> Across:
    """What of the faces `a` lies across from the faces `b`: the points whose nearest point of `b` is straight ahead
    along `b`'s normal, not over its edge, where the two faces face each other (`either`: `b` is a plane, which faces
    both ways). Read at `a`'s triangles' corners, then ever closer round the farthest."""
    sides, read = faces_of(b), {}

    def ahead(p, normal) -> tuple | None:
        """`(distance, point on b)` of `p`, a corner of a triangle with this normal, None where it is not across."""
        key = (*map(float, p), *normal)
        if key not in read:
            gap, pairs = _solutions(vertex_at(p), b)
            q = pairs[0][1]
            off = np.array(q) - np.array(p)
            there = sides if len(sides) == 1 else [f for f in sides if _solutions(vertex_at(q), f)[0] <= ON]
            read[key] = (gap, q) if any(
                (n @ normal < -FACING or either and abs(n @ normal) > FACING)
                and (gap <= ON or np.linalg.norm(np.cross(off, n)) <= STRAIGHT * gap)
                for n in (normal_at(f, q) for f in there) if n is not None) else None
        return read[key]

    def corners(triangles) -> list:
        normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        normal = np.round(normal / np.linalg.norm(normal, axis=1, keepdims=True), 9)
        return [[(ahead(p, tuple(n)), tuple(map(float, p))) for p in t] for t, n in zip(triangles, normal)]

    def far(corner) -> float:
        return max((hit[0] for hit, _ in corner if hit is not None), default=-1.0)

    triangles = _spread(a)
    met = corners(triangles)
    area = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
    share = float(area @ [sum(hit is not None for hit, _ in c) / 3 for c in met] / area.sum())
    if share <= 0:
        return Across(0.0)
    worst = max((c for t in met for c in t if c[0] is not None), key=lambda c: c[0][0])
    for _ in range(CLOSER):
        triangles = _quarters(triangles[sorted(range(len(met)), key=lambda i: -far(met[i]))[:4]])
        met = corners(triangles)
        worst = max([worst, *(c for t in met for c in t if c[0] is not None)], key=lambda c: c[0][0])
    (distance, q), p = worst
    return Across(share, distance, p, q)


def closed_sides(x, inside) -> dict[str, float]:
    """For each of the six directions, the share of what of `x` faces it that has `inside` beyond it that way."""
    skin, walls = _spread(x), (lambda m: m[0][m[1]])(body_mesh(inside, DEFLECTION, ANGLE))
    normal = np.cross(skin[:, 1] - skin[:, 0], skin[:, 2] - skin[:, 0])
    out = {}
    for name, d in DIRECTIONS.items():
        facing = np.cumsum(np.maximum(normal @ np.array(d), 0.0))
        picks = np.searchsorted(facing, (np.arange(LINES) + 0.5) / LINES * facing[-1])
        out[name] = float(np.mean(_met(skin[picks].mean(axis=1), next(i for i in range(3) if d[i]), sum(d), walls)))
    return out


def _met(points, axis: int, sign: float, triangles):
    """Whether the line from each of `points` along `axis` (`sign` its way) meets one of `triangles`: one touching
    the point, to the two meshes' chord error, among them."""
    u, v = (i for i in range(3) if i != axis)
    a, b, c = (triangles[:, i] for i in range(3))
    area = (b[:, u] - a[:, u]) * (c[:, v] - a[:, v]) - (b[:, v] - a[:, v]) * (c[:, u] - a[:, u])
    flat = np.abs(area) > 1e-12  # else edge on to the line
    a, b, c, area = a[flat], b[flat], c[flat], area[flat]

    def side(p, q, at):
        return ((q[:, u] - p[:, u]) * (at[v] - p[:, v]) - (q[:, v] - p[:, v]) * (at[u] - p[:, u])) / area

    met = []
    for at in points:
        wa, wb, wc = side(b, c, at), side(c, a, at), side(a, b, at)
        beyond = sign * (wa * a[:, axis] + wb * b[:, axis] + wc * c[:, axis] - at[axis])
        met.append(bool(np.any((np.minimum(np.minimum(wa, wb), wc) >= -1e-9) & (beyond >= -2 * DEFLECTION))))
    return met
