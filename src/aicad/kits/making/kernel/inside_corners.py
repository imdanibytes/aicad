"""The corners a turning cutter rounds: where two faces meet inside, or a fillet lies between them, and whether some mill
of the route leaves the radius the part has there. The height maps blur a corner by the route's slack; this reads it off
the exact faces, so a cutter too big for a pocket's corners is never passed as near enough.

A corner that runs along the tool takes a cutter of its own radius or less, and a sharp one none at all. A corner square
to the tool (a floor's edge) takes a cutter whose end is rounded by no more than it. Either is judged by the mills that
swept the faces beside it."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_IN

from aicad.kernel.cnc_brep import normal_at, read
from aicad.kernel.faces import FaceKey

SMOOTH = math.cos(math.radians(1.0))  # two faces nearer one plane than this meet smoothly
ALONG, SQUARE = 0.9999, 0.01  # a corner's direction against the tool's
NEAR = 0.01  # mm: a corner's radius read as the cutter's


@dataclass(frozen=True)
class InsideCorner:
    """Faces `a` and `b` (indices) meeting inside at `at` along `way`, with radius `r`; `normals` the outward normals
    either side."""

    a: int
    b: int
    at: np.ndarray
    way: np.ndarray
    r: float
    normals: tuple


def inside_corners(piece) -> list:
    """The inside corners of each of `piece`'s bodies, in its frame: sharp ones at an edge, rounded ones by their fillet's cylinder."""
    return [c for b in piece.bodies for c in _of_body(b)]


def _of_body(part) -> list:
    body, out = read(part.node), []
    for f in body.faces:
        if f.kind != "cyl" or not f.concave or f.hole:
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f.face)
        if u1 - u0 >= math.pi - 1e-6:
            continue  # a bore or a slot's end: the maps read whether a cutter fits in it
        ends = []
        for u in (u0, u1):
            p = _point(f, u, (v0 + v1) / 2)
            ends.append(normal_at(f.face, p, f))
        out.append(InsideCorner(f.index, f.index, _point(f, (u0 + u1) / 2, (v0 + v1) / 2), f.axis, f.r, tuple(ends)))
    for edge in body.edges:
        found = _sharp(body, edge)
        if found is not None:
            out.append(found)
    return [InsideCorner(c.a + part.first, c.b + part.first, part.moved(c.at), part.turn @ c.way, c.r,
                         tuple(part.turn @ n for n in c.normals)) for c in out]


def _point(f, u: float, v: float) -> np.ndarray:
    p = BRepAdaptor_Surface(f.face).Value(u, v)
    return np.array((p.X(), p.Y(), p.Z()))


def _sharp(body, edge) -> InsideCorner | None:
    recs = body.edge_faces.get(FaceKey(edge), [])
    if len(recs) != 2:
        return None  # a seam, or a face's own edge
    curve = BRepAdaptor_Curve(edge)
    middle = (curve.FirstParameter() + curve.LastParameter()) / 2
    p, d = curve.Value(middle), curve.DN(middle, 1)
    at, way = np.array((p.X(), p.Y(), p.Z())), np.array((d.X(), d.Y(), d.Z()))
    n1, n2 = (normal_at(r.face, at, r) for r in recs)
    if n1 is None or n2 is None or n1 @ n2 > SMOOTH or np.linalg.norm(way) < 1e-9:
        return None
    if not (body.inside(at + 0.01 * n1 - 0.01 * n2) == TopAbs_IN and body.inside(at + 0.01 * n2 - 0.01 * n1) == TopAbs_IN):
        return None  # an outside corner
    return InsideCorner(recs[0].index, recs[1].index, at, way / np.linalg.norm(way), 0.0, (n1, n2))


def _worked(run, stage, c, near, reach: float, swept, floor: bool) -> bool:
    """Whether the mill that `swept` this far down worked the faces beside corner `c`: some of the floor by it, or the
    foot of the walls that meet in it."""
    off = run.p[near] - c.at
    off -= (off @ c.way)[:, None] * c.way
    close = near[np.linalg.norm(off, axis=1) <= reach]
    up = stage.turn[2]
    if floor:
        close = close[run.pn[close] @ up > 0.95]
    elif len(close):
        z = run.p[close] @ up
        close = close[z <= z.min() + 2 * run.h]
    return bool(len(close)) and bool(run.swept(stage, run.p[close], run.pn[close], run.slack, swept).any())


def left_round(run) -> list:
    """`[(corner, the least radius a mill leaves there or None: none can work it, the setup, the tool)]`: each corner of
    a face the route must make that no mill beside it leaves as the part has it."""
    out = []
    for c in inside_corners(run.piece):
        if not {c.a, c.b} & run.needed:
            continue
        mine = np.isin(run.pf, (c.a, c.b))
        if not mine.any() or run.bored[mine].all():
            continue
        near = np.flatnonzero(mine)
        best, made = None, False
        for stage in run.stages:
            t_up = abs(float(c.way @ stage.turn[2]))
            up = [float(n @ stage.turn[2]) for n in c.normals]
            for t, _, swept in stage.cuts:
                reach = 2 * run.slack + t.tool.d
                if not _worked(run, stage, c, near, reach, swept, max(up) > 0.95):
                    continue
                if t_up > ALONG:
                    leaves = t.tool.d / 2
                    made |= leaves <= c.r + NEAR
                elif t_up < SQUARE and max(up) > 0.95:
                    leaves = t.tool.corner
                    made |= leaves <= c.r + NEAR
                else:
                    leaves = None
                if leaves is not None and (best is None or best[0] is None or leaves < best[0]) or best is None:
                    best = (leaves, stage.setup.name, t.tool)
            if made:
                break
        if not made and best is not None:
            out.append((c, *best))
    return out
