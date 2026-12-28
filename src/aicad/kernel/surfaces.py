"""Surface readings for freeform work (the mouse, 2026-10-26): a face's outward normal and principal curvatures at a
point, its least convex and concave radii over its samples, and how two faces meet along the edges they share (G0 the
gap, G1 the angle between their normals, G2 the jump in normal curvature across the edge).

Signs: a curvature is positive where the face bulges out (convex, away from the material: a ball's skin, a boss's
side) and negative where it dishes in (concave: a bore's wall, an inside fillet), whatever way OCCT parametrised it.
The normal curvature across an edge is read in each face along the direction square to the edge in that face,
pointing away from the edge into the face, so a tangent (G1) blend of a 5mm fillet into a plane reads 0.2/mm on the
fillet's side, 0 on the plane's: a 0.2/mm jump (G1, not G2).

What `aicad measure`'s `curvature()` and `continuity()` and the `smooth()` check read, and what `ops.shell`'s smooth
fallback asks of the edges it keeps."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepTools import BRepTools
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.GeomAbs import GeomAbs_CN
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
from OCP.gp import gp_Dir, gp_Pnt, gp_Pnt2d, gp_Vec
from OCP.IntTools import IntTools_FClass2d
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS

from aicad.core.vec import Vec, add, cross, dot, norm, scale
from aicad.kernel.faces import InSolid, edges_of
from aicad.kernel.history import shapes_of
from aicad.kernel.common import xyz_array as _v

GRID = 9  # samples a side over a face's parameters (`curvature`)
TURN, FINEST = 10.0, 288  # deg a face turns between two samples, and the most samples a side (`turning_samples`)
EDGE_SAMPLES = 21  # samples along an edge (`continuity`), its ends included
GAP, ANGLE, JUMP = 0.01, 1.0, 0.01  # mm, deg, 1/mm: a seam within these is G0; G0 and G1; G0, G1 and G2
FLAT = 1e-9  # 1/mm: a curvature this small is none (a radius past 1000km)


def normal(face, u: float, v: float) -> tuple[np.ndarray, np.ndarray | None]:
    """The point of `face` at (u, v) and its outward unit normal there (None where it has none: a pole)."""
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(u, v, p, n)
    m = n.Magnitude()
    return _v(p), (_v(n) / m if m > 1e-12 else None)


@dataclass(frozen=True)
class Principal:
    """A face's principal curvatures at a point (1/mm, signed: > 0 convex), with their unit directions and the
    outward normal."""

    point: np.ndarray
    normal: np.ndarray
    k1: float
    k2: float
    d1: np.ndarray
    d2: np.ndarray

    def along(self, d) -> float:
        """The normal curvature along the unit tangent direction `d` (Euler's formula)."""
        c = float(np.dot(d, self.d1))
        s = float(np.dot(d, self.d2))
        return self.k1 * c * c + self.k2 * s * s


def principal(face, u: float, v: float, surface=None) -> Principal | None:
    """`face`'s principal curvatures at (u, v); None where OCCT cannot read them (a pole, a degenerate point). On a
    plane, or where the face is flat, both are 0 (`d1`, `d2` then any two directions square to the normal)."""
    surface = surface if surface is not None else BRepAdaptor_Surface(face)
    props = BRepLProp_SLProps(surface, u, v, 2, 1e-9)
    if not props.IsNormalDefined():
        return None
    n = _v(props.Normal())
    point = _v(props.Value())
    # OCCT's curvature is the second derivative along its own normal (D1U x D1V): negative where the face bends away
    # from that normal. Outward is that normal on a forward face, its opposite on a reversed one.
    flip = face.Orientation() == TopAbs_REVERSED
    outward = -n if flip else n
    sign = 1.0 if flip else -1.0
    if not props.IsCurvatureDefined():
        return None
    if props.IsUmbilic():
        k = sign * props.MaxCurvature()
        a = np.cross(outward, (1.0, 0.0, 0.0))
        if np.linalg.norm(a) < 1e-6:
            a = np.cross(outward, (0.0, 1.0, 0.0))
        a = a / np.linalg.norm(a)
        return Principal(point, outward, k, k, a, np.cross(outward, a))
    a, b = gp_Dir(), gp_Dir()
    props.CurvatureDirections(a, b)
    return Principal(point, outward, sign * props.MaxCurvature(), sign * props.MinCurvature(), _v(a), _v(b))


def samples_uv(face, n: int = GRID) -> list[tuple[float, float]]:
    """Up to n x n (u, v) inside `face` (a grid over its parameters, classified against its boundary), a finer grid
    when none lands on it."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    cls = IntTools_FClass2d(face, 1e-7)
    for m in (n, 2 * n + 1):
        out = []
        for i in range(m):
            for j in range(m):
                u, v = u0 + (u1 - u0) * (i + 0.5) / m, v0 + (v1 - v0) * (j + 0.5) / m
                if cls.Perform(gp_Pnt2d(u, v)) == TopAbs_IN:
                    out.append((u, v))
        if out:
            return out
    return []


def turning_samples(face) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`(points, normals, inside)` of a grid over `face`'s parameters as fine as the face turns: at least three a smooth
    span of its surface (between a spline's knots), and its normal under `TURN` from one to the next (up to `FINEST` a
    side). `points` and `normals` are (nu, nv, 3), `inside` which of them lie on the face, with a normal there."""
    surface = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    nu, nv = (min(max(GRID, 3 * spans), FINEST) for spans in (surface.NbUIntervals(GeomAbs_CN),
                                                              surface.NbVIntervals(GeomAbs_CN)))
    while True:
        points, normals = np.zeros((nu, nv, 3)), np.zeros((nu, nv, 3))
        for i in range(nu):
            for j in range(nv):
                points[i, j], n = normal(face, u0 + (u1 - u0) * (i + 0.5) / nu, v0 + (v1 - v0) * (j + 0.5) / nv)
                normals[i, j] = 0.0 if n is None else n
        some = np.einsum("ijk,ijk->ij", normals, normals) > 0.5

        def turns(a, b) -> bool:  # `a`, `b`: each sample and the next, along one side
            both = some[a] & some[b]
            return bool((np.einsum("ijk,ijk->ij", normals[a], normals[b])[both] < math.cos(math.radians(TURN))).any())

        along = np.s_[:-1, :], np.s_[1:, :]
        across = np.s_[:, :-1], np.s_[:, 1:]
        finer = (min(2 * nu, FINEST) if turns(*along) else nu, min(2 * nv, FINEST) if turns(*across) else nv)
        if finer == (nu, nv):
            break
        nu, nv = finer
    cls = IntTools_FClass2d(face, 1e-7)
    inside = np.array([[some[i, j] and cls.Perform(gp_Pnt2d(u0 + (u1 - u0) * (i + 0.5) / nu,
                                                            v0 + (v1 - v0) * (j + 0.5) / nv)) == TopAbs_IN
                        for j in range(nv)] for i in range(nu)], dtype=bool)
    return points, normals, inside


@dataclass(frozen=True)
class Curvature:
    """`curvature(face)`: the least convex radius and the least concave radius over the face's samples (mm, each
    with its point), None for a side it never bends to (a plane has neither)."""

    convex: tuple[float, tuple] | None
    concave: tuple[float, tuple] | None
    samples: int


def curvature(face, n: int = GRID) -> Curvature:
    """The face's least convex and least concave radius over n x n samples inside it."""
    surface = BRepAdaptor_Surface(face)
    convex = concave = None
    count = 0
    for u, v in samples_uv(face, n):
        pr = principal(face, u, v, surface)
        if pr is None:
            continue
        count += 1
        p = tuple(float(c) for c in pr.point)
        for k in (pr.k1, pr.k2):
            if k > FLAT and (convex is None or 1 / k < convex[0]):
                convex = (1 / k, p)
            elif k < -FLAT and (concave is None or -1 / k < concave[0]):
                concave = (-1 / k, p)
    return Curvature(convex, concave, count)


def shared_edges(fa, fb) -> list:
    """The edges `fa` and `fb` share (as topological edges)."""
    eb = edges_of(fb)
    return [e for e in edges_of(fa) if any(e.IsSame(x) for x in eb)]


@dataclass(frozen=True)
class Continuity:
    """`continuity(a, b)` over their shared edges: the largest gap (mm), the largest angle between their outward
    normals (deg), the largest jump in normal curvature across the edge (1/mm), each with its point; `edges` how many
    edges were read and `samples` how many points."""

    gap: tuple[float, tuple]
    angle: tuple[float, tuple]
    jump: tuple[float, tuple] | None
    edges: int
    samples: int

    def unread(self) -> str | None:
        """What of it is no number (a NaN is under no bound and over none): "its gap", "its normals", "its curvature";
        None when every reading is one. An absent `jump` is no curvature read, which only G2 asks."""
        read = (("its gap", self.gap), ("its normals", self.angle), ("its curvature", self.jump))
        return next((what for what, r in read if r is not None and not math.isfinite(r[0])), None)

    def level(self) -> str:
        """"G2", "G1", "G0" or "apart": each asks the one before it (faces that stand apart meet in no way, however
        alike their normals)."""
        if not self.gap[0] <= GAP:
            return "apart"
        if not self.angle[0] <= ANGLE:
            return "G0"
        return "G2" if self.jump is not None and self.jump[0] <= JUMP else "G1"


def _worse(worst: tuple | None, value: float, here) -> tuple:
    """The worse of two readings, each `(value, point)`: the larger, and a NaN over any number."""
    return (value, here) if worst is None or not (value <= worst[0] or math.isnan(worst[0])) else worst


def joined(found: list) -> Continuity:
    """Several face pairs' readings as one seam's: the worst of each, `jump` None when any pair's was not read."""
    worst: dict = {}
    for c in found:
        for what in ("gap", "angle", "jump"):
            if getattr(c, what) is not None:
                worst[what] = _worse(worst.get(what), *getattr(c, what))
    if any(c.jump is None for c in found):
        worst["jump"] = None
    return Continuity(**worst, edges=sum(c.edges for c in found), samples=sum(c.samples for c in found))


def _across(face, edge, t: float, surface, curve2d, tangent) -> tuple[np.ndarray, np.ndarray | None, float | None]:
    """At the edge's parameter `t` in `face`: the point, the outward normal, and the normal curvature along the
    direction square to the edge, into the face (None where unread)."""
    uv = curve2d.Value(t)
    point, n = normal(face, uv.X(), uv.Y())
    if n is None:
        return point, None, None
    pr = principal(face, uv.X(), uv.Y(), surface)
    if pr is None:
        return point, n, None
    d = np.cross(n, tangent)
    m = float(np.linalg.norm(d))
    if m < 1e-9:
        return point, n, None
    return point, n, pr.along(d / m)


def continuity(fa, fb, edges=None, samples: int = EDGE_SAMPLES) -> Continuity | None:
    """How `fa` and `fb` meet along `edges` (default: every edge they share); None when they share none."""
    edges = shared_edges(fa, fb) if edges is None else edges
    if not edges:
        return None
    sa, sb = BRepAdaptor_Surface(fa), BRepAdaptor_Surface(fb)
    gap = angle = None
    jump = None
    count = 0
    for edge in edges:
        if BRep_Tool.Degenerated_s(edge):
            continue
        curve = BRepAdaptor_Curve(edge)
        ca, cb = BRepAdaptor_Curve2d(edge, fa), BRepAdaptor_Curve2d(edge, fb)
        t0, t1 = curve.FirstParameter(), curve.LastParameter()
        for i in range(samples):
            # the ends nudged in: at a vertex a third face may take over
            t = t0 + (t1 - t0) * (0.002 + 0.996 * i / (samples - 1))
            p, d1 = gp_Pnt(), gp_Vec()
            curve.D1(t, p, d1)
            if d1.Magnitude() < 1e-12:
                continue
            tangent = _v(d1) / d1.Magnitude()
            pa, na, ka = _across(fa, edge, t, sa, ca, tangent)
            pb, nb, kb = _across(fb, edge, t, sb, cb, tangent)
            count += 1
            here = tuple(float(c) for c in (pa + pb) / 2)
            gap = _worse(gap, float(np.linalg.norm(pa - pb)), here)
            if na is not None and nb is not None:
                a = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(na, nb))))))
                angle = _worse(angle, a, here)
            if ka is not None and kb is not None:
                jump = _worse(jump, abs(ka - kb), here)
    if gap is None:
        return None
    return Continuity(gap, angle if angle is not None else (float("nan"), gap[1]), jump, len(edges), count)


def edge_faces(shape) -> list[tuple]:
    """`[(edge, face_a, face_b)]`: every edge of `shape` two faces share, with them."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    out = []
    for i in range(1, ancestors.Extent() + 1):
        faces = [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromIndex(i))]
        unique = []
        for f in faces:
            if not any(f.IsSame(g) for g in unique):
                unique.append(f)
        if len(unique) == 2:
            out.append((TopoDS.Edge(ancestors.FindKey(i)), unique[0], unique[1]))
    return out


def _xyz(p) -> Vec:
    return (p.X(), p.Y(), p.Z())


def unit_or_none(a: Vec) -> Vec | None:
    """`a` one long; None where it has no length."""
    n = norm(a)
    return None if n < 1e-12 else scale(a, 1 / n)


def normal_near(face, point: Vec) -> tuple[Vec, Vec] | None:
    """`face`'s outward normal at the point of its surface nearest `point`, and that point."""
    proj = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face))
    if proj.NbPoints() == 0:
        return None
    u, v = proj.LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face, False), u, v, 1, 1e-6)
    if not props.IsNormalDefined():
        return None
    n = _xyz(props.Normal())
    return (scale(n, -1) if face.Orientation() == TopAbs_REVERSED else n), _xyz(proj.NearestPoint())


def edge_frame(edge, t: float = 0.5) -> tuple[Vec, Vec | None]:
    """The point at fraction `t` of `edge`'s parameter and its unit tangent there."""
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    p, d = gp_Pnt(), gp_Vec()
    curve.D1(a + (b - a) * t, p, d)
    return _xyz(p), unit_or_none(_xyz(d))


def into_face(face, p: Vec, t: Vec) -> Vec | None:
    """The unit direction in `face` at `p` (on one of its edges, tangent `t`), across the edge, into the face."""
    found = normal_near(face, p)
    if found is None:
        return None
    d = unit_or_none(cross(found[0], t))
    if d is None:
        return None
    surface = BRep_Tool.Surface_s(face)
    for step in (1e-3, 1e-2):
        for sign in (1, -1):
            proj = GeomAPI_ProjectPointOnSurf(gp_Pnt(*add(p, scale(d, sign * step))), surface)
            if proj.NbPoints() == 0:
                continue
            u, v = proj.LowerDistanceParameters()
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
                return scale(d, sign)
    return None


def concave(face_a, face_b, edge) -> bool | None:
    """Whether `edge` between `face_a` and `face_b` is an inside corner (the free space between the faces is less
    than a half space); None where it cannot be read (a tangent or degenerate edge)."""
    p, t = edge_frame(edge)
    if t is None:
        return None
    found, d_b = normal_near(face_a, p), into_face(face_b, p, t)
    if found is None or d_b is None:
        return None
    s = dot(found[0], d_b)
    return None if abs(s) < 1e-6 else s > 0


def sharpest_edge(shape, keep=lambda face: True, samples: int = 7) -> tuple[float, object, object, tuple] | None:
    """The edge of `shape` between two faces `keep` accepts whose faces' normals meet at the largest angle (deg), as
    `(angle, face_a, face_b, point)`; None when there is no such edge. A seam (one face on both sides) is skipped."""
    worst = None
    for edge, fa, fb in edge_faces(shape):
        if not (keep(fa) and keep(fb)) or BRep_Tool.Degenerated_s(edge):
            continue
        c = continuity(fa, fb, [edge], samples)
        if c is None or math.isnan(c.angle[0]):
            continue
        if worst is None or c.angle[0] > worst[0]:
            worst = (c.angle[0], fa, fb, c.angle[1])
    return worst


def acute_edges(shape, limit_deg: float, meeting=None) -> list[tuple]:
    """`[(angle_deg, face_a, face_b, mid)]`: each edge of the solid `shape` whose material angle at its middle is under
    `limit_deg` (a knife edge; a slot's round end running out tangent to a side, 0deg). `meeting`: its edges with
    their two faces, when read already (`edge_faces`)."""
    solid, out = None, []
    for edge, fa, fb in edge_faces(shape) if meeting is None else meeting:
        if BRep_Tool.Degenerated_s(edge):
            continue
        normals, points = [], []
        for face in (fa, fb):
            along = BRepAdaptor_Curve2d(edge, face)
            uv = along.Value((along.FirstParameter() + along.LastParameter()) / 2)
            point, n = normal(face, uv.X(), uv.Y())
            points.append(point)
            normals.append(n)
        if any(n is None for n in normals):
            continue
        a, b = normals
        angle = 180.0 - math.degrees(math.atan2(float(np.linalg.norm(np.cross(a, b))), float(a @ b)))
        if angle >= limit_deg - 1e-6:
            continue
        # material between the two faces, not air (a narrow groove's bottom): a step in between them is in the solid, and
        # one straight under a face at the edge is out past the other
        mid, into = (points[0] + points[1]) / 2, -(a + b)
        size = float(np.linalg.norm(into))
        solid = solid or InSolid(shape)
        if size > 1e-6 and solid.inside(mid + 0.01 * into / size) and not solid.inside(mid - 0.01 * a):
            out.append((angle, fa, fb, tuple(float(c) for c in mid)))
    return out
