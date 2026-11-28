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


def _offset(seg, d: float, far=None):
    """The segment's offset `d` to its left as a primitive for joining: `("L", point, direction)` or `("C", centre,
    radius)` (an arc's own far circle `far` where given: `_centres`); a spline's is None (its ends' tangent lines
    stand for it)."""
    kind = seg[0]
    if kind == "line":
        a, _, t, _ = _ends(seg)
        return ("L", a + d * _left(t), t)
    if kind == "arc":
        if far is not None:
            return ("C", np.asarray(far[0], float), far[1])
        c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
        return ("C", c, r - d if seg[4] else r + d)
    return None


def _centres(segments, ds: list) -> dict:
    """`{k: (centre, radius)}`: the far circle of each arc a square side (`ds` 0) runs into tangentially, so the far
    outline stays smooth where the machined face meets the cast one: the circle touching the square side's line and
    the arc's other neighbour's far offset (a line or a circle, as the arc touched it), of the radius the taper gives
    it (less for a rounding, more for a fillet), its centre the nearest such to the arc's. Its draft runs from none
    at the square side to about the taper's at its other end. Where no such circle is found (a spline beside it), the
    arc keeps its own offset."""
    out = {}
    n = len(segments)
    for k, seg in enumerate(segments):
        if seg[0] != "arc" or ds[k] == 0:
            continue
        for j, o, at_start in ((k - 1, (k + 1) % n, True), ((k + 1) % n, k - 1, False)):
            side = segments[j]
            if side[0] != "line" or ds[j] != 0:
                continue
            t_side = _ends(side)[2]
            t_arc = _ends(seg)[2] if at_start else _ends(seg)[3]
            if float(t_side @ t_arc) < math.cos(math.radians(NEAR_TANGENT)):
                continue
            c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
            rho = r - ds[k] if seg[4] else r + ds[k]
            line = _offset(side, 0.0)
            other = _offset(segments[o], ds[o])
            if other is None or rho <= 0:
                continue
            loci = [_locus(line, c, r, rho), _locus(other, c, r, rho)]
            if any(x is None for x in loci):
                continue
            found = [x for x in _crossings(*loci)
                     if _off(loci[0], x) < 1e-6 * (1 + r) and _off(loci[1], x) < 1e-6 * (1 + r)]
            if found:
                out[k] = (min(found, key=lambda x: float(np.linalg.norm(x - c))), rho)
            break
    return out


def _off(prim, x) -> float:
    if prim[0] == "L":
        e = x - prim[1]
        return abs(float(prim[2][0] * e[1] - prim[2][1] * e[0]))
    return abs(float(np.linalg.norm(x - prim[1])) - prim[2])


def _locus(prim, c, r: float, rho: float):
    """The centres of the circles of radius `rho` touching `prim` as the circle (c, r) touches its base: a line
    `rho` from it on c's side, or a circle about the other's centre (outside: the radii summed; inside: their
    difference)."""
    if prim[0] == "L":
        e = c - prim[1]
        side = 1.0 if float(prim[2][0] * e[1] - prim[2][1] * e[0]) >= 0 else -1.0
        return ("L", prim[1] + side * rho * _left(prim[2]), prim[2])
    o, big = prim[1], prim[2]
    dist = float(np.linalg.norm(c - o))
    if abs(dist - (big + r)) < abs(dist - abs(big - r)):
        return ("C", o, big + rho)
    return ("C", o, abs(big - rho)) if abs(big - rho) > 0 else None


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


def _joins(segments, ds: list, centres: dict) -> list:
    """`joins[k]`: where segment k's far curve starts (segment k-1's ends), round a closed loop; `ds[k]` segment k's
    offset (the taper's, or 0 for a square side). Where a square side meets a tapered one tangentially, the far
    curves join where their offsets cross, or where an arc's own far circle (`centres`) touches its neighbour; where
    they miss (a square line running on as a drafted one), `joins[k]` is the pair (the square side's far end, the
    drafted one's far start): a step the machining leaves."""
    out = []
    n = len(segments)
    for k in range(n):
        before, after = segments[k - 1], segments[k]
        d0, d1 = ds[k - 1], ds[k]
        _, end, _, t_end = _ends(before)
        start, _, t_start, _ = _ends(after)
        a, b = end + d0 * _left(t_end), start + d1 * _left(t_start)
        tangent = np.linalg.norm(a - b) <= TANGENT or float(t_end @ t_start) >= math.cos(math.radians(NEAR_TANGENT))
        pa = _offset(before, d0, centres.get((k - 1) % n)) or ("L", a, t_end)
        pb = _offset(after, d1, centres.get(k)) or ("L", b, t_start)
        if tangent and ((k - 1) % n in centres or k in centres):  # a far circle made to touch its neighbours
            out.append(_touch(pa, pb))
            continue
        if tangent and d0 == d1:
            out.append((a + b) / 2)  # tangent, or a hair off (a fit's): offsets that graze cross far off or never
            continue
        found = _crossings(pa, pb)
        vertex = (end + start) / 2
        if found and tangent:  # a square side and a tapered one: their crossing only near the join
            found = [x for x in found if float(np.linalg.norm(x - vertex)) <= 20 * abs(d0 - d1) + 1e-9]
        if not found and tangent:  # what offsets graze and miss (a square line running on drafted): a step
            out.append((a, b))  # from the square side's far end to the drafted one's, `drafted`'s machined step
            continue
        if not found:
            out.append(None)
            continue
        out.append(min(found, key=lambda x: float(np.linalg.norm(x - vertex))))
    return out


def _touch(pa, pb) -> np.ndarray:
    """Where two primitives that touch meet: a circle's point toward the line or the other circle (the one of its
    two along the centres' line nearer the other primitive)."""
    if pa[0] == "L" and pb[0] == "L":
        return pa[1]
    circle, other = (pa, pb) if pa[0] == "C" else (pb, pa)
    c, r = circle[1], circle[2]
    if other[0] == "L":
        foot = other[1] + ((c - other[1]) @ other[2]) * other[2]
        u = foot - c
    else:
        u = other[1] - c
    u = u / float(np.linalg.norm(u))
    return min((c + r * u, c - r * u), key=lambda x: _off(other, x))


def _far(seg, d: float, p0, p1, centre=None) -> tuple:
    """The segment's far curve in the plane, from join `p0` to join `p1`: a ("line", ...), ("arc", ...) or
    ("spline", ...) segment."""
    kind = seg[0]
    if kind == "line":
        return ("line", tuple(p0), tuple(p1))
    if kind == "arc":
        return ("arc", tuple(p0), tuple(p1), tuple(seg[3] if centre is None else centre[0]), seg[4])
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


def _collapsed(segments, joins: list, ds: list) -> set:
    """The short lines the taper closes before the far face (a flat between a sharp outside corner and a tangent
    join, shorter than the corner's offset): each one's far end shrunk to the apex where its neighbours' offsets meet,
    so its side is a triangle up to that point and the far outline runs from one neighbour straight to the other.
    `joins` is updated in place; a line whose neighbours' offsets do not meet stays as it was (refused after)."""
    out = set()
    n = len(segments)
    for k, seg in enumerate(segments):
        before, after = segments[k - 1], segments[(k + 1) % n]
        d0, d, d1 = ds[k - 1], ds[k], ds[(k + 1) % n]
        if seg[0] != "line" or n < 4 or (k - 1) % n in out or joins[k] is None or joins[(k + 1) % n] is None \
                or isinstance(joins[k], tuple) or isinstance(joins[(k + 1) % n], tuple):
            continue
        if not _turned_back(seg, _far(seg, d, joins[k], joins[(k + 1) % n]), d):
            continue
        a, b = _ends(before)[1], _ends(after)[0]
        pa = _offset(before, d0) or ("L", a + d0 * _left(_ends(before)[3]), _ends(before)[3])
        pb = _offset(after, d1) or ("L", b + d1 * _left(_ends(after)[2]), _ends(after)[2])
        found = _crossings(pa, pb)
        if not found:
            continue
        mid = (a + b) / 2
        apex = min(found, key=lambda x: float(np.linalg.norm(x - mid)))
        if float(np.linalg.norm(apex - mid)) > 4 * max(d0, d, d1) + float(np.linalg.norm(b - a)):
            continue
        joins[k] = joins[(k + 1) % n] = apex
        out.add(k)
    return out


def _step(feature, head: str, frame: Frame, lift: Frame, vertex, pair, maker, key: int):
    """The machined step's triangle where a square side runs on drafted: from the base's `vertex` up to the square
    side's far end and the drafted one's (`pair`); its far edge added to the far outline's `maker`."""
    lo = gp_Pnt(*frame.point(*vertex))
    a, b = gp_Pnt(*lift.point(*pair[0])), gp_Pnt(*lift.point(*pair[1]))
    far = BRepBuilderAPI_MakeEdge(a, b).Edge()
    maker.Add(far)
    tri = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(lo, a).Edge(), far, BRepBuilderAPI_MakeEdge(b, lo).Edge())
    face = BRepBuilderAPI_MakeFace(tri.Wire(), True) if tri.IsDone() else None
    if face is None or not face.IsDone() or not maker.IsDone():
        raise KernelOpError(feature, f"{head}: the machined step at side[{key}] failed")
    return face.Face()


def drafted(feature, region: Region, frame: Frame, edges: dict, start_face, depth: float, taper: float,
            head: str, square: frozenset = frozenset()) -> TaggedShape:
    """The region (its start face `start_face` in `frame`, its segment edges `edges` by index) swept `depth` along
    `frame.n` with each side `taper` degrees toward the inside (see the module), but the sides `square` names (region
    segment indices, as `side[k]`: a machined keep's, cut square after casting) swept straight. Tags: `start`, `end`,
    `side[k]`."""
    d_taper = depth * math.tan(math.radians(taper))
    lift = Frame(frame.point(0.0, 0.0, depth), frame.u, frame.v, frame.n)
    sides, wires, key = {}, [], 0
    for loop in (*region.outer, *region.holes):
        segments = loop.segments
        base = key
        ds = [0.0 if key + k in square else d_taper for k in range(len(segments))]
        centres = _centres(segments, ds) if len(segments) > 1 else {}
        joins = _joins(segments, ds, centres) if len(segments) > 1 else [None]
        closed = _collapsed(segments, joins, ds) if len(segments) > 1 else set()
        maker = BRepBuilderAPI_MakeWire()
        for k, seg in enumerate(segments):
            d = ds[k]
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
                if isinstance(p0, tuple):  # the machined step: a triangle up from the base's vertex, the square side's
                    step_key = base + (k - 1) % len(segments) if ds[k - 1] == 0 else key
                    sides[FaceKey(_step(feature, head, frame, lift, _ends(seg)[0], p0, maker, step_key))] = step_key
                    p0 = p0[1]
                if isinstance(p1, tuple):
                    p1 = p1[0]
                far = _far(seg, d, p0, p1, centres.get(k))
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

