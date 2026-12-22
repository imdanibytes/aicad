"""R3 (spec §1): a plate as a Ritz superelement, condensed exactly to the frame nodes it is attached at.

The design is the plate feasibility study's (`docs/sources/research_notes/Router stiffness R3/
r3_feasibility_plates.md`, its prototype `r3_feasibility/plates/plate_se.py`), built here on plain data: the kernel
 reads the domain, the thickness and the patches from the B-rep and the connection graph and hands them in as
numpy arrays.

- **Fields:** Kirchhoff bending w and plane-stress membrane u, v on the mid-plane, D = E·t³/12(1 − ν²) and
  A = E·t/(1 − ν²) at each integration point. Each field is a total-degree-`DEGREE` Legendre basis on the outline's
  minimum-area bounding rectangle, made orthonormal over the real domain (the mass matrix's eigenvectors, those under
  `DROP` of its largest dropped: a box's basis over a holed or L-shaped outline is near-dependent there; the study's
  L-shape lost rigid modes without it).
- **Integration:** collapsed (Duffy) Gauss-Legendre on each triangle of the domain, at most `degree + 3` points a
  direction (exact for the mass matrix's degree 2N), fewer on a small triangle: in each box direction its share of
  the box's side times that, + 2, at least 2 (the study's adaptive order, within 0.002% of the full order on its
  holed, windowed and L-shaped plates, `quadrature.out.txt`, taken per direction so a narrow strip keeps its order
  across its width).
- **Thickness:** the plate's nominal t, or the kernel's chord at each point (a pocket, a boss), capped at `CAP`·t: a
  full-thickness Kirchhoff section through a boss is too stiff and converges slowly (`boss.out.txt`: capped at 2·t,
  converged to 0.2%). The cap's share of the area is reported.
- **Couplings** (a `Patch` per attach node; spec §1 "Its attachments"): a screw group (`kind="screws"`) of three or
  more non-collinear screws is held rigidly at its screw centres at the band's stiff end (u, v and w at each equal the
  node's rigid motion there: never the field's rotation, which locks); at the soft end, and for any `kind="mean"`
  patch, the RBE3 mean: the patch's weighted least-squares rigid motion is the node's (six rows), over the same
  screw centres. The spec's soft end adds the washer ring; it is left out here (departure, the controller's
  decision): with the ring the soft end read stiffer than the stiff end about the normal (the
  difference's least eigenvalue −2.7%), and the study's router numbers used the centres alone. A patch of fewer
  than three non-collinear points takes a washer ring (`RING` points at radius d round each screw) and is mean at
  both ends: rigid rings lock (the study's `router_tip_rings_N16.out.txt`). A screw whose axis lies in the plate's
  plane adds points `AXIAL`·d either way along it. A node off the mid-plane is carried by an exact rigid offset. There
  is no API for a held rotation, a rigid ring or a rigid disc.
- **Condensation:** exact, through the SVD null space of the coupling rows (no penalty, no augmented Lagrangian: the
  study's fast path made spurious modes, `router_tip_fast_N16.out.txt`), the six rigid motions then projected out.
  Asserted on every plate: exactly six eigenvalues of the Jacobi-scaled K under `NULL_CUT` of its largest, and
  |K·R|/|K| under `RIGID_TOL` (R the rigid motions, orthonormal); a breach is `PlateInvariant` (a bug), never a
  `PlateError` (a plate the superelement can't model, which the kernel falls back from). The dense work runs on one BLAS thread
  (threadpoolctl: threaded OpenBLAS ran the study's 975-square Cholesky 60x slower on a shared 4-core box).

The stiff end's constraints are a subset of the soft end's on the same points (a field equal to the node's rigid
motion at every point has that motion as its least-squares fit), so the stiff end's K is at least the soft end's in
every direction, exactly. Units N, mm, MPa; the returned K is in world axes over each node's (ux, uy, uz, rx, ry, rz),
N/mm and N·mm/rad. Pure: numpy and threadpoolctl."""
import math
import time
from dataclasses import dataclass, field

import numpy as np
from threadpoolctl import threadpool_limits

from aicad.errors import AicadError

DEGREE = 16  # the plan's Decision 1: N 16 and N 28 agree within 1.3% on the router's tip (router_tip.out.txt)
CAP = 2.0  # x the nominal thickness: a boss read as a stiffening, not as rigid (boss.out.txt; spec §1)
DROP = 1e-12  # the orthonormalisation drops the mass matrix's eigenvalues under this of its largest (the study's)
RANK = 1e-10  # the coupling rows' singular values under this of the largest are their dependence (the study's)
CONSISTENT = 1e-8  # the coupling rows must reach every node motion to this (else two patches hold one field twice)
NULL_CUT = 1e-10  # the condensed K's null space: Jacobi-scaled eigenvalues under this of its largest (the study's)
RIGID_TOL = 1e-12  # |K·R|/|K| on the six rigid motions (spec §1)
AXIAL = 1.5  # a screw in the plate's plane: points this many diameters either way along its axis (spec §1)
IN_PLANE = math.sqrt(0.5)  # a screw axis within 45° of the plate's plane lies in it (|axis·n| under this)
RING = 12  # points round each screw of a group too small to hold six motions (the study's washer ring had 6), at
# multiples of 30° from the outline's box axes: a set the box's own symmetries (quarter turns, mirrors) map to itself,
# so K doesn't depend on which plate frame describes the plate
REACH = 0.02  # a patch's point may lie off the domain by this share of the outline's span, or its screw's d (a screw
# centre sits in its own hole; design choice: a point further off is not on this plate)
COLLINEAR = 1e-6  # points whose second principal spread is under this share of the outline's span lie on a line
CHUNK = 4096  # integration points a block (memory: six (n, CHUNK) basis arrays)
COUPLINGS = ("stiff", "soft")
KINDS = ("screws", "mean")


class PlateError(ValueError):
    """A plate the superelement can't model, with words saying why (the kernel keeps R2's band and prints them)."""


class PlateArgs(AicadError, ValueError):
    """A `Plate`, `Patch` or `condense` given arguments outside what it takes: a caller's bug, the words saying which
    (a `ValueError` too, so callers that catch one keep working)."""


class PlateInvariant(AssertionError):
    """The condensation broke its own invariant (six rigid motions exactly, none leaking): a numerical bug in this
    module, never a fallback to R2's band."""


@dataclass(frozen=True, eq=False)
class Plate:
    """A flat plate: its mid-plane frame in world axes (`origin` on the mid-plane, `e1` and `e2` orthonormal in it, the
    normal e1 x e2), its domain as `triangles` (k, 3, 2) in plate coordinates (x along e1, y along e2: the kernel's
    triangulation of the outline, holes left out), its nominal `thickness`, E and ν (MPa). `thickness_at` is the
    thickness over the domain where it varies: a callable of plate-coordinate arrays (x, y), or an array of one value a
    triangle; None is the nominal thickness everywhere. A point of zero thickness is not plate."""

    origin: np.ndarray
    e1: np.ndarray
    e2: np.ndarray
    triangles: np.ndarray
    thickness: float
    e: float
    nu: float
    thickness_at: object = None

    def __post_init__(self):
        o = np.asarray(self.origin, float).reshape(3)
        a, b = np.asarray(self.e1, float).reshape(3), np.asarray(self.e2, float).reshape(3)
        if abs(np.linalg.norm(a) - 1) > 1e-9 or abs(np.linalg.norm(b) - 1) > 1e-9 or abs(float(a @ b)) > 1e-9:
            raise PlateArgs("Plate: e1 and e2 must be orthonormal")
        tris = np.asarray(self.triangles, float)
        if tris.ndim != 3 or tris.shape[1:] != (3, 2) or not len(tris):
            raise PlateArgs("Plate: triangles must be a (k, 3, 2) array of plate coordinates")
        if not (self.thickness > 0 and self.e > 0 and -1 < self.nu < 0.5):
            raise PlateArgs("Plate: thickness and E must be positive and ν in (-1, 0.5)")
        t = self.thickness_at
        if t is not None and not callable(t):
            t = np.asarray(t, float).reshape(-1)
            if len(t) != len(tris):
                raise PlateArgs("Plate: thickness_at as an array has one value a triangle")
        for name, v in (("origin", o), ("e1", a), ("e2", b), ("triangles", tris), ("thickness_at", t)):
            object.__setattr__(self, name, v)

    @property
    def normal(self) -> np.ndarray:
        return np.cross(self.e1, self.e2)


@dataclass(frozen=True, eq=False)
class Patch:
    """Where one frame node holds the plate: the node at `node_point` (world; off the mid-plane by an exact rigid
    offset), coupled over `points` (m, 3) world, projected onto the mid-plane. `kind` "screws" (a screw group: its
    centres; rigid at the stiff end when three or more are non-collinear) or "mean" (a carriage's screws, a drive's
    support, the tip's or a load's footprint: the RBE3 mean at both ends). `d` the screws' diameter (one, or one a
    point), which a group of fewer than three non-collinear screws needs for its washer rings; `axes` (m, 3) each
    screw's axis (None: along the plate's normal); `weights` the mean's weight at each point (None: equal)."""

    node_point: np.ndarray
    points: np.ndarray
    kind: str = "mean"
    d: object = None
    axes: object = None
    weights: object = None

    def __post_init__(self):
        if self.kind not in KINDS:
            raise PlateArgs(f"Patch: kind is one of {', '.join(KINDS)}")
        pts = np.asarray(self.points, float).reshape(-1, 3)
        if not len(pts):
            raise PlateArgs("Patch: at least one point")
        object.__setattr__(self, "node_point", np.asarray(self.node_point, float).reshape(3))
        object.__setattr__(self, "points", pts)
        for name in ("d", "weights"):
            v = getattr(self, name)
            if v is not None:
                v = np.broadcast_to(np.asarray(v, float), (len(pts),)).copy()
                if (v <= 0).any():
                    raise PlateArgs(f"Patch: {name} must be positive")
                object.__setattr__(self, name, v)
        if self.axes is not None:
            ax = np.asarray(self.axes, float).reshape(-1, 3)
            if len(ax) != len(pts):
                raise PlateArgs("Patch: one axis a point")
            object.__setattr__(self, "axes", ax / np.linalg.norm(ax, axis=1)[:, None])


@dataclass(frozen=True, eq=False)
class PlateModel:
    """A condensed plate: `K` (6n x 6n, world axes) over `nodes` (n, 3), the patches' node points in their order, at
    `coupling` ("stiff" or "soft") and `degree`. `rigid` the patches held rigidly at their screw centres (indices; the
    rest mean); `coefs` the basis functions kept over the three fields; `gauss` the integration points; `capped` the
    share of the area whose thickness was capped at `CAP`·t and `t_max` the thickest point before the cap; `null` the
    condensed K's null count (6) and `residual` its |K·R|/|K|; `seconds` the time taken."""

    K: np.ndarray
    nodes: np.ndarray
    coupling: str
    degree: int
    rigid: tuple
    coefs: int
    gauss: int
    capped: float
    t_max: float
    null: int
    residual: float
    seconds: float = field(default=0.0)


# --- the basis --------------------------------------------------------------------------------------------------------


def _legendre(s: np.ndarray, n: int):
    """P_0..P_n and their first and second derivatives at s in [-1, 1]: three (n + 1, len(s)) arrays (Bonnet's
    recurrence; P'_{k+1} = P'_{k-1} + (2k + 1)·P_k, and its derivative)."""
    p = np.zeros((n + 1, s.size))
    d, dd = np.zeros_like(p), np.zeros_like(p)
    p[0] = 1.0
    if n >= 1:
        p[1], d[1] = s, 1.0
    for k in range(1, n):
        p[k + 1] = ((2 * k + 1) * s * p[k] - k * p[k - 1]) / (k + 1)
        d[k + 1] = d[k - 1] + (2 * k + 1) * p[k]
        dd[k + 1] = dd[k - 1] + (2 * k + 1) * d[k]
    return p, d, dd


class _Basis:
    """Total degree ≤ n products P_i(x/hx)·P_j(y/hy) on the box [-hx, hx] x [-hy, hy]."""

    def __init__(self, n: int, hx: float, hy: float):
        self.hx, self.hy, self.deg = hx, hy, n
        self.i = np.array([i for i in range(n + 1) for _ in range(n + 1 - i)])
        self.j = np.array([j for i in range(n + 1) for j in range(n + 1 - i)])
        self.n = len(self.i)

    def values(self, x, y) -> np.ndarray:
        px, _, _ = _legendre(np.asarray(x, float) / self.hx, self.deg)
        py, _, _ = _legendre(np.asarray(y, float) / self.hy, self.deg)
        return px[self.i] * py[self.j]

    def all(self, x, y) -> dict:
        """The basis and its derivatives at (x, y): (n, m) arrays "0", "x", "y", "xx", "yy", "xy"."""
        px, dx, ddx = _legendre(x / self.hx, self.deg)
        py, dy, ddy = _legendre(y / self.hy, self.deg)
        dx, ddx, dy, ddy = dx / self.hx, ddx / self.hx ** 2, dy / self.hy, ddy / self.hy ** 2
        i, j = self.i, self.j
        return {"0": px[i] * py[j], "x": dx[i] * py[j], "y": px[i] * dy[j], "xx": ddx[i] * py[j],
                "yy": px[i] * ddy[j], "xy": dx[i] * dy[j]}


# --- geometry ---------------------------------------------------------------------------------------------------------


def _hull(p: np.ndarray) -> np.ndarray:
    """The convex hull of 2D points, counter-clockwise (Andrew's monotone chain)."""
    p = np.unique(np.round(p, 12), axis=0)
    if len(p) < 3:
        return p

    def half(pts):
        out = []
        for q in pts:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (q[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(q)
        return out

    lower, upper = half(p), half(p[::-1])
    return np.array(lower[:-1] + upper[:-1])


def _box(tris: np.ndarray):
    """The outline's minimum-area bounding rectangle (over its hull's edges): `(Q, c, hx, hy)`, Q the 2 x 2 rotation
    taking plate coordinates to the box's axes (its first along the long side), c its centre there, hx ≥ hy its
    half-sides."""
    hull = _hull(tris.reshape(-1, 2))
    best = None
    for k in range(len(hull)):
        d = hull[(k + 1) % len(hull)] - hull[k]
        length = float(np.hypot(*d))
        if length < 1e-12:
            continue
        d = d / length
        q = np.array([d, (-d[1], d[0])])
        r = hull @ q.T
        lo, hi = r.min(axis=0), r.max(axis=0)
        area = float(np.prod(hi - lo))
        if best is None or area < best[0] * (1 - 1e-9):
            best = (area, q, lo, hi)
    _, q, lo, hi = best
    if hi[1] - lo[1] > hi[0] - lo[0]:  # the long side first: a quarter turn
        q = np.array([q[1], -q[0]])
        lo, hi = np.array([lo[1], -hi[0]]), np.array([hi[1], -lo[0]])
    return q, (lo + hi) / 2, float(hi[0] - lo[0]) / 2, float(hi[1] - lo[1]) / 2


def _gauss(tris: np.ndarray, qmax: int, hx: float, hy: float):
    """Collapsed Gauss-Legendre (Duffy) points and weights on each triangle (in box coordinates, the box's half-sides
    hx and hy), also each point's triangle. A triangle takes q = qmax·max(wx/2hx, wy/2hy) + 2 points a direction
    (wx, wy its extents), clamped to [2, qmax]: the degree-N basis has about N/2 waves across each side of the box, so
    a triangle spanning a share of a side sees that share of them, in each direction on its own (a triangle across a
    narrow strip's whole width spans all of its waves there however short it is: the longest edge over the outline's
    span gave a 600 x 60 strip 3 points across and read it 5 to 16% stiff)."""
    ext = tris.max(axis=1) - tris.min(axis=1)
    share = np.max(ext / (2 * np.array([hx, hy])), axis=1)
    qs = np.clip(np.ceil(qmax * share - 1e-9).astype(int) + 2, 2, qmax)
    pts, wts, owner = [], [], []
    for q in np.unique(qs):
        idx = np.flatnonzero(qs == q)
        g, wg = np.polynomial.legendre.leggauss(int(q))
        g, wg = (g + 1) / 2, wg / 2
        u, s = (a.ravel() for a in np.meshgrid(g, g, indexing="ij"))
        w = np.outer(wg, wg).ravel() * u  # dA = u du ds |det|
        t = tris[idx]
        e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        det = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
        p = t[:, None, 0] + u[None, :, None] * ((1 - s)[None, :, None] * e1[:, None] + s[None, :, None] * e2[:, None])
        pts.append(p.reshape(-1, 2))
        wts.append((det[:, None] * w[None, :]).ravel())
        owner.append(np.repeat(idx, len(w)))
    return np.vstack(pts), np.concatenate(wts), np.concatenate(owner)


def _distance(tris: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Each point's distance to the union of the triangles (0 inside one)."""
    out = np.full(len(p), np.inf)
    for k in range(0, len(tris), 2048):
        t = tris[k:k + 2048]
        a, b, c = t[:, 0][None], t[:, 1][None], t[:, 2][None]
        q = p[:, None, :]
        cross = lambda u, v: u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]  # noqa: E731
        s = np.sign(cross(b - a, c - a))
        inside = (s * cross(b - a, q - a) >= 0) & (s * cross(c - b, q - b) >= 0) & (s * cross(a - c, q - c) >= 0)
        d = np.full(inside.shape, np.inf)
        for u, v in ((a, b), (b, c), (c, a)):
            e = v - u
            r = np.clip(((q - u) * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-300), 0, 1)
            d = np.minimum(d, np.linalg.norm(q - u - r[..., None] * e, axis=-1))
        d[inside & (s != 0)] = 0.0
        out = np.minimum(out, d.min(axis=1))
    return out


def _skew(r: np.ndarray) -> np.ndarray:
    return np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])


def _rigid(nodes: np.ndarray) -> np.ndarray:
    """(6n, 6): the six rigid motions at the nodes, each node's (U + Θ x p, Θ)."""
    out = np.zeros((6 * len(nodes), 6))
    for k, p in enumerate(nodes):
        out[6 * k:6 * k + 3, :3] = np.eye(3)
        out[6 * k:6 * k + 3, 3:] = -_skew(p)
        out[6 * k + 3:6 * k + 6, 3:] = np.eye(3)
    return out


def _arms(s: np.ndarray, node: np.ndarray) -> np.ndarray:
    """(3m, 6): the displacement at each mid-plane point s (m, 2) of node `node`'s rigid motion (U, Θ)."""
    out = np.zeros((3 * len(s), 6))
    for k, q in enumerate(s):
        out[3 * k:3 * k + 3, :3] = np.eye(3)
        out[3 * k:3 * k + 3, 3:] = -_skew(np.array([q[0], q[1], 0.0]) - node)
    return out


def _collinear(p: np.ndarray, span: float) -> bool:
    if len(p) < 3:
        return True
    q = p - p.mean(axis=0)
    return float(np.sqrt(np.linalg.eigvalsh(q.T @ q / len(p))[0])) < COLLINEAR * span


# --- the superelement -------------------------------------------------------------------------------------------------


def condense(plate: Plate, patches, coupling: str, degree: int = DEGREE) -> PlateModel:
    """The plate condensed to its patches' nodes at band end `coupling` ("stiff": screw groups of three or more
    non-collinear screws rigid at their centres; "soft": every patch the RBE3 mean): a `PlateModel` whose K (6n x 6n,
    world axes, the patches' order) has the six rigid motions as its exact null space. Refuses (`PlateError`) a plate
    held at fewer than two patches (it carries nothing), a patch outside the plate, a patch of fewer than three points
    off one line with no screw diameter for its washers (it can't hold its node's six motions: a plate held only at
    such points turns freely about their line), and patches that hold one field twice."""
    if coupling not in COUPLINGS:
        raise PlateArgs(f"condense: coupling is one of {', '.join(COUPLINGS)}")
    if degree < 2:
        raise PlateArgs("condense: degree is at least 2")
    patches = list(patches)
    if len(patches) < 2:
        raise PlateError("the plate is held at fewer than two places: it carries nothing between them (leave it "
                         "out of the loop's stiffness)")
    t0 = time.perf_counter()
    with threadpool_limits(1):
        out = _condense(plate, patches, coupling, degree)
    return PlateModel(**out, seconds=time.perf_counter() - t0)


def _condense(plate: Plate, patches: list, coupling: str, degree: int) -> dict:
    n = plate.normal
    q, c, hx, hy = _box(plate.triangles)
    span = 2 * math.hypot(hx, hy)
    axes = q @ np.array([plate.e1, plate.e2])  # the box's axes in world: rows e1', e2'
    origin = plate.origin + axes.T @ c
    frame = np.vstack([axes, n])  # local = frame @ (world − origin)
    tris = plate.triangles @ q.T - c

    # the integration points and the thickness there
    x, wt, owner = _gauss(tris, degree + 3, hx, hy)
    t_at = plate.thickness_at
    if t_at is None:
        t = np.full(len(wt), float(plate.thickness))
    elif callable(t_at):
        xy = (np.c_[x] + c) @ q  # back to plate coordinates
        t = np.asarray(t_at(xy[:, 0], xy[:, 1]), float).reshape(-1)
    else:
        t = t_at[owner]
    keep = t > 1e-9
    if not keep.any():
        raise PlateError("the plate has no thickness anywhere on its outline")
    x, wt, t = x[keep], wt[keep], t[keep]
    cap = CAP * plate.thickness
    capped = float(wt[t > cap].sum() / wt.sum())
    t_max = float(t.max())
    t = np.minimum(t, cap)

    # the stiffness and mass over the raw basis, a block of points at a time
    basis = _Basis(degree, hx, hy)
    nb = basis.n
    e, nu = plate.e, plate.nu
    kb, kxx, kyy, kxy, mass = (np.zeros((nb, nb)) for _ in range(5))
    for k in range(0, len(wt), CHUNK):
        sl = slice(k, k + CHUNK)
        f = basis.all(x[sl, 0], x[sl, 1])
        dw = e * t[sl] ** 3 / (12 * (1 - nu ** 2)) * wt[sl]
        aw = e * t[sl] / (1 - nu ** 2) * wt[sl]
        xx, yy, xy = f["xx"], f["yy"], f["xy"]
        kb += (xx * dw) @ (xx + nu * yy).T + (yy * dw) @ (yy + nu * xx).T + 2 * (1 - nu) * ((xy * dw) @ xy.T)
        kxx += (f["x"] * aw) @ f["x"].T
        kyy += (f["y"] * aw) @ f["y"].T
        kxy += (f["x"] * aw) @ f["y"].T
        mass += (f["0"] * wt[sl]) @ f["0"].T
    lam, vec = np.linalg.eigh((mass + mass.T) / 2)
    kept = lam > DROP * lam[-1]
    g = vec[:, kept] / np.sqrt(lam[kept])  # the orthonormal basis over the domain, in the raw one
    m = g.shape[1]
    shear = (1 - nu) / 2
    blocks = [[(kb + kb.T) / 2, None, None], [None, kxx + shear * kyy, nu * kxy + shear * kxy.T],
              [None, None, kyy + shear * kxx]]
    kf = np.zeros((3 * m, 3 * m))
    for i in range(3):
        for j in range(i, 3):
            if blocks[i][j] is not None:
                kf[i * m:(i + 1) * m, j * m:(j + 1) * m] = g.T @ blocks[i][j] @ g
                if j != i:
                    kf[j * m:(j + 1) * m, i * m:(i + 1) * m] = kf[i * m:(i + 1) * m, j * m:(j + 1) * m].T
    kf = (kf + kf.T) / 2

    # the coupling rows: B c = T q
    nodes = np.array([frame @ (p.node_point - origin) for p in patches])
    rows_b, rows_t, rigid = [], [], []
    for k, p in enumerate(patches):
        pts, w, held = _points(p, k, frame, origin, tris, span, coupling)
        phi = basis.values(pts[:, 0], pts[:, 1]).T @ g  # (m_pts, m)
        disp = np.zeros((3 * len(pts), 3 * m))  # u, v, w at each point
        disp[0::3, m:2 * m], disp[1::3, 2 * m:], disp[2::3, :m] = phi, phi, phi
        arm = _arms(pts, nodes[k])
        if held:
            rigid.append(k)
            bk, ak = disp, arm
        else:
            ww = np.sqrt(np.repeat(w, 3))
            fit = np.linalg.pinv(ww[:, None] * arm) * ww[None, :]  # the weighted least-squares rigid fit
            bk, ak = fit @ disp, np.eye(6)
        tk = np.zeros((len(bk), 6 * len(patches)))
        tk[:, 6 * k:6 * k + 6] = ak
        scale = np.linalg.norm(bk, axis=1)
        scale[scale == 0] = 1.0
        rows_b.append(bk / scale[:, None])
        rows_t.append(tk / scale[:, None])
    b, tq = np.vstack(rows_b), np.vstack(rows_t)

    # exact condensation through the rows' null space
    u, s, vt = np.linalg.svd(b, full_matrices=True)
    rank = int((s > RANK * s[0]).sum())
    bplus = (vt[:rank].T / s[:rank]) @ u[:, :rank].T
    null = vt[rank:].T
    cp = bplus @ tq
    if np.linalg.norm(b @ cp - tq) > CONSISTENT * np.linalg.norm(tq):
        raise PlateError("two patches hold the same part of the plate (the same points, or more points than a "
                         f"degree-{degree} field tells apart): put the nodes of one place on one patch")
    kn = kf @ null
    sn = null.T @ kn
    try:
        chol = np.linalg.cholesky((sn + sn.T) / 2)
    except np.linalg.LinAlgError:
        raise PlateInvariant("the field's energy on the coupling's null space is not positive definite: every "
                             "patch holds six motions, so a field motion escaped the quadrature")
    z = -np.linalg.solve(chol.T, np.linalg.solve(chol, kn.T @ cp))
    cmap = cp + null @ z
    kq = cmap.T @ kf @ cmap

    # the rigid motions projected out (rounding leaves them at up to 1e-10 on an L-shape; the frame cuts at 1e-13)
    r, _ = np.linalg.qr(_rigid(nodes))
    proj = np.eye(len(kq)) - r @ r.T
    kq = proj @ kq @ proj
    kq = (kq + kq.T) / 2
    big = np.kron(np.eye(2 * len(patches)), frame)  # each node's (U, Θ) local = frame @ its world (U, Θ)
    kw = big.T @ kq @ big
    kw = (kw + kw.T) / 2

    world = np.array([p.node_point for p in patches])
    rw, _ = np.linalg.qr(_rigid(world))
    residual = float(np.linalg.norm(kw @ rw) / np.linalg.norm(kw))
    d = np.sqrt(np.maximum(np.diag(kw), 1e-300))
    ev = np.linalg.eigvalsh(kw / d[:, None] / d[None, :])
    count = int((ev < NULL_CUT * ev[-1]).sum())
    if count != 6 or residual >= RIGID_TOL:
        raise PlateInvariant(f"the condensed plate has {count} free motions, not the six rigid ones (|K·rigid|/|K| "
                         f"{residual:.1e}): a patch holds less than its node's six motions")
    return dict(K=kw, nodes=world, coupling=coupling, degree=degree, rigid=tuple(rigid), coefs=3 * m, gauss=len(wt),
                capped=capped, t_max=t_max, null=count, residual=residual)


def _points(p: Patch, k: int, frame: np.ndarray, origin: np.ndarray, tris: np.ndarray, span: float, coupling: str):
    """A patch's points on the mid-plane (local, (m, 2)), their weights, and whether it is held rigidly: its points
    projected, `AXIAL`·d either way along each screw in the plate's plane, and washer rings where it is too small to
    hold six motions (those mean at both ends)."""
    local = (p.points - origin) @ frame.T
    pts, w = local[:, :2], np.ones(len(local)) if p.weights is None else p.weights
    reach = REACH * span if p.d is None else np.maximum(REACH * span, p.d)
    if (_distance(tris, pts) > reach).any():  # one reach, the box's included: the basis is smooth just past it
        raise PlateError(f"patch {k} lies outside the plate: its points are off the plate's outline (couple only the "
                         "points on this plate; a node off it rides on its patch by its own offset)")
    if p.axes is not None and p.d is not None:  # a screw in the plate's plane: points along it (those on the plate)
        a = p.axes @ frame.T
        side = np.flatnonzero(np.abs(a[:, 2]) < IN_PLANE)
        if len(side):
            dirs = a[side, :2] / np.linalg.norm(a[side, :2], axis=1)[:, None]
            off = AXIAL * p.d[side, None] * dirs
            extra = np.vstack([pts[side] + off, pts[side] - off])
            on = _distance(tris, extra) <= REACH * span
            pts, w = np.vstack([pts, extra[on]]), np.concatenate([w, np.tile(w[side], 2)[on]])
    small = _collinear(pts, span)
    if small:
        if p.d is None:
            raise PlateError(f"patch {k} has fewer than three points off one line and no screw diameter: give its "
                             "screws' d (their washers hold it) or more points")
        turn = np.arange(RING) * 2 * math.pi / RING
        ring = np.array([q + d * np.array((math.cos(a), math.sin(a))) for q, d in zip(local[:, :2], p.d)
                         for a in turn])
        ring = ring[_distance(tris, ring) <= 1e-9 * span]
        pts = np.vstack([pts, ring])
        w = np.concatenate([w, np.full(len(ring), float(np.mean(w)))])
        if _collinear(pts, span):
            raise PlateError(f"patch {k}'s screws and their washers lie on one line: it can't hold its node's six "
                             "motions (couple it over more of the plate round its screws)")
    held = p.kind == "screws" and coupling == "stiff" and not small
    return pts, w, held
