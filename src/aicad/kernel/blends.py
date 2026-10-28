"""Curvature-continuous (G2) blends (the drill housing, 2026-10-27): `Fillet(r, ..., continuity="G2")`.

OCCT's fillet is a rolling ball: its section is a circular arc, tangent to both faces (G1) but with a jump in
curvature where it meets them, 1/r against a plane's 0, which shows as a highlight break on a glossy moulding. A G2
blend keeps the rolling ball's spring lines (where it meets the two faces, so it takes the same room) and replaces
each rolling-ball face with a surface whose every section is a quintic Bezier matching each face's position, tangent
plane and normal curvature across the edge (the curvature-continuous fillet of the commercial CAD tools, "same width
as the circular one, fuller in the middle").

How (`g2_blend`), for each face of the rolling-ball fillet:
- its two spring edges are the edges it shares with the faces it blends (A and B);
- stations at equal arc length along the spring on A, each with the point on B's spring in the plane through it
  square to A's spring (the rolling ball's section plane);
- at each station the section's six poles: p0, p0 + a·t0, p0 + 2a·t0 - h0·n0, and the same from p1, where t0 is the
  direction in A square to the edge pointing over it, n0 A's outward normal, a = 0.22 of the chord and
  h0 = κ0·5a²/4 the offset that gives the section A's normal curvature κ0 across the edge (a Bezier's curvature at its
  end is (deg-1)/deg · h/a²);
- each row of poles interpolated along the stations (cubic, periodic when the spring is a closed edge, on the same
  chord-length parameters), so the surface passes through every section exactly; stations double until the
  surface's boundary lies within `TOL` of the springs between stations.
Two neighbouring fillet faces share the section at their junction (computed once). The faces kept and the new ones
are sewn into the solid.

Where a round ends (freeform round two, 2026-10-28):
- round a closed loop of edges (a rim), it has no ends;
- on a flat third face (a box's end): its end section lies in that face (`_Blend.end_station`: leaving each face
  along the line where its tangent plane meets the end plane, with the curvature of that face's own edge there), and
  the end face is rebuilt with the section in place of the rolling ball's arc (`_replace_edge`);
- on a corner patch, where three rounds meet (OCCT's rolling ball leaves a sphere or a setback face): each round's end
  section bounds a new patch, OCCT's plate filling tangent to each round (`_corner_patch`). Not G2: no OCCT filling
  keeps a curvature constraint (OCCT-470), so the patch's largest curvature jump is measured and reported
  (`blend-corner`, a warning).
Refused: a round that ends on a curved face, two rounds meeting at a mitre (a sharp edge runs into the corner), a
rolling-ball face OCCT split so that it no longer runs between its edge's two faces.
"""
import math
from collections.abc import Hashable

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeVertex,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeFilling
from OCP.BRepTools import BRepTools_ReShape
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import (
    Array1_double,
    Array1_int,
    Array2_gp_Pnt,
    HArray1_double,
    HArray1_gp_Pnt,
)
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.Geom import Geom_BSplineSurface, Geom_Plane
from OCP.GeomAPI import GeomAPI_IntCS, GeomAPI_Interpolate, GeomAPI_ProjectPointOnCurve
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Vec
from OCP.ShapeFix import ShapeFix_Solid
from OCP.GeomAbs import GeomAbs_G1, GeomAbs_Plane
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_FORWARD, TopAbs_SHELL
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.kernel import surfaces
from aicad.kernel.faces import FaceKey, edges_of, faces_of, is_valid, volume
from aicad.kernel.history import shapes_of
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag

LAMBDA = 0.22  # the section's tangent length, of its chord
DEGREE = 5
TOL = 2e-4  # mm: how far the surface's boundary may stray from a spring between stations
SEW = 1e-3  # mm: the sewing tolerance (the boundary is within TOL)
MAX_STATIONS = 1600


class _Unblendable(Exception):  # noqa: N818  (caught in g2_blend and raised again as a KernelOpError)
    """A blend that cannot be built: its reason, for `g2_blend`'s refusal."""


def _v(p) -> np.ndarray:
    return np.array((p.X(), p.Y(), p.Z()), float)


def section_poles(p0, p1, t0, t1, n0, k0, n1, k1, lam: float = LAMBDA) -> list[np.ndarray]:
    """The six poles of a quintic Bezier from `p0` to `p1` leaving `p0` along `t0` and reaching `p1` along `t1` (unit
    tangents), with normal curvature `k0` at `p0` against the outward normal `n0` (> 0 convex: it bends away from
    `n0`), and `k1` at `p1` against `n1`: G2 to each face."""
    a = lam * float(np.linalg.norm(p1 - p0))
    h0 = k0 * DEGREE * a * a / (DEGREE - 1)
    h1 = k1 * DEGREE * a * a / (DEGREE - 1)
    return [p0, p0 + a * t0, p0 + 2 * a * t0 - h0 * n0, p1 - 2 * a * t1 - h1 * n1, p1 - a * t1, p1]


def section_curvature(poles, end: int) -> float:
    """The curvature (1/mm) of the Bezier with `poles` at its start (`end` 0) or its end (1): what `section_poles`
    matches (a test's reading)."""
    p = poles if end == 0 else poles[::-1]
    d1 = DEGREE * (p[1] - p[0])
    d2 = DEGREE * (DEGREE - 1) * (p[2] - 2 * p[1] + p[0])
    return float(np.linalg.norm(np.cross(d1, d2)) / np.linalg.norm(d1) ** 3)


def _surface(rows: list, closed: bool) -> Geom_BSplineSurface:
    """The surface through the sections `rows` (each six poles, in order along the spring): each row of poles
    interpolated, cubic, on chord-length parameters; periodic when `closed` (the last section is the first again)."""
    pts = rows[:-1] if closed else rows
    mids = [np.mean(p, axis=0) for p in pts] + ([np.mean(pts[0], axis=0)] if closed else [])
    d = [0.0]
    for a, b in zip(mids, mids[1:]):
        d.append(d[-1] + float(np.linalg.norm(b - a)))
    params = [x / d[-1] for x in d]
    curves = []
    for j in range(DEGREE + 1):
        points = HArray1_gp_Pnt(1, len(pts))
        for i, p in enumerate(pts):
            points.SetValue(i + 1, gp_Pnt(*p[j]))
        prm = HArray1_double(1, len(params))
        for i, x in enumerate(params):
            prm.SetValue(i + 1, x)
        op = GeomAPI_Interpolate(points, prm, closed, 1e-9)
        op.Perform()
        if not op.IsDone():
            raise _Unblendable("the sections' poles could not be interpolated")
        curves.append(op.Curve())
    first = curves[0]
    nu, nk = first.NbPoles(), first.NbKnots()
    grid = Array2_gp_Pnt(1, nu, 1, DEGREE + 1)
    for j, c in enumerate(curves):
        for i in range(nu):
            grid.SetValue(i + 1, j + 1, c.Pole(i + 1))
    uk, um = Array1_double(1, nk), Array1_int(1, nk)
    for i in range(nk):
        uk.SetValue(i + 1, first.Knot(i + 1))
        um.SetValue(i + 1, first.Multiplicity(i + 1))
    vk, vm = Array1_double(1, 2), Array1_int(1, 2)
    vk.SetValue(1, 0.0)
    vk.SetValue(2, 1.0)
    vm.SetValue(1, DEGREE + 1)
    vm.SetValue(2, DEGREE + 1)
    return Geom_BSplineSurface(grid, uk, vk, um, vm, first.Degree(), DEGREE, first.IsPeriodic(), False)


class _Blend:
    """One rolling-ball face and the two faces it blends, with its springs."""

    def __init__(self, face, a, ea, b, eb):
        self.face, self.a, self.ea, self.b, self.eb = face, a, ea, b, eb
        self.ca, self.cb = BRepAdaptor_Curve(ea), BRepAdaptor_Curve(eb)
        self.cb_geom = BRep_Tool.Curve_s(eb, 0.0, 1.0)
        self.sa, self.sb = BRepAdaptor_Surface(a), BRepAdaptor_Surface(b)
        self.c2a, self.c2b = BRepAdaptor_Curve2d(ea, a), BRepAdaptor_Curve2d(eb, b)
        self.closed = BRep_Tool.IsClosed_s(ea)
        self.length = GCPnts_AbscissaPoint.Length_s(self.ca)
        # how far apart the springs lie: the farthest of their ends' nearest distances
        ends_a = [_v(self.ca.Value(x)) for x in (self.ca.FirstParameter(), self.ca.LastParameter())]
        ends_b = [_v(self.cb.Value(x)) for x in (self.cb.FirstParameter(), self.cb.LastParameter())]
        self.reach = max(min(float(np.linalg.norm(a - b)) for b in ends_b) for a in ends_a)
        self.pa, self.pb = BRepAdaptor_Curve2d(ea, face), BRepAdaptor_Curve2d(eb, face)
        self.along = self._spine_parameter()

    def _spine_parameter(self) -> int | None:
        """Which of the rolling-ball face's (u, v) runs along the edge: the one that varies along both springs while
        the other stays put (OCCT's fillet surfaces have their springs on isolines); None when neither does."""
        for k in (0, 1):
            ok = True
            for c2, c in ((self.pa, self.ca), (self.pb, self.cb)):
                ts = np.linspace(c.FirstParameter(), c.LastParameter(), 7)
                vals = [(c2.Value(x).X(), c2.Value(x).Y()) for x in ts]
                runs = [v[k] for v in vals]
                stays = [v[1 - k] for v in vals]
                if max(stays) - min(stays) > 1e-6 * max(1.0, max(abs(x) for x in stays)) or \
                        max(runs) - min(runs) < 1e-9 or np.any(np.diff(runs) <= 0) and np.any(np.diff(runs) >= 0):
                    ok = False
            if ok:
                return k
        return None

    def _across_from(self, t: float) -> float:
        """B's spring parameter at A's `t` along the spine (`_spine_parameter`), by bisection; an end of B where the
        spine parameter runs past it."""
        k = self.along
        target = (self.pa.Value(t).X(), self.pa.Value(t).Y())[k]
        lo, hi = self.cb.FirstParameter(), self.cb.LastParameter()
        at = lambda w: (self.pb.Value(w).X(), self.pb.Value(w).Y())[k]
        rising = at(hi) > at(lo)
        if (target <= at(lo)) == rising:
            return lo
        if (target >= at(hi)) == rising:
            return hi
        for _ in range(60):
            mid = (lo + hi) / 2
            if (at(mid) < target) == rising:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def _at_length(self, s: float) -> float:
        if s <= 0:
            return self.ca.FirstParameter()
        if s >= self.length:
            return self.ca.LastParameter()
        return GCPnts_AbscissaPoint(self.ca, s, self.ca.FirstParameter()).Parameter()

    def station(self, s: float) -> list[np.ndarray]:
        """The section's poles at arc length `s` along A's spring: at an open spring's end, to B's spring's end there
        (the corner the two springs share with the next face's); between, to where the plane through A's point
        square to A's spring meets B's spring, the nearest such point."""
        t = self._at_length(s)
        p, d1 = gp_Pnt(), gp_Vec()
        self.ca.D1(t, p, d1)
        p0, tan_a = _v(p), _v(d1) / d1.Magnitude()
        lo, hi = self.cb.FirstParameter(), self.cb.LastParameter()

        def dist(w: float) -> float:
            return float(np.linalg.norm(_v(self.cb.Value(w)) - p0))

        if not self.closed and (s <= 0 or s >= self.length):
            w = min((lo, hi), key=dist)
        elif self.along is not None:  # the rolling ball's own section: B's point at the same spine parameter
            w = self._across_from(t)
        else:
            meet = GeomAPI_IntCS(self.cb_geom, Geom_Plane(gp_Pln(p, gp_Dir(*tan_a))))
            found = [meet.Parameters(i + 1)[2] for i in range(meet.NbPoints())] if meet.IsDone() else []
            found = [w for w in found if lo - 1e-7 <= w <= hi + 1e-7 and dist(w) <= 2 * self.reach]
            if not found:  # the section plane misses B's spring near here (a twisted end): its nearest point
                project = GeomAPI_ProjectPointOnCurve(p, self.cb_geom, lo, hi)
                if not project.NbPoints():
                    raise _Unblendable("no point of the second face's spring lies across from the first's")
                found = [project.LowerDistanceParameter()]
            w = min(found, key=dist)
        q, d2 = gp_Pnt(), gp_Vec()
        self.cb.D1(w, q, d2)
        p1, tan_b = _v(q), _v(d2) / d2.Magnitude()
        _, na, ka = surfaces._across(self.a, self.ea, t, self.sa, self.c2a, tan_a)
        _, nb, kb = surfaces._across(self.b, self.eb, w, self.sb, self.c2b, tan_b)
        if na is None or nb is None:
            raise _Unblendable("a face it blends has no normal at a spring point")
        chord = p1 - p0
        da = np.cross(na, tan_a)
        da /= np.linalg.norm(da)
        da *= 1.0 if np.dot(da, chord) > 0 else -1.0  # over A's edge, toward B
        db = np.cross(nb, tan_b)
        db /= np.linalg.norm(db)
        db *= 1.0 if np.dot(db, chord) > 0 else -1.0  # on into B, away from A
        return section_poles(p0, p1, da, db, na, ka or 0.0, nb, kb or 0.0)

    def end_station(self, s: float, plane) -> list[np.ndarray]:
        """The section's poles at an open end `s` (0 or the length) where the round ends on a flat third face in
        `plane` (`gp_Pln`): from A's spring end to B's, in that plane, leaving each face along the line where its
        tangent plane meets the end plane, with the curvature of the face's own edge on that plane there (its normal
        curvature that way over the cosine of the angle between the face's normal and the plane), so the end section
        lies on the end face and meets both faces G2."""
        t = self._at_length(s)
        p0 = _v(self.ca.Value(t))
        lo, hi = self.cb.FirstParameter(), self.cb.LastParameter()
        w = min((lo, hi), key=lambda x: float(np.linalg.norm(_v(self.cb.Value(x)) - p0)))
        p1 = _v(self.cb.Value(w))
        nk = np.array((plane.Axis().Direction().X(), plane.Axis().Direction().Y(), plane.Axis().Direction().Z()))
        origin = _v(plane.Location())
        size = max(1.0, float(np.linalg.norm(p1 - p0)))
        if max(abs(float(np.dot(q - origin, nk))) for q in (p0, p1)) > 1e-4 * size:
            raise _Unblendable("the round's end does not lie on the face it ends on")
        chord = p1 - p0
        out = []
        for face, uv, toward in ((self.a, self.c2a.Value(t), chord), (self.b, self.c2b.Value(w), -chord)):
            _, n = surfaces.normal(face, uv.X(), uv.Y())
            if n is None:
                raise _Unblendable("a face it blends has no normal at the round's end")
            d = np.cross(n, nk)
            if float(np.linalg.norm(d)) < 1e-6:
                raise _Unblendable("a face it blends lies in the plane of the face the round ends on")
            d /= np.linalg.norm(d)
            d *= 1.0 if np.dot(d, toward) > 0 else -1.0
            m = n - float(np.dot(n, nk)) * nk
            cos = float(np.linalg.norm(m))
            if cos < 0.3:
                raise _Unblendable("the face the round ends on meets a blended face at a grazing angle")
            pr = surfaces.principal(face, uv.X(), uv.Y())
            k = (pr.along(d) if pr is not None else 0.0) / cos
            out.append((d, m / cos, k))
        (da, ma, ka), (db, mb, kb) = out
        poles = section_poles(p0, p1, da, -db, ma, ka, mb, kb)
        return [q - float(np.dot(q - origin, nk)) * nk for q in poles]

    def deviation(self, surface, n: int) -> float:
        """How far the surface's two boundaries stray from the springs, read between the n stations."""
        worst = 0.0
        u0, u1 = surface.Bounds()[0], surface.Bounds()[1]
        for edge, v in ((self.ea, 0.0), (self.eb, 1.0)):
            for i in range(n):
                u = u0 + (u1 - u0) * (i + 0.5) / n
                q = surface.Value(u, v)
                d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(q).Vertex(), edge)
                worst = max(worst, d.Value())
        return worst


def _edge_owners(shape) -> dict:
    """Each edge of `shape` (by `IsSame`, through OCCT's hasher) with the faces it bounds."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    return ancestors


def _owners(ancestors, edge, face) -> list:
    """The faces other than `face` that `edge` bounds."""
    if not ancestors.Contains(edge):
        return []
    return [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(edge)) if not f.IsSame(face)]


def _blends(shape, fillet_faces: list, pairs: dict, feature: Hashable, head: str) -> tuple[list[_Blend], list]:
    """The edge blends among `fillet_faces` (each rolling-ball face an edge generated, with its springs on the two
    faces `pairs` names and the faces at its ends) and the corner patches (a face a vertex generated: where three
    rounds meet)."""
    ancestors = _edge_owners(shape)
    fset = {FaceKey(f) for f in fillet_faces}
    out, corners = [], []
    for face in fillet_faces:
        pair = pairs.get(FaceKey(face))
        if pair is None:
            corners.append(face)
            continue
        springs: dict[int, tuple] = {}
        ends, kept = [], []
        for edge in edges_of(face):
            if BRep_Tool.Degenerated_s(edge) or BRep_Tool.IsClosed_s(edge, face):
                continue  # a periodic face's seam
            owners = _owners(ancestors, edge, face)
            owner = owners[0] if owners else None
            if owner is not None and FaceKey(owner) not in fset:
                kept.append((owner, edge))
            side = next((k for k in (0, 1) if owner is not None and FaceKey(owner) in pair[k]), None)
            if side is not None and side not in springs:
                springs[side] = (owner, edge)
            else:
                ends.append((edge, owner))
        if len(springs) != 2 and len(kept) == 2:  # OCCT's history lost a face's image: its two kept faces are its own
            springs = {0: kept[0], 1: kept[1]}
            ends = [(e, o) for e, o in ends if not any(e.IsSame(k[1]) for k in kept)]
        if len(springs) != 2:
            raise KernelOpError(feature, f"{head}: a rolling-ball face does not run between the two faces of its "
                                         "edge (OCCT split it), so it cannot be rebuilt G2")
        order = [e for e in edges_of(face)]  # A is the spring met first round the face's outline
        (a, ea), (b, eb) = sorted(springs.values(), key=lambda s: next(i for i, e in enumerate(order) if e.IsSame(s[1])))
        blend = _Blend(face, a, ea, b, eb)
        blend.ends = ends
        out.append(blend)
    return out, corners


def _end_kind(blend: _Blend, ends_at: float, fset: set, corner_set: set):
    """What the blend meets at its spring's end `ends_at` (an arc length, 0 or its length): `("chain", None, edge)`
    another round of the same fillet, `("corner", face, edge)` a corner patch, `("face", face, edge)` a third face
    the round ends on, or `("none", None, None)` (a closed spring)."""
    if blend.closed:
        return "none", None, None
    p = _v(blend.ca.Value(blend._at_length(ends_at)))
    best = None
    for edge, owner in blend.ends:
        c = BRepAdaptor_Curve(edge)
        d = min(float(np.linalg.norm(_v(c.Value(x)) - p)) for x in (c.FirstParameter(), c.LastParameter()))
        if best is None or d < best[0]:
            best = (d, edge, owner)
    if best is None or best[2] is None:
        raise KernelOpError(blend.feature, f"{blend.head}: a round's end meets no face")
    _, edge, owner = best
    key = FaceKey(owner)
    if key in corner_set:
        return "corner", owner, edge
    if key in fset:
        c = BRepAdaptor_Curve(edge)
        ends = [_v(c.Value(x)) for x in (c.FirstParameter(), c.LastParameter())]
        chord = ends[1] - ends[0]
        tangent = _v(blend.ca.DN(blend._at_length(ends_at), 1))
        if float(np.linalg.norm(chord)) > 1e-9 and abs(float(np.dot(chord, tangent))) > \
                0.2 * float(np.linalg.norm(chord) * np.linalg.norm(tangent)):
            raise KernelOpError(blend.feature, f"{blend.head}: two rounds meet at a mitre, where a sharp edge runs "
                                               "into the corner; round that edge first (the rim then runs tangent "
                                               "all round), or round all three edges in this Fillet (edges_of=...)")
        return "chain", None, edge
    return "face", owner, edge


def _iso(surface, u: float):
    """The section of a blend surface at its spring parameter `u`: a curve across, from A's spring to B's."""
    return surface.UIso(u)


def _end_edge(face, curve):
    """The edge of a blend `face` that lies on `curve` (one of its two end sections)."""
    mid = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    best = None
    for edge in edges_of(face):
        if BRep_Tool.Degenerated_s(edge):
            continue
        c = BRepAdaptor_Curve(edge)
        q = c.Value((c.FirstParameter() + c.LastParameter()) / 2)
        d = q.Distance(mid)
        if best is None or d < best[0]:
            best = (d, edge)
    return best[1]


def _replace_edge(face, old, curve):
    """`face` with its edge `old` replaced by an edge on `curve` between the same two vertices (`BRepTools_ReShape`):
    a third face the round ends on, round its G2 end section."""
    old = TopoDS.Edge(old.Oriented(TopAbs_FORWARD))
    v1, v2 = TopExp.FirstVertex_s(old), TopExp.LastVertex_s(old)
    p1 = BRep_Tool.Pnt_s(v1)
    first = curve.Value(curve.FirstParameter())
    if first.Distance(p1) > curve.Value(curve.LastParameter()).Distance(p1):
        curve = curve.Reversed()
    made = BRepBuilderAPI_MakeEdge(curve, v1, v2)
    if not made.IsDone():
        raise _Unblendable("the end section does not meet the end face's corners")
    edge = made.Edge()
    reshape = BRepTools_ReShape()
    reshape.Replace(old, edge)
    return TopoDS.Face(reshape.Apply(face))


def _corner_patch(corner, blend_ends: dict, kept_ancestors, fset: set):
    """The corner patch rebuilt in place of the rolling ball's `corner` face: OCCT's plate filling
    (`BRepOffsetAPI_MakeFilling`) bounded by the corner's edges, each now the end section of the blend it meets
    (`blend_ends`: the old edge's G2 end edge and blend face) or a kept face's edge, tangent (G1) to that face.
    Not G2: `BRepFill_Filling` takes only G0 and G1 edge constraints, and the G2 constraints of `GeomPlate` (curves
    or points) do not survive its approximation to a B-spline (OCCT-470); `g2_blend` measures the jump left."""
    filling = BRepOffsetAPI_MakeFilling(3, 15, 2, False, 1e-5, 1e-4, 1e-2, 0.1, 8, 9)
    count = 0
    for edge in edges_of(corner):
        if BRep_Tool.Degenerated_s(edge):
            continue
        found = next((v for k, v in blend_ends.items() if k.IsSame(edge)), None)
        if found is not None:
            new_edge, support = found
        else:
            owners = _owners(kept_ancestors, edge, corner)
            if not owners or FaceKey(owners[0]) in fset:
                raise _Unblendable("a corner patch meets another corner patch, or nothing: only a corner where each "
                                   "round meets the patch along one edge can be rebuilt")
            new_edge, support = edge, owners[0]
        filling.Add(new_edge, support, GeomAbs_G1, True)
        count += 1
    if count < 2:
        raise _Unblendable("a corner patch has fewer than two edges")
    filling.Build()
    if not filling.IsDone():
        raise _Unblendable("OCCT's plate filling could not fill the corner")
    faces = faces_of(filling.Shape())
    if len(faces) != 1:
        raise _Unblendable("the corner patch is not one face")
    return faces[0]


def _rows(blend: _Blend, n: int, junction, end_plane: dict) -> list:
    rows = []
    for i in range(n + 1):
        s = blend.length * i / n
        if i in (0, n) and not blend.closed:
            plane = end_plane.get(0 if i == 0 else 1)
            rows.append(blend.end_station(s, plane) if plane is not None else junction(blend, s))
        else:
            rows.append(blend.station(s))
    if blend.closed:
        rows[-1] = rows[0]
    return rows


def g2_blend(filleted: TaggedShape, fillet_faces: list, feature: Hashable, r: float,
             pairs: dict | None = None, notes: list | None = None) -> TaggedShape:
    """`filleted` (a rolling-ball fillet's result) with each of its `fillet_faces` replaced by a G2 blend between the
    same spring lines (the module's docstring), every face's tags carried: a kept face's to its sewn image, a fillet
    face's to its blend. `pairs` (`ops._rolled_pairs`): each rolling-ball face's two blended faces' images. A round
    that ends on a third, flat face rebuilds that face round its end section; a corner patch where rounds meet is
    rebuilt tangent to them (`_corner_patch`): its largest curvature jump is a `blend-corner` note in `notes`."""
    head = f"fillet r={r:g}mm G2 failed"
    pairs = pairs or {}
    blends, corners = _blends(filleted.shape, fillet_faces, pairs, feature, head)
    fset = {FaceKey(f) for f in fillet_faces}
    corner_set = {FaceKey(f) for f in corners}
    shared: dict[tuple, list] = {}  # a junction's section, by its rounded spring points: computed once

    def key_of(poles) -> tuple:
        return tuple(round(float(c), 5) for c in (*poles[0], *poles[-1]))

    def junction(blend: _Blend, s: float):
        poles = blend.station(s)
        for k in (key_of(poles), key_of(poles[::-1])):
            if k in shared:
                found = shared[k]
                return found if np.linalg.norm(found[0] - poles[0]) < 1e-4 else found[::-1]
        shared[key_of(poles)] = poles
        return poles

    new_faces, rebuilt = {}, {}  # blend face -> its G2 face; a third face -> itself rebuilt round its end sections
    blend_ends: dict = {}  # a rolling ball's end edge on a corner patch -> (the G2 end edge, the G2 face)
    try:
        for blend in blends:
            blend.feature, blend.head = feature, head
            kinds = {k: _end_kind(blend, at, fset, corner_set) for k, at in ((0, 0.0), (1, blend.length))}
            end_plane = {}
            for k, (kind, owner, _) in kinds.items():
                if kind == "face":
                    end_plane[k] = _plane_of(owner)
            n = max(8, int(math.ceil(blend.length / 1.5)))
            while True:
                rows = _rows(blend, n, junction, end_plane)
                surface = _surface(rows, blend.closed)
                if blend.deviation(surface, n) <= TOL or n >= MAX_STATIONS:
                    break
                n *= 2
            face = BRepBuilderAPI_MakeFace(surface, 1e-7).Face()
            new_faces[FaceKey(blend.face)] = face
            u0, u1 = surface.Bounds()[0], surface.Bounds()[1]
            for k, (kind, owner, edge) in kinds.items():
                curve = _iso(surface, u0 if k == 0 else u1)
                if kind == "face":
                    key = FaceKey(owner)
                    rebuilt[key] = _replace_edge(rebuilt.get(key, owner), edge, curve)
                elif kind == "corner":
                    blend_ends[edge] = (_end_edge(face, curve), face)
        patches = {}
        kept_ancestors = _edge_owners(filleted.shape)
        for corner in corners:
            patches[FaceKey(corner)] = _corner_patch(corner, blend_ends, kept_ancestors, fset)
    except _Unblendable as err:
        raise KernelOpError(feature, f"{head}: {err}") from None
    new_faces.update(patches)
    sewing = BRepBuilderAPI_Sewing(SEW)
    kept = [rebuilt.get(FaceKey(f), f) for f in faces_of(filleted.shape) if FaceKey(f) not in new_faces]
    for f in kept + list(new_faces.values()):
        sewing.Add(f)
    sewing.Perform()
    sewn = sewing.SewedShape()
    shells = []
    explorer = TopExp_Explorer(sewn, TopAbs_SHELL)
    while explorer.More():
        shells.append(TopoDS.Shell(explorer.Current()))
        explorer.Next()
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise KernelOpError(feature, f"{head}: the blends did not close the solid ({sewing.NbFreeEdges()} free edges)")
    solid = ShapeFix_Solid().SolidFromShell(shells[0])  # oriented outward, as later fillets need
    if not is_valid(solid) or volume(solid) <= 0:
        raise KernelOpError(feature, f"{head}: the blended solid is not valid", code="invalid-solid")

    def image(face):
        out = sewing.Modified(face)
        return TopoDS.Face(out) if not out.IsNull() and out.ShapeType() == TopAbs_FACE else face

    faces = {FaceKey(f): set() for f in faces_of(solid)}
    for key, tags in filleted.table.faces.items():
        src = new_faces.get(key, rebuilt.get(key, key.face))
        img = FaceKey(image(src))
        if img not in faces:
            raise KernelOpError(feature, f"{head}: a face was lost sewing the blends")
        faces[img] |= set(tags)
    table = filleted.table.advance({k: frozenset(v) for k, v in faces.items()}, feature)
    if patches and notes is not None:
        worst = _corner_jump(solid, [image(f) for f in patches.values()])
        if worst is not None:
            jump, at = worst
            notes.append((feature, "blend-corner", f"fillet r={r:g}mm G2: the edge rounds are G2, but the {len(patches)} "
                                                f"corner patch{'es' if len(patches) > 1 else ''} where they meet "
                                                f"{'are' if len(patches) > 1 else 'is'} tangent only: the curvature "
                                                f"jumps up to {jump:.3g}/mm across {'their' if len(patches) > 1 else 'its'}"
                                                f" edges, near ({', '.join(f'{c:.4g}' for c in at)})mm (the rolling "
                                                f"ball's jump is {1 / r:.3g}/mm; OCCT's plate filling takes no curvature "
                                                f"constraint, OCCT-470)"))
    return TaggedShape(solid, table, filleted.frames)


def _corner_jump(solid, patches: list) -> tuple | None:
    """The largest curvature jump across the edges of the corner `patches` in `solid`, and where."""
    ancestors = _edge_owners(solid)
    worst = None
    for patch in patches:
        for edge in edges_of(patch):
            if BRep_Tool.Degenerated_s(edge):
                continue
            for other in _owners(ancestors, edge, patch):
                c = surfaces.continuity(patch, other, [edge])
                if c is not None and c.jump is not None and (worst is None or c.jump[0] > worst[0]):
                    worst = c.jump
    return worst


def _plane_of(face):
    """A third face's plane (`gp_Pln`): a round ends G2 only on a flat face."""
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        raise _Unblendable("the round ends on a curved face; a G2 round ends only on a flat face (or goes round a "
                           "closed loop of edges)")
    return surface.Plane()


def fillet_faces_of(result: TaggedShape, feature: Hashable) -> list:
    """The faces of a fillet's `result` tagged `<feature>.faces`."""
    return [key.face for key, tags in result.table.faces.items() if Tag(feature, "faces") in tags]
