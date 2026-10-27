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

What it refuses: an edge chain that ends on a third face (the rolling ball's end faces would need rebuilding: G2
blends here run round closed loops of edges, a rim), a fillet face that does not meet exactly two faces it blends."""
import math
from collections.abc import Hashable

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeVertex,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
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
from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.kernel import surfaces
from aicad.kernel.faces import FaceKey, edges_of, faces_of, is_valid, volume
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


def _blends(shape, fillet_faces: list, feature: Hashable, head: str) -> list[_Blend]:
    fset = {FaceKey(f) for f in fillet_faces}
    kept = [f for f in faces_of(shape) if FaceKey(f) not in fset]
    out = []
    for face in fillet_faces:
        springs, ends = [], []
        for edge in edges_of(face):
            if BRep_Tool.Degenerated_s(edge):
                continue
            owners = [g for g in kept if any(edge.IsSame(e) for e in edges_of(g))]
            if owners:
                springs.append((owners[0], edge))
            elif BRep_Tool.IsClosed_s(edge, face):
                continue  # a periodic face's seam
            elif not any(edge.IsSame(e) for f in fillet_faces if not f.IsSame(face) for e in edges_of(f)):
                ends.append(edge)
        if len(springs) != 2:
            raise KernelOpError(feature, f"{head}: a rolling-ball face meets {len(springs)} faces, where a G2 blend "
                                         "replaces a face between two (a corner where three rounds meet cannot be "
                                         "made G2)")
        (a, ea), (b, eb) = springs
        if any(a.IsSame(g) and ea.IsSame(e) for g, e in springs[1:]):
            raise KernelOpError(feature, f"{head}: a rolling-ball face meets one face on both sides")
        out.append(_Blend(face, a, ea, b, eb))
    return out


def _check_closed_chains(shape, fillet_faces: list, blends: list[_Blend], feature, head: str) -> None:
    """Refuse a chain of blends that ends on a third face: its end face would need its outline rebuilt."""
    fset = {FaceKey(f) for f in fillet_faces}
    for blend in blends:
        for edge in edges_of(blend.face):
            if edge.IsSame(blend.ea) or edge.IsSame(blend.eb) or BRep_Tool.Degenerated_s(edge):
                continue
            if BRep_Tool.IsClosed_s(edge, blend.face):
                continue
            others = [f for f in faces_of(shape) if not f.IsSame(blend.face) and any(edge.IsSame(e) for e in
                                                                                      edges_of(f))]
            if others and FaceKey(others[0]) not in fset:
                raise KernelOpError(feature, f"{head}: the edges run into a third face, so the round ends there; a G2 "
                                             "fillet goes round closed loops of edges (a rim, a cap's outline): round "
                                             "the whole loop, or use continuity=\"G1\"")


def g2_blend(filleted: TaggedShape, fillet_faces: list, feature: Hashable, r: float) -> TaggedShape:
    """`filleted` (a rolling-ball fillet's result) with each of its `fillet_faces` replaced by a G2 blend between the
    same spring lines (the module's docstring), every face's tags carried: a kept face's to its sewn image, a fillet
    face's to its blend."""
    head = f"fillet r={r:g}mm G2 failed"
    blends = _blends(filleted.shape, fillet_faces, feature, head)
    _check_closed_chains(filleted.shape, fillet_faces, blends, feature, head)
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

    new_faces = {}
    try:
        for blend in blends:
            n = max(8, int(math.ceil(blend.length / 1.5)))
            while True:
                rows = []
                for i in range(n + 1):
                    s = blend.length * i / n
                    rows.append(junction(blend, s) if i in (0, n) and not blend.closed else blend.station(s))
                if blend.closed:
                    rows[-1] = rows[0]
                surface = _surface(rows, blend.closed)
                if blend.deviation(surface, n) <= TOL or n >= MAX_STATIONS:
                    break
                n *= 2
            new_faces[FaceKey(blend.face)] = BRepBuilderAPI_MakeFace(surface, 1e-7).Face()
    except _Unblendable as err:
        raise KernelOpError(feature, f"{head}: {err}") from None
    sewing = BRepBuilderAPI_Sewing(SEW)
    kept = [f for f in faces_of(filleted.shape) if FaceKey(f) not in new_faces]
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
        src = new_faces.get(key, key.face)
        img = FaceKey(image(src))
        if img not in faces:
            raise KernelOpError(feature, f"{head}: a face was lost sewing the blends")
        faces[img] |= set(tags)
    table = filleted.table.advance({k: frozenset(v) for k, v in faces.items()}, feature)
    return TaggedShape(solid, table, filleted.frames)


def fillet_faces_of(result: TaggedShape, feature: Hashable) -> list:
    """The faces of a fillet's `result` tagged `<feature>.faces`."""
    return [key.face for key, tags in result.table.faces.items() if Tag(feature, "faces") in tags]
