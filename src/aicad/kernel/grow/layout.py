"""A grown body's layout (grown bodies spec §4): the least-weight members that carry a brief's loads to its supports
inside its space, sized by the process's rules. Pure Python: never imports OCP or `aicad.kernel`.

Plane coordinates (u, v) in mm, forces in N, stresses in MPa.

The answer belongs to the brief, not to the solver (spec §5b): `layout` is equivariant, so a brief moved, turned or
mirrored gives the layout moved, turned or mirrored (to round-off), and a brief a mirror or a turn carries onto itself
gives a layout that map carries onto itself. No `symmetry=` argument: the brief's symmetry group is detected
(`brief_symmetry`: the turns and mirrors about the space's centroid that carry the space minus avoid, the keeps, the
supports with the directions they push and the set of load cases onto themselves, and the rules' directions onto
theirs) and every stage keeps it. Rules with fixed directions (`directions`, an orthotropic `along`) are not turned
with the brief, so a turned brief under them is a different problem; moving and their own symmetries still hold.

The method, in order:

0. **The brief's frame** (`_frame`): its centroid, its symmetry group, a lattice that group keeps (square for turns
   of order 1, 2 or 4, triangular for 3 or 6, polar about the centroid for any other: a radial brief) and the
   lattice's angle read from the brief (a mirror line, else the space's principal axis, else the loads' second
   moment, else the farthest loads; ties the brief cannot tell apart lay the lattice at each). A square lattice is
   centred in the space's box along the frame's axes, as a grid centred in it.
1. **Ground structure.** Nodes: every load and support point, samples along each keep's boundary, samples along the
   boundary of the space minus avoid (sharp corners, then each run between corners divided evenly by arc length: a
   corner-free ring from a canonical start), then the lattice filling it; each set closed under the symmetry group.
   The spacing is the larger of `rules.min_member` and what gives about `TARGET_NODES` grid nodes (`layout(spacing=)`
   overrides it). A node closer than `MERGE` x spacing to one of an earlier set is dropped (loads and supports
   never), and near nodes of one set merge into their cluster's centroid (`_place`: no node order decides). A keep
   acts rigid: its nodes (its boundary samples, and the load and support points on or in it) share one rigid body's
   three freedoms, so force passes through a keep at no cost (unconservative for a thin keep, which would bend: the
   solid FEA step, step B, checks the drawn body with the keep's real stiffness; a carry-over). Candidates join every
   node pair whose straight segment lies in the space and out of avoid, lies along an allowed direction
   (`rules.directions`, to 1deg), passes through no other node (the shorter pieces stand for it) and does not join
   two nodes of one keep, in whole orbits of the group. "In the space and out of avoid" is to `SAGITTA` x the
   spacing: a chord between two samples of a curved boundary (a bore) strays across it by its sagitta, and without
   that allowance no member could follow a bore.
2. **Least volume** (Dorn, Gomory and Greenberg 1964), every case at once: per case each member's force splits into
   tension and compression parts, equilibrium holds at every node (or keep) with the supports' reactions free, a
   support's reaction column per fixed direction: `fixes` "u", "v" or "uv" take either sign, a signed contact "u+",
   "u-", "v+", "v-" (combinable: "u+v", "u-v+") only a push the way its sign names (a register face, a seat: its
   reaction column bounded to that sign). One case: minimise sum L (t / sigma_t + c / sigma_c). Several: an area
   a_i per member with each case's t / sigma_t + c / sigma_c within it, minimise sum L_i a_i. The allowables are the
   rules' over the brief's margin, each member's at its own angle (`GrowRules.at`: the same for every member unless
   the rules are orthotropic, wood along its grain or a print across its layers). scipy's HiGHS (dual simplex for
   one case, interior point with crossover for several). Above `DIRECT_LIMIT` candidates, member adding (Gilbert and
   Tyas 2003): solve on the short members (several cases: on them and the members carrying force in each case's own
   optimum), read each candidate's virtual strain from the equilibrium duals, add those that break the optimality
   criterion by more than `ADD_TOL` (largest first, with the rest of their orbits), until none does or `ADD_STALL`
   rounds in a row gain nothing (degenerate duals can keep naming members that do not lower the volume).
   The programme is degenerate (many layouts share the least volume; the simplex returns whichever vertex it reaches
   first), so the answer is made the brief's (`_Programme.solve`, `unique`): the programme is solved over symmetric
   layouts only (one variable per orbit, `_reduction`; a programme with a symmetry has a symmetric optimum, and its
   vertices are sparse, a few whole orbits); each member's cost carries a jitter of up to `JITTER`, a fixed generic
   function of where it lies in the brief's frame (`_jitter`: the same on a member's images, and on a moved brief's
   moved members), which breaks the ties that are not symmetries; what is left goes to the least sum of squared
   member volumes within `TIE` of the least (`_tie_break`, by an interior point, `_qp`), strictly convex so one
   answer. Least squares alone was the spec's first plan; it spreads force over every equal path (the bearing cap
   gained 16 members at their least width and 40% sized volume), so the jitter picks the sparse vertex first. The
   least volume is then exact to `JITTER` (1e-6), not 1e-9.
3. **Fewer members** where `min_member` binds: a member thinner than it costs its least area, so the sized volume is
   not linear; reweighted re-solves (`_fewer`) trade many thin members for fewer, keeping the set with the least sized
   volume. A heuristic: the result is a good layout, not a proven optimum, once min_member binds.
4. **Clean-up.** A member under `DROP` of its case's largest force in every case is dropped (a whole orbit at once:
   kept where any of it carries), and the layout re-solved
   on the rest (repeated until nothing drops; where a re-solve cannot hold equilibrium, a smaller fraction is tried,
   down to the members carrying nothing). Chains of collinear members through a node with only those two members (no
   load, support or keep there) merge into one member.
5. **Sizing.** Area: the governing force over its allowable / margin; width = area / thickness, at least
   `rules.min_member`. A member in compression is checked for buckling as a pin-ended strip (length L, width w,
   thickness t, Euler with the rules' modulus at its angle, the weaker of its two bending axes) and widened until
   its critical load is the margin times its compression. Widths snap up to `rules.sizes` when given (a width over
   every size raises GrowError naming the member and the largest size). Sized after merging: a merged chain buckles
   over its whole length.

Forces (and the reactions) are rounded to one step for all of them, `DIGITS` digits of the largest load (1e-8 N for
a load of 1-10 N), so the layout is the same across BLAS builds; `Layout.residual` is the equilibrium residual of
the rounded forces. A programme HiGHS stops on for any
reason but infeasibility (an iteration or time limit, numerical trouble) raises GrowError saying so, never
"infeasible".

`Layout.volume` sums each member's L x width x thickness: where members are at their least width and cross near a
node, that counts the shared material more than once (the drawn region, T2's, is the body's real volume).
`rules.hollows == "cost"` is not in the objective: a closed opening is not linear in the member areas. The form
applies an interim rule instead (`form._fill_holes`: an opening under `hollow_cost` mm^2 is filled); the objective's
own version is a carry-over. The same brief gives the same layout, bit for bit."""
import math
import re
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg  # noqa: F401  (sp.linalg.splu)
import shapely
from scipy.optimize import linprog, lsq_linear
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from aicad.core.grow_types import Brief2D, GrowError, GrownMember, GrowRules, Layout
from aicad.errors import AicadError

TARGET_NODES = 300      # about this many grid nodes fill the space, unless min_member asks for fewer
DIRECT_LIMIT = 4000     # above this many candidates, member adding
DROP = 0.01             # members under this fraction of their case's largest force are dropped
DROP_COST = 0.02        # unless the rest then needs this much more plastic volume
MERGE = 0.35            # nodes closer than this times the spacing merge, a cluster into its centroid
SYM_TOL = 1e-6          # a map is a symmetry of the brief to this fraction of its size (points, forces, areas)
ANISO = 1e-6            # a second moment whose principal values differ by less than this fraction is isotropic
POLAR_MIN = 0.5         # a polar lattice's ring is laid only where its points are at least this x spacing apart
FACE_TOL = 1e-9         # a variable whose reduced cost passes this (scaled) is off the programme's optimal face
TIE = 1e-9              # the tie-break keeps the least volume to this fraction
TIE_EPS = 1e-6          # and adds this x (the largest member cost)^2 x each force squared: strictly convex
START = 1e-2            # the tie-break's interior point starts this far inside the vertex's bounds
QP_ITERS = 80           # the tie-break's interior point gives up after this many steps (the vertex stands)
JITTER = 1e-6           # each member's cost is raised by up to this fraction, a canonical function of where it lies
SAGITTA = 0.05          # a member may stray this times the spacing out of the space or into avoid: a chord of a bore
FEWER_STEPS = (4.0, 2.0, 1.0, 0.5, 0.25, 0.1)  # toward fewer members: the continuation's widths
FEWER_FIXED = (10.0, 0.05, 8)                 # and the fixed reweighting's K, EPS and rounds
CORNER_DEG = 30.0       # a boundary vertex turning more than this is sampled as a node
METHOD = "highs-ds"     # one case: HiGHS dual simplex (its vertex duals steer member adding well)
METHOD_CASES = "highs-ipm"  # several: HiGHS interior point then crossover, faster on the area form; both deterministic
HIGHS = {"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10}  # equilibrium held tight
ADD_TOL = 1e-4          # member adding stops when no candidate beats the criterion by this (volume within it)
ADD_STALL = 3           # or when this many rounds in a row gain less than ADD_TOL
DIGITS = 9              # forces and reactions are rounded to this many digits of the largest load
POLISH_RCOND = 1e-7     # the polish leaves alone what only a near-mechanism (a node's members all but collinear) closes
_FIXES = re.compile(r"(u[+-]?)?(v[+-]?)?")


def layout(brief: Brief2D, rules: GrowRules, *, spacing: float | None = None) -> Layout:
    """The least-weight layout carrying every case of `brief` under `rules` (plan T1). `spacing` (mm) overrides the
    ground structure's grid spacing. Raises GrowError (a ValueError) naming the load's point when a load lies outside
    the space or no member inside it can carry the load."""
    _, domain, keeps = _geometry(brief)
    minx, miny, maxx, maxy = domain.bounds
    scale = max(maxx - minx, maxy - miny)
    tol = 1e-7 * scale
    h = spacing if spacing else max(rules.min_member, math.sqrt(domain.area / TARGET_NODES))
    frame = _frame(brief, rules, domain, keeps, scale)
    g = _Ground(brief, rules, domain, keeps, h, scale, tol, frame)
    sig_t = rules.tension / brief.margin
    lp = _Programme(g)
    chosen, forces = lp.solve_adding()
    least = rules.min_member * brief.thickness * sig_t / g.fscale   # min_member's area, scaled
    chosen, forces = _fewer(lp, chosen, forces, least)
    chosen, forces = _clean(lp, chosen, forces)
    # forces back to newtons; members as node pairs
    pairs = [(int(g.mi[m]), int(g.mj[m]), forces[:, k] * g.fscale) for k, m in enumerate(chosen)]
    pairs = _merge(g, pairs)
    pairs, reaction, residual = _equilibrium(g, pairs)
    members, volume = [], 0.0
    for i, j, f in pairs:
        a, b = tuple(map(float, g.xy[i])), tuple(map(float, g.xy[j]))
        if b < a:
            a, b = b, a
        length = math.dist(a, b)
        name = f"({a[0]:g}, {a[1]:g})-({b[0]:g}, {b[1]:g})"
        tension, compression, modulus = rules.at(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        w = _width(f, length, brief.thickness, tension / brief.margin, compression / brief.margin, brief.margin,
                   modulus, rules, name)
        k = int(np.argmax(np.abs(f)))
        members.append(GrownMember(a=a, b=b, force=float(f[k]), forces=tuple(float(x) for x in f), width=w))
        volume += length * w * brief.thickness
    members.sort(key=lambda m: (m.a, m.b))
    reactions = []
    for p, _ in brief.supports:
        n = g.point_index[(float(p[0]), float(p[1]))]
        reactions.append(tuple((reaction[c].get((n, 0), 0.0), reaction[c].get((n, 1), 0.0))
                               for c in range(len(g.F))))
    return Layout(members=tuple(members), volume=float(volume),
                  envelope_volume=float(domain.area * brief.thickness), residual=float(residual),
                  reactions=tuple(reactions))


# --- geometry ---------------------------------------------------------------------------------------------------


def _polygon(loop) -> Polygon:
    p = Polygon([tuple(map(float, q)) for q in loop])
    return p if p.is_valid else p.buffer(0)


def _geometry(brief: Brief2D):
    loops = list(brief.space)
    space = Polygon([tuple(map(float, q)) for q in loops[0]], [[tuple(map(float, q)) for q in h] for h in loops[1:]])
    if not space.is_valid:
        space = space.buffer(0)
    domain = space
    if brief.avoid:
        domain = space.difference(unary_union([_polygon(a) for a in brief.avoid]))
    if domain.is_empty or domain.area <= 0:
        raise GrowError("grow: the space minus avoid is empty")
    keeps = []
    if brief.keep:
        merged = unary_union([_polygon(k) for k in brief.keep])
        keeps = [p for p in shapely.get_parts(merged) if isinstance(p, Polygon)]
    return space, domain, keeps


def _rings(geom):
    for poly in (p for p in shapely.get_parts(geom) if isinstance(p, Polygon)):
        yield poly.exterior
        yield from poly.interiors


def _ring_samples(ring, h: float, frame: "_Frame") -> tuple:
    """A ring's samples, placed by the ring alone so that a moved, turned or mirrored ring gets the moved samples:
    `(corners, fill)`. Its sharp corners (turning over `CORNER_DEG`), then each run between two corners divided
    evenly by arc length into pieces of at most about `h` (a division that does not care where the ring starts or
    which way it runs). A ring with no corner (a bore) is divided evenly from a canonical start: where the ray from the
    frame's centre through the ring's centroid leaves the ring, or for a ring round the centre the ray at the frame's
    angle; a ring round the centre takes a multiple of the brief's rotation order, so its samples come in orbits."""
    raw = np.asarray(ring.coords)[:-1]
    keep = np.hypot(*(raw - np.roll(raw, 1, axis=0)).T) > 0
    coords = raw[keep] if keep.any() else raw[:1]
    n = len(coords)
    corners = []
    for k in range(n):
        p0, p1, p2 = coords[k - 1], coords[k], coords[(k + 1) % n]
        d1, d2 = p1 - p0, p2 - p1
        n1, n2 = np.hypot(*d1), np.hypot(*d2)
        if n1 == 0 or n2 == 0:
            continue
        c = float(np.clip(np.dot(d1, d2) / (n1 * n2), -1.0, 1.0))
        if math.degrees(math.acos(c)) > CORNER_DEG:
            corners.append(k)
    fill = []
    if corners:
        for a, b in zip(corners, corners[1:] + [corners[0] + n]):
            chain = coords[[k % n for k in range(a, b + 1)]]
            seg = np.hypot(*np.diff(chain, axis=0).T)
            total = float(seg.sum())
            m = max(1, math.ceil(total / h - 1e-9))
            if m < 2:
                continue
            at = np.concatenate([[0.0], np.cumsum(seg)])
            s = total * np.arange(1, m) / m
            fill.extend(zip(np.interp(s, at, chain[:, 0]), np.interp(s, at, chain[:, 1])))
        return [tuple(map(float, coords[k])) for k in corners], [(float(u), float(v)) for u, v in fill]
    length = ring.length
    count = max(3, math.ceil(length / h - 1e-9))
    centre = np.asarray(Polygon(ring).centroid.coords[0]) if n >= 3 else coords.mean(axis=0)
    away = centre - frame.centre
    if np.hypot(*away) > SYM_TOL * frame.scale:
        directions = [away / np.hypot(*away)]
    else:
        directions = [np.array([math.cos(a), math.sin(a)]) for a in frame.angles]
        count = frame.order * math.ceil(count / frame.order)
    s = []
    for direction in directions:
        far = LineString([centre, centre + direction * 4 * (frame.scale + np.hypot(*away))])
        hit = [np.asarray(p.coords[0]) for p in shapely.get_parts(far.intersection(ring)) if p.geom_type == "Point"]
        s0 = 0.0
        if hit:
            s0 = float(ring.project(Point(max(hit, key=lambda p: float(np.hypot(*(p - centre)))))))
        s.append((s0 + length * np.arange(count) / count) % length)
    pts = shapely.line_interpolate_point(ring, np.concatenate(s))
    return [], [tuple(map(float, q)) for q in shapely.get_coordinates(pts)]


# --- the brief's symmetry and frame (spec §5b) --------------------------------------------------------------------


@dataclass(frozen=True)
class SymmetryMap:
    """An isometry of the plane fixing `centre`: a turn by `angle` (radians) or, `mirror`, the reflection in the line
    through the centre at `angle` to the u axis."""

    centre: tuple
    angle: float
    mirror: bool

    @property
    def matrix(self) -> np.ndarray:
        if self.mirror:
            c, s = math.cos(2 * self.angle), math.sin(2 * self.angle)
            return np.array([[c, s], [s, -c]])
        c, s = math.cos(self.angle), math.sin(self.angle)
        return np.array([[c, -s], [s, c]])

    def points(self, xy) -> np.ndarray:
        c = np.asarray(self.centre)
        return c + (np.asarray(xy, float).reshape(-1, 2) - c) @ self.matrix.T

    def vectors(self, v) -> np.ndarray:
        return np.asarray(v, float).reshape(-1, 2) @ self.matrix.T

    def geometry(self, geom):
        (a, b), (d, e) = self.matrix
        c = np.asarray(self.centre)
        off = c - self.matrix @ c
        return affinity.affine_transform(geom, [a, b, d, e, float(off[0]), float(off[1])])

    def angle_deg(self, a: float) -> float:
        """A direction's angle (degrees) carried by the map."""
        t = math.degrees(self.angle)
        return (2 * t - a) if self.mirror else (a + t)


@dataclass(frozen=True)
class Symmetry:
    """A brief's symmetry group: `maps` (the identity first), each's permutation of the load cases (`cases[k][c]` is
    the case map k carries case c to), the turns' `order` and whether it holds mirrors."""

    maps: tuple
    cases: tuple
    order: int
    mirrored: bool


def _in_cone(v, rays, eps=1e-9) -> bool:
    for a in rays:
        if abs(a[0] * v[1] - a[1] * v[0]) <= eps and a @ v > 0:
            return True
    for i, a in enumerate(rays):
        for b in rays[i + 1:]:
            det = a[0] * b[1] - a[1] * b[0]
            if abs(det) <= eps:
                continue
            al = (v[0] * b[1] - v[1] * b[0]) / det
            be = (a[0] * v[1] - a[1] * v[0]) / det
            if al >= -eps and be >= -eps:
                return True
    return False


def _spans(rays) -> bool:
    """Whether `rays` push every way (their largest angular gap under a half turn)."""
    if len(rays) < 3:
        return False
    t = np.sort(np.arctan2([r[1] for r in rays], [r[0] for r in rays]))
    gaps = np.diff(np.concatenate([t, [t[0] + 2 * math.pi]]))
    return float(gaps.max()) < math.pi - 1e-9


def _same_cone(a, b) -> bool:
    sa, sb = _spans(a), _spans(b)
    if sa or sb:
        return sa and sb
    return all(_in_cone(v, b) for v in a) and all(_in_cone(v, a) for v in b)


def _brief_parts(brief: Brief2D, tol: float):
    """The brief's supports as points with the directions they can push the body (a fix either way, two), merged by
    point; its cases as (points, forces) summed by point."""
    pts, rays = [], []
    for p, fixes in brief.supports:
        p = np.array([float(p[0]), float(p[1])])
        r = []
        for axis, sign in _parse_fixes(fixes, p):
            e = np.zeros(2)
            e[axis] = 1.0
            r += [e, -e] if sign == 0 else [sign * e]
        for k, q in enumerate(pts):
            if np.hypot(*(p - q)) <= tol:
                rays[k] += r
                break
        else:
            pts.append(p)
            rays.append(r)
    cases = []
    for case in brief.cases:
        cp, cf = [], []
        for p, f in case:
            p = np.array([float(p[0]), float(p[1])])
            f = np.array([float(f[0]), float(f[1])])
            for k, q in enumerate(cp):
                if np.hypot(*(p - q)) <= tol:
                    cf[k] = cf[k] + f
                    break
            else:
                cp.append(p)
                cf.append(f)
        cases.append((np.array(cp).reshape(-1, 2), np.array(cf).reshape(-1, 2)))
    return np.array(pts).reshape(-1, 2), rays, cases


def _match(a, b, tol):
    """The index in `b` of each point of `a` within `tol`, or None when some point has none (or two share one)."""
    if len(a) != len(b):
        return None
    if not len(a):
        return np.zeros(0, int)
    d, k = cKDTree(b).query(a)
    if d.max() > tol or len(set(k.tolist())) != len(k):
        return None
    return k


def _maps_brief(m: SymmetryMap, rules, parts, domain, keeps, tol, ftol, atol):
    """The case permutation when `m` carries the brief onto itself (and the rules' directions onto theirs), else
    None."""
    if rules is not None:
        def same_angles(src, dst):
            return all(min(abs((m.angle_deg(a) - b + 90.0) % 180.0 - 90.0) for b in dst) <= 1e-6 for a in src)
        if rules.directions and not same_angles(rules.directions, rules.directions):
            return None
        if rules.along is not None and rules.across is not None and not same_angles((rules.along,), (rules.along,)):
            return None
    pts, rays, cases = parts
    k = _match(m.points(pts), pts, tol) if len(pts) else np.zeros(0, int)
    if k is None:
        return None
    for i, j in enumerate(k):
        if not _same_cone(list(m.vectors(np.array(rays[i]))), rays[j]):
            return None
    perm, used = [], set()
    for cp, cf in cases:
        mp, mf = m.points(cp), m.vectors(cf)
        for c, (qp, qf) in enumerate(cases):
            if c in used:
                continue
            k = _match(mp, qp, tol)
            if k is not None and (not len(k) or np.abs(qf[k] - mf).max() <= ftol):
                perm.append(c)
                used.add(c)
                break
        else:
            return None
    if m.geometry(domain).symmetric_difference(domain).area > atol:
        return None
    if keeps:
        union = unary_union(keeps)
        if m.geometry(union).symmetric_difference(union).area > atol:
            return None
    return tuple(perm)


def brief_symmetry(brief: Brief2D, rules: GrowRules | None = None) -> Symmetry:
    """The brief's symmetry group (spec §5b): every turn and mirror about the space's centroid that carries the space
    minus avoid, the keeps, the supports (each with the directions it can push) and the set of load cases onto
    themselves, to `SYM_TOL` of the brief's size, and (given `rules`) the rules' member directions and grain onto
    theirs. Detected, never declared: the layout closes its nodes under it."""
    _, domain, keeps = _geometry(brief)
    minx, miny, maxx, maxy = domain.bounds
    return _symmetry(brief, rules, domain, keeps, max(maxx - minx, maxy - miny))


def _symmetry(brief, rules, domain, keeps, scale) -> Symmetry:
    tol = SYM_TOL * scale
    centre = tuple(map(float, domain.centroid.coords[0]))
    c = np.asarray(centre)
    parts = _brief_parts(brief, tol)
    pts, _, cases = parts
    fmax = max((float(np.hypot(*cf.T).max(initial=0.0)) for _, cf in cases), default=0.0)
    ftol, atol = SYM_TOL * max(fmax, 1e-300), SYM_TOL * domain.area
    ident = SymmetryMap(centre, 0.0, False)
    # candidates: a symmetry carries the farthest of a class of points to one of that class as far out
    ref = None
    loads = np.vstack([cp for cp, _ in cases]) if cases else np.zeros((0, 2))
    outer = np.vstack([np.asarray(p.exterior.coords)[:-1] for p in shapely.get_parts(domain)
                       if isinstance(p, Polygon)])
    for cls in (pts, loads, outer):
        r = np.hypot(*(cls - c).T) if len(cls) else np.zeros(0)
        if len(r) and r.max() > tol:
            ref = cls[np.abs(r - r.max()) <= tol]
            break
    if ref is None:
        return Symmetry((ident,), (tuple(range(len(cases))),), 1, False)
    angles = np.arctan2(ref[:, 1] - c[1], ref[:, 0] - c[0])
    a0 = float(angles[0])
    cands = []
    for a in angles:
        cands.append((False, float(a - a0) % (2 * math.pi)))
        cands.append((True, float(a + a0) / 2 % math.pi))
    found, tried = [], []
    for mirror, ang in cands:
        p = math.pi if mirror else 2 * math.pi
        if not mirror and min(ang, 2 * math.pi - ang) <= 1e-9:
            continue
        if any(t[0] == mirror and abs((t[1] - ang + p / 2) % p - p / 2) <= 1e-9 for t in tried):
            continue
        tried.append((mirror, ang))
        m = SymmetryMap(centre, ang, mirror)
        if _maps_brief(m, rules, parts, domain, keeps, tol, ftol, atol) is not None:
            found.append(m)
    # snap to the exact group: n turns by 2 pi k / n, and n mirrors pi / n apart where there are any
    turns = sorted(f.angle for f in found if not f.mirror)
    n = len(turns) + 1
    if any(abs(t - 2 * math.pi * (k + 1) / n) > 1e-6 for k, t in enumerate(turns)):
        n, found = 1, [f for f in found if f.mirror][:1]      # not a cyclic group: numerical trouble; keep a mirror
    mirrors = [f.angle for f in found if f.mirror]
    maps = [ident] + [SymmetryMap(centre, 2 * math.pi * k / n, False) for k in range(1, n)]
    if mirrors:
        phi = math.atan2(sum(math.sin(2 * n * a) for a in mirrors), sum(math.cos(2 * n * a) for a in mirrors))
        phi = (phi / (2 * n)) % (math.pi / n)
        maps += [SymmetryMap(centre, phi + math.pi * k / n, True) for k in range(n)]
    perms, kept = [], []
    for m in maps:
        p = _maps_brief(m, rules, parts, domain, keeps, 10 * tol, 10 * ftol, 10 * atol) if m is not ident else \
            tuple(range(len(cases)))
        if p is not None:
            kept.append(m)
            perms.append(p)
    if len(kept) != len(maps):   # the snapped group fails: the identity alone
        return Symmetry((ident,), (tuple(range(len(cases))),), 1, False)
    return Symmetry(tuple(kept), tuple(perms), n, bool(mirrors))


def _second_moment(geom, c) -> np.ndarray:
    """[[int x^2, int xy], [int xy, int y^2]] dA of a polygonal region about `c`."""
    J = np.zeros((2, 2))
    for poly in (p for p in shapely.get_parts(geom) if isinstance(p, Polygon)):
        poly = orient(poly, 1.0)
        for ring in (poly.exterior, *poly.interiors):
            xy = np.asarray(ring.coords) - c
            x0, y0, x1, y1 = xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]
            cr = x0 * y1 - x1 * y0
            J[0, 0] += float((cr * (x0 * x0 + x0 * x1 + x1 * x1)).sum()) / 12
            J[1, 1] += float((cr * (y0 * y0 + y0 * y1 + y1 * y1)).sum()) / 12
            J[0, 1] += float((cr * (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0)).sum()) / 24
    J[1, 0] = J[0, 1]
    return J


def _major(J):
    """The major axis's angle of a 2 x 2 second moment, or None when it is isotropic (to `ANISO`)."""
    tr = J[0, 0] + J[1, 1]
    gap = math.hypot(J[0, 0] - J[1, 1], 2 * J[0, 1])
    if tr <= 0 or gap <= ANISO * tr:
        return None
    return 0.5 * math.atan2(2 * J[0, 1], J[0, 0] - J[1, 1])


@dataclass(frozen=True)
class _Frame:
    """Where the interior lattice lies: about `centre` (the space's centroid), of `kind` "square", "triangular" or
    "polar", turned to each of `angles` (radians; several only where the brief cannot tell them apart: their union is
    laid), closed under `symmetry`."""

    centre: np.ndarray
    kind: str
    angles: tuple
    symmetry: Symmetry
    scale: float
    boxes: tuple = ()

    @property
    def order(self) -> int:
        return self.symmetry.order

    def lattice(self, h: float, radius: float) -> np.ndarray:
        out = []
        c = self.centre
        for a in self.angles:
            e1 = np.array([math.cos(a), math.sin(a)])
            if self.kind == "polar":
                n = self.order * (2 if self.symmetry.mirrored else 1)
                ring = [c[None, :]]
                for k in range(1, math.ceil(radius / h) + 1):
                    r = k * h
                    m = n * max(1, round(2 * math.pi * r / (h * n)))
                    if 2 * math.pi * r / m < POLAR_MIN * h:
                        continue
                    t = a + (math.pi / m if k % 2 else 0.0) + 2 * math.pi * np.arange(m) / m
                    ring.append(c + r * np.column_stack([np.cos(t), np.sin(t)]))
                out.append(np.vstack(ring))
                continue
            e2 = np.array([-e1[1], e1[0]]) if self.kind == "square" else \
                np.array([math.cos(a + math.pi / 3), math.sin(a + math.pi / 3)])
            o, shift = c, np.zeros(2)
            if self.kind == "square" and self.boxes:
                # centred in the space's box along the frame's axes, as a grid centred in it: a node on the box's
                # middle line where a whole even number of spacings fits across, else the middle between two
                o, wx, wy = self.boxes[self.angles.index(a)]
                shift = np.array([0.5 if math.floor(w / h + 1e-9) % 2 else 0.0 for w in (wx, wy)])
            k = math.ceil((radius + float(np.hypot(*(o - c)))) / h) * (2 if self.kind == "triangular" else 1) + 2
            i, j = np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1))
            p = o + h * ((i.reshape(-1, 1) + shift[0]) * e1 + (j.reshape(-1, 1) + shift[1]) * e2)
            out.append(p[np.hypot(*(p - c).T) <= radius + 1e-9 * h])
        return np.vstack(out) if out else np.zeros((0, 2))


def _frame(brief, rules, domain, keeps, scale) -> _Frame:
    """The brief's own frame (spec §5b): its centroid, its symmetry group, a lattice the group keeps (square for
    turns of order 1, 2 or 4, triangular for 3 or 6, polar for any other) and the lattice's angle, read from the
    brief: a mirror's line, else the space's principal axis, else the loads' (each load's size times its arm squared),
    else the farthest loads' directions, else the farthest corners'. Where several such angles are not equivalent
    under the lattice and nothing in the brief tells them apart, the lattice is laid at each (their union, merged).
    Rules that fix directions (`directions`, an orthotropic `along`) set the angle themselves: turning such a brief
    is not a symmetry of the rules."""
    sym = _symmetry(brief, rules, domain, keeps, scale)
    c = np.asarray(domain.centroid.coords[0], float)
    n = sym.order
    kind = "square" if n in (1, 2, 4) else "triangular" if n in (3, 6) else "polar"
    if kind == "polar":
        period = math.pi / n if sym.mirrored else 2 * math.pi / n
    else:
        period = math.pi / 2 if kind == "square" else math.pi / 3
    if rules is not None and rules.along is not None and rules.across is not None:
        angles = (math.radians(rules.along),)
        return _Frame(c, kind, angles, sym, scale, _boxes(domain, c, angles, sym))
    if rules is not None and rules.directions:
        angles = (math.radians(min(float(d) % 180.0 for d in rules.directions)),)
        return _Frame(c, kind, angles, sym, scale, _boxes(domain, c, angles, sym))
    _, _, cases = _brief_parts(brief, SYM_TOL * scale)
    lp = np.vstack([cp for cp, _ in cases]) if cases else np.zeros((0, 2))
    lf = np.concatenate([np.hypot(*cf.T) for _, cf in cases]) if cases else np.zeros(0)
    if sym.mirrored:
        cands = [m.angle for m in sym.maps if m.mirror]
    else:
        cands = None
        for J in (_second_moment(domain, c), np.einsum("k,ki,kj->ij", lf, lp - c, lp - c)):
            a = _major(J)
            if a is not None:
                cands = [a]
                break
        if cands is None:
            outer = np.vstack([np.asarray(p.exterior.coords)[:-1] for p in shapely.get_parts(domain)
                               if isinstance(p, Polygon)])
            for cls in (lp, outer):
                r = np.hypot(*(cls - c).T) if len(cls) else np.zeros(0)
                if len(r) and r.max() > SYM_TOL * scale:
                    far = cls[np.abs(r - r.max()) <= SYM_TOL * scale]
                    cands = [math.atan2(*(q - c)[::-1]) for q in far]
                    break
        cands = cands or [0.0]
    outer = np.vstack([np.asarray(p.exterior.coords)[:-1] for p in shapely.get_parts(domain)
                       if isinstance(p, Polygon)])

    def score(a):
        d = np.array([math.cos(a), math.sin(a)])
        x = (outer - c) @ d
        y = (lp - c) @ d
        unit = SYM_TOL * scale
        return (round(float(x.max() - x.min()) / unit), round(float(lf @ (y * y)) / (unit * unit * max(lf.sum(), 1))))

    scored = sorted(((score(a), a) for a in cands), key=lambda t: t[0])
    best = [a for s, a in scored if s == scored[0][0]]
    angles = []
    for a in best:
        if not any(abs((a - b + period / 2) % period - period / 2) <= 1e-9 for b in angles):
            angles.append(a)
    return _Frame(c, kind, tuple(angles), sym, scale, _boxes(domain, c, angles, sym))


def _boxes(domain, c, angles, sym) -> tuple:
    """Per angle, the space's bounding box along the frame's axes: its middle (moved onto every symmetry's fixed
    points, by averaging) and its widths."""
    outer = np.vstack([np.asarray(p.exterior.coords)[:-1] for p in shapely.get_parts(domain)
                       if isinstance(p, Polygon)])
    out = []
    for a in angles:
        e1, e2 = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        x, y = (outer - c) @ e1, (outer - c) @ e2
        o = c + e1 * (x.max() + x.min()) / 2 + e2 * (y.max() + y.min()) / 2
        o = np.mean([m.points(o)[0] for m in sym.maps], axis=0)
        out.append((o, float(x.max() - x.min()), float(y.max() - y.min())))
    return tuple(out)


def _jitter(frame: _Frame, xy, i, j, h) -> np.ndarray:
    """Each member's (from node `i` to node `j` of `xy`) share of the cost jitter, in [0, 1]: a fixed, generic
    function of its ends in the brief's frame (units of the spacing `h`), averaged over the frame's own dihedral group
    (the turns and mirrors that leave the frame's lattice and orientation alone, so it does not matter which of its
    equivalent angles or which handedness the frame took), and of its length. The group holds the brief's symmetry,
    so a member and its images share a value; a moved, turned or mirrored brief gives its moved members the same
    values. Where the frame is not fixed by the brief (several angles), the ends count by their distances from the
    centre alone."""
    if not len(i):
        return np.zeros(0)
    c = np.asarray(frame.centre, float)
    xy = np.asarray(xy, float)

    def wave(x, y):
        return (np.sin(2.3 * x + 1.7 * y + 0.3) + np.sin(-1.1 * x + 2.9 * y + 1.3) + np.sin(3.7 * x - 0.7 * y + 2.1)
                + np.sin(0.9 * x + 0.4 * y + 2.9)) / 8 + 0.5

    if len(frame.angles) != 1:
        q = np.hypot(*(xy - c).T) / h
        node = wave(q, 0.37 * q)
    else:
        n = {"square": 4, "triangular": 6}.get(frame.kind, frame.order)
        al = frame.angles[0]
        R = np.array([[math.cos(al), math.sin(al)], [-math.sin(al), math.cos(al)]])
        node = np.zeros(len(xy))
        for k in range(n):
            t = 2 * math.pi * k / n
            ph = 2 * al + t   # the mirror in the line at al + t / 2
            for M in (np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]]),
                      np.array([[math.cos(ph), math.sin(ph)], [math.sin(ph), -math.cos(ph)]])):
                q = ((xy - c) @ M.T) @ R.T / h
                node += wave(q[:, 0], q[:, 1])
        node /= 2 * n
    length = np.hypot(*(xy[j] - xy[i]).T) / h
    return 0.4 * (node[i] + node[j]) + 0.2 * wave(length, 0.61 * length)


def _place(fixed, tiers, maps, r) -> np.ndarray:
    """The nodes: `fixed` exactly, then each tier in turn closed under `maps`, a point within `r` of a node already
    placed dropped, the rest clustered (points within `r` joined) and each cluster laid at its centroid. Nothing
    depends on the points' order."""
    acc = np.asarray(fixed, float).reshape(-1, 2)
    for tier in tiers:
        tier = np.asarray(tier, float).reshape(-1, 2)
        if not len(tier):
            continue
        pts = np.vstack([m.points(tier) for m in maps])
        if len(acc):
            d, _ = cKDTree(acc).query(pts)
            pts = pts[d >= r]
        if not len(pts):
            continue
        pairs = cKDTree(pts).query_pairs(r, output_type="ndarray")
        graph = sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(pts), len(pts)))
        count, label = connected_components(graph, directed=False)
        sums = np.zeros((count, 2))
        np.add.at(sums, label, pts)
        sizes = np.bincount(label, minlength=count)
        centroids = sums / sizes[:, None]
        # a cluster's centroid in the order of the cluster's least point: the same nodes in the same order
        first = np.full(count, len(pts))
        np.minimum.at(first, label, np.lexsort((pts[:, 1], pts[:, 0])).argsort())
        acc = np.vstack([acc, centroids[np.argsort(first)]])
    return acc


def _parse_fixes(fixes, at) -> list:
    """A support's `fixes` as [(axis, sign)]: axis 0 u, 1 v; sign 0 either way, +1 or -1 a contact pushing only
    that way. Raises GrowError naming a string it cannot read."""
    m = _FIXES.fullmatch(fixes) if isinstance(fixes, str) and fixes else None
    if m is None:
        raise GrowError(f"grow: the support at ({float(at[0]):g}, {float(at[1]):g}) fixes {fixes!r}, which is none "
                        "of 'u', 'v', 'uv' or a signed contact 'u+', 'u-', 'v+', 'v-' (combinable, e.g. 'u+v')")
    return [(axis, {"": 0, "+": 1, "-": -1}[token[1:]]) for axis, token in enumerate(m.groups()) if token]


class _Ground:
    """The ground structure: nodes, their freedoms (a keep's nodes share a rigid body's), candidate members, the loads
    and the supports' reaction columns, in scaled units (lengths / `scale`, forces / `fscale`)."""

    def __init__(self, brief, rules, domain, keeps, h, scale, tol, frame):
        self.scale, self.h, self.tol, self.frame = scale, h, tol, frame
        reach = domain.buffer(tol)
        shapely.prepare(reach)
        # 1. load and support points: exact, never dropped
        points, fixed = [], []
        self.case_loads = []
        for case in brief.cases:
            loads = []
            for (p, f) in case:
                p = (float(p[0]), float(p[1]))
                if not reach.covers(Point(p)):
                    raise GrowError(f"grow: the load at ({p[0]:g}, {p[1]:g}) lies outside the space or in avoid")
                loads.append((p, (float(f[0]), float(f[1]))))
                fixed.append(p)
            self.case_loads.append(loads)
        for p, _ in brief.supports:
            p = (float(p[0]), float(p[1]))
            if not reach.covers(Point(p)):
                raise GrowError(f"grow: the support at ({p[0]:g}, {p[1]:g}) lies outside the space or in avoid")
            fixed.append(p)
        index = {}
        for p in fixed:
            for q in points:
                if math.dist(p, q) <= tol:
                    index[p] = index[q]
                    break
            else:
                index[p] = len(points)
                points.append(p)
        # 2.-4. keep boundaries, the domain's boundary, the lattice, each closed under the brief's symmetry: dropped
        # when near a node already placed, merged into a cluster's centroid
        inside_keep = unary_union([k.buffer(-tol) for k in keeps]) if keeps else None
        if inside_keep is not None:
            shapely.prepare(inside_keep)

        def ok(pts, where):
            pts = np.asarray(pts, float).reshape(-1, 2)
            if not len(pts):
                return pts
            sel = shapely.covers(where, shapely.points(pts))
            if inside_keep is not None:
                sel &= ~shapely.contains(inside_keep, shapely.points(pts))
            return pts[sel]

        tiers = [[], [], [], []]
        for k in keeps:
            for ring in _rings(k):
                corners, fill = _ring_samples(ring, h, frame)
                tiers[0] += corners
                tiers[1] += fill
        for ring in _rings(domain):
            corners, fill = _ring_samples(ring, h, frame)
            tiers[2] += corners
            tiers[3] += fill
        tiers = [np.asarray(t, float).reshape(-1, 2) for t in tiers]
        tiers = [tiers[0][shapely.covers(reach, shapely.points(tiers[0]))] if len(tiers[0]) else tiers[0],
                 tiers[1][shapely.covers(reach, shapely.points(tiers[1]))] if len(tiers[1]) else tiers[1],
                 ok(tiers[2], reach), ok(tiers[3], reach)]
        c = frame.centre
        radius = max(float(np.hypot(*(np.asarray(r.coords) - c).T).max()) for r in _rings(domain)) + h
        tiers.append(ok(frame.lattice(h, radius), reach))
        maps = frame.symmetry.maps
        self.xy = _place(points, tiers, maps, MERGE * h)
        nn = len(self.xy)
        points = [tuple(map(float, p)) for p in self.xy]
        self.point_index = index
        # the symmetry as permutations of the nodes (a map the nodes do not follow, to their tolerance, is left out)
        tree = cKDTree(self.xy)
        self.maps, self.perms, self.case_perms = [], [], []
        for m, cp in zip(maps, frame.symmetry.cases):
            d, k = tree.query(m.points(self.xy))
            if d.max(initial=0.0) <= 10 * SYM_TOL * scale and len(np.unique(k)) == nn:
                self.maps.append(m)
                self.perms.append(k)
                self.case_perms.append(cp)
        # freedoms: a keep's nodes one rigid body (u, v, turn about its nodes' centroid), the rest two each
        group = np.full(nn, -1)
        for gi, k in enumerate(keeps):
            kb = k.buffer(tol)
            for n in range(nn):
                if group[n] < 0 and kb.covers(Point(points[n])):
                    group[n] = gi
        rows, cols, vals = [], [], []
        dof = 0
        group_dof, group_ref = {}, {}
        for gi in range(len(keeps)):
            members = np.flatnonzero(group == gi)
            if len(members):
                group_dof[gi] = dof
                group_ref[gi] = self.xy[members].mean(axis=0)
                dof += 3
        for n in range(nn):
            if group[n] < 0:
                rows += [2 * n, 2 * n + 1]
                cols += [dof, dof + 1]
                vals += [1.0, 1.0]
                dof += 2
            else:
                d0 = group_dof[group[n]]
                du, dv = (self.xy[n] - group_ref[group[n]]) / scale
                rows += [2 * n, 2 * n, 2 * n + 1, 2 * n + 1]
                cols += [d0, d0 + 2, d0 + 1, d0 + 2]
                vals += [1.0, -dv, 1.0, du]
        self.ndof = dof
        self.N = sp.csr_matrix((vals, (rows, cols)), shape=(2 * nn, dof))  # node displacement = N @ freedoms
        self.group = group
        # loads, scaled
        fmax = max((math.hypot(*f) for loads in self.case_loads for _, f in loads), default=0.0)
        if fmax <= 0:
            raise GrowError("grow: the brief has no load")
        self.fscale = fmax
        self.F = np.zeros((len(self.case_loads), dof))
        nodal = np.zeros((len(self.case_loads), nn, 2))
        for c, loads in enumerate(self.case_loads):
            for p, f in loads:
                nodal[c, index[p]] += np.asarray(f) / fmax
            self.F[c] = self.N.T @ nodal[c].reshape(-1)
        # the loads averaged over the symmetry (equal to them but for the brief's own round-off): the symmetric
        # programme's right-hand side
        even = np.zeros_like(nodal)
        for m, perm, cp in zip(self.maps, self.perms, self.case_perms):
            even += nodal[list(cp)][:, perm] @ m.matrix
        self.F_even = np.array([self.N.T @ e.reshape(-1) for e in even / len(self.maps)]).reshape(self.F.shape)
        # reactions: one column per fixed direction of a support's node, free or bounded to a contact's push
        signs = {}   # (node, axis) -> the signs its supports allow (0: either)
        for p, fixes in brief.supports:
            n = index[(float(p[0]), float(p[1]))]
            for axis, sign in _parse_fixes(fixes, p):
                signs.setdefault((n, axis), set()).add(sign)
        rcols, self.rbounds, self.rkey = [], [], []
        for (n, axis), allowed in sorted(signs.items()):
            e = np.zeros(2 * nn)
            e[2 * n + axis] = 1.0
            rcols.append(self.N.T @ e)
            # the column's r enters as B f + R r = F, so the reaction on the body is -r
            if 0 in allowed or allowed == {1, -1}:
                self.rbounds.append((None, None))
            else:
                self.rbounds.append((None, 0.0) if allowed == {1} else (0.0, None))
            self.rkey.append((n, axis))
        self.one_sided = any(b != (None, None) for b in self.rbounds)
        self.R = sp.csc_matrix(np.column_stack(rcols)) if rcols else sp.csc_matrix((dof, 0))
        chord = domain.buffer(SAGITTA * h)
        shapely.prepare(chord)
        self._candidates(rules, chord)

    def _candidates(self, rules, reach):
        xy, nn = self.xy, len(self.xy)
        i, j = np.triu_indices(nn, k=1)
        keep = (self.group[i] < 0) | (self.group[i] != self.group[j])
        i, j = i[keep], j[keep]
        d = xy[j] - xy[i]
        length = np.hypot(d[:, 0], d[:, 1])
        ok = length > self.tol
        i, j, d, length = i[ok], j[ok], d[ok], length[ok]
        if rules.directions:
            ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 180.0
            good = np.zeros(len(ang), bool)
            for allowed in rules.directions:
                diff = np.abs((ang - float(allowed) + 90.0) % 180.0 - 90.0)
                good |= diff <= 1.0 + 1e-9
            i, j, d, length = i[good], j[good], d[good], length[good]
        # through another node: the shorter pieces stand for it
        through = np.zeros(len(i), bool)
        eps = 1e-6 * self.scale
        step = max(1, 4_000_000 // max(nn, 1))
        for s in range(0, len(i), step):
            a, dd, ll = xy[i[s:s + step]], d[s:s + step], length[s:s + step]
            rel = xy[None, :, :] - a[:, None, :]                       # (m, nn, 2)
            t = (rel[..., 0] * dd[:, None, 0] + rel[..., 1] * dd[:, None, 1]) / (ll[:, None] ** 2)
            cross = (rel[..., 0] * dd[:, None, 1] - rel[..., 1] * dd[:, None, 0]) / ll[:, None]
            on = (np.abs(cross) <= eps) & (t * ll[:, None] > eps) & ((1 - t) * ll[:, None] > eps)
            through[s:s + step] = on.any(axis=1)
        i, j, d, length = i[~through], j[~through], d[~through], length[~through]
        # in the space and out of avoid
        inside = np.zeros(len(i), bool)
        for s in range(0, len(i), 50_000):
            segs = np.stack([xy[i[s:s + 50_000]], xy[j[s:s + 50_000]]], axis=1)
            inside[s:s + 50_000] = shapely.covers(reach, shapely.linestrings(segs))
        i, j, d, length = i[inside], j[inside], d[inside], length[inside]
        # whole orbits only: a candidate stays where every map of the symmetry carries it to a candidate
        nn = len(xy)
        key = i.astype(np.int64) * nn + j
        order = np.argsort(key)
        sk = key[order]
        valid = np.ones(len(i), bool)
        found = []
        for perm in self.perms[1:]:
            a, b = perm[i], perm[j]
            k = np.minimum(a, b).astype(np.int64) * nn + np.maximum(a, b)
            pos = np.clip(np.searchsorted(sk, k), 0, max(len(sk) - 1, 0))
            hit = (sk[pos] == k) if len(sk) else np.zeros(0, bool)
            valid &= hit
            found.append(order[pos])
        new = np.cumsum(valid) - 1
        i, j, d, length = i[valid], j[valid], d[valid], length[valid]
        self.images = [np.arange(len(i))] + [new[f[valid]] for f in found]
        self.orbit = np.min(np.vstack(self.images), axis=0) if len(i) else np.zeros(0, int)
        self.mi, self.mj = i, j
        self.unit = d / length[:, None]
        self.length = length / self.scale   # scaled
        self.full_length_mm = length
        # each member's allowables over the margin-free tension allowable along u (`GrowRules.at`): 1 and
        # compression / tension for every member of isotropic rules
        if rules.along is None or rules.across is None:
            self.st = np.ones(len(self.mi))
            self.sc = np.full(len(self.mi), rules.compression / rules.tension)
        else:
            ang = np.degrees(np.arctan2(self.unit[:, 1], self.unit[:, 0]))
            at = np.array([rules.at(float(a))[:2] for a in ang]).reshape(-1, 2)
            self.st, self.sc = at[:, 0] / rules.tension, at[:, 1] / rules.tension
        self.cost = 1.0 + JITTER * _jitter(self.frame, xy, self.mi, self.mj, self.h)

    def bmat(self, idx) -> sp.csr_matrix:
        """Equilibrium columns of members `idx`: freedoms x members (B f = load, tension +)."""
        m = len(idx)
        u = self.unit[idx]
        rows = np.concatenate([2 * self.mi[idx], 2 * self.mi[idx] + 1, 2 * self.mj[idx], 2 * self.mj[idx] + 1])
        cols = np.tile(np.arange(m), 4)
        vals = np.concatenate([-u[:, 0], -u[:, 1], u[:, 0], u[:, 1]])
        D = sp.csr_matrix((vals, (rows, cols)), shape=(2 * len(self.xy), m))
        return (self.N.T @ D).tocsr()

    def elongation(self, y: np.ndarray) -> np.ndarray:
        """Each candidate's elongation under the freedoms' displacements `y`."""
        disp = (self.N @ y).reshape(-1, 2)
        rel = disp[self.mj] - disp[self.mi]
        return rel[:, 0] * self.unit[:, 0] + rel[:, 1] * self.unit[:, 1]


# --- the linear programme ---------------------------------------------------------------------------------------


class _Trouble(GrowError):
    """HiGHS stopped for a reason other than infeasibility: a limit or numerical trouble."""


def _linprog(cost, problem, method):
    """HiGHS on the programme by `method`; where it stops for a reason other than solved or infeasible (numerical
    trouble on a badly scaled set), once more by the other method (dual simplex <-> interior point)."""
    res = linprog(cost, method=method, options=HIGHS, **problem)
    if res.status not in (0, 2):
        other = METHOD_CASES if method == METHOD else METHOD
        again = linprog(cost, method=other, options=HIGHS, **problem)
        if again.status in (0, 2):
            return again
    return res


def _qp(H, A, lo, hi, lb, ub, iters=QP_ITERS, start=None):
    """min 1/2 x H x subject to lo <= A x <= hi (each row an equality, lo = hi, or bounded above only) and
    lb <= x <= ub (each variable free or bounded on one side): x, or None where it does not converge.

    A primal-dual interior point method (path following, Mehrotra's predictor and corrector), its Newton systems
    solved sparse and lightly regularised (rows may repeat one another: an equilibrium row of a node no face member
    reaches is empty). An interior point keeps every symmetry of the programme to round-off at each step, where an
    active set picks among ties. (HiGHS's own QP, as scipy 1.18 ships it, came back with NaN on some of these
    programmes and cycled on others.)"""
    A = sp.csr_matrix(A)
    lo, hi, lb, ub = (np.asarray(v, float) for v in (lo, hi, lb, ub))
    m, n = A.shape
    # x = shift + sign * z: a lower bound l gives z = x - l >= 0, an upper u gives z = u - x >= 0, else free
    low, up = np.isfinite(lb), ~np.isfinite(lb) & np.isfinite(ub)
    sign = np.where(up, -1.0, 1.0)
    shift = np.where(low, lb, np.where(up, ub, 0.0))
    S = sp.diags(sign)
    eq = lo == hi
    ineq = ~eq & np.isfinite(hi)
    rhs = np.where(eq, lo, hi) - A @ shift
    AS = (A @ S).tocsr()
    k = int(ineq.sum())
    # slacks for the inequality rows: [AS  E] [z; s] = rhs, s >= 0
    E = sp.csr_matrix((np.ones(k), (np.flatnonzero(ineq), np.arange(k))), shape=(m, k))
    rows = eq | ineq
    M = sp.hstack([AS, E]).tocsr()[rows]
    b = rhs[rows]
    used = np.diff(M.indptr) > 0
    if np.abs(b[~used]).max(initial=0.0) > 0:
        return None
    M, b = M[used], b[used]
    Q = sp.block_diag([S @ sp.csr_matrix(H) @ S, sp.csr_matrix((k, k))]).tocsr()
    q = np.concatenate([S @ (sp.csr_matrix(H) @ shift), np.zeros(k)])   # the shift's linear term
    pos = np.concatenate([low | up, np.ones(k, bool)])                   # z >= 0 here, free elsewhere
    big = max(float(abs(Q).data.max(initial=0.0)), float(abs(M).data.max(initial=0.0)), 1.0)
    delta, rho = 1e-10 * big, 1e-12 * big
    if start is None:
        z = np.where(pos, 1.0, 0.0)
    else:
        # from a feasible point (the simplex's vertex), moved inside its bounds
        x = np.asarray(start, float)
        z = np.concatenate([sign * (x - shift), (np.where(eq, lo, hi) - A @ x)[ineq]])
        z = np.where(pos, np.maximum(z, 0.0), z)
        z = np.where(pos, z + START * max(float(np.abs(z).max(initial=0.0)), 1.0), z)
    w = np.where(pos, START * big, 0.0)
    y = np.zeros(len(b))
    scale_b = max(float(np.abs(b).max(initial=0.0)), 1.0)
    reg = sp.diags(np.where(pos, 0.0, delta))
    for _ in range(iters):
        rd = Q @ z + q - M.T @ y - w           # dual residual
        rp = b - M @ z                          # primal residual
        mu = float(z[pos] @ w[pos]) / max(int(pos.sum()), 1)
        size = max(scale_b, float(np.abs(z).max(initial=0.0)))
        if np.abs(rp).max(initial=0.0) <= 1e-10 * size and np.abs(rd).max(initial=0.0) <= 1e-10 * big and \
                mu <= 1e-12 * big:
            return shift + sign * z[:n]
        d = np.where(pos, w / np.where(pos, z, 1.0), 0.0)
        K = sp.bmat([[Q + sp.diags(d) + reg, -M.T], [-M, -rho * sp.identity(len(b))]], format="csc")
        try:
            lu = sp.linalg.splu(K)
        except RuntimeError:
            return None

        dz, dy, dw = _newton(lu, pos, z, w, rd, rp, 0.0)
        a_aff = min(_reach(pos, z, dz), _reach(pos, w, dw))
        mu_aff = float((z + a_aff * dz)[pos] @ (w + a_aff * dw)[pos]) / max(int(pos.sum()), 1)
        sigma = (mu_aff / mu) ** 3 if mu > 0 else 0.0
        dz, dy, dw = _newton(lu, pos, z, w, rd, rp, sigma * mu, dz * dw)
        a = 0.99 * min(_reach(pos, z, dz), _reach(pos, w, dw))
        z, y, w = z + a * dz, y + a * dy, w + a * dw
        z[pos] = np.maximum(z[pos], 1e-300)
        w[pos] = np.maximum(w[pos], 1e-300)
    return None


def _newton(lu, pos, z, w, rd, rp, sigma_mu, second=None):
    """One interior-point direction (dz, dy, dw) from the factored Newton system `lu`: the complementarity aimed at
    `sigma_mu`, less Mehrotra's second-order term `second` (the predictor's dz dw) where given."""
    comp = np.where(pos, sigma_mu - z * w, 0.0)
    if second is not None:
        comp = comp - np.where(pos, second, 0.0)
    zs = np.where(pos, z, 1.0)
    # dw = (comp - W dz) / Z folded in: (Q + D) dz - M^T dy = -rd + comp / z
    sol = lu.solve(np.concatenate([-rd + np.where(pos, comp / zs, 0.0), -rp]))
    dz, dy = sol[:len(z)], sol[len(z):]
    return dz, dy, np.where(pos, (comp - w * dz) / zs, 0.0)


def _reach(pos, v, dv) -> float:
    """The longest step (at most 1) along `dv` that keeps `v` at or above 0 where `pos`."""
    neg = pos & (dv < 0)
    return min(1.0, float((-v[neg] / dv[neg]).min(initial=np.inf)))


def _tie_break(res, cost, A_eq, b_eq, A_ub, b_ub, bounds, volume, forced) -> np.ndarray:
    """The unique layout among the least-volume ones (spec §5b): over the programme's optimal face (the variables
    whose reduced cost in `res` passes `FACE_TOL` are zero in every optimum, and are held so), with the volume kept
    within `TIE` of the least, the least sum of squared member volumes (`volume` @ x, each member's) plus `TIE_EPS`
    of each force variable (`forced`) squared: strictly convex, so one optimum, which inherits every symmetry of the
    programme. Skipped (a small LP shows no variable at a bound can leave it) where the face is the one point `res.x`;
    else `_qp`, and where that fails or comes back off the programme, the simplex's own vertex `res.x`."""
    x0 = np.asarray(res.x, float)
    best = float(res.fun)
    lb = np.array([-np.inf if b[0] is None else b[0] for b in bounds], float)
    ub = np.array([np.inf if b[1] is None else b[1] for b in bounds], float)
    d = np.asarray(res.lower.marginals, float)
    top = max(float(np.abs(cost).max(initial=0.0)), 1e-300)
    on = ~((lb == 0) & np.isinf(ub) & (d > FACE_TOL * top))
    cols = np.flatnonzero(on)
    rows, lo, hi = [A_eq[:, cols]], [b_eq], [b_eq]
    if A_ub is not None:
        rows.append(A_ub[:, cols])
        lo.append(np.full(A_ub.shape[0], -np.inf))
        hi.append(b_ub)
    # x0 is a basic optimum: its variables off their bounds have independent columns. Where none of the face's
    # variables at a bound can leave it while the volume stays least (a small LP), the face is the one point x0
    size = max(float(np.abs(x0).max(initial=0.0)), 1e-300)
    xc, lc, uc = x0[cols], lb[cols], ub[cols]
    at_low, at_up = xc - lc <= 1e-12 * size, uc - xc <= 1e-12 * size
    if not (at_low | at_up).any():
        return x0
    A_face = sp.vstack(rows[:1] + [sp.csr_matrix(cost[cols].reshape(1, -1))] + rows[1:]).tocsr()
    test = linprog(np.where(at_low, -1.0, 0.0) + np.where(at_up & ~at_low, 1.0, 0.0), method=METHOD, options=HIGHS,
                   A_eq=rows[0], b_eq=b_eq, bounds=list(zip(np.where(np.isfinite(lc), lc, None),
                                                            np.where(np.isfinite(uc), uc, None))),
                   A_ub=A_face[len(b_eq):], b_ub=np.concatenate([[best * (1 + 1e-12) + 1e-300]] + hi[1:]))
    if test.status == 0:
        move = np.where(at_low, test.x - lc, 0.0) + np.where(at_up & ~at_low, uc - test.x, 0.0)
        if float(move.max(initial=0.0)) <= 1e-7 * size:
            return x0
    V = volume[:, cols]
    w = float(np.abs(volume.data).max(initial=1.0))
    H = (2 * (V.T @ V) + sp.diags(np.where(forced[cols], 2 * TIE_EPS * w * w, 2e-12 * w * w))).tocsc()
    rows.append(sp.csr_matrix(cost[cols].reshape(1, -1)))
    lo.append([-np.inf])
    hi.append([best * (1 + TIE)])
    x = _qp(H, sp.vstack(rows).tocsr(), np.concatenate(lo), np.concatenate(hi), lb[cols], ub[cols], start=x0[cols])
    if x is None:
        return x0
    full = np.zeros(len(x0))
    full[cols] = np.clip(x, lb[cols], ub[cols])
    scale = max(float(np.abs(b_eq).max(initial=0.0)), float(np.abs(full).max(initial=0.0)), 1.0)
    if np.abs(A_eq @ full - b_eq).max(initial=0.0) > 1e-8 * scale or cost @ full > best * (1 + 1e-7) + 1e-12 or \
            (A_ub is not None and (A_ub @ full - b_ub).max(initial=0.0) > 1e-8 * scale):
        return x0
    return full


def _solved(res) -> bool:
    """True when solved, False when infeasible (status 2); any other status (1 a limit, 3 unbounded, 4 numerical
    trouble) raises `_Trouble` naming it: the brief is not shown infeasible."""
    if res.status == 0:
        return True
    if res.status == 2:
        return False
    what = {1: "hit an iteration or time limit", 3: "found the programme unbounded",
            4: "ran into numerical trouble"}.get(res.status, "stopped")
    raise _Trouble(f"grow: the layout's linear programme {what} (HiGHS status {res.status}: {res.message}); this "
                   "does not show the brief infeasible: try another spacing")


class _Programme:
    """Least volume over the ground structure, all cases at once, in scaled units (the rules' tension allowable 1;
    each member's own allowables `g.st`, `g.sc` in those units)."""

    def __init__(self, g: _Ground, cases=None):
        self.g = g
        self.F = g.F if cases is None else g.F[list(cases)]
        self.cases = len(self.F)

    def solve(self, idx, weight=None, unique=True, tie=True):
        """(areas, forces cases x members, duals cases x freedoms) on members `idx`, or None when infeasible; each
        member's cost is its length times `weight` (1 by default) and its jitter (`g.cost`).

        Per case each force splits into tension t >= 0 and compression c >= 0 (f = t - c). One case: minimise
        sum L (t / st + c / sc) with B (t - c) + R r = F. Several: an area a per member with t / st + c / sc <= a in
        every case, minimise sum L a (st, sc each member's allowables). The duals of equilibrium are the virtual
        displacements member adding reads.

        `unique` (spec §5b): the answer is the brief's, not the solver's. Where the brief has a symmetry and `idx`
        holds whole orbits, the programme is solved over the symmetric layouts only (one variable per orbit of the
        forces, `_reduction`): every least-volume programme with a symmetry has a symmetric optimum, and its vertex
        is a sparse one, a few whole orbits. The jitter breaks the ties that are not symmetries, and what is left of
        the least volume's degeneracy goes to `_tie_break` (least sum of squared member volumes): one answer, whatever
        vertex the simplex reached. The duals are then the symmetric programme's (member adding reads the plain
        programme's, `unique=False`). `tie=False` skips the tie-break (the jittered symmetric vertex stands: the
        fewer-members heuristic's inner re-solves, whose answers only steer it)."""
        g, C, n = self.g, self.cases, len(idx)
        nr = g.R.shape[1]
        B = g.bmat(idx)
        plain = g.length[idx]
        L = plain * getattr(g, "cost", np.ones(len(g.length)))[idx]
        L = L if weight is None else L * weight
        st, sc = g.st[idx], g.sc[idx]
        if C == 1:
            A_eq = sp.hstack([B, -B, g.R]).tocsr()
            cost = np.concatenate([L / st, L / sc, np.zeros(nr)])
            bounds = [(0, None)] * (2 * n) + g.rbounds
            A_ub = b_ub = None
            volume = sp.hstack([sp.diags(plain / st), sp.diags(plain / sc), sp.csr_matrix((n, nr))]).tocsr()
            forced = np.concatenate([np.ones(2 * n, bool), np.zeros(nr, bool)])
            starts = [0]
        else:
            # variables: a (n), then per case t (n), c (n), r (nr)
            width = n + C * (2 * n + nr)
            eq, ub = [], []
            eye, over_t, over_c = sp.identity(n, format="csr"), sp.diags(1.0 / st, format="csr"), \
                sp.diags(1.0 / sc, format="csr")
            starts = [n + k * (2 * n + nr) for k in range(C)]
            for col in starts:
                eq.append(sp.hstack([sp.csr_matrix((g.ndof, col)), B, -B, g.R,
                                     sp.csr_matrix((g.ndof, width - col - 2 * n - nr))]))
                ub.append(sp.hstack([-eye, sp.csr_matrix((n, col - n)), over_t, over_c,
                                     sp.csr_matrix((n, width - col - 2 * n))]))
            # a case's forces cost a `JITTER` of their own volume: a case that does not govern a member leaves its
            # force free within the area, and this picks one way, the brief's, through that freedom
            spare = np.concatenate([JITTER * L / st, JITTER * L / sc, np.zeros(nr)])
            cost = np.concatenate([L, np.tile(spare, C)])
            bounds = [(0, None)] * n
            for _ in range(C):
                bounds += [(0, None)] * (2 * n) + g.rbounds
            A_ub, A_eq, b_ub = sp.vstack(ub).tocsr(), sp.vstack(eq).tocsr(), np.zeros(C * n)
            volume = sp.hstack([sp.diags(plain), sp.csr_matrix((n, width - n))]).tocsr()
            forced = np.ones(width, bool)
            forced[:n] = False
            for col in starts:
                forced[col + 2 * n:col + 2 * n + nr] = False
        P = self._reduction(idx, starts, nr) if unique else None
        b_eq = (g.F_even if P is not None else self.F).reshape(-1)
        if P is not None:
            # one variable per orbit; the reactions stay as they are
            cost, A_eq = P.T @ cost, (A_eq @ P).tocsr()
            A_ub = (A_ub @ P).tocsr() if A_ub is not None else None
            volume, forced = (volume @ P).tocsr(), (abs(P).T @ forced.astype(float)) > 0
            full_bounds, bounds = bounds, [None] * P.shape[1]
            for v, k in zip(*P.nonzero()):
                bounds[k] = full_bounds[v]
        problem = {"A_eq": A_eq, "b_eq": b_eq, "bounds": bounds}
        if A_ub is not None:
            problem.update(A_ub=A_ub, b_ub=b_ub)
        res = _linprog(cost, problem, METHOD if C == 1 else METHOD_CASES)
        if not _solved(res):
            if P is None:
                return None
            return self.solve(idx, weight, unique=False)   # the symmetric programme refused: (round-off) the plain one
        x = res.x
        if unique and tie:
            x = _tie_break(res, cost, A_eq, b_eq, A_ub, b_ub, bounds, volume, forced)
        if P is not None:
            x = P @ x
        forces = np.empty((C, n))
        for k, col in enumerate(starts):
            forces[k] = x[col:col + n] - x[col + n:col + 2 * n]
        duals = np.asarray(res.eqlin.marginals).reshape(C, g.ndof)
        return _areas(self, idx, forces), forces, duals

    def _reduction(self, idx, starts, nr):
        """The symmetric programme's variables (spec §5b): a sparse 0/1 matrix P, full variables x = P y. A member's
        area (several cases) has one variable per orbit of members; a case's tension and compression one per orbit
        of (case, member) pairs (a map carries case c's member m to case g c's member g m); each reaction its own.
        None where the brief has no symmetry, `idx` is not whole orbits or the programme holds only some cases."""
        g = self.g
        images = getattr(g, "images", None)
        if not images or len(images) < 2 or self.cases != len(g.F):
            return None
        n, C = len(idx), self.cases
        pos = np.full(len(g.mi), -1)
        pos[idx] = np.arange(n)
        img = []
        for im in images:
            k = pos[im[idx]]
            if (k < 0).any():
                return None
            img.append(k)
        width = (n if C > 1 else 0) + C * (2 * n + nr)
        cls = np.arange(width)
        if C > 1:
            cls[:n] = np.min(np.vstack(img), axis=0)
        ids = np.full(C * n, C * n)
        for k, cp in zip(img, g.case_perms):
            for c in range(C):
                np.minimum.at(ids, c * n + np.arange(n), cp[c] * n + k)
        for half in (0, 1):
            # a pair's class: its orbit's least (case, member) pair, in that case's block
            for c, col in enumerate(starts):
                least = ids[c * n:(c + 1) * n]
                lc, lm = least // n, least % n
                cls[col + half * n:col + (half + 1) * n] = np.asarray(starts)[lc] + half * n + lm
        _, col_of = np.unique(cls, return_inverse=True)
        return sp.csr_matrix((np.ones(width), (np.arange(width), col_of)), shape=(width, col_of.max() + 1))

    def solve_adding(self, unique=True):
        """The optimum over every candidate: directly at most `DIRECT_LIMIT`, else by member adding, which adds
        whole orbits of the brief's symmetry (its working set stays symmetric); the last set solved `unique`."""
        g = self.g
        total = len(g.mi)
        everything = np.arange(total)
        if total <= DIRECT_LIMIT:
            out = self.solve(everything, unique=unique)
            if out is None:
                self._name_unreachable()
            return everything, out[1]
        out = None
        short = 1.5 * math.sqrt(2) * g.h / g.scale * (1 + 1e-9)   # a node's grid neighbours, diagonals included
        if self.cases > 1:
            # start from the members carrying force in each case's own optimum (each found fast by its own member
            # adding) and the short members round every node: together they carry every case, the short ones give
            # the duals a connected ground to read, and the joint optimum mostly reuses the cases' members. (Each
            # case's whole working set, as before, made a joint programme twice the size for the same optimum.)
            seed = [everything[g.length <= short]]
            for c in range(self.cases):
                idx, f = _Programme(g, (c,)).solve_adding(unique=False)
                mag = np.abs(f[0])
                seed.append(idx[mag > 1e-9 * max(float(mag.max(initial=0.0)), 1e-300)])
            chosen = _whole(g, np.unique(np.concatenate(seed)))
            out = self.solve(chosen, unique=False)
        radius = short
        while out is None:
            chosen = everything[g.length <= radius]
            out = self.solve(chosen, unique=False) if len(chosen) else None
            if out is not None:
                break
            if len(chosen) == total:
                self._name_unreachable()
            radius *= 2
        limit = max(50, total // 20)
        best, still = math.inf, 0
        for self.rounds in range(200):
            areas, forces, duals = out
            volume = float(g.length[chosen] @ areas)
            if volume < best * (1 - ADD_TOL):
                best, still = volume, 0
            else:
                still += 1
            if still >= ADD_STALL:
                return chosen, (self.solve(chosen)[1] if unique else forces)
            crit = np.zeros(total)
            for c in range(self.cases):
                e = g.elongation(duals[c])
                crit += g.st * np.maximum(e, 0.0) + g.sc * np.maximum(-e, 0.0)
            crit /= g.length
            member = np.zeros(total, bool)
            member[chosen] = True
            viol = np.flatnonzero(~member & (crit > 1.0 + ADD_TOL))
            if len(viol) == 0:
                return chosen, (self.solve(chosen)[1] if unique else forces)
            order = np.lexsort((viol, -crit[viol]))[:max(limit, len(chosen) // 10)]
            chosen = _whole(g, np.sort(np.concatenate([chosen, viol[order]])))
            out = self.solve(chosen, unique=False)
        raise GrowError("grow: member adding did not converge")  # pragma: no cover

    def _name_unreachable(self):
        """Raise naming the first load whose force no member set inside the space can balance."""
        g = self.g
        A = sp.hstack([g.bmat(np.arange(len(g.mi))), g.R]).tocsr()
        M = (A @ A.T).toarray()
        w, vecs = np.linalg.eigh(M)
        null = vecs[:, w <= 1e-10 * max(float(w.max(initial=0.0)), 1.0)]
        nn = len(g.xy)
        for loads in g.case_loads:
            for p, f in loads:
                if math.hypot(*f) == 0:
                    continue
                n = g.point_index[p]
                node = np.zeros(2 * nn)
                node[2 * n], node[2 * n + 1] = f[0] / g.fscale, f[1] / g.fscale
                load = g.N.T @ node
                if np.linalg.norm(null.T @ load) > 1e-6 * np.linalg.norm(load):
                    raise GrowError(f"grow: no member inside the space can carry the load at ({p[0]:g}, {p[1]:g})")
        points = ", ".join(f"({p[0]:g}, {p[1]:g})" for loads in g.case_loads for p, _ in loads)
        if g.one_sided:
            raise GrowError(f"grow: no member inside the space can carry the loads at {points} with the supports' "
                            "one-sided contacts only pushing")
        raise GrowError(f"grow: no member inside the space can carry the loads at {points} together")


# --- clean-up, merging, sizing ----------------------------------------------------------------------------------


def _whole(g, idx):
    """Members `idx` with the rest of their orbits under the brief's symmetry, sorted."""
    orbit = getattr(g, "orbit", None)
    if orbit is None or not len(idx):
        return idx
    return np.flatnonzero(np.isin(orbit, orbit[idx]))


def _by_orbit(g, idx, values, how):
    """`values` over members `idx`, each replaced by `how` (np.maximum or np.add, then a mean) over its orbit's
    members among `idx`."""
    orbit = getattr(g, "orbit", None)
    if orbit is None or not len(idx):
        return values
    _, inv = np.unique(orbit[idx], return_inverse=True)
    if how == "mean":
        sums = np.zeros(inv.max() + 1)
        np.add.at(sums, inv, values)
        return (sums / np.bincount(inv))[inv]
    if values.dtype == bool:
        out = np.zeros(inv.max() + 1, bool)
        np.logical_or.at(out, inv, values)
    else:
        out = np.full(inv.max() + 1, -np.inf)
        np.maximum.at(out, inv, values)
    return out[inv]


def _areas(lp: _Programme, idx, forces) -> np.ndarray:
    """Each of members `idx`'s area in scaled units (tension allowable 1): its worst case's."""
    g = lp.g
    return (np.maximum(forces, 0.0) / g.st[idx] + np.maximum(-forces, 0.0) / g.sc[idx]).max(axis=0)


def _fewer(lp: _Programme, chosen, forces, least: float):
    """Fewer, larger members where `min_member` makes many thin ones heavy. The sized volume, sum L max(a, least), is
    not linear (every member used costs at least its least area), so it is approached by re-solving with each member's
    cost per unit area weighted by its last area (reweighted L1, Candes, Wakin and Boyd 2008): two schedules, a
    continuation 1 + exp(-a / (d least)) / d over `FEWER_STEPS` widths d and a fixed 1 + K least / (a + EPS least)
    (`FEWER_FIXED`), each over every candidate (several cases: those joining two of the nodes the plain optimum uses),
    keeping the member set whose sized volume is least. Skipped where the plain optimum's sized volume is within 1% of
    its plastic volume (min_member barely binds)."""
    if least <= 0 or len(chosen) == 0:
        return chosen, forces
    g = lp.g

    def sized(idx, f):
        return float((g.length[idx] * np.maximum(_areas(lp, idx, f), least)).sum())

    a0 = _by_orbit(g, chosen, _areas(lp, chosen, forces), "mean")
    used = a0 > 1e-6 * a0.max()
    start = sized(chosen[used], forces[:, used])
    best = (start, chosen[used], forces[:, used])
    if best[0] <= 1.01 * float((g.length[chosen] * a0).sum()):
        return chosen, forces
    pool = chosen
    if lp.cases > 1:
        # several cases solve slowly: only the candidates among the nodes the plain optimum uses (may drop a node,
        # never add one)
        nodes = np.zeros(len(g.xy), bool)
        nodes[g.mi[chosen[used]]] = nodes[g.mj[chosen[used]]] = True
        inner = nodes[g.mi[chosen]] & nodes[g.mj[chosen]]
        pool, a0 = chosen[inner], a0[inner]
    k, eps, rounds = FEWER_FIXED
    schedules = ([lambda a, d=d: 1.0 + np.exp(-a / (d * least)) / d for d in FEWER_STEPS],
                 [lambda a: 1.0 + k * least / (a + eps * least)] * rounds)
    for schedule in schedules:
        a = a0
        for weight in schedule:
            try:
                out = lp.solve(pool, weight(a), tie=False)
            except _Trouble:
                out = None
            if out is None:
                break
            a = _by_orbit(g, pool, _areas(lp, pool, out[1]), "mean")
            now = a > 1e-6 * a.max()
            vol = sized(pool[now], out[1][:, now])
            if vol < best[0] * (1 - 1e-9):
                best = (vol, pool[now], out[1][:, now])
    # the plain least volume on the set found: forces in equilibrium, unweighted; kept only where its own sized
    # volume beats the plain start's (the unweighted re-solve may spread force back onto members at their least
    # width), else (or where it cannot hold the loads) the plain optimum stands
    try:
        out = lp.solve(best[1])
    except _Trouble:
        out = None
    if out is None:
        return chosen, forces
    now = _by_orbit(g, best[1], _areas(lp, best[1], out[1]), "mean") > 0
    if sized(best[1][now], out[1][:, now]) < start * (1 - 1e-9):
        return best[1], out[1]
    return chosen, forces


def _clean(lp: _Programme, chosen, forces):
    """Drop members under `DROP` of their case's largest force in every case, re-solving until none drops. Where the
    re-solve cannot hold equilibrium (a small load needs its small member), a smaller fraction is tried, down to the
    members carrying nothing. A re-solve that needs more than `DROP_COST` more plastic volume (the rest can hold the
    loads only as a near-mechanism, with large forces) is refused the same way."""
    g = lp.g
    # against the volume before clean-up began, so rounds cannot compound DROP_COST
    volume = float(g.length[chosen] @ _areas(lp, chosen, forces)) if len(chosen) else 0.0
    for _ in range(20):
        mag = np.abs(forces)
        if not mag.size:
            return chosen, forces
        top = np.maximum(mag.max(axis=1, keepdims=True), 1e-300)
        for frac in (DROP, 1e-3, 1e-4, 1e-6, 1e-9):
            big = _by_orbit(g, chosen, (mag >= frac * top).any(axis=0), "any")
            if big.all():
                continue
            try:
                out = lp.solve(chosen[big])
            except _Trouble:
                out = None
            if out is not None and float(g.length[chosen[big]] @ _areas(lp, chosen[big], out[1])) <= \
                    volume * (1 + DROP_COST):
                chosen, forces = chosen[big], out[1]
                break
        else:
            return chosen, forces
    return chosen, forces


def _merge(g: _Ground, pairs):
    """Merge chains of collinear members through nodes with only those two members and no load, support or keep."""
    pinned = set(g.point_index.values()) | set(np.flatnonzero(g.group >= 0).tolist())
    pairs = list(pairs)
    changed = True
    while changed:
        changed = False
        at = {}
        for k, (i, j, _) in enumerate(pairs):
            at.setdefault(i, []).append(k)
            at.setdefault(j, []).append(k)
        for node in sorted(at):
            ks = at[node]
            if len(ks) != 2 or node in pinned:
                continue
            (i1, j1, f1), (i2, j2, f2) = pairs[ks[0]], pairs[ks[1]]
            o1 = j1 if i1 == node else i1
            o2 = j2 if i2 == node else i2
            d1, d2 = g.xy[o1] - g.xy[node], g.xy[o2] - g.xy[node]
            n1, n2 = np.hypot(*d1), np.hypot(*d2)
            if abs(d1[0] * d2[1] - d1[1] * d2[0]) / (n1 * n2) > 1e-9 or np.dot(d1, d2) >= 0:
                continue
            merged = (min(o1, o2), max(o1, o2), (f1 + f2) / 2)
            pairs = [p for k, p in enumerate(pairs) if k not in ks] + [merged]
            changed = True
            break
    return pairs


def _quantised(x: float, exp: int) -> float:
    """`x` rounded to a multiple of 10^exp (an exact decimal, the same however the solvers' round-off fell)."""
    n = round(x * 10.0 ** -exp)
    return float(f"{n}e{exp}") if n else 0.0


def _equilibrium(g: _Ground, pairs):
    """The members' forces polished to equilibrium (the reactions first fitted to the forces, then each case's
    least-squares correction, the smallest that closes it: the programme's tolerance matters where near-collinear
    members carry large forces; a direction below `POLISH_RCOND` is left, else a node whose members are collinear to
    1e-10 would flip their forces to close round-off) and rounded to `DIGITS` digits of the largest load; per case
    the reactions on the body, {(node, axis): N}, rounded too; and the worst residual of the rounded forces over the
    cases (N)."""
    nn = len(g.xy)
    rows, cols, vals = [], [], []
    for k, (i, j, _) in enumerate(pairs):
        d = g.xy[j] - g.xy[i]
        u = d / np.hypot(*d)
        rows += [2 * i, 2 * i + 1, 2 * j, 2 * j + 1]
        cols += [k] * 4
        vals += [-u[0], -u[1], u[0], u[1]]
    D = sp.csr_matrix((vals, (rows, cols)), shape=(2 * nn, len(pairs)))
    A = np.hstack([(g.N.T @ D).toarray(), g.R.toarray()])
    n = len(pairs)
    forces = np.array([p[2] for p in pairs]).reshape(n, len(g.F)) / g.fscale
    Rd = g.R.toarray()
    out = np.empty_like(forces)
    # one step for every force: DIGITS digits of the largest load (a near-mechanism's forces, far above the load,
    # rounded to their own digits would leave a residual far above the load's)
    exp = math.floor(math.log10(g.fscale)) - DIGITS + 1
    worst, reactions = 0.0, []
    for c in range(len(g.F)):
        r = np.zeros(Rd.shape[1])
        if Rd.shape[1] and g.one_sided:  # a contact's reaction kept to its sign (several supports on one keep
            # leave the reactions indeterminate, and the plain least squares would pick a pull)
            lo = [-np.inf if b[0] is None else b[0] for b in g.rbounds]
            hi = [np.inf if b[1] is None else b[1] for b in g.rbounds]
            r = lsq_linear(Rd, g.F[c] - A[:, :n] @ forces[:, c], bounds=(lo, hi), method="bvls").x
        elif Rd.shape[1]:
            r, *_ = np.linalg.lstsq(Rd, g.F[c] - A[:, :n] @ forces[:, c], rcond=None)
        x = np.concatenate([forces[:, c], r])
        for _ in range(2):
            fix, *_ = np.linalg.lstsq(A, g.F[c] - A @ x, rcond=POLISH_RCOND)
            x = x + fix
        newtons = np.array([_quantised(v * g.fscale, exp) for v in x])
        out[:, c] = newtons[:n]
        reactions.append({key: -float(v) for key, v in zip(g.rkey, newtons[n:])})
        worst = max(worst, float(np.abs(g.F[c] - A @ (newtons / g.fscale)).max(initial=0.0)) * g.fscale)
    return [(i, j, out[k]) for k, (i, j, _) in enumerate(pairs)], reactions, worst


def _width(f, length, t, sig_t, sig_c, margin, modulus, rules: GrowRules, name: str = "") -> float:
    tension = float(np.maximum(f, 0.0).max(initial=0.0))
    compression = float(np.maximum(-f, 0.0).max(initial=0.0))
    area = max(tension / sig_t, compression / sig_c)
    w = max(area / t, rules.min_member)
    if compression > 0:
        # pin-ended strip, Euler: P = pi^2 E I / L^2 with I = min(w t^3, t w^3) / 12, at margin x compression
        need = 12 * margin * compression * length ** 2 / (math.pi ** 2 * modulus)
        thin = (need / t) ** (1 / 3)       # in-plane bending governs while w < t
        w = max(w, thin if thin <= t else need / t ** 3)
    if rules.sizes:
        bigger = sorted(s for s in rules.sizes if s >= w - 1e-12)
        if not bigger:
            raise GrowError(f"grow: the member {name} needs a width of {w:.4g}mm, over the largest size "
                            f"{max(rules.sizes):g}mm; add a larger size, thicken the body or ease the loads")
        w = float(bigger[0])
    return float(w)
