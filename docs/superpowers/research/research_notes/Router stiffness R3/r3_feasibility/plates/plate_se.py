"""R3 feasibility (plates): a Ritz plate superelement, condensed to its attach nodes. Scratch, not aicad code.

Fields on the plate's mid-plane (local x, y; n its normal): Kirchhoff bending w and plane-stress membrane u, v, each a
total-degree-N Legendre basis on the bounding rectangle. Energy integrated by Gauss points over the real outline
(tensor Gauss on a rectangle; collapsed (Duffy) Gauss-Legendre on each triangle of a triangulated outline), the
thickness t at each point. Each attach node couples to the field over a patch of sample points:
  "rigid": every sample point's (u, v, w) held to the node's rigid motion (3 rows a point, exact);
  "mean":  the patch's weighted least-squares rigid motion is the node's (RBE3-style: 6 rows a patch, exact).
The constrained minimum of the field's energy for given node motions q is condensed exactly (B c = T q:
c = B+ T q + N z, z eliminated), giving a (6n x 6n) stiffness whose null space is the plate's 6 rigid motions.
Units N, mm, MPa. numpy only (OCP for the B-rep in `from_solid`)."""
import math
import time
from dataclasses import dataclass, field

import numpy as np


# --- basis -----------------------------------------------------------------------------------------------------------


def legendre(s, n):
    """P_0..P_n and first and second derivatives at s (in [-1, 1]): three (n+1, len(s)) arrays."""
    s = np.asarray(s, float)
    P = np.zeros((n + 1, s.size)); D = np.zeros_like(P); DD = np.zeros_like(P)
    P[0] = 1.0
    if n >= 1:
        P[1] = s; D[1] = 1.0
    for k in range(1, n):
        P[k + 1] = ((2 * k + 1) * s * P[k] - k * P[k - 1]) / (k + 1)
        D[k + 1] = D[k - 1] + (2 * k + 1) * P[k]
        DD[k + 1] = DD[k - 1] + (2 * k + 1) * D[k]
    return P, D, DD


class Basis:
    """Total degree <= N products P_i(x) P_j(y) on the rectangle [x0, x1] x [y0, y1]."""

    def __init__(self, N, x0, x1, y0, y1):
        self.N = N
        self.box = (x0, x1, y0, y1)
        self.idx = [(i, j) for i in range(N + 1) for j in range(N + 1 - i)]
        self.n = len(self.idx)
        self.I = np.array([i for i, _ in self.idx]); self.J = np.array([j for _, j in self.idx])

    def eval(self, x, y):
        """dict of (n, m) arrays: 0, x, y, xx, yy, xy."""
        x0, x1, y0, y1 = self.box
        hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
        sx = (np.asarray(x, float) - (x0 + x1) / 2) / hx
        sy = (np.asarray(y, float) - (y0 + y1) / 2) / hy
        Px, Dx, DDx = legendre(sx, self.N); Py, Dy, DDy = legendre(sy, self.N)
        Dx = Dx / hx; DDx = DDx / hx ** 2; Dy = Dy / hy; DDy = DDy / hy ** 2
        I, J = self.I, self.J
        return {"0": Px[I] * Py[J], "x": Dx[I] * Py[J], "y": Px[I] * Dy[J], "xx": DDx[I] * Py[J],
                "yy": Px[I] * DDy[J], "xy": Dx[I] * Dy[J]}


# --- quadrature ------------------------------------------------------------------------------------------------------


@dataclass
class Domain:
    """Gauss points on the mid-plane (local x, y), their weights and the thickness there."""

    x: np.ndarray
    y: np.ndarray
    w: np.ndarray
    t: np.ndarray
    tris: np.ndarray | None = None  # (k, 3, 2) the outline's triangles, when triangulated

    @property
    def box(self):
        return float(self.x.min()), float(self.x.max()), float(self.y.min()), float(self.y.max())


def rect_domain(a, b, t, ng=40, x0=None, y0=None):
    """A rectangle a x b centred on the origin (or from x0, y0), tensor Gauss ng x ng, thickness t."""
    g, wg = np.polynomial.legendre.leggauss(ng)
    x0 = -a / 2 if x0 is None else x0
    y0 = -b / 2 if y0 is None else y0
    X = x0 + (g + 1) * a / 2; Y = y0 + (g + 1) * b / 2
    XX, YY = np.meshgrid(X, Y, indexing="ij")
    W = np.outer(wg * a / 2, wg * b / 2)
    tris = np.array([[[x0, y0], [x0 + a, y0], [x0 + a, y0 + b]], [[x0, y0], [x0 + a, y0 + b], [x0, y0 + b]]])
    return Domain(XX.ravel(), YY.ravel(), W.ravel(), np.full(XX.size, float(t)), tris)


def tri_points(tris, q):
    """Collapsed Gauss-Legendre (Duffy) on each triangle (k, 3, 2): points (m, 2) and weights (m,)."""
    g, wg = np.polynomial.legendre.leggauss(q)
    g = (g + 1) / 2; wg = wg / 2
    U, S = np.meshgrid(g, g, indexing="ij"); WU, WS = np.meshgrid(wg, wg, indexing="ij")
    U, S, W = U.ravel(), S.ravel(), (WU * WS * U).ravel()  # dA = u du ds |det|
    tris = np.asarray(tris, float)
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    det = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    pts = v0[:, None, :] + U[None, :, None] * ((1 - S)[None, :, None] * e1[:, None, :] + S[None, :, None] * e2[:, None, :])
    wts = det[:, None] * W[None, :]
    return pts.reshape(-1, 2), wts.ravel()


ADAPT = {"on": True, "extra": 2, "min": 2}


def tri_domain(tris, thickness, q=16):
    """Gauss points over triangles; `thickness` a float or a function of (x, y) arrays. With ADAPT on, a triangle
    of longest edge h in an outline of span L takes q·h/L + 3 points a direction (at least 3, at most q): a
    degree-N field has about N/2 waves across L, so a small triangle sees few (measured against full q in
    quadrature.py)."""
    tris = np.asarray(tris, float)
    if ADAPT["on"] and len(tris) > 2:
        pts_all = tris.reshape(-1, 2)
        L = float(np.max(pts_all.max(axis=0) - pts_all.min(axis=0)))
        h = np.max(np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2), axis=1)
        qs = np.clip(np.ceil(q * h / L).astype(int) + ADAPT["extra"], ADAPT["min"], q)
        ps_, ws_ = [], []
        for qq in np.unique(qs):
            a, b = tri_points(tris[qs == qq], int(qq))
            ps_.append(a); ws_.append(b)
        p, w = np.vstack(ps_), np.concatenate(ws_)
    else:
        p, w = tri_points(tris, q)
    t = np.full(len(w), float(thickness)) if np.isscalar(thickness) else np.asarray(thickness(p[:, 0], p[:, 1]))
    keep = t > 1e-9
    return Domain(p[keep, 0], p[keep, 1], w[keep], t[keep], np.asarray(tris, float))


def inside(tris, x, y, tol=1e-9):
    """Whether each point lies in some triangle of `tris` (k, 3, 2)."""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    out = np.zeros(x.size, bool)
    for a, b, c in np.asarray(tris, float):
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-300:
            continue
        l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        l3 = 1 - l1 - l2
        out |= (l1 >= -tol) & (l2 >= -tol) & (l3 >= -tol)
    return out


# --- the element -----------------------------------------------------------------------------------------------------


def field_stiffness(basis, dom, E, nu, membrane=True):
    """K over c = [w | u | v] coefficients (3n), or [w] alone without `membrane`."""
    B = basis.eval(dom.x, dom.y)
    D = E * dom.t ** 3 / (12 * (1 - nu ** 2)) * dom.w
    xx, yy, xy = B["xx"], B["yy"], B["xy"]
    A1 = (xx * D) @ (xx + nu * yy).T  # three products: xxᵀD(xx + ν yy) + its transpose's yy part + 2(1-ν) xyᵀD xy
    Kb = A1 + ((yy * D) @ (yy + nu * xx).T) + 2 * (1 - nu) * ((xy * D) @ xy.T)
    Kb = (Kb + Kb.T) / 2
    if not membrane:
        return Kb
    C = E * dom.t / (1 - nu ** 2) * dom.w
    bx, by = B["x"], B["y"]
    Pxx, Pyy, Pxy = (bx * C) @ bx.T, (by * C) @ by.T, (bx * C) @ by.T
    Kuu = Pxx + (1 - nu) / 2 * Pyy
    Kvv = Pyy + (1 - nu) / 2 * Pxx
    Kuv = nu * Pxy + (1 - nu) / 2 * Pxy.T
    n = basis.n
    K = np.zeros((3 * n, 3 * n))
    K[:n, :n] = Kb
    K[n:2 * n, n:2 * n] = Kuu; K[2 * n:, 2 * n:] = Kvv
    K[n:2 * n, 2 * n:] = Kuv; K[2 * n:, n:2 * n] = Kuv.T
    return K


def skew(r):
    return np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])


@dataclass
class Patch:
    """An attach node at local point P (x, y, z: z its offset off the mid-plane), coupled over sample points (m, 2)
    on the mid-plane with weights, by "rigid" or "mean"; `held` the local field components a rigid patch holds
    (0 u, 1 v, 2 w)."""

    P: np.ndarray
    pts: np.ndarray
    wts: np.ndarray
    how: str = "mean"
    held: tuple = (0, 1, 2)
    name: str = ""
    node: int | None = None  # the node it couples to (several sub-patches may share one: "multi-mean")


def _disp_rows(basis, pts, membrane=True):
    """(3m, nc): u, v, w at each point (rows point by point: u, v, w)."""
    B = basis.eval(pts[:, 0], pts[:, 1])["0"].T  # (m, n)
    m, n = B.shape
    nc = 3 * n if membrane else n
    R = np.zeros((3 * m, nc))
    if membrane:
        R[0::3, n:2 * n] = B; R[1::3, 2 * n:] = B
    R[2::3, :n] = B
    return R


def _rigid_rows(P, pts):
    """(3m, 6): the displacement at each point of a rigid motion (U, Θ) of node P (local)."""
    m = len(pts)
    A = np.zeros((3 * m, 6))
    for k, s in enumerate(pts):
        r = np.array([s[0], s[1], 0.0]) - P
        A[3 * k:3 * k + 3, :3] = np.eye(3)
        A[3 * k:3 * k + 3, 3:] = -skew(r)
    return A


def constraints(basis, patches, membrane=True):
    """(B, T): rows B c = T q over the patches' nodes (6 per node, local axes)."""
    Bs, Ts = [], []
    ids = node_ids(patches)
    nn = max(ids) + 1
    for p, k in zip(patches, ids):
        D = _disp_rows(basis, p.pts, membrane)
        A = _rigid_rows(p.P, p.pts)
        if p.how == "rigid":
            keep = [3 * i + d for i in range(len(p.pts)) for d in p.held]
            Bk, Ak = D[keep], A[keep]
        else:  # the weighted least-squares rigid motion of the patch's points is the node's
            W = np.repeat(p.wts, 3)
            M = A.T @ (W[:, None] * A)
            G = np.linalg.solve(M, A.T * W[None, :])  # (6, 3m)
            Bk, Ak = G @ D, np.eye(6)
        T = np.zeros((len(Bk), 6 * nn))
        T[:, 6 * k:6 * k + 6] = Ak
        Bs.append(Bk); Ts.append(T)
    return np.vstack(Bs), np.vstack(Ts)


def node_ids(patches):
    """Each patch's node index: its `node`, else its own place among the patches with none."""
    out, nxt = [], 0
    for p in patches:
        if p.node is None:
            out.append(nxt); nxt += 1
        else:
            out.append(p.node)
    return out


def condense(K, B, T, rtol=1e-10):
    """The condensed stiffness (6n x 6n) of min ½cᵀKc s.t. Bc = Tq; also the maps (c = Cq) and B's rank info."""
    U, s, Vt = np.linalg.svd(B, full_matrices=True)
    rank = int((s > rtol * s[0]).sum())
    Bp = (Vt[:rank].T / s[:rank]) @ U[:, :rank].T  # pseudo-inverse
    Nb = Vt[rank:].T
    # B must reach every Tq: rows it can't satisfy are dropped consistency (rank < rows: redundant rows)
    resid = np.linalg.norm(B @ (Bp @ T) - T) / max(np.linalg.norm(T), 1e-300)
    KN = K @ Nb
    S = Nb.T @ KN
    S = (S + S.T) / 2
    cp = Bp @ T  # (nc, 6n)
    z = -np.linalg.solve(S, KN.T @ cp)
    C = cp + Nb @ z
    Kq = C.T @ K @ C
    Kq = (Kq + Kq.T) / 2
    return Kq, C, {"rank": rank, "rows": B.shape[0], "coefs": B.shape[1], "resid": resid, "Nb": Nb, "S": S}


def condense_fast(K, B, T):
    """The same condensed stiffness by an augmented Lagrangian and one Cholesky (no SVD): Kα = K + α·BᵀB is positive
    definite when the patches hold the plate's rigid motions; min ½cᵀKαc s.t. Bc = d is ½dᵀS⁻¹d, S = B Kα⁻¹ Bᵀ, and on
    that set ½cᵀKc = ½cᵀKαc − ½α|d|², so Kq = Tᵀ(S⁻¹ − α I)T. B must have full row rank (the rows a patch adds are
    independent: distinct points, or an RBE3's six)."""
    import scipy.linalg as sl

    alpha = float(np.mean(np.diag(K))) / max(float(np.mean(np.sum(B * B, axis=1))), 1e-300)
    Ka = K + alpha * (B.T @ B)
    cf = sl.cho_factor(Ka)
    X = sl.cho_solve(cf, B.T)  # Kα⁻¹ Bᵀ
    S = B @ X
    S = (S + S.T) / 2
    Si = np.linalg.inv(S)
    Kq = T.T @ (Si - alpha * np.eye(len(S))) @ T
    return (Kq + Kq.T) / 2, X @ (Si @ T)


def field_load(info, F):
    """(f_q, c0): a field load F's equivalent node forces (Cᵀ F) and the field's response with the nodes held."""
    Nb, S = info["Nb"], info["S"]
    return info["C"].T @ F, Nb @ np.linalg.solve(S, Nb.T @ F)


def solve_field(K, B, T, q, F=None):
    """The field c for node motions q and a field load F (min ½cᵀKc − Fᵀc s.t. Bc = Tq)."""
    U, s, Vt = np.linalg.svd(B, full_matrices=True)
    rank = int((s > 1e-10 * s[0]).sum())
    Bp = (Vt[:rank].T / s[:rank]) @ U[:, :rank].T
    Nb = Vt[rank:].T
    cp = Bp @ (T @ q)
    F = np.zeros(K.shape[0]) if F is None else F
    z = np.linalg.solve(Nb.T @ K @ Nb, Nb.T @ (F - K @ cp))
    return cp + Nb @ z


def null_count(Kq, cut=1e-10):
    """How many Jacobi-scaled eigenvalues of Kq lie under `cut` of the largest; and the spectrum's low end."""
    d = np.sqrt(np.maximum(np.diag(Kq), 1e-300))
    Ks = Kq / d[:, None] / d[None, :]
    w = np.linalg.eigvalsh(Ks)
    rel = w / w[-1]
    return int((rel < cut).sum()), rel[:8]


def rigid_modes(nodes_local):
    """(6n, 6): the 6 rigid motions of a body evaluated at the nodes (local points), each node's (U, Θ)."""
    n = len(nodes_local)
    R = np.zeros((6 * n, 6))
    for k, P in enumerate(nodes_local):
        R[6 * k:6 * k + 3, :3] = np.eye(3)
        R[6 * k:6 * k + 3, 3:] = -skew(np.asarray(P, float))  # U + Θ x P
        R[6 * k + 3:6 * k + 6, 3:] = np.eye(3)
    return R


# --- patches ---------------------------------------------------------------------------------------------------------


def disc(cx, cy, r, rings=2, per=8):
    """Sample points of a disc: its centre and `rings` rings of `per`·ring points, area weights."""
    pts, wts = [(cx, cy)], [1.0]
    if r <= 0:
        return np.array(pts), np.array(wts)
    for i in range(1, rings + 1):
        rr = r * i / rings
        k = per * i
        for a in np.arange(k) * 2 * math.pi / k:
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            wts.append(rr * 2 * math.pi / k * (r / rings))
    return np.array(pts), np.array(wts)


def clip(pts, wts, tris):
    keep = inside(tris, pts[:, 0], pts[:, 1])
    return pts[keep], wts[keep]


# --- a plate from a solid --------------------------------------------------------------------------------------------


@dataclass
class PlateGeom:
    origin: np.ndarray  # world point on the mid-plane
    R: np.ndarray  # rows e1, e2, n (world)
    dom: Domain
    t_nom: float
    up_tris: np.ndarray  # projected upward-facing triangles (k, 3, 2)
    info: dict = field(default_factory=dict)
    chord: object = None
    q: int = 0

    def at_order(self, q):
        """The domain's Gauss points at q x q a triangle (collapsed Gauss exact to about degree 2q - 2 in each
        direction: q >= N + 2 for the bending integrand of a degree-N basis)."""
        if q != self.q:
            t0 = time.perf_counter()
            self.dom = tri_domain(self.up_tris, self.chord, q)
            self.q = q
            self.info.update(gauss=len(self.dom.w), area=float(self.dom.w.sum()), quad_s=time.perf_counter() - t0,
                             t_range=(float(self.dom.t.min()), float(self.dom.t.max())))
        return self.dom

    def local(self, p):
        return self.R @ (np.asarray(p, float) - self.origin)


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        yield TopoDS.Face(ex.Current())
        ex.Next()


def _plane(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED

    s = BRepAdaptor_Surface(face)
    if s.GetType() != GeomAbs_Plane:
        return None
    pl = s.Plane()
    d = pl.Axis().Direction()
    n = np.array((d.X(), d.Y(), d.Z()))
    if face.Orientation() == TopAbs_REVERSED:
        n = -n
    o = pl.Location()
    return n, np.array((o.X(), o.Y(), o.Z()))


def _area(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, g)
    return g.Mass()


def _triangles(shape, deflection):
    """Every boundary triangle of the solid (k, 3, 3) world, outward-oriented."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy

    shape = BRepBuilderAPI_Copy(shape, True, False).Shape()  # its own mesh at this deflection (the part's is finer)
    BRepMesh_IncrementalMesh(shape, deflection, False, 0.5, True)
    out = []
    for f in _faces(shape):
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            continue
        tr = loc.Transformation()
        nodes = []
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(tr)
            nodes.append((p.X(), p.Y(), p.Z()))
        nodes = np.array(nodes)
        rev = f.Orientation() == TopAbs_REVERSED
        for i in range(1, tri.NbTriangles() + 1):
            a, b, c = tri.Triangle(i).Get()
            if rev:
                b, c = c, b
            out.append(nodes[[a - 1, b - 1, c - 1]])
    return np.array(out)


def _min_rect_axis(p2, a, b):
    """The long side's direction (world) of the projected outline's minimum-area bounding rectangle (hull edges)."""
    from scipy.spatial import ConvexHull

    hull = p2[ConvexHull(p2).vertices]
    best = None
    for i in range(len(hull)):
        d = hull[(i + 1) % len(hull)] - hull[i]
        L = np.linalg.norm(d)
        if L < 1e-9:
            continue
        d = d / L
        m = np.c_[d, (-d[1], d[0])]
        q = hull @ m
        ext = q.max(axis=0) - q.min(axis=0)
        area = ext[0] * ext[1]
        if best is None or area < best[0] - 1e-9:
            best = (area, d if ext[0] >= ext[1] else np.array((-d[1], d[0])))
    d = best[1]
    e1 = d[0] * a + d[1] * b
    return e1 / np.linalg.norm(e1)


def from_solid(shape, deflection=0.5, q=14):
    """The plate of a placed solid: its mid-plane between its two largest antiparallel planar faces, the projected
    outline's triangles (upward-facing boundary triangles) as the domain, the thickness at each Gauss point the
    solid's chord along n (Σ over the boundary triangles crossed: +height on an exit, −height on an entry)."""
    t0 = time.perf_counter()
    planes = []
    for f in _faces(shape):
        pl = _plane(f)
        if pl is not None:
            planes.append((_area(f), pl[0], pl[1]))
    planes.sort(key=lambda x: -x[0])
    A1, n1, o1 = planes[0]
    opp = [p for p in planes[1:] if float(p[1] @ n1) < -0.999]
    A2, n2, o2 = opp[0]
    n = n1 / np.linalg.norm(n1)
    h1, h2 = float(o1 @ n), float(o2 @ n)
    t_nom = abs(h1 - h2)
    tris3 = _triangles(shape, deflection)
    N = np.cross(tris3[:, 1] - tris3[:, 0], tris3[:, 2] - tris3[:, 0])
    area2 = np.linalg.norm(N, axis=1)
    ok = area2 > 1e-12
    tris3, N = tris3[ok], N[ok] / area2[ok][:, None]
    # local frame: e1 along the outline's longest extent
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)); a /= np.linalg.norm(a)
    b = np.cross(n, a)
    pts = tris3.reshape(-1, 3)
    e1 = _min_rect_axis(np.c_[pts @ a, pts @ b], a, b)
    for ax in np.eye(3):  # snap e1 to a world axis when near one (rectangular parts)
        if abs(abs(float(e1 @ ax)) - 1) < 1e-3:
            e1 = ax * np.sign(float(e1 @ ax))
    e2 = np.cross(n, e1)
    R = np.vstack([e1, e2, n])
    mid = (h1 + h2) / 2
    c = pts.mean(axis=0)
    origin = c + (mid - float(c @ n)) * n
    loc = (tris3 - origin) @ R.T  # (k, 3, 3) local
    cos = N @ n
    up = cos < -1e-6  # the side facing away from the largest face: its pockets' and bosses' edges are its edges
    face = np.abs(cos) > 1e-6
    up_tris = loc[up][:, :, :2]
    ft = loc[face]
    fsign = np.sign(cos[face])

    def chord(x, y):
        """Σ sign·height over the facing triangles each point's line crosses (x-sorted candidates a triangle)."""
        out = np.zeros(x.size)
        order = np.argsort(x)
        xs = x[order]
        for T, sg in zip(ft, fsign):
            lo, hi = np.searchsorted(xs, [T[:, 0].min() - 1e-9, T[:, 0].max() + 1e-9])
            if hi <= lo:
                continue
            idx = order[lo:hi]
            py = y[idx]
            m = (py >= T[:, 1].min() - 1e-9) & (py <= T[:, 1].max() + 1e-9)
            if not m.any():
                continue
            idx = idx[m]
            a_, b_, c_ = T
            d = (b_[1] - c_[1]) * (a_[0] - c_[0]) + (c_[0] - b_[0]) * (a_[1] - c_[1])
            if abs(d) < 1e-14:
                continue
            X, Y = x[idx], y[idx]
            l1 = ((b_[1] - c_[1]) * (X - c_[0]) + (c_[0] - b_[0]) * (Y - c_[1])) / d
            l2 = ((c_[1] - a_[1]) * (X - c_[0]) + (a_[0] - c_[0]) * (Y - c_[1])) / d
            l3 = 1 - l1 - l2
            hit = (l1 > -1e-12) & (l2 > -1e-12) & (l3 > -1e-12)
            out[idx[hit]] += sg * (l1 * a_[2] + l2 * b_[2] + l3 * c_[2])[hit]
        return out

    dom = tri_domain(up_tris, chord, q)
    info = {"planes": (A1, A2), "t_nom": t_nom, "tris": len(tris3), "up_tris": len(up_tris), "gauss": len(dom.w),
            "mesh_s": time.perf_counter() - t0, "area": float(dom.w.sum()),
            "t_range": (float(dom.t.min()), float(dom.t.max()))}
    return PlateGeom(origin, R, dom, t_nom, up_tris, info, chord, q)


OPTS = {"orthonormal": True, "drop": 1e-12, "fast": False, "project": True}  # fast: see router_tip (cancellation)


def element(geom_or_dom, patches, E, nu, N, membrane=True):
    """(Kq local, info): the condensed stiffness over the patches' nodes in the plate's local axes."""
    t0 = time.perf_counter()
    dom = geom_or_dom.at_order(N + 3) if isinstance(geom_or_dom, PlateGeom) else getattr(geom_or_dom, "dom", geom_or_dom)
    basis = Basis(N, *dom.box)
    K = field_stiffness(basis, dom, E, nu, membrane)
    G = None
    if OPTS["orthonormal"]:  # the basis made orthonormal over the real outline (its mass matrix), modes the outline
        # can't tell apart dropped: a bounding-box basis on a holed or L-shaped outline is near-dependent there
        Bv = basis.eval(dom.x, dom.y)["0"]
        M = (Bv * dom.w) @ Bv.T
        lam, V = np.linalg.eigh(M)
        keep = lam > OPTS["drop"] * lam[-1]
        Q = V[:, keep] / np.sqrt(lam[keep])
        G = np.kron(np.eye(3 if membrane else 1), Q)
        K = G.T @ K @ G
    t1 = time.perf_counter()
    B, T = constraints(basis, patches, membrane)
    if G is not None:
        B = B @ G
    fallback = ""
    if OPTS["fast"]:
        try:
            Kq, C = condense_fast(K, B, T)
            info = {"rank": B.shape[0], "rows": B.shape[0], "coefs": B.shape[1], "resid": 0.0}
        except np.linalg.LinAlgError as err:  # K + αBᵀB not positive definite: the SVD's, which says why
            fallback = f"fast condensation failed ({err}); SVD"
            Kq, C, info = condense(K, B, T)
    else:
        Kq, C, info = condense(K, B, T)
    info["fallback"] = fallback
    if "S" in info:
        ev = np.linalg.eigvalsh(info["S"]) if info["S"].size else np.zeros(1)
        info["S_eig"] = (float(ev[0]), float(ev[-1]))
    if OPTS["project"]:  # the six rigid motions taken out exactly (rounding left them at up to 1e-10 of the
        # largest scaled eigenvalue on an L-shaped outline; the frame's free-motion cut is 1e-13)
        ids = node_ids(patches)
        P_of = {}
        for p, k in zip(patches, ids):
            P_of.setdefault(k, p.P)
        Rm = rigid_modes([P_of[k] for k in range(len(P_of))])
        Pr = np.eye(Kq.shape[0]) - Rm @ np.linalg.solve(Rm.T @ Rm, Rm.T)
        Kq = Pr.T @ Kq @ Pr
        Kq = (Kq + Kq.T) / 2
    info.update(assemble_s=t1 - t0, condense_s=time.perf_counter() - t1, basis=basis, K=K, B=B, T=T, C=C, G=G,
                kept=K.shape[0])
    return Kq, info


def to_world(Kq_local, R):
    """Kq in world dofs: each node's (U, Θ) local = R (U, Θ) world."""
    n = Kq_local.shape[0] // 6
    Tm = np.kron(np.eye(2 * n), R)
    return Tm.T @ Kq_local @ Tm
