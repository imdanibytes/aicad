"""A plane-stress solve of a grown body's drawn section (grown bodies spec §5c, item 1): the region meshed in
quadratic triangles, finer at its edges, each load case of its brief applied, its keeps tied rigid, the material's
modulus and orthotropy read from the process's rules. Pure numerics (numpy, scipy, shapely): never imports OCP.

Units: mm, N, MPa. Plane coordinates (u, v) as the brief's; the body's `thickness` the brief's.

**The mesh** (`mesh`). Each loop of the region (its outline and its holes, the region on the left) is resampled by
arc length at about `h`, its sharp corners (turning over `CORNER_DEG`) kept as they are; each keep's outline inside the
region is sampled the same way and kept as a line of the mesh, so no element straddles a keep's edge. Then rings of
points at growing depths: the region shrunk by the depth (`shapely.buffer`), each ring sampled at a spacing that
grows by `GRADE` per ring up to `h_max`, points nearer than `NEAR` x their spacing to one already placed dropped, and
those inside a boundary segment's circle (they would cut it) dropped. scipy's Delaunay (qhull) triangulates the lot;
a boundary or keep segment it misses is split at its middle and the lot triangulated again (a conforming Delaunay
mesh); the triangles whose centroids lie in the region are kept, the inner points relaxed (`RELAX` Laplacian passes,
each kept only where no triangle turns over), and a node put at each edge's middle (six-node triangles, straight
sided). The same region and sizes give the same mesh, bit for bit.

**The element.** The six-node triangle (quadratic displacement, linear strain), integrated by the three-point rule
(exact for a straight-sided one); plane stress, `D` isotropic from the rules' `modulus` and `nu`, or orthotropic where
the rules give `along` and `across` (moduli E1 along, E2 across from `GrowRules.at`, nu12 = `nu`, the shear modulus by
Saint-Venant's estimate 1 / G12 = 1 / E1 + 1 / E2 + 2 nu12 / E1, an approximation: the rules carry no shear modulus),
turned to the plane's axes. Stiffness assembled as scipy sparse.

**Loads and supports** (`solve`). Each case's point forces as the brief gives them (a bearing's load is its points). A
point in a keep loads the keep's rigid body (its force and its moment about the keep's centroid: exact). A point
within `PATCH` x `h` of the region's edge is spread over the edge within that radius as a traction (the consistent
loads of a quadratic edge, 1/6, 4/6, 1/6 of each edge's share, weighted by a tent falling to nothing at the radius),
summing to the force; any other point inside the region loads its element by its shape functions. A support holds
the same patch's weighted mean displacement along each axis it fixes (one equation per axis, like a distributing
coupling: it does not stiffen the patch), or the keep's rigid motion at its point. Keeps are tied rigid: every node
in a keep moves with its three freedoms. The supports' equations are held by Lagrange multipliers (a sparse LU of the
saddle system per case); a signed contact ("u+" and the like) is a tie held while it pushes and let go where it
would pull (an active set, re-closed where the body would then pass through it), to `ACTIVE_ITERS` rounds. A body its
supports do not hold (a mechanism) raises GrowError.

**Stresses.** Each element's stress at its six nodes (`CaseResult.element_stress`), their average at each node
(`nodal_stress`), von Mises and the principal stresses. **Edge stresses** (`EdgeSamples`) at every boundary node of
each loop in order: on a free (traction-free) edge the stress is uniaxial along the edge, so the tangential stress is
read from the edge's own strain, sigma_t = E_t x du_t / ds (the derivative of the edge's quadratic displacement; at a
corner node the mean of its two edges'), E_t the modulus along the edge (1 / (a^T S a), S the compliance); its von
Mises is |sigma_t| and its principal stresses (sigma_t, 0). That is more accurate than the elements' recovered stress.
`utilisation`: the stress over the allowable that governs it, tension's or compression's (`GrowRules.at` at the
edge's angle) by its sign. Off the free edges (a load or support patch, a keep) the nodal stress is read: von Mises
over the tension allowable where the two allowables are equal, else the larger of the principal stresses over their
allowables (a brittle material's criterion). Margins (the brief's) are not applied: utilisation 1 is at the
allowable.

**As landed with the forms (spec §5c item 3).** A point load near the edge spreads along the loop nearest it, by arc
length from its foot (a bearing's patch follows its bore, never jumping across the body to an edge beside it), over
`PATCH` x h or, where its case has another load within `SPREAD` x h (the points a bearing's or a pressure's load is
shared to), the distance to the nearest (`case_radii`): the tents then overlap into an even traction, where a row of
point loads with free edge between them bent the edge between the points, an artefact (the main cap's bore read twice
the stress it carries). Supports holding one motion twice (three seats on one keep's rigid body) are regularised
(`REGULAR`), not singular. A loop's corners nearer than `CLUSTER` x h along it are one (a booleans' crumb)."""
import functools
import itertools
import math
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg  # noqa: F401  (sp.linalg.splu)
import shapely
from scipy.spatial import Delaunay, cKDTree
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowError
from aicad.kits.grown.kernel.symmetry import _parse_fixes

NU = 0.3            # Poisson's ratio where the rules give none (a metal's)
DIVISIONS = 40      # the default edge size h: the square root of the region's area over this
COARSE = 4.0        # the default largest size inside: this x h
GRADE = 1.3         # each ring of inner points this much coarser than the last
CLUSTER = 0.25      # x h: corners this near along a loop are one
CORNER_DEG = 25.0   # a loop's vertex turning more than this is a corner, kept as a node
TURN_TIE = 1e-4     # rad: corners within this of the sharpest in a cluster tie, picked in canonical order
NEAR = 0.6          # an inner point nearer than this x its spacing to a placed one is dropped
RELAX = 3           # Laplacian passes over the inner nodes
SPLITS = 12         # rounds of splitting missed segments before the mesh is given up
PATCH = 1.5         # a point load or support within this x h of the edge is spread over the edge this far round it
SPREAD = 10.0       # x h: a case's loads this near each other are one distributed load (`case_radii`)
TIE = 1e-6          # x h: a node this near a keep is tied to it
REGULAR = 1e-9      # the saddle system's multiplier block, x the stiffness's mean diagonal (redundant supports)
ACTIVE_ITERS = 30   # rounds of the signed contacts' active set
PULL = 1e-9         # of the case's largest load: a contact pulling by more than this is let go
GAUSS = (np.array([[1 / 6, 1 / 6], [2 / 3, 1 / 6], [1 / 6, 2 / 3]]), np.full(3, 1 / 6))
NODES_XI = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.5, 0.0], [0.5, 0.5], [0.0, 0.5]])


# --- the mesh -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TriMesh:
    """Six-node triangles: `nodes` (n, 2); `elements` (m, 6), corners counter-clockwise then the middles of edges
    0-1, 1-2, 2-0; `rings` the region's loops as node index arrays (corner, middle, corner, ...; closed implicitly; the
    region on the left: the outline counter-clockwise, holes clockwise); `h` the edge size it was made at."""

    nodes: np.ndarray
    elements: np.ndarray
    rings: tuple
    h: float


def as_region(region) -> Polygon:
    """`region` as one oriented shapely Polygon (outline counter-clockwise, holes clockwise); a region in several
    pieces or none raises GrowError."""
    if isinstance(region, MultiPolygon):
        parts = [p for p in region.geoms if p.area > 0]
        if len(parts) != 1:
            raise GrowError(f"plane_fe: the region is in {len(parts)} pieces; a section must be one piece")
        region = parts[0]
    if not isinstance(region, Polygon) or region.is_empty or region.area <= 0:
        raise GrowError("plane_fe: the region is empty")
    if not region.is_valid:
        region = region.buffer(0)
        if not isinstance(region, Polygon):
            return as_region(region)
    return orient(region, 1.0)


def _ring_xy(ring) -> np.ndarray:
    xy = np.asarray(ring.coords, float)[:-1]
    keep = np.ones(len(xy), bool)
    keep[1:] = np.hypot(*np.diff(xy, axis=0).T) > 1e-9
    xy = xy[keep]
    if len(xy) > 1 and np.hypot(*(xy[-1] - xy[0])) <= 1e-9:
        xy = xy[:-1]
    return xy


def canonical_ring(xy: np.ndarray) -> np.ndarray:
    """A closed loop's points (no closing repeat) rolled to start at its bottom-most leftmost vertex."""
    if len(xy) < 2:
        return xy
    span = max(float(xy[:, 0].max() - xy[:, 0].min()), float(xy[:, 1].max() - xy[:, 1].min()), 1.0)
    band = np.flatnonzero(xy[:, 0] <= xy[:, 0].min() + 1e-8 * span)
    start = int(band[int(np.argmin(xy[band, 1]))])
    return np.roll(xy, -start, axis=0)


def _centroid_key(items: list, points: list) -> list:
    if len(items) < 2:
        return items
    xs = [c[0] for c in points]
    ys = [c[1] for c in points]
    tol = 1e-7 * max(max(xs) - min(xs), max(ys) - min(ys), 1.0)

    def cmp(i: int, j: int) -> int:
        dx = points[i][0] - points[j][0]
        if abs(dx) > tol:
            return -1 if dx < 0 else 1
        dy = points[i][1] - points[j][1]
        return -1 if dy < 0 else (1 if dy > 0 else 0)

    order = sorted(range(len(items)), key=functools.cmp_to_key(cmp))
    return [items[i] for i in order]


def _sorted_polys(geom) -> list:
    """Non-empty Polygon parts of `geom`, sorted deterministically by centroid (x, y)."""
    polys = [p for p in shapely.get_parts(geom) if isinstance(p, Polygon) and not p.is_empty]
    return _centroid_key(polys, [(float(p.centroid.x), float(p.centroid.y)) for p in polys])


def _turns(xy) -> np.ndarray:
    a = xy - np.roll(xy, 1, axis=0)
    b = np.roll(xy, -1, axis=0) - xy
    return np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)))


def resample(xy, h: float, corner_deg: float = CORNER_DEG) -> np.ndarray:
    """A closed loop's vertices `xy` (k, 2) resampled by arc length at about `h`, its corners (turning over
    `corner_deg`) kept: each run between two corners divided evenly. A loop with no corner is divided evenly from its
    canonical start."""
    xy = canonical_ring(np.asarray(xy, float))
    turns = _turns(xy)
    corners = np.flatnonzero(turns > math.radians(corner_deg))
    if len(corners) > 1:
        # corners nearer than `CLUSTER` x h along the loop (a booleans' crumb: two turns micrometres apart) are one,
        # the sharpest (ties within `TURN_TIE` broken in canonical order): a run between them would put nodes on top
        # of each other, which no element can reach
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T))])
        total = s[-1]
        rem = list(corners)
        kept = []
        while rem:
            best_t = max(float(turns[c]) for c in rem)
            pick = next(c for c in rem if turns[c] >= best_t - TURN_TIE)
            kept.append(pick)
            rem = [c for c in rem if min(abs(s[c] - s[pick]), total - abs(s[c] - s[pick])) >= CLUSTER * h]
        corners = np.sort(np.array(kept))
    if not len(corners):
        corners = np.array([0])
        periodic = True
    else:
        periodic = False
    out = []
    k = len(xy)
    for i, c in enumerate(corners):
        d = corners[(i + 1) % len(corners)]
        span = (d - c) % k or k
        run = xy[(c + np.arange(span + 1)) % k]
        seg = np.hypot(*np.diff(run, axis=0).T)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        n = max(3 if periodic else 1, round(float(s[-1]) / h))
        t = s[-1] * np.arange(n) / n
        out.append(np.column_stack([np.interp(t, s, run[:, 0]), np.interp(t, s, run[:, 1])]))
    return np.vstack(out)


def _ring_samples(ring_coords, spacing: float) -> np.ndarray:
    xy = canonical_ring(_ring_xy(ring_coords))
    if len(xy) < 3:
        return np.zeros((0, 2))
    closed = np.vstack([xy, xy[:1]])
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(closed, axis=0).T))])
    n = max(3, round(float(s[-1]) / spacing))
    t = s[-1] * np.arange(n) / n
    return np.column_stack([np.interp(t, s, closed[:, 0]), np.interp(t, s, closed[:, 1])])


def _rings_of(geom):
    for p in _sorted_polys(geom):
        yield p.exterior
        holes = list(p.interiors)
        if len(holes) > 1:
            holes = _centroid_key(holes, [(float(Polygon(r).centroid.x), float(Polygon(r).centroid.y)) for r in holes])
        yield from holes


def _edge_keys(tris: np.ndarray, n: int) -> np.ndarray:
    e = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e.sort(axis=1)
    return e[:, 0].astype(np.int64) * n + e[:, 1]


def mesh(region, h: float, *, h_max: float | None = None, keeps=(), grade: float = GRADE, lines=()) -> TriMesh:
    """The region (a shapely Polygon, holes allowed) meshed in six-node triangles of edge size about `h` at its loops
    and `keeps`' outlines (polygons whose edges inside the region become lines of the mesh), growing by `grade` per
    ring inward to `h_max` (default `COARSE` x h). `lines`: more polygons whose outlines are lines of the mesh (a
    flanged section's pockets), but off the keeps' outlines too (a stretch within half `h` of one is the keep's).
    Deterministic. Raises GrowError where the mesh cannot be made."""
    region = as_region(region)
    h = float(h)
    h_max = float(h_max) if h_max is not None else COARSE * h
    pts, chains = [], []      # chains: (indices, closed)
    count = 0
    for ring in (region.exterior, *region.interiors):
        xy = resample(_ring_xy(ring), h)
        pts.append(xy)
        chains.append((list(range(count, count + len(xy))), True))
        count += len(xy)
    n_rings = len(chains)
    edge = region.boundary
    walls = unary_union([region.boundary, *(k.boundary for k in keeps)]) if lines else edge
    for keep, near in [*((k, edge) for k in keeps), *((g, walls) for g in lines)]:
        for ring in _rings_of(keep):
            xy = resample(_ring_xy(ring), h)
            inside = shapely.contains_xy(region, xy[:, 0], xy[:, 1]) & \
                (shapely.distance(near, shapely.points(xy)) > 0.5 * h)
            if inside.sum() < 2:
                continue
            idx = np.full(len(xy), -1)
            idx[inside] = count + np.arange(inside.sum())
            pts.append(xy[inside])
            count += int(inside.sum())
            run = []
            k = len(xy)
            start = int(np.flatnonzero(~inside)[0]) + 1 if (~inside).any() else 0
            for j in range(k):
                i = (start + j) % k
                if idx[i] >= 0:
                    run.append(int(idx[i]))
                elif len(run) > 1:
                    chains.append((run, False))
                    run = []
                else:
                    run = []
            if len(run) > 1:
                chains.append((run, bool(inside.all())))
    fixed = np.vstack(pts)
    inner = _inner_points(region, fixed, h, h_max, grade)
    P = np.vstack([fixed, inner]) if len(inner) else fixed
    n_fixed = len(fixed)
    for _ in range(SPLITS):
        segs = _segments(chains)
        P, alive = _drop_encroaching(P, n_fixed, segs)
        if not alive.all():
            remap = np.cumsum(alive) - 1
            P = P[alive]
            chains = [([int(remap[i]) for i in c], cl) for c, cl in chains]
            segs = _segments(chains)
        tris = Delaunay(P, qhull_options="Qbb Qc Qz Q12").simplices
        have = set(_edge_keys(tris, len(P)).tolist())
        s = np.sort(segs, axis=1)
        missing = [k for k, key in enumerate((s[:, 0].astype(np.int64) * len(P) + s[:, 1]).tolist())
                   if key not in have]
        if not missing:
            break
        P, chains, n_fixed = _split(P, chains, n_fixed, {tuple(segs[k]) for k in missing})
    else:
        raise GrowError("plane_fe: the mesh cannot recover the region's edges (a feature far under the mesh size?)")
    loops = [P[c] for c, _ in chains[:n_rings]]
    drawn = Polygon(loops[0], loops[1:])
    if not drawn.is_valid:
        raise GrowError("plane_fe: the region's loops cross once sampled at the mesh size (a feature far under it)")
    tris = _inside(P, tris, drawn, h)
    used = np.zeros(len(P), bool)
    used[tris.ravel()] = True
    for c, _ in chains[:n_rings]:
        if not used[c].all():
            raise GrowError("plane_fe: a loop of the region has nodes no element reaches")
    remap = np.cumsum(used) - 1
    P = P[used]
    tris = remap[tris]
    chains = [([int(remap[i]) for i in c if used[i]], cl) for c, cl in chains]
    on_line = np.zeros(len(P), bool)
    for c, _ in chains:
        on_line[c] = True
    P = _relax(P, tris, on_line)
    return _quadratic(P, tris, [np.array(c) for c, _ in chains[:n_rings]], h)


def _inner_points(region, fixed, h, h_max, grade) -> np.ndarray:
    base = region.simplify(1e-7, preserve_topology=True)
    if not isinstance(base, Polygon) or base.is_empty or not base.is_valid:
        base = region
    placed = [fixed]
    tree = cKDTree(fixed)
    depth, spacing = 0.0, h
    while True:
        depth += spacing * math.sqrt(3) / 2
        spacing = min(h_max, spacing * grade)
        off = base.buffer(-depth, quad_segs=16)
        if off.is_empty:
            break
        cand = [_ring_samples(r, spacing) for r in _rings_of(off)]
        cand = np.vstack([c for c in cand if len(c)]) if any(len(c) for c in cand) else np.zeros((0, 2))
        if not len(cand):
            break
        d, _ = tree.query(cand)
        cand = cand[d >= NEAR * spacing]
        if len(cand) > 1:
            drop = np.zeros(len(cand), bool)
            for i, j in sorted(cKDTree(cand).query_pairs(NEAR * spacing)):
                if not drop[i]:
                    drop[j] = True
            cand = cand[~drop]
        if len(cand):
            placed.append(cand)
            tree = cKDTree(np.vstack(placed))
    return np.vstack(placed[1:]) if len(placed) > 1 else np.zeros((0, 2))


def _segments(chains) -> np.ndarray:
    segs = []
    for c, closed in chains:
        segs += list(itertools.pairwise(c))
        if closed:
            segs.append((c[-1], c[0]))
    return np.array(segs, int).reshape(-1, 2)


def _drop_encroaching(P, n_fixed, segs):
    """Inner points inside a segment's diametral circle (a little enlarged) would cut it: dropped."""
    alive = np.ones(len(P), bool)
    if len(P) == n_fixed:
        return P, alive
    a, b = P[segs[:, 0]], P[segs[:, 1]]
    mid, rad = (a + b) / 2, np.hypot(*(b - a).T) / 2 * 1.05
    tree = cKDTree(P[n_fixed:])
    for m, r in zip(mid, rad):
        for j in tree.query_ball_point(m, r):
            alive[n_fixed + j] = False
    return P, alive


def _split(P, chains, n_fixed, missing):
    """Each missed segment split at its middle (the new point a fixed one, ahead of the inner points)."""
    extra = []
    out = []
    for c, closed in chains:
        cc = []
        k = len(c)
        for j in range(k):
            cc.append(c[j])
            if j + 1 < k or closed:
                a, b = c[j], c[(j + 1) % k]
                if (a, b) in missing:
                    cc.append(("new", len(extra)))
                    extra.append((P[a] + P[b]) / 2)
        out.append((cc, closed))
    m = len(extra)
    # renumber: fixed points, then the new ones, then the inner points
    def idx(i):
        if isinstance(i, tuple):
            return n_fixed + i[1]
        return i if i < n_fixed else i + m
    chains = [([idx(i) for i in c], cl) for c, cl in out]
    P = np.vstack([P[:n_fixed], np.array(extra).reshape(-1, 2), P[n_fixed:]])
    return P, chains, n_fixed + m


def _area2(P, tris) -> np.ndarray:
    a, b, c = P[tris[:, 0]], P[tris[:, 1]], P[tris[:, 2]]
    return (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])


def _inside(P, tris, region, h) -> np.ndarray:
    ar = _area2(P, tris)
    flip = ar < 0
    tris = tris.copy()
    tris[flip] = tris[flip][:, [0, 2, 1]]
    ar = np.abs(ar)
    c = P[tris].mean(axis=1)
    keep = shapely.contains_xy(region, c[:, 0], c[:, 1]) & (ar > 1e-10 * h * h)
    tris = tris[keep]
    if len(tris):
        m = np.argmin(tris, axis=1)
        i = np.arange(len(tris))
        tris = np.column_stack([tris[i, m], tris[i, (m + 1) % 3], tris[i, (m + 2) % 3]])
        tris = tris[np.lexsort((tris[:, 2], tris[:, 1], tris[:, 0]))]
    return tris


def _relax(P, tris, on_line) -> np.ndarray:
    e = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e = np.unique(np.sort(e, axis=1), axis=0)
    n = len(P)
    A = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    deg = np.asarray(A.sum(axis=1)).ravel()
    free = ~on_line & (deg > 0)
    least = _area2(P, tris).min()
    for _ in range(RELAX):
        Q = P.copy()
        Q[free] = (A @ P)[free] / deg[free, None]
        if _area2(Q, tris).min() <= 0.2 * least:
            break
        P = Q
    return P


def _quadratic(P, tris, rings, h) -> TriMesh:
    n = len(P)
    e = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    key = np.sort(e, axis=1)
    keys = key[:, 0].astype(np.int64) * n + key[:, 1]
    uniq, inv = np.unique(keys, return_inverse=True)
    a, b = uniq // n, uniq % n
    mids = (P[a] + P[b]) / 2
    m = len(tris)
    mid_idx = n + inv.reshape(3, m).T
    elements = np.column_stack([tris, mid_idx])
    lookup = dict(zip(uniq.tolist(), range(len(uniq))))
    out = []
    for r in rings:
        q = np.roll(r, -1)
        k = np.minimum(r, q).astype(np.int64) * n + np.maximum(r, q)
        if any(x not in lookup for x in k.tolist()):
            raise GrowError("plane_fe: a loop's edge is in no element (a feature far under the mesh size)")
        mid = np.array([n + lookup[x] for x in k.tolist()])
        out.append(np.column_stack([r, mid]).ravel())
    return TriMesh(np.vstack([P, mids]), elements, tuple(out), h)


# --- the element ----------------------------------------------------------------------------------------------------


def _dN(xi: float, eta: float) -> np.ndarray:
    """The six shape functions' derivatives by (xi, eta) at a point: (6, 2)."""
    l1, l2, l3 = 1 - xi - eta, xi, eta
    d1, d2, d3 = np.array([-1.0, -1.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0])
    return np.array([(4 * l1 - 1) * d1, (4 * l2 - 1) * d2, (4 * l3 - 1) * d3,
                     4 * (l2 * d1 + l1 * d2), 4 * (l3 * d2 + l2 * d3), 4 * (l1 * d3 + l3 * d1)])


def _N(xi: float, eta: float) -> np.ndarray:
    l1, l2, l3 = 1 - xi - eta, xi, eta
    return np.array([l1 * (2 * l1 - 1), l2 * (2 * l2 - 1), l3 * (2 * l3 - 1), 4 * l1 * l2, 4 * l2 * l3, 4 * l3 * l1])


def _B(X: np.ndarray, xi: float, eta: float):
    """Strain-displacement matrices (m, 3, 12) and Jacobian determinants (m,) of elements X (m, 6, 2) at a point."""
    dN = _dN(xi, eta)
    J = np.einsum("mai,ak->mik", X, dN)
    det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
    inv = np.empty_like(J)
    inv[:, 0, 0], inv[:, 1, 1] = J[:, 1, 1] / det, J[:, 0, 0] / det
    inv[:, 0, 1], inv[:, 1, 0] = -J[:, 0, 1] / det, -J[:, 1, 0] / det
    g = np.einsum("ak,mki->mai", dN, inv)
    B = np.zeros((len(X), 3, 12))
    B[:, 0, 0::2] = g[:, :, 0]
    B[:, 1, 1::2] = g[:, :, 1]
    B[:, 2, 0::2] = g[:, :, 1]
    B[:, 2, 1::2] = g[:, :, 0]
    return B, det


def material(rules: GrowRules, nu: float = NU) -> np.ndarray:
    """The plane-stress elasticity matrix (3 x 3, engineering shear) in the plane's axes: isotropic from the rules'
    modulus, or orthotropic along the rules' `along` (see the module's docstring)."""
    if rules.along is None or rules.across is None:
        E = float(rules.modulus)
        return E / (1 - nu * nu) * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1 - nu) / 2]])
    e1, e2 = float(rules.at(rules.along)[2]), float(rules.at(rules.along + 90.0)[2])
    g12 = 1.0 / (1 / e1 + 1 / e2 + 2 * nu / e1)
    S = np.array([[1 / e1, -nu / e1, 0.0], [-nu / e1, 1 / e2, 0.0], [0.0, 0.0, 1 / g12]])
    Dm = np.linalg.inv(S)
    a = math.radians(rules.along)
    c, s = math.cos(a), math.sin(a)
    Ts = np.array([[c * c, s * s, 2 * c * s], [s * s, c * c, -2 * c * s], [-c * s, c * s, c * c - s * s]])
    Te = np.array([[c * c, s * s, c * s], [s * s, c * c, -c * s], [-2 * c * s, 2 * c * s, c * c - s * s]])
    return np.linalg.solve(Ts, Dm @ Te)


def stiffness(m: TriMesh, D: np.ndarray, thickness) -> sp.csr_matrix:
    """The assembled stiffness (2n x 2n, dofs u0, v0, u1, ...); `thickness` one figure, or each element's (m,): a
    flanged section's web thinner than its rims (`web=` of `solve`)."""
    X = m.nodes[m.elements]
    thickness = np.broadcast_to(np.asarray(thickness, float), (len(X),))
    K = np.zeros((len(X), 12, 12))
    for (xi, eta), w in zip(*GAUSS):
        B, det = _B(X, xi, eta)
        if (det <= 0).any():
            raise GrowError("plane_fe: an element is turned over (the mesh is broken)")
        K += np.einsum("mji,jk,mkl->mil", B, D, B) * (w * thickness * det)[:, None, None]
    dofs = np.empty((len(X), 12), int)
    dofs[:, 0::2] = 2 * m.elements
    dofs[:, 1::2] = 2 * m.elements + 1
    r = np.repeat(dofs, 12, axis=1).ravel()
    c = np.tile(dofs, (1, 12)).ravel()
    n = 2 * len(m.nodes)
    return sp.csr_matrix((K.ravel(), (r, c)), shape=(n, n))


def element_stress(m: TriMesh, D: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Each element's stress (sigma_u, sigma_v, tau_uv) at its six nodes: (m, 6, 3), from displacements (n, 2)."""
    X = m.nodes[m.elements]
    ue = u[m.elements].reshape(len(X), 12)
    out = np.empty((len(X), 6, 3))
    for k, (xi, eta) in enumerate(NODES_XI):
        B, _ = _B(X, xi, eta)
        out[:, k] = np.einsum("ij,mjk,mk->mi", D, B, ue)
    return out


def nodal_stress(m: TriMesh, es: np.ndarray) -> np.ndarray:
    """The elements' node stresses averaged at each node: (n, 3)."""
    n = len(m.nodes)
    s = np.zeros((n, 3))
    np.add.at(s, m.elements.ravel(), es.reshape(-1, 3))
    cnt = np.bincount(m.elements.ravel(), minlength=n)
    return s / np.maximum(cnt, 1)[:, None]


def principal(s: np.ndarray) -> np.ndarray:
    """Principal stresses (k, 2), larger first, of stresses (k, 3)."""
    c = (s[:, 0] + s[:, 1]) / 2
    r = np.hypot((s[:, 0] - s[:, 1]) / 2, s[:, 2])
    return np.column_stack([c + r, c - r])


def von_mises(s: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum(s[:, 0] ** 2 - s[:, 0] * s[:, 1] + s[:, 1] ** 2 + 3 * s[:, 2] ** 2, 0.0))


def edges(m: TriMesh):
    """Each loop's boundary edges as (k, 3) node arrays (corner, middle, corner), the region on the left."""
    out = []
    for r in m.rings:
        c, mid = r[0::2], r[1::2]
        out.append(np.column_stack([c, mid, np.roll(c, -1)]))
    return out


def edge_loads(m: TriMesh, ring: int, select, traction) -> np.ndarray:
    """The consistent nodal forces (n, 2) of a uniform `traction` (N/mm per mm of thickness: MPa x thickness, as a
    (tu, tv) per unit length) over the boundary edges of loop `ring` whose middles `select(points) -> bool` picks."""
    f = np.zeros((len(m.nodes), 2))
    e = edges(m)[ring]
    pick = np.asarray(select(m.nodes[e[:, 1]]), bool)
    L = np.hypot(*(m.nodes[e[:, 2]] - m.nodes[e[:, 0]]).T)
    t = np.asarray(traction, float)
    for (a, b, c), ln in zip(e[pick], L[pick]):
        f[a] += ln * t / 6
        f[b] += ln * t * 4 / 6
        f[c] += ln * t / 6
    return f


# --- the solve ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class EdgeSamples:
    """One loop's boundary nodes in order (corner, middle, corner, ...): `nodes` their indices, `points`, unit
    `tangent` (the region on its left) and outward `normal`; `free` where the edge is traction-free (no keep, load or
    support patch); per case `sigma` the stress along the edge (MPa, tension +; read from the edge's strain), `mises`
    (|sigma| where free, else the nodal stress's), `utilisation` (over the allowable, see the module's docstring)."""

    nodes: np.ndarray
    points: np.ndarray
    tangent: np.ndarray
    normal: np.ndarray
    free: np.ndarray
    sigma: np.ndarray
    mises: np.ndarray
    utilisation: np.ndarray


@dataclass(frozen=True)
class CaseResult:
    """One load case: nodal `displacement` (n, 2), `element_stress` (m, 6, 3: sigma_u, sigma_v, tau_uv at each
    element's nodes), their average at each node `nodal_stress` (n, 3), `mises` (n,), `principal` (n, 2), and each
    support's `reactions` (the (u, v) force it puts on the body, N; a direction it does not fix, or a contact let go,
    0)."""

    displacement: np.ndarray
    element_stress: np.ndarray
    nodal_stress: np.ndarray
    mises: np.ndarray
    principal: np.ndarray
    reactions: tuple


@dataclass(frozen=True)
class PlaneSolution:
    """A section solved: its `mesh`, `cases` (CaseResult each), `edges` (EdgeSamples per loop), `tied` (n,) each node's
    keep index or -1, and `D` the elasticity matrix used. `thickness` (m,) each element's thickness, and `web` (m,)
    True for the elements of a flanged section's web (its pockets; all False for a flat section)."""

    mesh: TriMesh
    cases: tuple
    edges: tuple
    tied: np.ndarray
    D: np.ndarray
    thickness: np.ndarray | None = None
    web: np.ndarray | None = None

    def peak(self) -> float:
        """The largest utilisation on the free edges over every case (0 where there is no free edge)."""
        vals = [e.utilisation[:, e.free].max() for e in self.edges if e.free.any()]
        return float(max(vals)) if vals else 0.0


def case_radii(case, h: float, patch: float = PATCH) -> list:
    """The radius each of a case's point loads is spread over at the edge: `patch` x `h`, or, where the case has
    another load within `SPREAD` x `h` (the points a bearing's or a pressure's load is shared to), the distance to the
    nearest such one: the tents then overlap into an even traction, not a row of point loads with free edge between
    them (whose bending between the points is an artefact, not the bearing's)."""
    pts = np.array([[float(p[0]), float(p[1])] for p, _ in case]).reshape(-1, 2)
    out = []
    for i, p in enumerate(pts):
        d = np.hypot(*(np.delete(pts, i, axis=0) - p).T) if len(pts) > 1 else np.zeros(0)
        d = d[(d > 1e-9) & (d <= SPREAD * h)]
        out.append(max(patch * h, float(d.min())) if len(d) else patch * h)
    return out


def default_h(region) -> float:
    return math.sqrt(as_region(region).area) / DIVISIONS


class _Spread:
    """Where a point's load or support goes: a keep's rigid body, or nodal weights (summing to one)."""

    def __init__(self, keep=None, nodes=None, weights=None):
        self.keep, self.nodes, self.weights = keep, nodes, weights


def _spread(p, m: TriMesh, keeps, tol, radius, tree, centroids) -> _Spread:
    p = np.asarray(p, float)
    for k, keep in enumerate(keeps):
        if keep.distance(shapely.Point(p)) <= tol:
            return _Spread(keep=k)
    # the loop nearest the point, and on it the edges within `radius` of the nearest point along the loop (by arc
    # length: a bearing's patch follows its bore, never jumping across the body to an edge beside it)
    nodes, w = [], []
    best = None
    for ring, e in enumerate(edges(m)):
        a, b = m.nodes[e[:, 0]], m.nodes[e[:, 2]]
        segs = shapely.linestrings(np.stack([a, b], axis=1))
        d = shapely.distance(segs, shapely.Point(p))
        k = int(np.argmin(d))
        if best is None or d[k] < best[0]:
            best = (float(d[k]), ring, k)
    if best is not None and best[0] < radius:
        _, ring, k0 = best
        e = edges(m)[ring]
        a, b = m.nodes[e[:, 0]], m.nodes[e[:, 2]]
        L = np.hypot(*(b - a).T)
        s = np.concatenate([[0.0], np.cumsum(L)])
        total = s[-1]
        ab = b[k0] - a[k0]
        t = float(np.clip((p - a[k0]) @ ab / max(float(ab @ ab), 1e-300), 0.0, 1.0))
        foot = s[k0] + t * L[k0]
        mid = (s[:-1] + s[1:]) / 2
        g = np.abs(mid - foot)
        g = np.minimum(g, total - g)
        near = g < radius
        for (i, j, k), ln, gg in zip(e[near], L[near], g[near]):
            wt = ln * (1 - gg / radius)
            nodes += [i, j, k]
            w += [wt / 6, 4 * wt / 6, wt / 6]
    if nodes and sum(w) > 0:
        nodes, w = np.array(nodes), np.array(w)
        u, inv = np.unique(nodes, return_inverse=True)
        ws = np.bincount(inv, weights=w)
        return _Spread(nodes=u, weights=ws / ws.sum())
    # inside: the element holding the point, by its shape functions
    for j in tree.query(p, k=min(8, len(centroids)))[1]:
        X = m.nodes[m.elements[j, :3]]
        T = np.column_stack([X[1] - X[0], X[2] - X[0]])
        xi, eta = np.linalg.solve(T, p - X[0])
        if xi >= -1e-9 and eta >= -1e-9 and xi + eta <= 1 + 1e-9:
            return _Spread(nodes=m.elements[j], weights=_N(xi, eta))
    raise GrowError(f"plane_fe: the point ({p[0]:g}, {p[1]:g}) is not on the body (a load or support off the "
                    "section)")


def solve(region, brief: Brief2D, rules: GrowRules, *, h: float | None = None, h_max: float | None = None,
          nu: float = NU, patch: float = PATCH, web=None) -> PlaneSolution:
    """Solve the section `region` (a shapely Polygon, mm) under every case of `brief` (its keeps tied rigid, its
    supports held, `brief.thickness` thick) with the material of `rules` (see the module's docstring). `h` the edge
    mesh size (default sqrt(area) / `DIVISIONS`), `h_max` the largest inside, `patch` the radius (x h) a point load or
    support is spread over. `web`: a flanged section's `(pockets, t_w)` (grown bodies spec §5d): the elements inside
    `pockets` (a shapely geometry in the plane, its outlines lines of the mesh) are `t_w` thick, the rest (the rims
    along the edges, the keeps) the full thickness. Raises GrowError when a load or support is off the body or the
    body is not held."""
    region = as_region(region)
    h = float(h) if h is not None else default_h(region)
    keeps = []
    if brief.keep:
        merged = unary_union([Polygon(k).buffer(0) for k in brief.keep]).intersection(region)
        keeps = [p for p in _sorted_polys(merged) if p.area > 1e-9 * region.area]
    pockets = []
    if web is not None:
        inside = web[0].intersection(region) if not web[0].is_empty else web[0]
        pockets = [p for p in _sorted_polys(inside) if p.area > 1e-9 * region.area]
    m = mesh(region, h, h_max=h_max, keeps=keeps, lines=pockets)
    D = material(rules, nu)
    t = float(brief.thickness)
    cen = m.nodes[m.elements[:, :3]].mean(axis=1)
    thin = np.zeros(len(m.elements), bool)
    if pockets:
        thin = shapely.contains_xy(unary_union(pockets), cen[:, 0], cen[:, 1])
    thick = np.where(thin, float(web[1]) if web is not None else t, t)
    K = stiffness(m, D, thick)
    n = len(m.nodes)
    tol = TIE * h
    tied = np.full(n, -1)
    for k, keep in enumerate(keeps):
        near = shapely.contains_xy(keep.buffer(tol), m.nodes[:, 0], m.nodes[:, 1])
        tied[near & (tied < 0)] = k
    # the reduced freedoms: a free node's two, a keep's three (u, v at its centroid, and its turn x its size)
    free_nodes = np.flatnonzero(tied < 0)
    nf = len(free_nodes)
    nr = 2 * nf + 3 * len(keeps)
    cent = [np.asarray(kp.centroid.coords[0]) for kp in keeps]
    size = [math.sqrt(kp.area) for kp in keeps]
    rows, cols, vals = [], [], []
    rows += list(2 * free_nodes) + list(2 * free_nodes + 1)
    cols += list(2 * np.arange(nf)) + list(2 * np.arange(nf) + 1)
    vals += [1.0] * (2 * nf)
    for k in range(len(keeps)):
        idx = np.flatnonzero(tied == k)
        base = 2 * nf + 3 * k
        dx = (m.nodes[idx] - cent[k]) / size[k]
        rows += list(2 * idx) + list(2 * idx) + list(2 * idx + 1) + list(2 * idx + 1)
        cols += [base] * len(idx) + [base + 2] * len(idx) + [base + 1] * len(idx) + [base + 2] * len(idx)
        vals += [1.0] * len(idx) + list(-dx[:, 1]) + [1.0] * len(idx) + list(dx[:, 0])
    T = sp.csr_matrix((vals, (rows, cols)), shape=(2 * n, nr))
    Kr = (T.T @ K @ T).tocsc()
    radius = patch * h
    cents = m.nodes[m.elements[:, :3]].mean(axis=1)
    tree = cKDTree(cents)

    def at_point(spread: _Spread, p, vec) -> np.ndarray:
        """The reduced load (or constraint row) of a vector `vec` at point `p`, spread as `spread`."""
        if spread.keep is not None:
            k = spread.keep
            out = np.zeros(nr)
            base = 2 * nf + 3 * k
            d = (np.asarray(p, float) - cent[k]) / size[k]
            out[base:base + 2] = vec
            out[base + 2] = d[0] * vec[1] - d[1] * vec[0]
            return out
        full = np.zeros(2 * n)
        full[2 * spread.nodes] = spread.weights * vec[0]
        full[2 * spread.nodes + 1] = spread.weights * vec[1]
        return T.T @ full

    patched = np.zeros(n, bool)
    # supports: one equation per fixed axis
    cons = []          # (support index, axis, sign, row)
    for si, (p, fixes) in enumerate(brief.supports):
        sp_ = _spread(p, m, keeps, tol, radius, tree, cents)
        if sp_.keep is None:
            patched[sp_.nodes] = True
        for axis, sign in _parse_fixes(fixes, p):
            e = np.zeros(2)
            e[axis] = 1.0
            cons.append((si, axis, sign, at_point(sp_, p, e)))
    loads = []
    fmax = []
    for case in brief.cases:
        f = np.zeros(nr)
        big = 0.0
        for (p, fv), r in zip(case, case_radii(case, h, patch)):
            sp_ = _spread(p, m, keeps, tol, r, tree, cents)
            if sp_.keep is None:
                patched[sp_.nodes] = True
            fv = np.array([float(fv[0]), float(fv[1])])
            f += at_point(sp_, p, fv)
            big = max(big, float(np.hypot(*fv)))
        loads.append(f)
        fmax.append(big)
    C = np.array([c[3] for c in cons]).reshape(-1, nr)
    scale = float(np.abs(Kr.diagonal()).mean())
    results = []
    for f, big in zip(loads, fmax):
        q, lam, active = _solve_active(Kr, C, f, cons, scale, big)
        u = (T @ q).reshape(-1, 2)
        es = element_stress(m, D, u)
        ns = nodal_stress(m, es)
        reac = [[0.0, 0.0] for _ in brief.supports]
        for (si, axis, _, _), on, lv in zip(cons, active, lam):
            if on:
                reac[si][axis] += float(-scale * lv)
        results.append(CaseResult(u, es, ns, von_mises(ns), principal(ns), tuple(tuple(r) for r in reac)))
    free = (tied < 0) & ~patched
    edge = tuple(_edge_samples(m, D, rules, results, ring, free) for ring in range(len(m.rings)))
    return PlaneSolution(m, tuple(results), edge, tied, D, thick, thin)


def _solve_active(Kr, C, f, cons, scale, big):
    """The saddle system with the supports' equations; signed contacts let go where they pull and re-closed where
    the body would pass through them."""
    active = np.ones(len(cons), bool)
    seen = set()
    for _ in range(ACTIVE_ITERS):
        A_ = C[active]
        na = len(A_)
        # the multipliers' block a hair negative: supports that hold the same motion twice (three seats along one
        # keep's rigid body, a guide and a contact at one point) leave the saddle system singular; regularised, the
        # redundant ones share their reaction (the least-norm split) and each is held to REGULAR of the motion
        M = sp.bmat([[Kr, scale * sp.csr_matrix(A_.T)],
                     [scale * sp.csr_matrix(A_), -REGULAR * scale * sp.identity(na, format="csr")]], format="csc") \
            if na else Kr
        rhs = np.concatenate([f, np.zeros(na)])
        try:
            lu = sp.linalg.splu(M)
            if float(np.abs(lu.U.diagonal()).min()) < 1e-12 * scale:
                raise RuntimeError("singular")
            x = lu.solve(rhs)
        except RuntimeError as err:
            # a self-equilibrated load on an unconstrained rigid-body mode (e.g. a symmetric lift hanging from a
            # single pin after its seat contacts release) leaves M singular so splu adds an arbitrary rigid motion;
            # a hair on Kr's diagonal selects the minimum-norm motion, while a real mechanism still fails the
            # unregularised residual check below
            Kr_reg = Kr + 1e-12 * scale * sp.identity(Kr.shape[0], format="csc")
            M_reg = sp.bmat([[Kr_reg, scale * sp.csr_matrix(A_.T)],
                             [scale * sp.csr_matrix(A_), -REGULAR * scale * sp.identity(na, format="csr")]],
                            format="csc") if na else Kr_reg
            try:
                x = sp.linalg.splu(M_reg).solve(rhs)
            except RuntimeError:
                raise GrowError("plane_fe: the body is not held by its supports (a mechanism)") from err
        if not np.isfinite(x).all() or np.abs(M @ x - rhs).max() > 1e-6 * max(np.abs(rhs).max(), 1e-30):
            raise GrowError("plane_fe: the body is not held by its supports (a mechanism)")
        q = x[:Kr.shape[0]]
        lam = np.zeros(len(cons))
        lam[active] = x[Kr.shape[0]:]
        change = False
        for i, (_, _, sign, row) in enumerate(cons):
            if not sign:
                continue
            if active[i] and -scale * lam[i] * sign < -PULL * max(big, 1e-30):
                active[i], change = False, True
            elif not active[i] and (row @ q) * sign < -1e-12 * max(np.abs(q).max(), 1e-30):
                active[i], change = True, True
        if not change:
            return q, lam, active
        key = active.tobytes()
        if key in seen:
            break
        seen.add(key)
    raise GrowError("plane_fe: the signed contacts do not settle (a case they cannot hold)")


def _compliance_along(D, tangent) -> np.ndarray:
    S = np.linalg.inv(D)
    c, s = tangent[:, 0], tangent[:, 1]
    a = np.column_stack([c * c, s * s, c * s])
    return 1.0 / np.einsum("ki,ij,kj->k", a, S, a)


def _edge_samples(m: TriMesh, D, rules: GrowRules, results, ring: int, free) -> EdgeSamples:
    e = edges(m)[ring]
    k = len(e)
    a, b = m.nodes[e[:, 0]], m.nodes[e[:, 2]]
    L = np.hypot(*(b - a).T)
    te = (b - a) / L[:, None]
    tc = te + np.roll(te, 1, axis=0)
    tc /= np.maximum(np.hypot(*tc.T), 1e-300)[:, None]
    tang = np.empty((2 * k, 2))
    tang[0::2], tang[1::2] = tc, te
    nodes = np.empty(2 * k, int)
    nodes[0::2], nodes[1::2] = e[:, 0], e[:, 1]
    Ee = _compliance_along(D, te)
    Ec = _compliance_along(D, tc)
    ang = np.degrees(np.arctan2(tang[:, 1], tang[:, 0]))
    allow = np.array([rules.at(float(x))[:2] for x in ang])
    same = math.isclose(rules.tension, rules.compression) and rules.across is None
    sig, mis, uti = [], [], []
    for r in results:
        u = r.displacement
        ua, um, ub = u[e[:, 0]], u[e[:, 1]], u[e[:, 2]]
        half = (L / 2)[:, None]
        d_start = (-1.5 * ua + 2 * um - 0.5 * ub) / half
        d_mid = (ub - ua) / 2 / half
        d_end = (0.5 * ua - 2 * um + 1.5 * ub) / half
        s_mid = Ee * (d_mid * te).sum(1)
        # a corner node: its two edges' strains along the mean tangent, averaged
        eps_c = ((d_start * tc).sum(1) + (np.roll(d_end, 1, axis=0) * tc).sum(1)) / 2
        s = np.empty(2 * k)
        s[0::2], s[1::2] = Ec * eps_c, s_mid
        f = free[nodes]
        ns = r.nodal_stress[nodes]
        mises = np.where(f, np.abs(s), von_mises(ns))
        u_free = np.where(s >= 0, s / allow[:, 0], -s / allow[:, 1])
        if same:
            u_off = von_mises(ns) / allow[:, 0]
        else:
            pr = principal(ns)
            u_off = np.maximum(np.maximum(pr[:, 0], 0) / allow[:, 0], np.maximum(-pr[:, 1], 0) / allow[:, 1])
        sig.append(s)
        mis.append(mises)
        uti.append(np.where(f, u_free, u_off))
    normal = np.column_stack([tang[:, 1], -tang[:, 0]])
    return EdgeSamples(nodes, m.nodes[nodes], tang, normal, free[nodes], np.array(sig), np.array(mis), np.array(uti))
