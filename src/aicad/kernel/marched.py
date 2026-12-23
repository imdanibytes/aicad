"""The wedge a rolling ball leaves along a concave edge, marched by aicad: what `fillet_heal.roll` rolls where a face
beside the edge is freeform. OCCT's own fillet walks such an edge with a solver that gives up, or never comes back,
at radii with nothing special about them (OCCT-1031); here every station is solved on its own.

How (`marched`), at concave edge e between faces A and B:
1. Each surface is carried on past where it ends (a freeform one straight on, along its tangents).
2. Stations stand along e, and past its ends by `past`. At each, in the plane square to e: the ball touching both
   surfaces (Newton on its two contact points: their offset points by r meet, in the plane), and the point where the
   surfaces cross (the same with no radius).
3. The round is the surface through the stations' sections, each an exact arc (a rational quadratic), its poles
   interpolated along the run. Stations are added until it lies within `FIT` of the ball between them too.
4. The wedge is closed by the strip of A and of B between the crossing and the contact line and by a flat end at the
   first and last station, every edge a curve on its own surfaces, and sewn. No boolean is taken: the wedge touches
   the body along lines where it is tangent to it, which is what a boolean reads worst.
Refused: a ball that does not fit (it would not touch, or it reaches past a face where the face curves tighter than
the radius)."""
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeVertex,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepLib import BRepLib
from OCP.collections import (
    HArray1_double,
    HArray1_gp_Pnt2d,
)
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.Geom import Geom_BSplineSurface, Geom_Plane
from OCP.Geom2dAPI import Geom2dAPI_Interpolate
from OCP.GeomAbs import GeomAbs_BezierSurface, GeomAbs_BSplineSurface, GeomAbs_C1
from OCP.GeomConvert import GeomConvert
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Vec
from OCP.ShapeExtend import ShapeExtend_WireData
from OCP.ShapeFix import ShapeFix_Face, ShapeFix_Solid, ShapeFix_Wire
from OCP.TopAbs import TopAbs_REVERSED, TopAbs_SHELL
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS
from scipy.interpolate import make_interp_spline
from scipy.optimize import brentq

from aicad.kernel.common import distance
from aicad.kernel.common import xyz_array as _v
from aicad.kernel.common import bspline_surface, compound
from aicad.kernel.faces import edges_of, sound_solid

FIT = 1e-4  # mm: how far the round may lie from the ball between two stations
SEW = 1e-3  # mm: the sewing tolerance (its faces' edges are within FIT)
FIRST, MOST = 24, 768  # stations along a run: at first, at most
MEETS = 1e-9  # mm: a station is solved to this


class NoFit(Exception):  # noqa: N818  (`marched` returns its reason)
    """The ball does not fit, or the wedge does not close: its reason."""


@dataclass
class RolledRound:
    """The wedge along an edge: the solid and its rounded face (a ring's two)."""

    solid: object
    blend: object


class _Side:
    """One face beside the edge: its surface carried on past its ends, and the ball's side of it."""

    def __init__(self, face, edge, r: float, reach: float):
        self.face = face
        self.surface = carried_on(face, reach)
        self.r = -r if face.Orientation() == TopAbs_REVERSED else r  # the ball rolls outside the material
        self.on = BRep_Tool.CurveOnSurface_s(edge, face, 0.0, 1.0)
        self.period = (self.surface.UPeriod() if self.surface.IsUPeriodic() else 0.0,
                       self.surface.VPeriod() if self.surface.IsVPeriodic() else 0.0)

    def d1(self, uv) -> tuple:
        p, su, sv = gp_Pnt(), gp_Vec(), gp_Vec()
        self.surface.D1(float(uv[0]), float(uv[1]), p, su, sv)
        return _v(p), _v(su), _v(sv)

    def beside(self, uv, other) -> list[float]:
        """`uv` on the same turn as `other`, where the surface goes round."""
        return [x + p * round((y - x) / p) if p else x for x, y, p in zip(uv, other, self.period)]

    def off(self, uv, r: float) -> tuple:
        """The point at `uv` and the one `r` off it along the normal."""
        p, su, sv = self.d1(uv)
        n = np.cross(su, sv)
        size = float(np.linalg.norm(n))
        if size == 0.0:
            raise NoFit("a face beside it has a point with no normal")
        return p, p + (r / size) * n


def carried_on(face, reach: float):
    """`face`'s surface, a freeform one carried on straight, along its tangents, by about `reach` past each end it
    has."""
    kind = BRepAdaptor_Surface(face).GetType()
    surface = BRep_Tool.Surface_s(face)
    if kind not in (GeomAbs_BSplineSurface, GeomAbs_BezierSurface):
        return surface
    made = GeomConvert.SurfaceToBSplineSurface_s(surface)
    if made.IsUPeriodic():
        made.SetUNotPeriodic()
    if made.IsVPeriodic():
        made.SetVNotPeriodic()
    poles = np.array([[(p.X() * w, p.Y() * w, p.Z() * w, w) for j in range(1, made.NbVPoles() + 1)
                       for p, w in ((made.Pole(i, j), made.Weight(i, j)),)] for i in range(1, made.NbUPoles() + 1)])
    ku = [made.UKnot(i) for i in range(1, made.NbUKnots() + 1)]
    kv = [made.VKnot(i) for i in range(1, made.NbVKnots() + 1)]
    mu = [made.UMultiplicity(i) for i in range(1, made.NbUKnots() + 1)]
    mv = [made.VMultiplicity(i) for i in range(1, made.NbVKnots() + 1)]
    if not made.IsUClosed():
        poles, ku, mu = _longer(poles, ku, mu, made.UDegree(), reach)
    if not made.IsVClosed():
        across, kv, mv = _longer(poles.swapaxes(0, 1), kv, mv, made.VDegree(), reach)
        poles = across.swapaxes(0, 1)
    if poles[..., 3].min() > 0:
        round_u, round_v = made.IsUClosed(), made.IsVClosed()
        made = bspline_surface(poles, ku, mu, kv, mv, made.UDegree(), made.VDegree())
        if round_u:  # so the ball rolls on over the seam
            made.SetUPeriodic()
        if round_v:
            made.SetVPeriodic()
    return made


def _longer(poles: np.ndarray, knots: list, times: list, degree: int, reach: float) -> tuple:
    """A clamped B-spline's (homogeneous) poles, knots and multiplicities with a straight span of about `reach` added
    at each end of its first direction, along its tangents there."""
    for _ in range(2):  # the far end, then the other, turned round
        slope = degree * (poles[-1] - poles[-2]) / (knots[-1] - knots[-2])
        speed = float(np.median(np.linalg.norm(slope[..., :3], axis=-1)))
        if speed > 0:
            span = reach / speed
            more = [poles[-1] + slope * span * (j / degree) for j in range(1, degree + 1)]
            poles = np.concatenate([poles, more])
            knots, times = [*knots, knots[-1] + span], [*times[:-1], degree, degree + 1]
        poles, knots, times = poles[::-1], [-k for k in reversed(knots)], times[::-1]
    return poles, knots, times


def _newton(residual, x: np.ndarray, why: str) -> np.ndarray:
    f = residual(x)
    for _ in range(40):
        size = float(np.linalg.norm(f))
        if size < MEETS:
            return x
        jac = np.empty((len(f), len(x)))
        for j in range(len(x)):
            h = 1e-6 * max(1.0, abs(x[j]))
            y = x.copy()
            y[j] += h
            jac[:, j] = (residual(y) - f) / h
        try:
            step = np.linalg.solve(jac, -f)
        except np.linalg.LinAlgError:
            raise NoFit(why) from None
        k = 1.0
        while True:
            g = residual(x + k * step)
            if float(np.linalg.norm(g)) < size:
                break
            k /= 2
            if k < 1e-3:
                if size < 100 * MEETS:  # as near as the arithmetic goes
                    return x
                raise NoFit(why)
        x, f = x + k * step, g
    raise NoFit(why)


class _Run:
    """The ball's walk along the edge."""

    def __init__(self, edge, a: _Side, b: _Side, r: float):
        self.a, self.b, self.r = a, b, r
        self.curve = BRepAdaptor_Curve(edge)
        self.first, self.last = self.curve.FirstParameter(), self.curve.LastParameter()
        self.length = GCPnts_AbscissaPoint.Length_s(self.curve)
        self.closed = BRep_Tool.IsClosed_s(edge)
        self.solved: dict = {}

    def start(self, s: float) -> tuple:
        """The section plane at length `s` (past an end: along the tangent there, or on round a closed edge) and the
        edge's contact there."""
        if self.closed:
            s %= self.length
        inside = min(max(s, 0.0), self.length)
        t = self.first if inside <= 0 else self.last if inside >= self.length else \
            GCPnts_AbscissaPoint(self.curve, inside, self.first).Parameter()
        p, d = gp_Pnt(), gp_Vec()
        self.curve.D1(t, p, d)
        if d.Magnitude() == 0.0:
            raise NoFit("the edge has no direction")
        along = _v(d) / d.Magnitude()
        qa, qb = self.a.on.Value(t), self.b.on.Value(t)
        return _v(p) + (s - inside) * along, along, np.array((qa.X(), qa.Y(), qb.X(), qb.Y()))

    def square(self, cross: np.ndarray, along: np.ndarray) -> tuple:
        """The plane square to where the surfaces cross at `cross`, facing `along`: from the surfaces themselves. The
        edge's own curve is an approximation, whose direction wavers by more than its place does."""
        p, su, sv = self.a.d1(cross[:2])
        _, tu, tv = self.b.d1(cross[2:])
        n = np.cross(np.cross(su, sv), np.cross(tu, tv))
        size = float(np.linalg.norm(n))
        if size == 0.0:
            raise NoFit("the faces beside it meet smoothly")
        return p, n / size * (1 if float(np.dot(n, along)) > 0 else -1)

    def touch(self, x: np.ndarray, k: float, o, n) -> np.ndarray:
        """The contact points of the ball of `k` radii whose centre is in the plane (`o`, `n`), from the guess `x`."""
        def residual(x):
            ca, cb = self.a.off(x[:2], k * self.a.r)[1], self.b.off(x[2:], k * self.b.r)[1]
            return np.append(ca - cb, float(np.dot(ca - o, n)))
        return _newton(residual, x, "a ball of the radius does not touch both faces' surfaces all along it")

    def grown(self, x: np.ndarray, o, n) -> np.ndarray:
        for k in (0.1, 0.3, 0.6, 1.0):
            x = self.touch(x, k, o, n)
        return x

    def walk(self, stations: list[float]) -> None:
        """Solve `stations` (those not solved yet): at each the crossing's (ua, va, ub, vb), the ball's contacts' and
        the section plane, each from the nearest one solved, outward from the middle."""
        middle = sorted(stations)[len(stations) // 2]
        for s in sorted(stations, key=lambda s: abs(s - middle)):
            if s in self.solved:
                continue
            o, n, on = self.start(s)
            near = min(self.solved, key=lambda k: abs(k - s), default=None)
            if near is not None:
                was = self.solved[near][0]
                on = np.array([*self.a.beside(on[:2], was[:2]), *self.b.beside(on[2:], was[2:])])
                if not self.closed and not 0 <= s <= self.length:
                    on = was
            cross = self.touch(on, 0.0, o, n)
            o, n = self.square(cross, n)
            try:
                ball = self.grown(cross, o, n) if near is None else self.touch(self.solved[near][1], 1.0, o, n)
            except NoFit:
                ball = self.grown(cross, o, n)
            self.solved[s] = cross, ball, (o, n)

    def solved_at(self, s: float) -> tuple:
        self.walk([float(s)])
        return self.solved[float(s)]

    def followed(self, s0: float, s1: float) -> tuple:
        """The stations from `s0` to `s1` that follow the ball's path to `FIT`, and the round through them: a span
        whose middle strays is halved, with the spans beside it."""
        s = [float(x) for x in np.linspace(s0, s1, FIRST + 1)]
        while True:
            mids = [(x + y) / 2 for x, y in zip(s, s[1:])]
            self.walk(s + mids)
            surface = _round(np.array(s), self.sections(s), self.r)
            off = [max(float(np.linalg.norm(_v(surface.Value(t, 0.0)) - pa)),
                       float(np.linalg.norm(_v(surface.Value(t, 1.0)) - pb)),
                       abs(float(np.linalg.norm(_v(surface.Value(t, 0.5)) - c)) - self.r))
                   for t, (pa, pb, c) in zip(mids, self.sections(mids))]
            stray = {j for i, x in enumerate(off) if x > FIT for j in (i - 1, i, i + 1)}
            if not stray:
                return np.array(s), surface
            s = sorted([*s, *(t for i, t in enumerate(mids) if i in stray)])
            if len(s) > MOST or min(y - x for x, y in zip(s, s[1:])) < 10 * FIT:
                raise NoFit(f"the ball's path is too rough to follow ({max(off):.2g}mm off between stations)")

    def sections(self, stations: list) -> np.ndarray:
        """Each station's (contact on A, contact on B, centre)."""
        out = []
        for _, x, _ in (self.solved[s] for s in stations):
            pa, centre = self.a.off(x[:2], self.a.r)
            out.append((pa, self.b.off(x[2:], self.b.r)[0], centre))
        return np.array(out)


def _round(s: np.ndarray, sections: np.ndarray, r: float) -> Geom_BSplineSurface:
    """The surface through the sections' arcs, across from A (v = 0) to B (v = 1)."""
    rows = []
    for a, b, c in sections:
        half = (a + b) / 2 - c
        h = float(np.linalg.norm(half))
        if h < 0.05 * r:
            raise NoFit("the faces fold back on each other along it")
        w = h / r
        apex = c + half * (r * r / (h * h))
        rows.append((*a, 1.0, *(w * apex), w, *b, 1.0))
    spline = make_interp_spline(s, np.array(rows), k=3)
    poles = spline.c.reshape(-1, 3, 4)
    knots, times = np.unique(spline.t, return_counts=True)
    return bspline_surface(poles, knots, times, (0.0, 1.0), (3, 3), 3, 2)


def _curve(surface, uv: np.ndarray, t: np.ndarray):
    """The edge on `surface` through the points `uv` at parameters `t`."""
    points, params = HArray1_gp_Pnt2d(1, len(uv)), HArray1_double(1, len(uv))
    for i, (p, x) in enumerate(zip(uv, t)):
        points.SetValue(i + 1, gp_Pnt2d(float(p[0]), float(p[1])))
        params.SetValue(i + 1, float(x))
    op = Geom2dAPI_Interpolate(points, params, False, 1e-12)
    op.Perform()
    if not op.IsDone():
        raise NoFit("its contact line could not be drawn")
    edge = BRepBuilderAPI_MakeEdge(op.Curve(), surface, float(t[0]), float(t[-1])).Edge()
    BRepLib.BuildCurves3d_s(edge, FIT / 10, GeomAbs_C1, 14, 400)
    return edge


def _across(side: _Side, uv0, uv1, o, n, m: int = 16) -> np.ndarray:
    """`side`'s surface points in the plane (`o`, `n`) from `uv0` to `uv1`, evenly along the chord between them."""
    a, b = side.d1(uv0)[0], side.d1(uv1)[0]
    size = float(np.linalg.norm(b - a))
    if size == 0.0:
        raise NoFit("the round has no width at one end")
    chord, out = (b - a) / size, []
    for k in np.linspace(0, 1, m + 1):
        def residual(x, k=k):
            p = side.d1(x)[0]
            return np.array((float(np.dot(p - o, n)), float(np.dot(p - a, chord)) - k * size))
        out.append(_newton(residual, (1 - k) * np.asarray(uv0) + k * np.asarray(uv1), "a face beside it turns away "
                           "from the round's end"))
    return np.array(out)


def _face(surface, edges: list):
    """The face of `surface` within `edges`, given end to end."""
    data = ShapeExtend_WireData()
    for e in edges:
        data.Add(e)
    fix = ShapeFix_Wire()
    fix.Load(data)
    fix.SetPrecision(SEW)
    fix.FixReorder()
    fix.FixConnected(SEW)
    wire = fix.Wire()
    for e in edges_of(wire):  # the round leaves each face along its tangent: a corner closes over a visible width
        for vertex in (TopExp.FirstVertex_s(e), TopExp.LastVertex_s(e)):
            BRep_Builder().UpdateVertex(vertex, SEW)
    made = BRepBuilderAPI_MakeFace(surface, wire, True)
    if not made.IsDone():
        raise NoFit("a face of the round could not be made")
    whole = ShapeFix_Face(made.Face())
    whole.FixOrientation()
    return whole.Face()


def _stretch(run: _Run, s0: float, s1: float) -> tuple:
    """The faces of the wedge between the planes square to the edge at `s0` and `s1`: its round, the strips it leaves
    on the two faces, and the flat ends. The ball touches a face a little before or
    after the plane its centre is in, so it is walked past each plane and the round trimmed there."""
    a, b = run.a, run.b
    s, surface = run.followed(s0 - run.r, s1 + run.r)
    _require_clear(a, run.sections(s), run.r)
    _require_clear(b, run.sections(s), run.r)
    cuts = [_cut(surface, at, s, *run.solved_at(at)[2]) for at in (s0, s1)]
    inner = [x for x in s if s0 < x < s1]
    touch, cross = [], [np.array([run.solved_at(x)[0] for x in (s0, *inner, s1)])] * 2
    for v in (0, -1):
        lo, hi = float(cuts[0][v, 0]), float(cuts[1][v, 0])
        at = np.array([lo, *(x for x in s if lo + 10 * FIT < x < hi - 10 * FIT), hi])
        touch.append((at, np.array([run.solved_at(x)[1] for x in at])))
    faces, sides = [], ([], [])
    for side, k, (at, ball), line in zip((a, b), (0, 2), touch, cross):
        shut = []
        for i, where in ((0, s0), (-1, s1)):
            uv = _across(side, line[i, k:k + 2], ball[i, k:k + 2], *run.solved_at(where)[2])
            shut.append(_curve(side.surface, uv, np.linspace(0, 1, len(uv))))
            sides[i].append(shut[-1])
        faces.append(_face(side.surface, [_curve(side.surface, line[:, k:k + 2], np.array([s0, *inner, s1])), shut[1],
                                          _curve(side.surface, ball[:, k:k + 2], at), shut[0]]))
    arcs = [_curve(surface, cut, np.linspace(0, 1, len(cut))) for cut in cuts]
    rims = [_curve(surface, np.array([[at[0], v], [at[-1], v]]), at[[0, -1]]) for v, (at, _) in enumerate(touch)]
    blend = _face(surface, [rims[0], arcs[1], rims[1], arcs[0]])
    ends = []
    for pair, arc, where in zip(sides, arcs, (s0, s1)):
        o, n = run.solved_at(where)[2]
        ends.append(_face(Geom_Plane(gp_Pln(gp_Pnt(*o), gp_Dir(*n))), [*pair, arc]))
    return blend, faces, ends


def _sewn(faces: list):
    """The solid `faces` close."""
    sewing = BRepBuilderAPI_Sewing(SEW)
    for f in faces:
        sewing.Add(f)
    sewing.Perform()
    shape = sewing.SewedShape()
    if sewing.NbFreeEdges() or shape.IsNull() or shape.ShapeType() != TopAbs_SHELL:
        raise NoFit("the round's faces do not close")
    solid = ShapeFix_Solid().SolidFromShell(TopoDS.Shell(shape))
    if not sound_solid(solid):
        raise NoFit("the round's faces do not make a sound body")
    return solid


def _cut(surface, near: float, stations: np.ndarray, o, n, m: int = 16) -> np.ndarray:
    """The round's (u, v) points in the plane (`o`, `n`), across it from A to B."""
    out = []
    for v in np.linspace(0, 1, m + 1):
        def above(u, v=v):
            return float(np.dot(_v(surface.Value(u, v)) - o, n))
        lo, hi = float(stations[0]), float(stations[-1])
        step = min(near - lo, hi - near)
        lo, hi = max(lo, near - step), min(hi, near + step)
        if above(lo) * above(hi) >= 0:
            raise NoFit("the round does not reach across its end")
        out.append((brentq(above, lo, hi, xtol=1e-12), v))
    return np.array(out)


def _require_clear(side: _Side, sections: np.ndarray, r: float) -> None:
    """Refuse a ball that touches `side`'s face where it says and yet runs into it somewhere else."""
    for section in sections[:: max(1, len(sections) // 24)]:
        centre = BRepBuilderAPI_MakeVertex(gp_Pnt(*section[2])).Vertex()
        if distance(centre, side.face) < r - 10 * FIT:
            raise NoFit("a face beside it curves tighter than the radius")


def marched(edge, a, b, r: float, past: float) -> tuple[RolledRound | None, str]:
    """The wedge a ball of radius `r` leaves along concave `edge` between the faces `a` and `b`, run on by `past`
    beyond the edge's ends; None, and why not, when it does not fit. A closed edge's is a ring, of two halves."""
    try:
        reach = 2 * past + 2 * r
        sides = _Side(a, edge, r, reach), _Side(b, edge, r, reach)
        run = _Run(edge, *sides, r)
        if not run.closed:
            blend, strips, ends = _stretch(run, -past, run.length + past)
            return RolledRound(_sewn([blend, *strips, *ends]), blend), ""
        half = run.length / 2
        one, two = _stretch(run, 0.0, half), _stretch(_Run(edge, *sides, r), half, run.length)
        return RolledRound(_sewn([one[0], *one[1], two[0], *two[1]]), compound([one[0], two[0]])), ""
    except NoFit as err:
        return None, str(err)
