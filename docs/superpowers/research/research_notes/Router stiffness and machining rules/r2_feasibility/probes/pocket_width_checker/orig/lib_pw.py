"""Shared helpers for the pocket-width probe: loading the dumped bodies, setup directions, pocket floors, the slice
of a body at a level (as OCCT faces and as shapely polygons, each boundary piece knowing the body face it came from),
and the 2D chord reader (the shortest double-normal chord) used by the slice methods.

Scratch code (R2 feasibility, not aicad's). Run anything here through `uv run --with shapely python ...` from the
worktree: shapely is not an aicad dependency (pyproject lists build123d, numpy, pillow).
"""
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Section
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp, BRepGProp_Face
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_OUT, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as TopTools_IndexedDataMapOfShapeListOfShape
from OCP.TopoDS import TopoDS, TopoDS_Shape
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Vec

HERE = Path(__file__).parent
DIRS = [(0.0, 0.0, 1.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)]
BIG = 1e4


# ---------------------------------------------------------------- loading


def read_brep(path) -> TopoDS_Shape:
    shape = TopoDS_Shape()
    BRepTools.Read_s(shape, str(path), BRep_Builder())
    return shape


def faces(shape) -> list:
    return [TopoDS.Face(f) for f in _explore(shape, TopAbs_FACE)]


def face_props(f):
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(f, g)
    c = g.CentreOfMass()
    return abs(g.Mass()), np.array((c.X(), c.Y(), c.Z()))


def tagged_faces(shape, index_faces):
    """Each face of `shape` with the feature tags its dump recorded (matched by centroid and area)."""
    out = []
    for f in faces(shape):
        a, c = face_props(f)
        best, err = None, 1e9
        for rec in index_faces:
            e = abs(rec["area"] - a) + float(np.linalg.norm(np.array(rec["centroid"]) - c))
            if e < err:
                best, err = rec, e
        out.append((f, tuple(best["features"]) if best is not None and err < 1e-2 else ()))
    return out


@dataclass
class Body:
    name: str
    shape: object
    tags: list  # [(face, features)]
    truth: dict | None = None
    kind: str = "fixture"

    def is_hole_face(self, f) -> bool:
        for g, feats in self.tags:
            if g.IsSame(f):
                return "Holes" in feats
        return False


def load_fixtures(names=None):
    from fixtures import FIXTURES
    idx = {r["name"]: r for r in json.loads((HERE / "fixtures_brep/index.json").read_text())}
    out = []
    for name, (_cls, truth) in FIXTURES.items():
        if names and name not in names:
            continue
        shape = read_brep(HERE / f"fixtures_brep/{name}.brep")
        out.append(Body(name, shape, tagged_faces(shape, idx[name]["faces"]), truth, "fixture"))
    return out


def load_router(names=None):
    idx = json.loads((HERE / "router_parts/index.json").read_text())
    out = []
    for rec in idx:
        if names and rec["name"] not in names:
            continue
        shape = read_brep(HERE / f"router_parts/{rec['name']}.brep")
        out.append(Body(rec["name"], shape, tagged_faces(shape, rec["faces"]), None, "router"))
    return out


# ---------------------------------------------------------------- geometry


def basis(d):
    d = np.asarray(d, float)
    a = np.array((1.0, 0, 0)) if abs(d[0]) < 0.9 else np.array((0, 1.0, 0))
    u = np.cross(d, a)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    return u, v


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return np.array((lo.X(), lo.Y(), lo.Z())), np.array((hi.X(), hi.Y(), hi.Z()))


def extent_along(shape, d):
    lo, hi = bounds(shape)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    h = corners @ np.asarray(d, float)
    return float(h.min()), float(h.max())


def tight_extent_along(shape, d):
    """min/max of the shape along d from its vertices and its edges' sampled points (tight, unlike the box)."""
    pts = []
    e = TopExp_Explorer(shape, TopAbs_EDGE)
    while e.More():
        c = BRepAdaptor_Curve(TopoDS.Edge(e.Current()))
        u0, u1 = c.FirstParameter(), c.LastParameter()
        for i in range(17):
            p = c.Value(u0 + (u1 - u0) * i / 16)
            pts.append((p.X(), p.Y(), p.Z()))
        e.Next()
    h = np.asarray(pts) @ np.asarray(d, float)
    return float(h.min()), float(h.max())


def plane_normal(f):
    s = BRepAdaptor_Surface(f)
    pl = s.Plane()
    ax = pl.Axis().Direction()
    sign = -1.0 if f.Orientation() == TopAbs_REVERSED else 1.0
    if not pl.Position().Direct():
        sign = -sign
    return np.array((ax.X(), ax.Y(), ax.Z())) * sign


def normal_at(f, u, v):
    """The outward unit normal of face f at (u, v), and the point (BRepGProp_Face orients it by the face)."""
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(f).Normal(u, v, p, n)
    m = n.Magnitude()
    return np.array((p.X(), p.Y(), p.Z())), (np.array((n.X(), n.Y(), n.Z())) / m if m > 0 else None)


def surface_type(f):
    return BRepAdaptor_Surface(f).GetType()


class Classifier:
    def __init__(self, shape):
        self.c = BRepClass3d_SolidClassifier(shape)

    def state(self, p, tol=1e-6):
        self.c.Perform(gp_Pnt(*map(float, p)), tol)
        return self.c.State()

    def inside(self, p):
        return self.state(p) == TopAbs_IN

    def outside(self, p):
        return self.state(p) == TopAbs_OUT


def edge_face_map(shape):
    m = TopTools_IndexedDataMapOfShapeListOfShape()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, m)
    return m


def faces_of_edge(m, edge):
    out = []
    try:
        lst = m.FindFromKey(edge)
    except Exception:
        return out
    for s in lst:
        out.append(TopoDS.Face(s))
    return out


# ---------------------------------------------------------------- floors and levels


def floor_faces(body: Body, d, skip_holes=True, tol=1e-6):
    """Planar faces whose outward normal is d and which lie below the part's top along d: `(face, h)`."""
    lo, hi = tight_extent_along(body.shape, d)
    out = []
    for f, feats in body.tags:
        if surface_type(f) != GeomAbs_Plane:
            continue
        n = plane_normal(f)
        if float(n @ np.asarray(d)) < 1 - 1e-9:
            continue
        a, c = face_props(f)
        if a < 1e-6:
            continue
        h = float(c @ np.asarray(d))
        if h >= hi - 1e-4:
            continue
        if skip_holes and "Holes" in feats:
            continue
        out.append((f, h))
    return out


def up_levels(body: Body, d):
    """Heights along d of every planar face facing d (floors and tops), sorted."""
    hs = set()
    for f, _ in body.tags:
        if surface_type(f) == GeomAbs_Plane and float(plane_normal(f) @ np.asarray(d)) > 1 - 1e-9:
            hs.add(round(float(face_props(f)[1] @ np.asarray(d)), 6))
    return sorted(hs)


def read_level(body: Body, d, h):
    """Where the slice methods read a pocket whose floor is at h: halfway to the next level facing d above it
    (the next floor or the top), so a floor's fillets and the step above do not narrow the reading."""
    lo, hi = tight_extent_along(body.shape, d)
    above = [x for x in up_levels(body, d) if x > h + 1e-4] + [hi]
    return (h + min(above)) / 2


# ---------------------------------------------------------------- slices


def section_faces(shape, d, h):
    """The body's section at h along d as OCCT faces (BRepAlgoAPI_Common with a big plane face, as
    aicad.kernel.sections.slice_regions does)."""
    dd = np.asarray(d, float)
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*(h * dd)), gp_Dir(*dd)), -BIG, BIG, -BIG, BIG).Face()
    common = BRepAlgoAPI_Common(shape, plane)
    return [TopoDS.Face(s) for s in _explore(common.Shape(), TopAbs_FACE)], common


def _explore(shape, kind):
    out = []
    e = TopExp_Explorer(shape, kind)
    while e.More():
        out.append(e.Current())
        e.Next()
    return out


def sample_edge(edge, step=0.2, ang=math.radians(2.0), reverse=False):
    c = BRepAdaptor_Curve(edge)
    u0, u1 = c.FirstParameter(), c.LastParameter()
    if reverse:
        u0, u1 = u1, u0
    t = c.GetType()
    p = GProp_GProps()
    BRepGProp.LinearProperties_s(edge, p)
    length = p.Mass()
    if t == GeomAbs_Line:
        k = max(1, math.ceil(length / step))
    elif t == GeomAbs_Circle:
        k = max(4, math.ceil(length / step), math.ceil(abs(u1 - u0) / ang))
    else:
        k = max(16, math.ceil(length / step))
    pts = []
    for i in range(k):
        q = c.Value(u0 + (u1 - u0) * i / k)
        pts.append((q.X(), q.Y(), q.Z()))
    return pts


def wire_points(wire, step=0.2, face=None):
    """Points round a wire in order (each edge from its start as the wire runs), and the edge each piece came from."""
    pts, src = [], []
    walk = BRepTools_WireExplorer(wire, face) if face is not None else BRepTools_WireExplorer(wire)
    while walk.More():
        e = walk.Current()
        ps = sample_edge(e, step, reverse=e.Orientation() == TopAbs_REVERSED)
        pts += ps
        src += [e] * len(ps)
        walk.Next()
    return pts, src


@dataclass
class Slice:
    """A body's section at a level as 2D (u, v) rings: material polygons (shapely) and, per ring point, the 3D
    section edge it came from."""
    d: np.ndarray
    h: float
    u: np.ndarray
    v: np.ndarray
    occ_faces: list
    material: object  # shapely (Multi)Polygon
    rings: list = field(default_factory=list)  # [(Nx2 points, [section edge]*N, [body face or None]*N)]


def make_slice(shape, d, h, step=0.2):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    d = np.asarray(d, float)
    u, v = basis(d)
    occ, common = section_faces(shape, d, h)
    edge_face = []  # (section edge, body face) from the Common's history: each body face generates its cut edges
    for f in faces(shape):
        for g in common.Generated(f):
            edge_face.append((g, f))
    polys = []
    rings = []
    for f in occ:
        outer = BRepTools.OuterWire_s(f)
        loops = []
        for w in _explore(f, TopAbs_WIRE):
            w = TopoDS.Wire(w)
            pts, src = wire_points(w, step, f)
            if len(pts) < 3:
                continue
            P = np.asarray(pts) @ np.c_[u, v]
            loops.append((w.IsSame(outer), P, src))
        ext = [P for is_o, P, _ in loops if is_o]
        holes = [P for is_o, P, _ in loops if not is_o]
        if not ext:
            continue
        poly = Polygon(ext[0], holes).buffer(0)
        polys.append(poly)
        for is_o, P, src in loops:
            body_faces = []
            for e in src:
                hit = None
                for g, f in edge_face:
                    if g.IsSame(e):
                        hit = f
                        break
                body_faces.append(hit)
            rings.append((P, src, body_faces))
    material = unary_union(polys) if polys else None
    return Slice(d, h, u, v, occ, material, rings)


def to2d(sl: Slice, p3):
    p = np.asarray(p3, float)
    return np.array((p @ sl.u, p @ sl.v))


# ---------------------------------------------------------------- 2D chords


def oriented_segments(poly, interior_left=True):
    """The boundary of a shapely Polygon as segments (a, b), oriented so the polygon's interior lies on the left."""
    from shapely.geometry.polygon import orient
    p = orient(poly, 1.0)  # exterior ccw, holes cw: interior on the left of every ring
    segs = []
    for ring in [p.exterior, *p.interiors]:
        c = np.asarray(ring.coords)[:, :2]
        segs.append(np.c_[c[:-1], c[1:]])
    S = np.vstack(segs)
    if not interior_left:
        S = S[:, [2, 3, 0, 1]]
    return S


def _ray_hits(origins, dirs, S, eps=1e-7):
    """For each ray (origin, unit dir), the nearest hit t > eps on segments S (Nx4), the segment index and its
    parameter u: (t, j, u), t = inf when none."""
    a, b = S[:, 0:2], S[:, 2:4]
    e = b - a
    T = np.full(len(origins), np.inf)
    J = np.full(len(origins), -1)
    U = np.zeros(len(origins))
    chunk = max(1, int(4e6 // max(1, len(S))))
    for i0 in range(0, len(origins), chunk):
        o = origins[i0:i0 + chunk, None, :]
        r = dirs[i0:i0 + chunk, None, :]
        denom = r[..., 0] * e[None, :, 1] - r[..., 1] * e[None, :, 0]
        w = a[None] - o
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (w[..., 0] * e[None, :, 1] - w[..., 1] * e[None, :, 0]) / denom
            uu = (w[..., 0] * r[..., 1] - w[..., 1] * r[..., 0]) / denom
        ok = (np.abs(denom) > 1e-12) & (t > eps) & (uu >= -1e-9) & (uu <= 1 + 1e-9)
        t = np.where(ok, t, np.inf)
        j = np.argmin(t, axis=1)
        T[i0:i0 + chunk] = t[np.arange(len(j)), j]
        J[i0:i0 + chunk] = j
        U[i0:i0 + chunk] = uu[np.arange(len(j)), j]
    return T, J, U


def ignored_mask(S, sl, body, frame=None):
    """For each segment of S (a cavity's boundary in the slice's (u, v)): whether it lies on the stock frame (an open
    cavity's outside) or on a face a Holes feature made (holes come from their specs, not the B-rep lints)."""
    mids = (S[:, 0:2] + S[:, 2:4]) / 2
    out = np.zeros(len(S), bool)
    if frame is not None:
        from shapely import points as _pts, distance as _dist
        out |= _dist(_pts(mids), frame) < 1e-6
    pts, hole = [], []
    for P, _src, bfaces in sl.rings:
        pts.append(P)
        hole.append(np.array([f is not None and body.is_hole_face(f) for f in bfaces]))
    if not pts:
        return out
    P = np.vstack(pts)
    H = np.concatenate(hole)
    if not H.any():
        return out
    for i0 in range(0, len(mids), 2000):
        m = mids[i0:i0 + 2000]
        dd = ((m[:, None, :] - P[None, :, :]) ** 2).sum(axis=2)
        out[i0:i0 + 2000] |= H[np.argmin(dd, axis=1)]
    return out


def narrowest_chord(poly, frame=None, step=0.2, ang_tol=math.radians(3.0), fan=math.radians(2.0), max_len=None,
                    sl=None, body=None):
    """The shortest double-normal chord across a shapely Polygon (its narrowest width): rays along the inward normal
    from points every `step` along each boundary piece, and fans of rays across the normal cone of every reflex
    vertex; a chord counts when it ends on a piece it meets head on (within `ang_tol` of antiparallel) or on a
    reflex vertex inside that vertex's cone. Pieces on `frame` (a shapely geometry: the stock frame of an open
    cavity) neither cast nor end chords. Returns (length, (p, q)) or (None, None)."""
    S = oriented_segments(poly)
    if sl is not None and body is not None:
        on_frame = ignored_mask(S, sl, body, frame)
    else:
        on_frame = np.zeros(len(S), bool)
        if frame is not None:
            from shapely import points as _pts, distance as _dist
            mids = (S[:, 0:2] + S[:, 2:4]) / 2
            on_frame = _dist(_pts(mids), frame) < 1e-6
    return narrowest_chord_segments(S, on_frame, step, ang_tol, fan, max_len)


def narrowest_chord_segments(S, on_frame, step=0.2, ang_tol=math.radians(3.0), fan=math.radians(2.0), max_len=None):
    """narrowest_chord on plain segments (Nx4, interior on the left of each) and a mask of frame pieces: numpy only."""
    a, b = S[:, 0:2], S[:, 2:4]
    e = b - a
    L = np.linalg.norm(e, axis=1)
    keep = L > 1e-9
    S, a, b, e, L, on_frame = S[keep], a[keep], b[keep], e[keep], L[keep], np.asarray(on_frame)[keep]
    t_hat = e / L[:, None]
    n_in = np.c_[-t_hat[:, 1], t_hat[:, 0]]  # interior on the left
    # samples along each piece
    origins, dirs, src = [], [], []
    for j in range(len(S)):
        if on_frame[j]:
            continue
        k = max(1, int(L[j] // step))
        for i in range(k):
            s = (i + 0.5) / k
            origins.append(a[j] + s * e[j])
            dirs.append(n_in[j])
            src.append(j)
    # reflex vertices: piece j ends where piece j+1 starts (same ring); turning right (cw) with interior on the left
    nxt = np.full(len(S), -1)
    starts = {tuple(np.round(a[j], 9)): j for j in range(len(S))}
    for j in range(len(S)):
        nxt[j] = starts.get(tuple(np.round(b[j], 9)), -1)
    reflex = {}
    for j in range(len(S)):
        k = nxt[j]
        if k < 0 or on_frame[j] or on_frame[k]:
            continue
        cross = t_hat[j, 0] * t_hat[k, 1] - t_hat[j, 1] * t_hat[k, 0]
        turn = math.atan2(cross, float(t_hat[j] @ t_hat[k]))
        if turn < -math.radians(5):  # a right turn: the interior angle is over 180: reflex
            reflex[k] = (n_in[j], n_in[k])
            a0 = math.atan2(n_in[j][1], n_in[j][0])
            sweep = -turn
            m = max(2, int(sweep / fan) + 1)
            for i in range(m + 1):
                ang = a0 - sweep * i / m  # from piece j's normal round to piece k's (clockwise)
                origins.append(a[k].copy())
                dirs.append(np.array((math.cos(ang), math.sin(ang))))
                src.append(-1)
    if not origins:
        return None, None
    O, D = np.asarray(origins), np.asarray(dirs)
    T, J, U = _ray_hits(O + 1e-7 * D, D, S)
    best, chord = None, None
    cos_tol = math.cos(ang_tol)
    for i in range(len(O)):
        if not np.isfinite(T[i]):
            continue
        j = J[i]
        if on_frame[j]:
            continue
        ok = float(-D[i] @ n_in[j]) >= cos_tol
        if not ok:
            # ended at a reflex vertex: the start or end of piece j
            for vid, uu in ((j, U[i]), (nxt[j], U[i] - 1.0)):
                if vid in reflex and abs(uu) * L[j] < 1e-6 + 1e-3:
                    n1, n2 = reflex[vid]
                    if float(-D[i] @ n1) >= -1e-6 and float(-D[i] @ n2) >= -1e-6:
                        ok = True
        if ok and (best is None or T[i] < best):
            best, chord = float(T[i]), (O[i], O[i] + T[i] * D[i])
    if max_len is not None and best is not None and best > max_len:
        return None, None
    return best, chord


def timed(fn, *a, **k):
    t0 = time.perf_counter()
    r = fn(*a, **k)
    return r, time.perf_counter() - t0


def points_on_face(f, n=5):
    """Up to n x n points inside face f (a UV grid, classified against the face's own boundary), with the outward
    normal at each: [(p, normal)]."""
    from OCP.IntTools import IntTools_FClass2d
    from OCP.gp import gp_Pnt2d
    s = BRepAdaptor_Surface(f)
    u0, u1, v0, v1 = s.FirstUParameter(), s.LastUParameter(), s.FirstVParameter(), s.LastVParameter()
    from OCP.BRepTools import BRepTools as _BT
    u0, u1, v0, v1 = _BT.UVBounds_s(f)
    cls = IntTools_FClass2d(f, 1e-7)
    out = []
    for i in range(n):
        for j in range(n):
            uu = u0 + (u1 - u0) * (i + 0.5) / n
            vv = v0 + (v1 - v0) * (j + 0.5) / n
            if cls.Perform(gp_Pnt2d(uu, vv)) == TopAbs_IN:
                p, nn = normal_at(f, uu, vv)
                if nn is not None:
                    out.append((p, nn))
    return out


def point_on_face(f):
    for n in (3, 5, 9, 17):
        pts = points_on_face(f, n)
        if pts:
            return pts[len(pts) // 2][0]
    return face_props(f)[1]


def cavity_at(body: Body, d, h, probe3, step=0.2, margin=5.0):
    """The cavity component at level h along d holding the point probe3 (projected): (slice, polygon, frame, open)
    where frame is the stock's outline (the body's box in the slice plane, grown by margin) and open says the
    component reaches it."""
    from shapely.geometry import Point, box as sbox
    sl = make_slice(body.shape, d, h, step)
    lo, hi = bounds(body.shape)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    uv = corners @ np.c_[sl.u, sl.v]
    fr = sbox(uv[:, 0].min() - margin, uv[:, 1].min() - margin, uv[:, 0].max() + margin, uv[:, 1].max() + margin)
    space = fr.difference(sl.material) if sl.material is not None else fr
    p = Point(*to2d(sl, probe3))
    comps = list(space.geoms) if hasattr(space, "geoms") else [space]
    hit = None
    for c in comps:
        if c.buffer(1e-6).contains(p):
            hit = c
            break
    if hit is None:  # nearest component
        hit = min(comps, key=lambda c: c.distance(p)) if comps else None
    is_open = hit is not None and hit.exterior.distance(fr.exterior) < 1e-6
    return sl, hit, fr.exterior, is_open


class Rays:
    """Rays against one body (IntCurvesFace_ShapeIntersector, loaded once)."""

    def __init__(self, shape, tol=1e-6):
        from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
        self.x = IntCurvesFace_ShapeIntersector()
        self.x.Load(shape, tol)

    def first(self, p, d, t0=1e-6):
        """The first hit's distance along the unit ray from p (beyond t0), or None."""
        from OCP.gp import gp_Lin
        self.x.Perform(gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*map(float, d))), t0, 1e9)
        if not self.x.IsDone() or self.x.NbPnt() == 0:
            return None
        return min(self.x.WParameter(i) for i in range(1, self.x.NbPnt() + 1))

    def first_hit(self, p, d, t0=1e-6):
        """(distance, face) of the first hit, or (None, None)."""
        from OCP.gp import gp_Lin
        self.x.Perform(gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*map(float, d))), t0, 1e9)
        if not self.x.IsDone() or self.x.NbPnt() == 0:
            return None, None
        i = min(range(1, self.x.NbPnt() + 1), key=lambda k: self.x.WParameter(k))
        return self.x.WParameter(i), self.x.Face(i)

    def leaves(self, p, d, nudge=0.01, normal=None):
        """Whether a ray from p (nudged off its face along its normal and along d) leaves the part along d."""
        q = np.asarray(p, float) + nudge * np.asarray(d, float)
        if normal is not None:
            q = q + nudge * np.asarray(normal, float)
        return self.first(q, d) is None


def reachable_floor(body: Body, f, d, rays: "Rays") -> bool:
    """A floor counts when the cutter reaches some of it from d: a ray along d from one of its points leaves."""
    for p, n in points_on_face(f, 5):
        if rays.leaves(p, d, normal=n):
            return True
    return False


def occ_face_segments(face, sl, step=0.2):
    """An OCCT planar face's wires as 2D segments in the slice's (u, v), interior on the left (numpy only)."""
    rings = []
    for w in _explore(face, TopAbs_WIRE):
        pts, _ = wire_points(TopoDS.Wire(w), step, face)
        P = np.asarray(pts) @ np.c_[sl.u, sl.v]
        rings.append(P)
    def area(P):
        x, y = P[:, 0], P[:, 1]
        return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
    outer = max(rings, key=lambda P: abs(area(P)))
    flip = area(outer) < 0
    segs = []
    for P in rings:
        S = np.c_[P, np.roll(P, -1, axis=0)]
        if flip:
            S = S[:, [2, 3, 0, 1]]
        segs.append(S)
    return np.vstack(segs)
