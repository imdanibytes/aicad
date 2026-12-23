"""Areas, volumes, centres and inertias of faces and bodies, integrated here rather than by OpenCascade.

OCCT's integrals are exact on analytic shapes (`faces.is_analytic`) and not on others: its adaptive one read a plate
with a spline outline 1.5% light, whatever accuracy it was asked for (OCCT-781), and its Gauss-Kronrod one, right
there, runs for minutes on a screw thread. Both spread their points without regard to where the surface's and the
outline's pieces meet. Here every piece is integrated by itself, at `ORDER` Gauss points, which is exact for the
polynomials most of them are.

A body's volume is the flux of a field through its faces (the divergence theorem), so all that is asked is integrals of
functions g(u, v) over each face's part of its parameter plane. That part is bounded by the edges' curves in the plane,
so by Green's theorem the integral is that of G(u, v), g integrated along u from a fixed line, times dv along them; or
the same with u and v changed over, whichever crosses fewer of the surface's pieces (a fillet has hundreds one way)."""
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.collections import Array1_double
from OCP.Geom2dAdaptor import Geom2dAdaptor_Curve
from OCP.GeomAbs import (
    GeomAbs_BSplineSurface, GeomAbs_Circle, GeomAbs_CN, GeomAbs_Cone, GeomAbs_Cylinder,
    GeomAbs_Ellipse, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_SurfaceOfExtrusion, GeomAbs_SurfaceOfRevolution,
    GeomAbs_Torus,
)
from OCP.gp import gp_Mat, gp_Pnt, gp_Pnt2d, gp_Vec, gp_Vec2d
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_FORWARD, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ORDER = 10  # Gauss points along each piece
TURN = np.pi / 4  # rad: the longest piece round an axis
AT_ONCE = 200_000  # surface points evaluated in one go
_X, _W = (a / 2 for a in np.polynomial.legendre.leggauss(ORDER))
_X = _X + 0.5  # on 0 to 1
_ROUND = {GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus}


@dataclass(frozen=True)
class Properties:
    """What `GProp_GProps` answers, of a body's volume or a face's area: its size, centre, and (a volume's) inertia
    about that centre per unit density."""

    size: float
    centre: np.ndarray
    second: np.ndarray | None = None  # the integral of x xT about the centre

    def Mass(self) -> float:
        return self.size

    def CentreOfMass(self) -> gp_Pnt:
        return gp_Pnt(*map(float, self.centre))

    def MatrixOfInertia(self) -> gp_Mat:
        return gp_Mat(*map(float, (np.trace(self.second) * np.eye(3) - self.second).ravel()))


def _xyz(v) -> np.ndarray:
    return np.array([v.X(), v.Y(), v.Z()])


def _basis(knots: np.ndarray, degree: int, at: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The `degree` + 1 B-splines that are not zero at each of `at`: the first one's number, their values and slopes."""
    last = len(knots) - degree - 2
    span = np.clip(np.searchsorted(knots, at, side="right") - 1, degree, last)
    values = np.ones((len(at), 1))
    slopes = np.zeros((len(at), 1))
    for d in range(1, degree + 1):
        nth = span[:, None] + np.arange(1 - d, 1)  # the first knot of each B-spline of degree d - 1
        low, high = knots[nth], knots[nth + d]
        share = values / (high - low)
        values = np.zeros((len(at), d + 1))
        values[:, :-1] += (high - at[:, None]) * share
        values[:, 1:] += (at[:, None] - low) * share
        if d == degree:
            slopes = np.zeros((len(at), d + 1))
            slopes[:, :-1] -= d * share
            slopes[:, 1:] += d * share
    return span - degree, values, slopes


def _spline(adaptor):
    """A B-spline surface's points and slopes, at arrays of u and v."""
    s = adaptor.BSpline().Copy()  # a copy, as its period is taken off and it may be the model's own
    periods = [(s.IsUPeriodic(), s.Bounds()[0], s.Bounds()[1]), (s.IsVPeriodic(), s.Bounds()[2], s.Bounds()[3])]
    s.SetUNotPeriodic()
    s.SetVNotPeriodic()
    nu, nv = s.NbUPoles(), s.NbVPoles()
    poles = np.empty((nu, nv, 4))
    for i in range(nu):
        for j in range(nv):
            w = s.Weight(i + 1, j + 1)
            poles[i, j] = (*(w * _xyz(s.Pole(i + 1, j + 1))), w)
    knots = [np.array(list(k)) for k in (s.UKnotSequence(), s.VKnotSequence())]
    degrees = s.UDegree(), s.VDegree()

    def at(u, v):
        (iu, bu, du), (iv, bv, dv) = (
            _basis(k, d, lo + np.mod(x - lo, hi - lo) if periodic else x)
            for k, d, x, (periodic, lo, hi) in zip(knots, degrees, (u, v), periods))
        near = poles[iu[:, None, None] + np.arange(degrees[0] + 1)[:, None], iv[:, None, None] + np.arange(degrees[1] + 1)]
        along = np.einsum("nijk,nj->nik", near, bv)
        p = np.einsum("nik,ni->nk", along, bu)
        pu = np.einsum("nik,ni->nk", along, du)
        pv = np.einsum("nijk,nj,ni->nk", near, dv, bu)
        w = p[:, 3:]
        x = p[:, :3] / w
        return x, (pu[:, :3] - x * pu[:, 3:]) / w, (pv[:, :3] - x * pv[:, 3:]) / w
    return at


def _round(adaptor):
    """The same of a cylinder, cone, sphere or torus."""
    kind = adaptor.GetType()
    shape = {GeomAbs_Cylinder: "Cylinder", GeomAbs_Cone: "Cone", GeomAbs_Sphere: "Sphere",
             GeomAbs_Torus: "Torus"}[kind]
    s = getattr(adaptor, shape)()
    axes = s.Position()
    o, x, y, z = (_xyz(a) for a in (axes.Location(), axes.XDirection(), axes.YDirection(), axes.Direction()))

    def profile(v):
        """How far from the axis and along it, and their slopes."""
        one = np.ones_like(v)
        if kind == GeomAbs_Cylinder:
            return s.Radius() * one, v, 0 * v, one
        if kind == GeomAbs_Cone:
            a = s.SemiAngle()
            return s.RefRadius() + v * np.sin(a), v * np.cos(a), np.sin(a) * one, np.cos(a) * one
        big, r = (0.0, s.Radius()) if kind == GeomAbs_Sphere else (s.MajorRadius(), s.MinorRadius())
        return big + r * np.cos(v), r * np.sin(v), -r * np.sin(v), r * np.cos(v)

    def at(u, v):
        out = np.cos(u)[:, None] * x + np.sin(u)[:, None] * y
        round_ = np.cos(u)[:, None] * y - np.sin(u)[:, None] * x
        r, h, dr, dh = (a[:, None] for a in profile(v))
        return o + r * out + h * z, r * round_, dr * out + dh * z
    return at


def _flat(adaptor):
    axes = adaptor.Plane().Position()
    o, x, y = (_xyz(a) for a in (axes.Location(), axes.XDirection(), axes.YDirection()))
    return lambda u, v: (o + u[:, None] * x + v[:, None] * y, np.broadcast_to(x, (len(u), 3)),
                         np.broadcast_to(y, (len(u), 3)))


def _any(adaptor):
    """The same of any other surface, asked of OCCT a point at a time."""
    def at(u, v):
        p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
        rows = np.empty((len(u), 9))
        for i, (a, b) in enumerate(zip(u.tolist(), v.tolist())):
            adaptor.D1(a, b, p, du, dv)
            rows[i] = p.X(), p.Y(), p.Z(), du.X(), du.Y(), du.Z(), dv.X(), dv.Y(), dv.Z()
        return rows[:, :3], rows[:, 3:6], rows[:, 6:]
    return at


def _breaks(count, fill, longest: float | None = None) -> np.ndarray:
    """Where the smooth pieces of an adaptor's curve or surface meet, its ends too, from its `NbIntervals` and
    `Intervals`; none longer than `longest`."""
    found = Array1_double(1, count(GeomAbs_CN) + 1)
    fill(found, GeomAbs_CN)
    at = np.array(list(found))
    if longest is None:
        return at
    return np.unique(np.concatenate([np.linspace(a, b, int(np.ceil((b - a) / longest - 1e-9)) + 1)
                                     for a, b in zip(at, at[1:])]))


def _surface(face):
    """The surface of `face`: its points and slopes at arrays of u and v, and where its pieces meet in each."""
    adaptor = BRepAdaptor_Surface(face)
    kind = adaptor.GetType()
    at, bends = _any, (False, False)  # `bends`: whether it goes round an axis or a circle along u, and along v
    if kind == GeomAbs_BSplineSurface:
        at = _spline
    elif kind == GeomAbs_Plane:
        at = _flat
    elif kind in _ROUND:
        at, bends = _round, (True, kind in (GeomAbs_Sphere, GeomAbs_Torus))
    elif kind in (GeomAbs_SurfaceOfExtrusion, GeomAbs_SurfaceOfRevolution):
        circle = adaptor.BasisCurve().GetType() in (GeomAbs_Circle, GeomAbs_Ellipse)
        bends = (circle, False) if kind == GeomAbs_SurfaceOfExtrusion else (True, circle)
    return (at(adaptor), _breaks(adaptor.NbUIntervals, adaptor.UIntervals, TURN if bends[0] else None),
            _breaks(adaptor.NbVIntervals, adaptor.VIntervals, TURN if bends[1] else None))


def _outline(face, across: np.ndarray, turned: bool):
    """Gauss points along the outline of `face` (taken forward) in its parameter plane: u, v and the weight times
    dv, each edge cut where its curve's pieces meet and where it crosses one of `across`, values of v. `turned`: v, u
    and the weight times -du, `across` values of u."""
    points = []
    face = TopoDS.Face(face.Oriented(TopAbs_FORWARD))
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    p, d = gp_Pnt2d(), gp_Vec2d()
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        if edge.Orientation() not in (TopAbs_FORWARD, TopAbs_REVERSED):
            continue  # an edge inside the face bounds nothing
        first, last = BRep_Tool.Range_s(edge, face)
        curve = Geom2dAdaptor_Curve(BRep_Tool.CurveOnSurface_s(edge, face, first, last), first, last)
        sign = 1 if (edge.Orientation() == TopAbs_FORWARD) != turned else -1

        def height(t):
            return curve.Value(t).X() if turned else curve.Value(t).Y()
        bends = curve.GetType() in (GeomAbs_Circle, GeomAbs_Ellipse)
        cuts = list(_breaks(curve.NbIntervals, curve.Intervals, TURN if bends else None))
        for a, b in list(zip(cuts, cuts[1:])):
            seen = np.linspace(a, b, ORDER + 1)
            at = [height(t) for t in seen]
            for (s, e), (low, high) in zip(zip(seen, seen[1:]), zip(at, at[1:])):
                for level in across[(across > min(low, high)) & (across < max(low, high))]:
                    x, y = s, e
                    for _ in range(40):
                        m = (x + y) / 2
                        x, y = (m, y) if (height(m) < level) == (low < high) else (x, m)
                    cuts.append((x + y) / 2)
        cuts = sorted(cuts)
        for a, b in zip(cuts, cuts[1:]):
            for x, w in zip(_X, _W):
                curve.D1(a + (b - a) * x, p, d)
                (u, v), rise = ((p.Y(), p.X()), d.X()) if turned else ((p.X(), p.Y()), d.Y())
                if rise:
                    points.append((u, v, sign * w * (b - a) * rise))
    return np.array(points).reshape(-1, 3).T


def _of_face(face, origin: np.ndarray, volume: bool) -> np.ndarray:
    """What `face` adds to its body's volume, first moments and second ones (10 numbers), or its own area and first
    moments (4), about `origin`."""
    at, us, vs = _surface(face)
    turned = len(us) > len(vs)
    if turned:
        us, vs = vs, us
    u, v, w = _outline(face, vs, turned)
    # each point's line from the first u to its own, cut where the surface's pieces meet
    low = np.broadcast_to(us[:-1], (len(u), len(us) - 1)).copy()
    high = np.minimum(us[1:], u[:, None])
    high[:, 0] = np.minimum(high[:, 0], u)
    high[:, -1] = np.where(u > us[-1], u, high[:, -1])
    which, piece = np.nonzero((high > low) | (np.arange(len(us) - 1) == 0))
    start, long = low[which, piece], (high - low)[which, piece]
    total = np.zeros(10 if volume else 4)
    size = max(AT_ONCE // ORDER, 1)
    for k in range(0, len(which), size):
        n, a, b = which[k:k + size], start[k:k + size], long[k:k + size]
        along, fixed = (a[:, None] + b[:, None] * _X).ravel(), np.repeat(v[n], ORDER)
        x, xu, xv = at(fixed, along) if turned else at(along, fixed)
        weight = ((w[n] * b)[:, None] * _W).ravel()
        x = x - origin
        normal = np.cross(xu, xv) * weight[:, None]
        if volume:
            half = x * normal / 2
            total[0] += np.einsum("ij,ij->", x, normal) / 3
            total[1:4] += np.einsum("ij,ij->j", x, half)
            total[4:7] += np.einsum("ij,ij,ij->j", x * x, x, normal) / 3
            total[7:] += [np.einsum("i,i,i->", x[:, i], half[:, i], x[:, j]) for i, j in ((0, 1), (1, 2), (2, 0))]
        else:
            area = np.linalg.norm(np.cross(xu, xv), axis=1) * weight
            total += [area.sum(), *(area @ x)]
    return total if not volume or face.Orientation() == TopAbs_FORWARD else -total


def _sum(shape, volume: bool) -> tuple[np.ndarray, np.ndarray]:
    faces, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        faces.append(TopoDS.Face(explorer.Current()))
        explorer.Next()
    if not faces:
        return np.zeros(10 if volume else 4), np.zeros(3)
    first = BRepAdaptor_Surface(faces[0])
    a, b, c, d = BRepTools.UVBounds_s(faces[0])
    origin = _xyz(first.Value((a + b) / 2, (c + d) / 2))  # near the body: figures the size of it, not of where it is
    return sum(_of_face(f, origin, volume) for f in faces), origin


def of_volume(shape) -> Properties:
    """The volume the faces of `shape` enclose, a solid's or several's."""
    total, origin = _sum(shape, True)
    size = float(total[0])
    if not size:
        return Properties(0.0, origin, np.zeros((3, 3)))
    centre = total[1:4] / size
    xx, yy, zz, xy, yz, zx = total[4:]
    second = np.array([[xx, xy, zx], [xy, yy, yz], [zx, yz, zz]]) - size * np.outer(centre, centre)
    return Properties(size, origin + centre, second)


def of_area(shape) -> Properties:
    """The area of the faces of `shape`."""
    total, origin = _sum(shape, False)
    size = float(total[0])
    return Properties(size, origin + (total[1:] / size if size else 0.0))
