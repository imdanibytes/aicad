"""A grown body's layout (grown bodies spec §4): the least-weight members that carry a brief's loads to its supports
inside its space, sized by the process's rules. Pure Python: never imports OCP or `aicad.kernel`.

Plane coordinates (u, v) in mm, forces in N, stresses in MPa.

The method, in order:

1. **Ground structure.** Nodes: every load and support point, samples along each keep's boundary, samples along the
   boundary of the space minus avoid (sharp corners first), then a grid filling it. The spacing is the larger of
   `rules.min_member` and what gives about `TARGET_NODES` grid nodes (`layout(spacing=)` overrides it). Nodes closer
   than `MERGE` x spacing to one already kept are dropped (loads and supports never). A keep acts rigid: its nodes
   (its boundary samples, and the load and support points on or in it) share one rigid body's three freedoms, so
   force passes through a keep at no cost (unconservative for a thin keep, which would bend: the solid FEA step,
   step B, checks the drawn body with the keep's real stiffness; a carry-over). Candidates join every node pair whose straight segment lies in the space
   and out of avoid, lies along an allowed direction (`rules.directions`, to 1deg), passes through no other node (the
   shorter pieces stand for it) and does not join two nodes of one keep. "In the space and out of avoid" is to
   `SAGITTA` x the spacing: a chord between two samples of a curved boundary (a bore) strays across it by its
   sagitta, and without that allowance no member could follow a bore.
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
   criterion by more than `ADD_TOL` (largest first), until none does or `ADD_STALL` rounds in a row gain nothing
   (degenerate duals can keep naming members that do not lower the volume).
3. **Fewer members** where `min_member` binds: a member thinner than it costs its least area, so the sized volume is
   not linear; reweighted re-solves (`_fewer`) trade many thin members for fewer, keeping the set with the least sized
   volume. A heuristic: the result is a good layout, not a proven optimum, once min_member binds.
4. **Clean-up.** A member under `DROP` of its case's largest force in every case is dropped, and the layout re-solved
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

import numpy as np
import scipy.sparse as sp
import shapely
from scipy.optimize import linprog, lsq_linear
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import Brief2D, GrownMember, GrowError, GrowRules, Layout
from aicad.errors import AicadError

TARGET_NODES = 300      # about this many grid nodes fill the space, unless min_member asks for fewer
DIRECT_LIMIT = 4000     # above this many candidates, member adding
DROP = 0.01             # members under this fraction of their case's largest force are dropped
DROP_COST = 0.02        # unless the rest then needs this much more plastic volume
MERGE = 0.35            # nodes closer than this times the spacing merge into the earlier one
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
    g = _Ground(brief, rules, domain, keeps, h, scale, tol)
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


def _ring_samples(ring, h: float) -> list:
    """A ring's sharp corners, then points every about `h` along it."""
    coords = np.asarray(ring.coords)[:-1]
    out = []
    n = len(coords)
    for k in range(n):
        p0, p1, p2 = coords[k - 1], coords[k], coords[(k + 1) % n]
        d1, d2 = p1 - p0, p2 - p1
        n1, n2 = np.hypot(*d1), np.hypot(*d2)
        if n1 == 0 or n2 == 0:
            continue
        c = float(np.clip(np.dot(d1, d2) / (n1 * n2), -1.0, 1.0))
        if math.degrees(math.acos(c)) > CORNER_DEG:
            out.append((float(p1[0]), float(p1[1])))
    length = ring.length
    count = max(3, math.ceil(length / h - 1e-9))
    for k in range(count):
        p = ring.interpolate(k * length / count)
        out.append((float(p.x), float(p.y)))
    return out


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

    def __init__(self, brief, rules, domain, keeps, h, scale, tol):
        self.scale, self.h, self.tol = scale, h, tol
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
        # 2.-4. keep boundaries, the domain's boundary, the grid: dropped when near a kept node
        grid = _Hash(MERGE * h)
        for p in points:
            grid.add(p)
        inside_keep = [k.buffer(-tol) for k in keeps]
        for k in keeps:
            for ring in _rings(k):
                for p in _ring_samples(ring, h):
                    if reach.covers(Point(p)) and not grid.near(p):
                        grid.add(p)
                        points.append(p)

        def free(p):
            return not any(k.contains(Point(p)) for k in inside_keep)

        for ring in _rings(domain):
            for p in _ring_samples(ring, h):
                if free(p) and not grid.near(p):
                    grid.add(p)
                    points.append(p)
        minx, miny, maxx, maxy = domain.bounds
        nx, ny = int((maxx - minx) / h), int((maxy - miny) / h)
        us = minx + ((maxx - minx) - nx * h) / 2 + h * np.arange(nx + 1)
        vs = miny + ((maxy - miny) - ny * h) / 2 + h * np.arange(ny + 1)
        gu, gv = np.meshgrid(us, vs)
        cand = np.column_stack([gu.ravel(), gv.ravel()])
        inside = shapely.covers(reach, shapely.points(cand)) if len(cand) else np.zeros(0, bool)
        for p in cand[inside]:
            p = (float(p[0]), float(p[1]))
            if free(p) and not grid.near(p):
                grid.add(p)
                points.append(p)
        self.xy = np.asarray(points, dtype=float)
        nn = len(points)
        self.point_index = index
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
        for c, loads in enumerate(self.case_loads):
            node = np.zeros(2 * nn)
            for p, f in loads:
                n = index[p]
                node[2 * n] += f[0] / fmax
                node[2 * n + 1] += f[1] / fmax
            self.F[c] = self.N.T @ node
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
        self.mi, self.mj = i[inside], j[inside]
        d, length = d[inside], length[inside]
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


class _Hash:
    """Points in square cells of side `r`: is a point within `r` of one added?"""

    def __init__(self, r: float):
        self.r, self.cells = r, {}

    def _key(self, p):
        return (math.floor(p[0] / self.r), math.floor(p[1] / self.r))

    def add(self, p):
        self.cells.setdefault(self._key(p), []).append(p)

    def near(self, p) -> bool:
        ku, kv = self._key(p)
        for a in (ku - 1, ku, ku + 1):
            for b in (kv - 1, kv, kv + 1):
                for q in self.cells.get((a, b), ()):
                    if math.dist(p, q) < self.r:
                        return True
        return False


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

    def solve(self, idx, weight=None):
        """(areas, forces cases x members, duals cases x freedoms) on members `idx`, or None when infeasible; each
        member's cost is its length times `weight` (1 by default).

        Per case each force splits into tension t >= 0 and compression c >= 0 (f = t - c). One case: minimise
        sum L (t / st + c / sc) with B (t - c) + R r = F. Several: an area a per member with t / st + c / sc <= a in
        every case, minimise sum L a (st, sc each member's allowables). The duals of equilibrium are the virtual displacements member adding reads."""
        g, C, n = self.g, self.cases, len(idx)
        nr = g.R.shape[1]
        B = g.bmat(idx)
        L = g.length[idx] if weight is None else g.length[idx] * weight
        st, sc = g.st[idx], g.sc[idx]
        if C == 1:
            A_eq = sp.hstack([B, -B, g.R]).tocsr()
            cost = np.concatenate([L / st, L / sc, np.zeros(nr)])
            bounds = [(0, None)] * (2 * n) + g.rbounds
            res = _linprog(cost, dict(A_eq=A_eq, b_eq=self.F[0], bounds=bounds), METHOD)
            if not _solved(res):
                return None
            t, c = res.x[:n], res.x[n:2 * n]
            return t / st + c / sc, (t - c)[None, :], np.asarray(res.eqlin.marginals)[None, :]
        # variables: a (n), then per case t (n), c (n), r (nr)
        width = n + C * (2 * n + nr)
        eq, ub = [], []
        eye, over_t, over_c = sp.identity(n, format="csr"), sp.diags(1.0 / st, format="csr"), sp.diags(1.0 / sc,
                                                                                                      format="csr")
        for k in range(C):
            col = n + k * (2 * n + nr)
            blocks = [sp.csr_matrix((g.ndof, col)), B, -B, g.R, sp.csr_matrix((g.ndof, width - col - 2 * n - nr))]
            eq.append(sp.hstack(blocks))
            blocks = [-eye, sp.csr_matrix((n, col - n)), over_t, over_c,
                      sp.csr_matrix((n, width - col - 2 * n))]
            ub.append(sp.hstack(blocks))
        cost = np.concatenate([L, np.zeros(width - n)])
        bounds = [(0, None)] * n
        for _ in range(C):
            bounds += [(0, None)] * (2 * n) + g.rbounds
        res = _linprog(cost, dict(A_ub=sp.vstack(ub).tocsr(), b_ub=np.zeros(C * n), A_eq=sp.vstack(eq).tocsr(),
                                  b_eq=self.F.reshape(-1), bounds=bounds), METHOD_CASES)
        if not _solved(res):
            return None
        x = res.x
        forces = np.empty((C, n))
        for k in range(C):
            col = n + k * (2 * n + nr)
            forces[k] = x[col:col + n] - x[col + n:col + 2 * n]
        return x[:n], forces, np.asarray(res.eqlin.marginals).reshape(C, g.ndof)

    def solve_adding(self):
        """The optimum over every candidate: directly at most `DIRECT_LIMIT`, else by member adding."""
        g = self.g
        total = len(g.mi)
        everything = np.arange(total)
        if total <= DIRECT_LIMIT:
            out = self.solve(everything)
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
                idx, f = _Programme(g, (c,)).solve_adding()
                mag = np.abs(f[0])
                seed.append(idx[mag > 1e-9 * max(float(mag.max(initial=0.0)), 1e-300)])
            chosen = np.unique(np.concatenate(seed))
            out = self.solve(chosen)
        radius = short
        while out is None:
            chosen = everything[g.length <= radius]
            out = self.solve(chosen) if len(chosen) else None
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
                return chosen, forces
            crit = np.zeros(total)
            for c in range(self.cases):
                e = g.elongation(duals[c])
                crit += g.st * np.maximum(e, 0.0) + g.sc * np.maximum(-e, 0.0)
            crit /= g.length
            member = np.zeros(total, bool)
            member[chosen] = True
            viol = np.flatnonzero(~member & (crit > 1.0 + ADD_TOL))
            if len(viol) == 0:
                return chosen, forces
            order = np.lexsort((viol, -crit[viol]))[:max(limit, len(chosen) // 10)]
            chosen = np.sort(np.concatenate([chosen, viol[order]]))
            out = self.solve(chosen)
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

    a0 = _areas(lp, chosen, forces)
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
                out = lp.solve(pool, weight(a))
            except _Trouble:
                out = None
            if out is None:
                break
            a = _areas(lp, pool, out[1])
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
    now = _areas(lp, best[1], out[1]) > 0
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
            big = (mag >= frac * top).any(axis=0)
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
    members carry large forces) and rounded to `DIGITS` digits of the largest load; per case the reactions on the body,
    {(node, axis): N}, rounded too; and the worst residual of the rounded forces over the cases (N)."""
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
            fix, *_ = np.linalg.lstsq(A, g.F[c] - A @ x, rcond=None)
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
