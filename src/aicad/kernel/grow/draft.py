"""A grown region swept with a draft (grown bodies spec §5: the side tapered along the pull): each side the ruled face
from a region segment to its offset at the far end, so every ruling stands `taper` off the normal.

OCCT's `BRepOffsetAPI_DraftAngle` (the Extrude taper's route, `sweeps.tapered_prism`) leaves a grown region's prism
invalid: its outlines are chains of tangent lines and arcs (fillets round every join) with sharp corners only where
a keep meets the space, and the drafted faces do not close (OCCT-780). The region's segments are known exactly, so the
far outline is made here in the plane: each segment offset `depth·tan(taper)` to its left (into the material: the
region is always on a loop's left), a line along its normal, an arc to its radius less or more, a spline through its
points each moved along its normal (the same cubic rule, `form.segment_points`: within the offset's curvature change
of the exact offset, under a micrometre at a casting's draft); consecutive offsets joined where they meet (the offset
of a tangent join; else their crossing, a spline's end standing for its tangent line), so a sharp corner's two sides
share the corner's ruling; a join within `NEAR_TANGENT` of tangent at the offset ends' midpoint. A short line the
taper closes before the far face (a flat between a sharp outside corner and a tangent join) rises as a triangle to the
apex where its neighbours' offsets meet (`_collapsed`). The sides, the start face and the far cap are sewn into the
solid. Any other taper that turns a far segment back on itself (an outside arc under the offset's size) closes the
outline there and is refused, naming where."""
import math

import numpy as np
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepFill import BRepFill
from OCP.GC import GC_MakeArcOfCircle
from OCP.Geom import Geom_BSplineCurve
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.ShapeFix import ShapeFix_Solid
from OCP.collections import Array1_double, Array1_gp_Pnt, Array1_int
from scipy.interpolate import make_interp_spline

from aicad.core.grow_types import Region
from aicad.kernel.faces import FaceKey, faces_of, is_planar, is_valid, shells_of, volume
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.grow import form as grow_form
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

TANGENT = 1e-7  # mm: two offset ends this near are one join (a tangent join's)
NEAR_TANGENT = 2.0  # deg: a join this near tangent joins at its offset ends' midpoint (off by under d·sin(2deg)):
#                     there a line and an arc's offsets graze, crossing far along the line or not at all


def _pnt(frame: Frame, p) -> gp_Pnt:
    return gp_Pnt(*frame.point(p[0], p[1]))


def _bspline(frame: Frame, points, periodic: bool):
    """The cubic `segment_points` samples through `points`, chord-length: periodic closed, else not-a-knot (natural
    with 3 points), as an exact `Geom_BSplineCurve`."""
    p = np.asarray(points, float)
    if periodic:
        p = np.vstack([p, p[:1]])
    t = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    bc = "periodic" if periodic else ("not-a-knot" if len(p) >= 4 else "natural")
    b = make_interp_spline(t, p, k=3, bc_type=bc)
    if periodic:
        n = len(points)
        poles, knots, mults = b.c[:n], t, [1] * len(t)
    else:
        poles = b.c
        knots, counts = np.unique(b.t, return_counts=True)
        mults = [int(c) for c in counts]
    pa = Array1_gp_Pnt(1, len(poles))
    for i, c in enumerate(poles):
        pa.SetValue(i + 1, _pnt(frame, c))
    ka, ma = Array1_double(1, len(knots)), Array1_int(1, len(knots))
    for i, (k, m) in enumerate(zip(knots, mults)):
        ka.SetValue(i + 1, float(k))
        ma.SetValue(i + 1, m)
    return Geom_BSplineCurve(pa, ka, ma, 3, periodic)


def edge_of(frame: Frame, seg):
    """A region segment's exact edge in `frame`: a line, an arc, or the cubic `segment_points` spline."""
    kind = seg[0]
    if kind == "line":
        return BRepBuilderAPI_MakeEdge(_pnt(frame, seg[1]), _pnt(frame, seg[2])).Edge()
    if kind == "arc":
        p0, p1, c, ccw = seg[1:]
        a0, sweep = grow_form._arc_sweep(p0, p1, c, ccw)
        r = math.dist(p0, c)
        mid = (c[0] + r * math.cos(a0 + sweep / 2), c[1] + r * math.sin(a0 + sweep / 2))
        return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(_pnt(frame, p0), _pnt(frame, mid), _pnt(frame, p1))
                                       .Value()).Edge()
    points, periodic = seg[1], seg[2]
    if not periodic and len(points) == 2:
        return BRepBuilderAPI_MakeEdge(_pnt(frame, points[0]), _pnt(frame, points[1])).Edge()
    return BRepBuilderAPI_MakeEdge(_bspline(frame, points, periodic)).Edge()



def _left(d) -> np.ndarray:
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    return np.array([-d[1], d[0]])


def _ends(seg) -> tuple:
    """`(start, end, start tangent, end tangent)` of a segment, the tangents unit and along it."""
    kind = seg[0]
    if kind == "line":
        a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
        t = (b - a) / np.linalg.norm(b - a)
        return a, b, t, t
    if kind == "arc":
        p0, p1, c, ccw = (np.asarray(seg[1], float), np.asarray(seg[2], float), np.asarray(seg[3], float), seg[4])
        turn = 1.0 if ccw else -1.0
        t0 = turn * np.array([-(p0 - c)[1], (p0 - c)[0]])
        t1 = turn * np.array([-(p1 - c)[1], (p1 - c)[0]])
        return p0, p1, t0 / np.linalg.norm(t0), t1 / np.linalg.norm(t1)
    cs, length = grow_form._spline(seg[1], seg[2])
    d = cs.derivative()
    a, b = cs(0.0), cs(length)
    t0, t1 = d(0.0), d(length)
    return np.asarray(a), np.asarray(b), t0 / np.linalg.norm(t0), t1 / np.linalg.norm(t1)


def _offset(seg, d: float):
    """The segment's offset `d` to its left as a primitive for joining: `("L", point, direction)` or `("C", centre,
    radius)`; a spline's is None (its ends' tangent lines stand for it)."""
    kind = seg[0]
    if kind == "line":
        a, _, t, _ = _ends(seg)
        return ("L", a + d * _left(t), t)
    if kind == "arc":
        c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
        return ("C", c, r - d if seg[4] else r + d)
    return None


def _crossings(pa, pb) -> list:
    """The points where two primitives meet."""
    if pa[0] == "L" and pb[0] == "L":
        m = np.column_stack([pa[2], -pb[2]])
        if abs(np.linalg.det(m)) < 1e-12:
            return []
        s, _ = np.linalg.solve(m, pb[1] - pa[1])
        return [pa[1] + s * pa[2]]
    if pa[0] == "C" and pb[0] == "L":
        pa, pb = pb, pa
    if pa[0] == "L":
        (_, c, dirn), (_, o, r) = pa, pb
        foot = c + ((o - c) @ dirn) * dirn
        h2 = r * r - float((foot - o) @ (foot - o))
        return [] if h2 < 0 else [foot + math.sqrt(h2) * dirn, foot - math.sqrt(h2) * dirn]
    (_, o1, r1), (_, o2, r2) = pa, pb
    span = float(np.linalg.norm(o2 - o1))
    if span < 1e-12:
        return []
    u = (o2 - o1) / span
    a = (span ** 2 + r1 ** 2 - r2 ** 2) / (2 * span)
    h2 = r1 * r1 - a * a
    if h2 < 0:
        return []
    base, n = o1 + a * u, np.array([-u[1], u[0]])
    return [base + math.sqrt(h2) * n, base - math.sqrt(h2) * n]


def _joins(segments, d: float) -> list:
    """`joins[k]`: where segment k's far curve starts (segment k-1's ends), round a closed loop."""
    out = []
    n = len(segments)
    for k in range(n):
        before, after = segments[k - 1], segments[k]
        _, end, _, t_end = _ends(before)
        start, _, t_start, _ = _ends(after)
        a, b = end + d * _left(t_end), start + d * _left(t_start)
        if np.linalg.norm(a - b) <= TANGENT or float(t_end @ t_start) >= math.cos(math.radians(NEAR_TANGENT)):
            out.append((a + b) / 2)  # tangent, or a hair off (a fit's): offsets that graze cross far off or never
            continue
        pa = _offset(before, d) or ("L", a, t_end)
        pb = _offset(after, d) or ("L", b, t_start)
        found = _crossings(pa, pb)
        if not found:
            out.append(None)
            continue
        vertex = (end + start) / 2
        out.append(min(found, key=lambda x: float(np.linalg.norm(x - vertex))))
    return out


def _far(seg, d: float, p0, p1) -> tuple:
    """The segment's far curve in the plane, from join `p0` to join `p1`: a ("line", ...), ("arc", ...) or
    ("spline", ...) segment."""
    kind = seg[0]
    if kind == "line":
        return ("line", tuple(p0), tuple(p1))
    if kind == "arc":
        return ("arc", tuple(p0), tuple(p1), tuple(seg[3]), seg[4])
    pts = np.asarray(seg[1], float)
    cs, _ = grow_form._spline(seg[1], seg[2])
    p = np.vstack([pts, pts[:1]]) if seg[2] else pts
    t = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    der = cs.derivative()
    moved = np.array([q + d * _left(der(s)) for q, s in zip(p, t)])
    if seg[2]:
        return ("spline", tuple(map(tuple, moved[:-1])), True)
    moved[0], moved[-1] = p0, p1
    return ("spline", tuple(map(tuple, moved)), False)


def _turned_back(seg, far, d: float) -> bool:
    """Whether the taper closed the segment: an arc's offset radius gone to nothing, or the far curve running the
    other way from its segment (its joins crossed over)."""
    if seg[0] == "arc":
        r = math.dist(seg[1], seg[3]) - (d if seg[4] else -d)
        if r <= 1e-6:
            return True
        s0 = grow_form._arc_sweep(seg[1], seg[2], seg[3], seg[4])[1]
        s1 = grow_form._arc_sweep(far[1], far[2], far[3], far[4])[1]
        return abs(s1) > abs(s0) + math.pi
    if seg[0] == "spline" and seg[2]:
        return False
    a, b = _ends(seg)[:2]
    fa, fb = (np.asarray(far[1][0]), np.asarray(far[1][-1])) if far[0] == "spline" else (np.asarray(far[1]),
                                                                                        np.asarray(far[2]))
    return float((fb - fa) @ (b - a)) <= 0


def _collapsed(segments, joins: list, d: float) -> set:
    """The short lines the taper closes before the far face (a flat between a sharp outside corner and a tangent
    join, shorter than the corner's offset): each one's far end shrunk to the apex where its neighbours' offsets meet,
    so its side is a triangle up to that point and the far outline runs from one neighbour straight to the other.
    `joins` is updated in place; a line whose neighbours' offsets do not meet stays as it was (refused after)."""
    out = set()
    n = len(segments)
    for k, seg in enumerate(segments):
        before, after = segments[k - 1], segments[(k + 1) % n]
        if seg[0] != "line" or n < 4 or (k - 1) % n in out or joins[k] is None or joins[(k + 1) % n] is None:
            continue
        if not _turned_back(seg, _far(seg, d, joins[k], joins[(k + 1) % n]), d):
            continue
        a, b = _ends(before)[1], _ends(after)[0]
        pa = _offset(before, d) or ("L", a + d * _left(_ends(before)[3]), _ends(before)[3])
        pb = _offset(after, d) or ("L", b + d * _left(_ends(after)[2]), _ends(after)[2])
        found = _crossings(pa, pb)
        if not found:
            continue
        mid = (a + b) / 2
        apex = min(found, key=lambda x: float(np.linalg.norm(x - mid)))
        if float(np.linalg.norm(apex - mid)) > 4 * d + float(np.linalg.norm(b - a)):
            continue
        joins[k] = joins[(k + 1) % n] = apex
        out.add(k)
    return out


def drafted(feature, region: Region, frame: Frame, edges: dict, start_face, depth: float, taper: float,
            head: str) -> TaggedShape:
    """The region (its start face `start_face` in `frame`, its segment edges `edges` by index) swept `depth` along
    `frame.n` with each side `taper` degrees toward the inside (see the module). Tags: `start`, `end`, `side[k]`."""
    d = depth * math.tan(math.radians(taper))
    lift = Frame(frame.point(0.0, 0.0, depth), frame.u, frame.v, frame.n)
    sides, wires, key = {}, [], 0
    for loop in (*region.outer, *region.holes):
        segments = loop.segments
        joins = _joins(segments, d) if len(segments) > 1 else [None]
        closed = _collapsed(segments, joins, d) if len(segments) > 1 else set()
        maker = BRepBuilderAPI_MakeWire()
        for k, seg in enumerate(segments):
            if k in closed:  # a triangle from the segment up to its apex
                a, b = _ends(seg)[:2]
                apex = gp_Pnt(*lift.point(*joins[k]))
                lo, hi = gp_Pnt(*frame.point(*a)), gp_Pnt(*frame.point(*b))
                tri = BRepBuilderAPI_MakeWire(edges[key], BRepBuilderAPI_MakeEdge(hi, apex).Edge(),
                                              BRepBuilderAPI_MakeEdge(apex, lo).Edge())
                face = BRepBuilderAPI_MakeFace(tri.Wire(), True) if tri.IsDone() else None
                if face is None or not face.IsDone():
                    raise KernelOpError(feature, f"{head}: side[{key}]'s drafted face, closed by the taper, failed")
                sides[FaceKey(face.Face())] = key
                key += 1
                continue
            if len(segments) == 1:
                far = _far(seg, d, None, None)
            else:
                p0, p1 = joins[k], joins[(k + 1) % len(segments)]
                if p0 is None or p1 is None:
                    raise KernelOpError(feature, f"{head}: the drafted sides at side[{key}]'s end do not meet")
                far = _far(seg, d, p0, p1)
                if _turned_back(seg, far, d):
                    where = np.round(_ends(seg)[0], 2)
                    raise KernelOpError(feature, f"{head}: a {taper:g}deg taper over {depth:g}mm closes the outline at "
                                                 f"side[{key}], from ({where[0]:g}, {where[1]:g}): round or widen it")
            far_edge = edge_of(lift, far)
            maker.Add(far_edge)
            if not maker.IsDone():
                raise KernelOpError(feature, f"{head}: the drafted outline does not close at side[{key}]")
            try:
                side = BRepFill.Face_s(edges[key], maker.Edge())
            except Exception as err:
                raise KernelOpError(feature, f"{head}: side[{key}]'s drafted face failed") from err
            sides[FaceKey(side)] = key
            key += 1
        wires.append(maker.Wire())
    cap_op = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*lift.origin), gp_Dir(*frame.n)), wires[0], True)
    for w in wires[1:]:
        cap_op.Add(w)
    if not cap_op.IsDone():
        raise KernelOpError(feature, f"{head}: the drafted far outline bounds no face")
    cap = cap_op.Face()
    sewing = BRepBuilderAPI_Sewing(1e-6)
    for face in [start_face, cap, *(k.face for k in sides)]:
        sewing.Add(face)
    sewing.Perform()
    shells = shells_of(sewing.SewedShape())
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise KernelOpError(feature, f"{head}: the drafted sides did not close into a solid ({sewing.NbFreeEdges()} "
                                     "free edges)")
    solid = ShapeFix_Solid().SolidFromShell(shells[0])
    if not is_valid(solid) or volume(solid) <= 0:
        raise KernelOpError(feature, f"{head}: the drafted region is not one valid solid", code="invalid-solid")

    def sewn(face):
        return sewing.Modified(face) if sewing.IsModified(face) else face

    roles = {FaceKey(sewn(start_face)): Tag(feature, "start"), FaceKey(sewn(cap)): Tag(feature, "end")}
    for side, k in sides.items():
        roles[FaceKey(sewn(side.face))] = Tag(feature, "side", key=k)
    solid_faces = faces_of(solid)
    if len(solid_faces) != len(roles) or any(FaceKey(f) not in roles for f in solid_faces):
        raise KernelOpError(feature, f"{head}: the drafted solid's faces are not the faces it was sewn from")
    table = TagTable({FaceKey(f): frozenset({roles[FaceKey(f)]}) for f in solid_faces})
    frames = {roles[FaceKey(f)]: face_frame(f) for f in solid_faces if is_planar(f)}
    return TaggedShape(solid, table, frames)

