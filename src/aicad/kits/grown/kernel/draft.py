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
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepFill import BRepFill
from OCP.collections import Array1_double, Array1_gp_Pnt, Array1_int
from OCP.GC import GC_MakeArcOfCircle
from OCP.Geom import Geom_BSplineCurve, Geom_ConicalSurface, Geom_CylindricalSurface
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt
from OCP.ShapeFix import ShapeFix_Solid
from scipy.interpolate import make_interp_spline

from aicad.kits.grown.grown_types import Region
from aicad.kits.grown.kernel import form as grow_form
from aicad.kits.grown.kernel.draft_outline import (
    _centres,
    _collapsed,
    _ends,
    _far,
    _joins,
    _turned_back,
)
from aicad.kernel.faces import FaceKey, faces_of, is_planar, shells_of, sound_solid
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable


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



SAME_ARC = 1e-9  # rad, mm: a far arc on its base's centre spanning its angles to this is a cone's (or a cylinder's)


def _conical(frame: Frame, seg, far, depth: float):
    """The side face from an arc `seg` to its far arc `far` (`depth` up `frame.n`) as an exact cone (a cylinder where
    the radius holds: a square side), when the far arc lies on the base's centre over the same angles: so a hole's
    bore and an arc's flank read as the cone or cylinder they are (`faces(type=cylinder)`, a drawing's hole callouts).
    None for any other pair (a far circle moved to touch a square neighbour, `_centres`): a ruled face then."""
    if seg[0] != "arc" or far[0] != "arc" or math.dist(seg[3], far[3]) > SAME_ARC:
        return None
    a0, sweep = grow_form._arc_sweep(seg[1], seg[2], seg[3], seg[4])
    b0, far_sweep = grow_form._arc_sweep(far[1], far[2], far[3], far[4])
    if abs(sweep - far_sweep) > SAME_ARC or abs(math.remainder(a0 - b0, 2 * math.pi)) > SAME_ARC:
        return None
    r, rho = math.dist(seg[1], seg[3]), math.dist(far[1], far[3])
    if abs(math.dist(seg[2], seg[3]) - r) > 1e-7 or abs(math.dist(far[2], far[3]) - rho) > 1e-7 or rho <= 0:
        return None
    axes = gp_Ax3(_pnt(frame, seg[3]), gp_Dir(*frame.n), gp_Dir(*frame.u))
    lo, hi = (a0, a0 + sweep) if sweep >= 0 else (a0 + sweep, a0)
    if abs(rho - r) <= 1e-9:
        surface = Geom_CylindricalSurface(axes, r)
        top = depth
    else:
        angle = math.atan2(rho - r, depth)
        surface = Geom_ConicalSurface(axes, angle, r)
        top = math.hypot(rho - r, depth)
    made = BRepBuilderAPI_MakeFace(surface, lo, hi, 0.0, top, 1e-7)
    return made.Face() if made.IsDone() else None


def _planar(frame: Frame, lift: Frame, seg, far):
    """The side face from a line `seg` to its far line `far` (lifted by `lift`) as the plane they lie in (a drafted
    flat is planar: its far line is its offset); None for any other pair."""
    if seg[0] != "line" or far[0] != "line":
        return None
    pts = [_pnt(frame, seg[1]), _pnt(frame, seg[2]), gp_Pnt(*lift.point(*far[2])), gp_Pnt(*lift.point(*far[1]))]
    if pts[2].Distance(pts[3]) <= 1e-7 or pts[0].Distance(pts[1]) <= 1e-7:
        return None
    # the plane through the base line and its far offset's direction (exact: its draft reads as the taper), when the
    # far line's ends lie on it (a join a hair off the offset's, `_joins`, leaves a ruled face instead)
    a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
    t = (b - a) / float(np.linalg.norm(b - a))
    rise = np.asarray(lift.point(*far[1])) - np.asarray(frame.point(*far[1]))
    along = np.asarray(frame.point(*b)) - np.asarray(frame.point(*a))
    offset = np.asarray(frame.point(*(a + _left_of(t)))) - np.asarray(frame.point(*a))
    lean = float(np.dot(np.asarray(lift.point(*far[1])) - np.asarray(frame.point(*a)), offset))
    normal = np.cross(along, offset * lean + rise)
    if float(np.linalg.norm(normal)) <= 1e-12:
        return None
    normal = normal / float(np.linalg.norm(normal))
    base = np.asarray(frame.point(*a))
    if any(abs(float(np.dot(np.array([q.X(), q.Y(), q.Z()]) - base, normal))) > 1e-7 for q in pts):
        return None
    poly = BRepBuilderAPI_MakePolygon(*pts, True)
    if not poly.IsDone():
        return None
    made = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*base), gp_Dir(*normal)), poly.Wire(), True)
    return made.Face() if made.IsDone() else None


def _left_of(t) -> np.ndarray:
    return np.array([-t[1], t[0]])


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
    sides, steps, wires, key = {}, [], [], 0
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
                    j = k if p0 is None else (k + 1) % len(segments)
                    before, after = segments[j - 1], segments[j]
                    t0, t1 = _ends(before)[3], _ends(after)[2]
                    turn = math.degrees(math.atan2(t0[0] * t1[1] - t0[1] * t1[0], float(t0 @ t1)))
                    where = np.round(_ends(after)[0], 3)
                    raise KernelOpError(feature, f"{head}: the drafted sides at side[{key}]'s end do not meet: at "
                                                 f"({where[0]:g}, {where[1]:g}) a {before[0]} turns {turn:.3g}deg into "
                                                 f"a {after[0]}, drafted {ds[j - 1]:.4g}mm and {ds[j]:.4g}mm "
                                                 f"({before!r} then {after!r})")
                if isinstance(p0, tuple):  # the machined step: a triangle up from the base's vertex, the square side's
                    step_key = base + (k - 1) % len(segments) if ds[k - 1] == 0 else key
                    steps.append(_step(feature, head, frame, lift, _ends(seg)[0], p0, maker, step_key))
                    sides[FaceKey(steps[-1])] = step_key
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
            side = _conical(frame, seg, far, depth) or _planar(frame, lift, seg, far)
            if side is None:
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
    if not sound_solid(solid):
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
    beside = {FaceKey(sewn(step)) for step in steps}  # a step's triangle is its side's face too, not its plane
    frames = {roles[FaceKey(f)]: face_frame(f) for f in solid_faces if is_planar(f) and FaceKey(f) not in beside}
    return TaggedShape(solid, table, frames)

