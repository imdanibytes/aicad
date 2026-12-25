"""A grow brief's symmetry (grown bodies spec §5b): the turns and mirrors of the plane that carry a brief onto
itself (its space minus avoid, keeps, supports with the directions they push, the set of load cases and, given the
rules, their member directions and grain), found to `SYM_TOL` of its size, never declared. `layout.brief_symmetry`
reads it from a brief; the layout closes its nodes under it, evening and the forms keep it, and `grown_ok` reads a
body's departure from it. Split out of `aicad.kits.grown.kernel.layout`. Pure Python: never imports OCP."""
import math
import re
from dataclasses import dataclass

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

from aicad.kits.grown.grown_types import Brief2D, GrowError

SYM_TOL = 1e-6          # a map is a symmetry of the brief to this fraction of its size (points, forces, areas)
_FIXES = re.compile(r"(u[+-]?)?(v[+-]?)?")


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


def _parse_fixes(fixes, at) -> list:
    """A support's `fixes` as [(axis, sign)]: axis 0 u, 1 v; sign 0 either way, +1 or -1 a contact pushing only
    that way. Raises GrowError naming a string it cannot read."""
    m = _FIXES.fullmatch(fixes) if isinstance(fixes, str) and fixes else None
    if m is None:
        raise GrowError(f"grow: the support at ({float(at[0]):g}, {float(at[1]):g}) fixes {fixes!r}, which is none "
                        "of 'u', 'v', 'uv' or a signed contact 'u+', 'u-', 'v+', 'v-' (combinable, e.g. 'u+v')")
    return [(axis, {"": 0, "+": 1, "-": -1}[token[1:]]) for axis, token in enumerate(m.groups()) if token]
