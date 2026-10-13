"""The methods compared by the pocket-width probe (scratch). Each returns a value (mm, or a bool for undercuts), a
status ("ok", "refused", "none") and notes; the runner times them.

Pocket width, narrowest (w):
  b  BRepExtrema_DistShapeShape between the pocket's wall faces, kept when the chord is a double normal (each end in
     a face whose normal runs along the chord, or on a sharp edge with the chord inside its normal cone) and its
     middle lies in the cavity; a concave cylinder of 180deg or more adds its diameter.
  c2 the slice at the read level (lib_pw.cavity_at) and the 2D shortest double-normal chord (lib_pw.narrowest_chord).
  d  analytic faces: opposite planar walls facing each other whose outlines overlap (aicad's thin_walls mirrored),
     concave cylinders' diameters, an island cylinder to a wall or a bore.
Pocket width, inscribed (w_ins, spec §6's "width the floor outline survives an inward offset of"):
  a1 BRepOffsetAPI_MakeOffset(floor face).Perform(-t), bisection on t (largest t still leaving a region), each floor
     face as it is in the body; a1u the same after ShapeUpgrade_UnifySameDomain merged coplanar floor pieces;
  a2 the floor's outer wire alone (unified); a3 the OCCT cavity region at the read level (a face with holes);
     each with GeomAbs_Arc and GeomAbs_Intersection joins;
  c1 shapely.maximum_inscribed_circle of the slice cavity.
Inside-corner radius (r):
  d1 the wall faces: concave cylinders with their axis along d (their radius) and concave line edges along d
     between two walls (sharp, 0);
  d2 the OCCT cavity region's edges at the read level: circles bounding it from outside (their radius) and corners
     where its interior angle is under 180deg (sharp);
  c  the shapely ring's turning: runs of turning toward the cavity, radius = run length / turn.
Wall thickness (whole body):
  i  aicad.kernel.lint.thin_walls(shape, inf) (opposite planar faces, the classifier's midpoint);
  b  BRepExtrema between every pair of faces (box-pruned), double normal facing away, middle in the material;
  c  slices at aicad's stations along x, y and z, the 2D shortest double-normal chord inside the material;
  r  3D rays from a 5 x 5 grid on every face along its inward normal, the first hit met head on (within 5deg)
     or at a sharp edge.
Undercut (whole body):
  r  rays: every face's 5 x 5 samples along each of the six directions it does not face away from; a face is
     reached when one direction's rays from all its samples leave the part (spec §6);
  p  prisms: each face moved 0.01mm off itself and swept along d past the part (BRepPrimAPI_MakePrism), common with
     the body (BRepAlgoAPI_Common): nothing in common (volume and area under 1e-6) means d reaches it.
"""
import math
import time

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_SupportType
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Intersection, GeomAbs_Line, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.ShapeAnalysis import ShapeAnalysis_Surface
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_OUT, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec

import lib_pw as L

COS3 = math.cos(math.radians(3.0))
COS5 = math.cos(math.radians(5.0))


# ---------------------------------------------------------------- the pocket's walls (from the slice)


def wall_faces(sl, cav, tol=1e-5, body=None):
    """The body faces whose cut edges bound the cavity component at the slice level (with `body`, less the faces
    Holes made: holes come from their specs)."""
    from shapely import points, distance
    bd = cav.boundary
    out = []
    for P, _src, bfaces in sl.rings:
        dist = distance(points(P), bd)
        for k in np.nonzero(dist < tol)[0]:
            f = bfaces[k]
            if f is not None and not any(f.IsSame(g) for g in out):
                if body is not None and body.is_hole_face(f):
                    continue
                out.append(f)
    return out


# ---------------------------------------------------------------- double normals (b)


def _uv_on(face, p):
    sas = ShapeAnalysis_Surface(BRepAdaptor_Surface(face).Surface().Surface())
    uv = sas.ValueOfUV(gp_Pnt(*map(float, p)), 1e-7)
    return uv.X(), uv.Y()


def _normal_on(face, p):
    u, v = _uv_on(face, p)
    return L.normal_at(face, u, v)[1]


def _vertical_edge_at(body_efm, vertex, d):
    """The one edge at `vertex` running along d, or None."""
    from OCP.TopExp import TopExp
    found = []
    for i in range(1, body_efm.Extent() + 1):
        e = TopoDS.Edge(body_efm.FindKey(i))
        v1, v2 = TopExp.FirstVertex_s(e), TopExp.LastVertex_s(e)
        if not (v1.IsSame(vertex) or v2.IsSame(vertex)):
            continue
        c = BRepAdaptor_Curve(e)
        if c.GetType() != GeomAbs_Line:
            continue
        dd = c.Line().Direction()
        if d is not None and abs(dd.X() * d[0] + dd.Y() * d[1] + dd.Z() * d[2]) > 0.999:
            found.append(e)
    return found[0] if len(found) == 1 else None


IGNORE = []  # faces a chord may not end against, even at an edge (the faces Holes made, when holes are skipped)


def _ignored(f):
    return any(f.IsSame(g) for g in IGNORE)


def _edge_cone_ok(body_efm, clf, edge, p, direction, cavity):
    adj = L.faces_of_edge(body_efm, edge)
    if len(adj) != 2:
        return False, "edge?"
    if any(_ignored(a) for a in adj):
        return False, "edge on an ignored face"
    n1, n2 = _normal_on(adj[0], p), _normal_on(adj[1], p)
    if n1 is None or n2 is None:
        return False, "edge?"
    sgn = 1.0 if cavity else -1.0
    if float(n1 @ n2) > math.cos(math.radians(1.0)):  # a smooth edge: the chord must be normal to it
        return sgn * float(n1 @ direction) > COS3, "smooth-edge"
    convex = clf.outside(p + 0.01 * n1 - 0.01 * n2) and clf.outside(p + 0.01 * n2 - 0.01 * n1)
    if cavity:
        return convex and float(n1 @ direction) >= -1e-6 and float(n2 @ direction) >= -1e-6, "edge"
    return (not convex) and float(n1 @ direction) <= 1e-6 and float(n2 @ direction) <= 1e-6, "edge"


def _end_ok(body_efm, clf, ext, k, which, face, direction, cavity: bool, d=None):
    """Whether a chord leaving the point (solution k, shape `which`) along `direction` is normal to the boundary
    there. First the face handed in: its outward normal at the point along the chord (a cavity chord) or against it
    (a wall chord); BRepExtrema reports two parallel faces' minimum at their vertices, so the support type alone
    would miss it. Else, on a sharp edge (or a vertex with one edge along d), the chord inside the edge's normal
    cone, the edge convex for the material (cavity) or concave (wall)."""
    st = ext.SupportTypeShape1(k) if which == 1 else ext.SupportTypeShape2(k)
    p = ext.PointOnShape1(k) if which == 1 else ext.PointOnShape2(k)
    p = np.array((p.X(), p.Y(), p.Z()))
    sgn = 1.0 if cavity else -1.0
    n = _normal_on(face, p)
    if n is not None and sgn * float(n @ direction) > COS3:
        return True, "face"
    if st == BRepExtrema_SupportType.BRepExtrema_IsOnEdge:
        edge = TopoDS.Edge(ext.SupportOnShape1(k) if which == 1 else ext.SupportOnShape2(k))
        return _edge_cone_ok(body_efm, clf, edge, p, direction, cavity)
    if st == BRepExtrema_SupportType.BRepExtrema_IsVertex and d is not None:
        vtx = TopoDS.Vertex(ext.SupportOnShape1(k) if which == 1 else ext.SupportOnShape2(k))
        edge = _vertical_edge_at(body_efm, vtx, d)
        if edge is not None:
            return _edge_cone_ok(body_efm, clf, edge, p, direction, cavity)
    return False, "no"


def chord_pair(body_efm, clf, fa, fb, cavity: bool, d=None, level_band=None):
    """The double-normal chords BRepExtrema finds between faces fa and fb: [(length, mid)], and a status."""
    ext = BRepExtrema_DistShapeShape(fa, fb)
    if not ext.IsDone():
        return [], "refused"
    out = []
    for k in range(1, ext.NbSolution() + 1):
        a, b = ext.PointOnShape1(k), ext.PointOnShape2(k)
        a, b = np.array((a.X(), a.Y(), a.Z())), np.array((b.X(), b.Y(), b.Z()))
        v = b - a
        Lv = float(np.linalg.norm(v))
        if Lv < 1e-6:
            continue
        v /= Lv
        if d is not None and abs(float(v @ d)) > 0.02:
            continue
        mid = (a + b) / 2
        if level_band is not None:
            h = float(mid @ d)
            if not (level_band[0] - 1e-6 <= h <= level_band[1] + 1e-6):
                continue
        ok1, _ = _end_ok(body_efm, clf, ext, k, 1, fa, v, cavity, d)
        ok2, _ = _end_ok(body_efm, clf, ext, k, 2, fb, -v, cavity, d)
        if not (ok1 and ok2):
            continue
        # the middle must not lie in the material (a cavity chord) or out of it (a wall chord); ON counts, since
        # BRepExtrema reports parallel faces' minimum at their vertices, so the chord can run along a third face
        st_mid = clf.state(mid)
        if cavity and st_mid == TopAbs_IN:
            continue
        if not cavity and st_mid == TopAbs_OUT:
            continue
        out.append((Lv, mid))
    return out, "ok"


def _cyl(face):
    s = BRepAdaptor_Surface(face)
    if s.GetType() != GeomAbs_Cylinder:
        return None
    c = s.Cylinder()
    ax = c.Axis()
    o, dd = ax.Location(), ax.Direction()
    o, dd = np.array((o.X(), o.Y(), o.Z())), np.array((dd.X(), dd.Y(), dd.Z()))
    span = abs(s.LastUParameter() - s.FirstUParameter())
    pts = L.points_on_face(face, 3)
    if not pts:
        return None
    p, n = pts[len(pts) // 2]
    radial = p - o - float((p - o) @ dd) * dd
    concave = float(n @ radial) < 0  # the outward normal points at the axis: the material is outside the cylinder
    return dict(R=c.Radius(), o=o, axis=dd, span=math.degrees(span), concave=concave)


def width_b(body, d, walls, band, clf, efm):
    d = np.asarray(d, float)
    best, refused, n_pairs = None, 0, 0
    for i, fa in enumerate(walls):
        cy = _cyl(fa)
        if cy and cy["concave"] and abs(float(cy["axis"] @ d)) > 0.999 and cy["span"] >= 179.0:
            mid = cy["o"] + (float((band[0] + band[1]) / 2) - float(cy["o"] @ d)) * d
            if clf.outside(mid):
                best = 2 * cy["R"] if best is None else min(best, 2 * cy["R"])
        for fb in walls[i + 1:]:
            n_pairs += 1
            chords, st = chord_pair(efm, clf, fa, fb, True, d, band)
            if st == "refused":
                refused += 1
            for Lv, _ in chords:
                best = Lv if best is None else min(best, Lv)
    return best, dict(pairs=n_pairs, refused=refused)


# ---------------------------------------------------------------- analytic (d)


def _plane_frame(n):
    return L.basis(n)


def _proj_box(face, u, v):
    pts = []
    for p, _ in L.points_on_face(face, 9):
        pts.append(p)
    from OCP.TopExp import TopExp_Explorer
    e = TopExp_Explorer(face, TopAbs_EDGE)
    while e.More():
        c = BRepAdaptor_Curve(TopoDS.Edge(e.Current()))
        for i in range(9):
            q = c.Value(c.FirstParameter() + (c.LastParameter() - c.FirstParameter()) * i / 8)
            pts.append(np.array((q.X(), q.Y(), q.Z())))
        e.Next()
    P = np.asarray(pts)
    return (P @ u).min(), (P @ v).min(), (P @ u).max(), (P @ v).max()


def width_d(body, d, walls, clf):
    d = np.asarray(d, float)
    planes, cyls = [], []
    for f in walls:
        t = L.surface_type(f)
        if t == GeomAbs_Plane:
            n = L.plane_normal(f)
            if abs(float(n @ d)) < 1e-6:
                planes.append((f, n, L.face_props(f)[1]))
        elif t == GeomAbs_Cylinder:
            cy = _cyl(f)
            if cy and abs(float(cy["axis"] @ d)) > 0.999:
                cyls.append((f, cy))
    best = None

    def take(x):
        nonlocal best
        best = x if best is None else min(best, x)

    for i, (fa, na, ca) in enumerate(planes):
        u, v = _plane_frame(na)
        ba = _proj_box(fa, u, v)
        for fb, nb, cb in planes[i + 1:]:
            if float(na @ nb) > -0.9999:
                continue
            s = float((cb - ca) @ na)
            if s <= 1e-6:
                continue  # facing away: a wall, not a slot
            bb = _proj_box(fb, u, v)
            ox0, oy0, ox1, oy1 = max(ba[0], bb[0]), max(ba[1], bb[1]), min(ba[2], bb[2]), min(ba[3], bb[3])
            if ox1 - ox0 <= 1e-6 or oy1 - oy0 <= 1e-6:
                continue
            mid = (ox0 + ox1) / 2 * u + (oy0 + oy1) / 2 * v + (float(ca @ na) + s / 2) * na
            if clf.outside(mid):
                take(s)
    for f, cy in cyls:
        if cy["concave"] and cy["span"] >= 179.0:
            take(2 * cy["R"])
    for f, cy in cyls:
        if cy["concave"]:
            continue
        for fp, n, c in planes:  # an island to a wall facing it
            dist = float((cy["o"] - c) @ n)
            if dist - cy["R"] <= 1e-6:
                continue
            u, v = _plane_frame(n)
            box = _proj_box(fp, u, v)
            foot = cy["o"] - dist * n
            if box[0] - 1e-6 <= foot @ u <= box[2] + 1e-6 and box[1] - 1e-6 <= foot @ v <= box[3] + 1e-6:
                take(dist - cy["R"])
        for g, cz in cyls:  # an island in a bore
            if cz["concave"]:
                off = np.linalg.norm((cz["o"] - cy["o"]) - float((cz["o"] - cy["o"]) @ d) * d)
                gap = cz["R"] - cy["R"] - off
                if gap > 1e-6:
                    take(gap)
    return best


# ---------------------------------------------------------------- MakeOffset (a)


def _area_of_wires(shape):
    """Total area of the faces built from the wires of a MakeOffset result (outer loops positive, loops inside
    another negative)."""
    loops = []
    for w in L._explore(shape, TopAbs_WIRE):
        f = BRepBuilderAPI_MakeFace(TopoDS.Wire(w), True)
        if f.IsDone():
            g = GProp_GProps()
            BRepGProp.SurfaceProperties_s(f.Face(), g)
            loops.append((abs(g.Mass()), f.Face(), TopoDS.Wire(w)))
    loops.sort(key=lambda x: -x[0])
    total, outs = 0.0, []
    from OCP.BRep import BRep_Tool
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_VERTEX
    for a, f, w in loops:
        e = TopExp_Explorer(w, TopAbs_VERTEX)
        p = BRep_Tool.Pnt_s(TopoDS.Vertex(e.Current()))
        inside = any(BRepClass_FaceClassifier(o, p, 1e-6).State() == TopAbs_IN for o in outs)
        if inside:
            total -= a
        else:
            outs.append(f)
            total += a
    return total


FLIPPED = []  # faces whose inward offset needed +t (a REVERSED face)
GARBAGE = []  # offsets whose loops left the face (read as collapsed under retry_reversed)


def offset_survival(face, join, t_hi, iters=30, lenient=False, retry_reversed=False):
    """The largest inward offset t of `face` that still leaves a region (bisection), and how OCCT behaved:
    ('ok', ~2t, refusals) or ('refused', ..., refusals) when IsDone() was False (or it raised) at a t tried.
    The sign that shrinks the face is found at a small t (a REVERSED face, as a Cut can hand back, grows under -t).
    lenient: not done after a done at a smaller t reads as collapsed (a single-edge disc past its radius).
    retry_reversed: where the face is not done, the same face Reversed() (its own shrinking sign) is tried."""
    refusals = []
    g0 = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, g0)
    area0 = abs(g0.Mass())

    flo, fhi = L.bounds(face)

    def one(f, sg, t):
        try:
            op = BRepOffsetAPI_MakeOffset(f, join)
            op.Perform(sg * t)
            if not op.IsDone():
                return None
            res = op.Shape()
            if retry_reversed:  # an inward offset lies inside the face: a loop outside it is OCCT's garbage
                for w in L._explore(res, TopAbs_WIRE):
                    wlo, whi = L.bounds(w)
                    if (wlo < flo - 1e-6).any() or (whi > fhi + 1e-6).any():
                        GARBAGE.append(t)
                        return 0.0
            return _area_of_wires(res)
        except Exception:
            return None

    def shrinking_sign(f):
        for sg in (-1.0, 1.0):
            a = one(f, sg, 1e-3)
            if a is not None and a < area0 - 1e-12:
                return sg
        return None

    candidates = [(face, shrinking_sign(face))]
    if retry_reversed:
        rev = TopoDS.Face(face.Reversed())
        candidates.append((rev, shrinking_sign(rev)))
    if candidates[0][1] == 1.0:
        FLIPPED.append(1)

    def offset_area(t):
        for f, sg in candidates:
            if sg is None:
                continue
            a = one(f, sg, t)
            if a is not None:
                return a
        return None

    def survives(t):
        a = offset_area(t)
        if a is None:
            refusals.append(t)
            return None
        return a > 1e-9

    first = survives(1e-3)
    if first is None:
        return "refused", None, refusals
    lo, hi = 1e-3, t_hi
    if survives(hi):
        return "ok", 2 * hi, refusals  # survives past half its extent: OCCT's result is not the face's offset
    for _ in range(iters):
        mid = (lo + hi) / 2
        s_ = survives(mid)
        if s_ is None:
            if lenient:  # not done after a done at a smaller t: read as collapsed (a disc past its radius)
                s_ = False
            else:
                return "refused", (lo + hi), refusals  # the bisection cannot go on: report the bracket's top
        if s_:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-4:
            break
    return "ok", lo + hi, refusals  # diameter = 2 * t ~ lo + hi


def unified(shape):
    u = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    u.Build()
    return u.Shape()


def outer_face(face):
    return BRepBuilderAPI_MakeFace(BRepTools.OuterWire_s(face), True).Face()


def occ_cavity_face(sl, frame_margin, probe2):
    """The cavity at the slice level as an OCCT planar face: the stock frame face less the section faces, the piece
    holding the probe."""
    from OCP.TopAbs import TopAbs_FACE as F
    d = sl.d
    lo_u, lo_v, hi_u, hi_v = frame_margin
    o = sl.h * d
    pts = [o + a * sl.u + b * sl.v for a, b in ((lo_u, lo_v), (hi_u, lo_v), (hi_u, hi_v), (lo_u, hi_v))]
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    poly = BRepBuilderAPI_MakePolygon()
    for p in pts:
        poly.Add(gp_Pnt(*p))
    poly.Close()
    frame = BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()
    from OCP.TopoDS import TopoDS_Compound
    from OCP.BRep import BRep_Builder
    comp = TopoDS_Compound()
    bld = BRep_Builder()
    bld.MakeCompound(comp)
    for f in sl.occ_faces:
        bld.Add(comp, f)
    cut = BRepAlgoAPI_Cut(frame, comp)
    if not cut.IsDone():
        return None
    p3 = gp_Pnt(*(o + probe2[0] * sl.u + probe2[1] * sl.v))
    best = None
    for f in L._explore(cut.Shape(), F):
        f = TopoDS.Face(f)
        if BRepClass_FaceClassifier(f, p3, 1e-6).State() == TopAbs_IN:
            return f
        best = f
    return None


# ---------------------------------------------------------------- corners


FLOOR_EDGES = []


def corners_d1(body, d, walls, clf, efm, rays=None):
    """Concave cylinders along d among the walls (radius) and concave line edges along d between two walls (0)."""
    d = np.asarray(d, float)
    rs = []
    for f in walls:
        cy = _cyl(f)
        if cy and cy["concave"] and abs(float(cy["axis"] @ d)) > 0.999:
            rs.append(cy["R"])
    seen = []
    for f in walls:
        for e in L._explore(f, TopAbs_EDGE):
            e = TopoDS.Edge(e)
            if any(e.IsSame(s) for s in seen):
                continue
            seen.append(e)
            c = BRepAdaptor_Curve(e)
            if c.GetType() != GeomAbs_Line:
                continue
            dd = c.Line().Direction()
            if abs(dd.X() * d[0] + dd.Y() * d[1] + dd.Z() * d[2]) < 0.999:
                continue
            adj = L.faces_of_edge(efm, e)
            if len(adj) != 2 or not all(any(a.IsSame(w) for w in walls) for a in adj):
                continue
            q = c.Value((c.FirstParameter() + c.LastParameter()) / 2)
            p = np.array((q.X(), q.Y(), q.Z()))
            n1, n2 = _normal_on(adj[0], p), _normal_on(adj[1], p)
            if n1 is None or n2 is None or float(n1 @ n2) > math.cos(math.radians(1.0)):
                continue  # smooth: a fillet's tangent edge
            if clf.inside(p + 0.01 * n1 - 0.01 * n2) and clf.inside(p + 0.01 * n2 - 0.01 * n1):
                # a floor edge for another setup is not an inside corner: one face, near the edge, reached along
                # its own normal (a flat end mill leaves that edge sharp: the slab's top beside a block on it)
                if rays is not None and (rays.leaves(p + 0.05 * n2, n1, 0.01) or rays.leaves(p + 0.05 * n1, n2, 0.01)):
                    FLOOR_EDGES.append(1)
                    continue
                rs.append(0.0)
    return (min(rs) if rs else None), rs


def corners_d2(face_occ, normal, frame_uv=None, sl=None):
    """The OCCT cavity face's corners: circle edges the cavity lies inside (their radius) and vertices where its
    interior angle is under 179deg (0)."""
    n = np.asarray(normal, float)
    rs = []
    for w in L._explore(face_occ, TopAbs_WIRE):
        w = TopoDS.Wire(w)
        edges = []
        walk = BRepTools_WireExplorer(w, face_occ)
        while walk.More():
            edges.append(walk.Current())
            walk.Next()
        tans = []
        for e in edges:
            c = BRepAdaptor_Curve(e)
            u0, u1 = c.FirstParameter(), c.LastParameter()
            rev = e.Orientation() == TopAbs_REVERSED
            p0, v0, p1, v1 = gp_Pnt(), gp_Vec(), gp_Pnt(), gp_Vec()
            c.D1(u0, p0, v0)
            c.D1(u1, p1, v1)
            t0 = np.array((v0.X(), v0.Y(), v0.Z()))
            t1 = np.array((v1.X(), v1.Y(), v1.Z()))
            if rev:
                t0, t1 = -t1, -t0
            tans.append((t0 / np.linalg.norm(t0), t1 / np.linalg.norm(t1)))
            if c.GetType() == GeomAbs_Circle:
                circ = c.Circle()
                o = circ.Location()
                o = np.array((o.X(), o.Y(), o.Z()))
                mid = c.Value((u0 + u1) / 2)
                mid = np.array((mid.X(), mid.Y(), mid.Z()))
                # the face's material (the cavity) lies on the left of the edge (seen from n) as the wire runs
                tm = gp_Vec()
                pm = gp_Pnt()
                c.D1((u0 + u1) / 2, pm, tm)
                tmv = np.array((tm.X(), tm.Y(), tm.Z()))
                if rev:
                    tmv = -tmv
                left = np.cross(n, tmv)
                if float(left @ (o - mid)) > 0:  # the centre lies on the cavity's side: a concave wall
                    rs.append(circ.Radius())
        k = len(edges)
        for i in range(k):
            a, b = tans[i][1], tans[(i + 1) % k][0]
            turn = math.degrees(math.atan2(float(np.cross(a, b) @ n), float(a @ b)))
            if turn > 1.0:  # a left turn with the face on the left: a convex corner of the cavity, sharp
                if frame_uv is not None and sl is not None:
                    c = BRepAdaptor_Curve(edges[i])
                    q = c.Value(c.FirstParameter() if edges[i].Orientation() == TopAbs_REVERSED else c.LastParameter())
                    uv = np.array((q.X(), q.Y(), q.Z())) @ np.c_[sl.u, sl.v]
                    if min(abs(uv[0] - frame_uv[0]), abs(uv[0] - frame_uv[2]), abs(uv[1] - frame_uv[1]),
                           abs(uv[1] - frame_uv[3])) < 1e-6:
                        continue  # the stock frame's own corner (an open cavity)
                rs.append(0.0)
    return (min(rs) if rs else None), rs


def corners_c(poly, min_turn=math.radians(0.5), frame_uv=None):
    """Runs of the ring turning toward the cavity (left turns, interior on the left): radius = length / turn."""
    from shapely.geometry.polygon import orient
    p = orient(poly, 1.0)
    rs = []
    for ring in [p.exterior, *p.interiors]:
        c = np.asarray(ring.coords)[:-1, :2]
        n = len(c)
        if n < 3:
            continue
        seg = np.roll(c, -1, axis=0) - c
        Ls = np.linalg.norm(seg, axis=1)
        t = seg / np.maximum(Ls, 1e-12)[:, None]
        tp = np.roll(t, 1, axis=0)
        turn = np.arctan2(tp[:, 0] * t[:, 1] - tp[:, 1] * t[:, 0], np.sum(tp * t, axis=1))  # at vertex i
        left = turn > min_turn
        if left.all():
            rs.append(float(Ls.sum() / turn.sum()))
            continue
        start = int(np.argmin(left))  # begin on a non-turning vertex
        i, cnt = start, 0
        while cnt < n:
            if left[i % n]:
                tot, length, j = 0.0, 0.0, i
                while left[j % n] and j - i < n:
                    tot += turn[j % n]
                    j += 1
                # the run's vertices i..j-1; its arc runs over the segments between them
                length = float(sum(Ls[k % n] for k in range(i, j - 1)))
                on_frame = frame_uv is not None and any(
                    min(abs(c[k % n][0] - frame_uv[0]), abs(c[k % n][0] - frame_uv[2]), abs(c[k % n][1] - frame_uv[1]),
                        abs(c[k % n][1] - frame_uv[3])) < 1e-6 for k in range(i, j))
                if math.degrees(tot) > 10 and not on_frame:
                    rs.append(length / tot)
                cnt += j - i
                i = j
            else:
                i += 1
                cnt += 1
    return (min(rs) if rs else None), rs


# ---------------------------------------------------------------- walls (whole body)


def wall_i(body):
    from aicad.kernel.lint import thin_walls
    best = None
    for t, *_ in thin_walls(body.shape, math.inf):
        best = t if best is None else min(best, t)
    return best


def wall_b(body, clf, efm, limit=None):
    fs = L.faces(body.shape)
    boxes = [L.bounds(f) for f in fs]
    pairs = []
    for i in range(len(fs)):
        for j in range(i + 1, len(fs)):
            gap = np.maximum(0, np.maximum(boxes[i][0] - boxes[j][1], boxes[j][0] - boxes[i][1]))
            pairs.append((float(np.linalg.norm(gap)), i, j))
    pairs.sort()
    best, n, refused = None, 0, 0
    for gap, i, j in pairs:
        if best is not None and gap >= best:
            break
        if limit is not None and gap > limit:
            break
        n += 1
        chords, st = chord_pair(efm, clf, fs[i], fs[j], False)
        if st == "refused":
            refused += 1
        for Lv, _ in chords:
            best = Lv if best is None else min(best, Lv)
    return best, dict(pairs=n, of=len(pairs), refused=refused)


def wall_c(body, step=0.2):
    from aicad.kernel.sections import stations
    best, n = None, 0
    for d in ((1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0)):
        for s, _w in stations(body.shape, d, n=4):
            sl = L.make_slice(body.shape, d, s, step)
            if sl.material is None:
                continue
            geoms = list(sl.material.geoms) if hasattr(sl.material, "geoms") else [sl.material]
            for g in geoms:
                n += 1
                w, _ = L.narrowest_chord(g, step=step)
                if w is not None:
                    best = w if best is None else min(best, w)
    return best, dict(slices=n)


def wall_r(body, rays, efm, clf, grid=5):
    best = None
    for f, _ in body.tags:
        for p, nrm in L.points_on_face(f, grid):
            t, hit = rays.first_hit(p - 1e-4 * nrm, -nrm, 1e-6)
            if t is None:
                continue
            q = p - (t + 1e-4) * nrm
            hf = TopoDS.Face(hit)
            nh = _normal_on(hf, q)
            if nh is None:
                continue
            ok = float(nh @ (-nrm)) > COS5  # the far face's outward normal points along the ray: met head on
            if not ok:
                continue
            L_ = t + 1e-4
            best = L_ if best is None else min(best, L_)
    return best


# ---------------------------------------------------------------- undercuts (whole body)


def undercut_r(body, rays, grid=5):
    """Faces no direction reaches: [(face index, centroid)]."""
    bad = []
    for idx, (f, _) in enumerate(body.tags):
        pts = L.points_on_face(f, grid)
        if not pts:
            continue
        reached = False
        for d in L.DIRS:
            dd = np.asarray(d)
            if any(float(n @ dd) < -1e-6 for _, n in pts):
                continue
            if all(rays.leaves(p, dd, 0.01, n) for p, n in pts):
                reached = True
                break
        if not reached:
            bad.append((idx, L.face_props(f)[1]))
    return bad


def _moved(face, v):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(*map(float, v)))
    return BRepBuilderAPI_Transform(face, t, True).Shape()


def undercut_p(body, rays=None, grid=3):
    """Prism sweeps (see the module doc). A face parallel to d (|n.d| < 0.05 somewhere on it) makes a zero-volume
    prism the boolean refuses (BRepPrimAPI_MakePrism reports a SOLID for a face swept along its own plane), so a
    planar one is swept along d tilted 3deg into the cavity (a thin wedge in front of it), and a curved one falls
    back to the rays (counted)."""
    lo, hi = L.bounds(body.shape)
    reach = float(np.linalg.norm(hi - lo)) + 10.0
    bad, n_bool, refused, fallback = [], 0, 0, 0
    for idx, (f, _) in enumerate(body.tags):
        pts = L.points_on_face(f, grid)
        if not pts:
            continue
        _, nc = pts[len(pts) // 2]
        planar = L.surface_type(f) == GeomAbs_Plane
        reached = False
        for d in L.DIRS:
            dd = np.asarray(d)
            if any(float(n @ dd) < -1e-6 for _, n in pts):
                continue
            parallel = any(abs(float(n @ dd)) < 0.05 for _, n in pts)
            if parallel and not planar:
                fallback += 1
                if rays is not None and all(rays.leaves(p, dd, 0.01, n) for p, n in L.points_on_face(f, 5)):
                    reached = True
                    break
                continue
            sweep = dd + (math.tan(math.radians(3.0)) * nc if parallel else 0.0)
            sweep = sweep / np.linalg.norm(sweep)
            moved = _moved(f, 0.01 * nc + 0.001 * dd)
            prism = BRepPrimAPI_MakePrism(moved, gp_Vec(*(reach * sweep))).Shape()
            com = BRepAlgoAPI_Common(body.shape, prism)
            n_bool += 1
            if not com.IsDone():
                refused += 1
                continue
            g = GProp_GProps()
            BRepGProp.VolumeProperties_s(com.Shape(), g)
            if abs(g.Mass()) < 1e-6:
                reached = True
                break
        if not reached:
            bad.append((idx, L.face_props(f)[1]))
    return bad, dict(booleans=n_bool, refused=refused, curved_wall_fallbacks=fallback)
