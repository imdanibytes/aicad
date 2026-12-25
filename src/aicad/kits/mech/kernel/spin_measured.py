"""`mech.turns_ok(self, spin)` measured (engine spec §2.3): a rotor's whole turn by its revolved envelope.

**The envelope.** Each moving unit is meshed as placed (a copy: placed shapes are shared) and seen in its axis' (r, t)
half-plane, r the distance from the axis and t the height along it. The heights where its mesh has nodes (an extruded
or turned part's few levels, every one of its flat ends among them; at most `MAX_BANDS`, the gaps between filled to
`FILL` of its height) cut it into bands. In each band its outer radius is the largest r of the mesh's nodes in the
band and of its edges' crossings with the band's two levels: the slice of a triangle between two levels is a convex
polygon whose corners are just those points, and r is convex, so it holds its largest r at a corner. Its inner radius
is the least distance from the axis of any triangle reaching into the band (0 where a triangle meets the axis, or the
axis runs inside the solid there, `_inside`). Each band's annulus, grown by `GROW` (twice the mesh's chord sag) every
way, revolved: the stack holds the unit at every angle, for its section at any height lies between its boundary's
least and greatest r there. Conservative, never exact: a band's annulus also fills the gaps between a hub and its
blades.

**The gap.** A still unit's distance from a stack of revolved annuli is, point by point, the distance of its (r, t)
from the stack's rectangles (a revolved solid's distance is its profile's), never more than its true 3D distance. Its
mesh's triangles are boxed in (r, t) (their least r from the axis, greatest at a corner) and grown by `GROW`: a box's
distance from the rectangles is a lower bound on its triangle's. The triangles that may hold the least (their bound
below the best node's distance less `GROW` and `TOL`, or not above `clear`) are split in four, `DEPTH` times at most. A still
unit whose bound stays above `clear` is clear of the rotor at every angle: proved, the bound its distance. A still
solid holding a rotor's vertex is 0 (the rotor inside it). The still units are taken nearest first, by the boxes round
them: one whose box is clear, and farther than a unit already read, needs no mesh, for only the closest is reported.

**Faces that will not mesh.** A face OCCT leaves without triangles is missing from the mesh, so neither its rotor's
envelope nor its still unit's gap can stand for the solid: every pair with such a unit is swept instead.

**The fallback.** A pair the envelope cannot prove (a tongue inside the blade tips' circle) is swept over one period,
360/symmetry deg, the symmetry confirmed first (`_repeats`: the rotor turned by the period, cut by the rotor, and the
rotor cut by it turned, both hold no volume past `SAME` of the rotor's (a feature on one blade only, adding no vertex
of its own, is caught); else, or should the boolean fail, the whole turn). Each sample's exact distance d
(`Unit.distance`) proves the pair apart for the next (d - clear)/reach rad, reach the rotor's greatest radius (no
point of it moves faster). Near contact the steps stop shrinking at `RESOLUTION` (0.1mm of the rim's travel): such a
step is proved by both its ends, the distance between samples d0 and d1 a step of rim travel s apart never below
(d0 + d1 - s)/2, and a step that bound cannot prove is bisected, down to `FINE` (0.001mm of the rim's travel). The
first sample at clear or closer fails, naming the angle; a step still unproved at `FINE` is closer than clear by at
most `FINE`/2, and the reply says it passed to within that.

**A motor's shaft** (`Revolved.turning`, `Nema.turns_with`): its triangles are left out of the motor's still mesh,
and a fallback measures the motor less the shaft's cylinder (`nd_cut`)."""
import itertools
import math
from dataclasses import dataclass

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf
from OCP.TopAbs import TopAbs_IN, TopAbs_ON
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound

from aicad.checks import FAIL, PASS
from aicad.core.units import mm
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import solids_of, vertices_of, volume
from aicad.kernel.measure.base import check_result, unit_of, units_of
from aicad.kernel.measure.distance import Unit, midpoint, placed_unit
from aicad.kernel.nondestructive import BooleanFailed, nd_cut
from aicad.kernel.triangulate import body_mesh

DEFLECTION = 0.01  # mm: the meshes' chord sag
ANGULAR = 0.2  # rad
GROW = 2 * DEFLECTION  # mm: every box and annulus grown by this, each way (the sag, twice over)
MAX_BANDS = 400  # the most node heights taken as band levels
FILL = 1 / 200  # of the unit's height: the longest band, gaps between levels split to it
TOL = 0.01  # mm: the gap's bound refined to within this of the closest node's distance
DEPTH = 8  # the most times a triangle is split
CAP = 400_000  # the most triangles a gap refines at once
RESOLUTION = 0.1  # mm of the rim's travel: the fallback's shortest step, before bisection
FINE = 0.001  # mm of the rim's travel: the shortest step a bisection takes
SAME = 1e-6  # of the rotor's volume: the most the rotor turned one period may differ from it and still repeat
CHUNK = 4096
# a box's two triangles a side, of its corners as `itertools.product` gives them
BOX = np.array([(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4),
                (1, 3, 7), (1, 7, 5)])


@dataclass(frozen=True)
class SpinAxis:
    """A placed axis: `origin` and unit `n` (world), with `u`, `w` square to it and each other."""

    origin: np.ndarray
    n: np.ndarray
    u: np.ndarray
    w: np.ndarray

    @classmethod
    def of(cls, origin, n) -> "SpinAxis":
        n = np.asarray(n, float) / np.linalg.norm(n)
        seed = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        u = seed - n * (seed @ n)
        u /= np.linalg.norm(u)
        return cls(np.asarray(origin, float), n, u, np.cross(n, u))

    def local(self, points: np.ndarray) -> np.ndarray:
        """`points` (..., 3) world as (x, y, t): across the axis, and along it."""
        d = points - self.origin
        return np.stack([d @ self.u, d @ self.w, d @ self.n], axis=-1)

    def turn(self, degrees: float) -> gp_Trsf:
        out = gp_Trsf()
        out.SetRotation(gp_Ax1(gp_Pnt(*self.origin), gp_Dir(*self.n)), math.radians(degrees))
        return out


@dataclass(frozen=True)
class Envelope:
    """A revolved envelope: band k the annulus `rmin[k]` to `rmax[k]` from the axis, `lo[k]` to `hi[k]` along it (mm,
    grown by `GROW`)."""

    lo: np.ndarray
    hi: np.ndarray
    rmin: np.ndarray
    rmax: np.ndarray
    whole: bool = True  # every face meshed: else the envelope may miss what the missing faces bound

    @property
    def reach(self) -> float:
        return float(self.rmax.max())

    def box_gap(self, r0, r1, z0, z1) -> np.ndarray:
        """Each (r, t) box's least distance from the bands' rectangles (0 where they meet), in chunks: the bands are
        read in runs of neighbours, a run only where its own rectangle lies nearer than the nearest band found."""
        size = math.isqrt(len(self.lo) - 1) + 1
        runs = np.minimum(np.arange(math.ceil(len(self.lo) / size) * size), len(self.lo) - 1).reshape(-1, size)
        bands = [x[runs] for x in (self.rmin, self.rmax, self.lo, self.hi)]
        around = [bands[0].min(1), bands[1].max(1), bands[2].min(1), bands[3].max(1)]
        out = np.empty(len(r0))
        for k in range(0, len(r0), CHUNK):
            box = [x[k:k + CHUNK, None] for x in (r0, r1, z0, z1)]
            far = _rectangle_gap(box, around)
            first = far.argmin(axis=1)
            best = _rectangle_gap(box, [x[first] for x in bands]).min(axis=1)
            far[np.arange(len(far)), first] = np.inf
            at, run = np.nonzero(far < best[:, None])
            np.minimum.at(best, at, _rectangle_gap([x[at] for x in box], [x[run] for x in bands]).min(axis=1))
            out[k:k + CHUNK] = best
        return out

    def gap(self, r, z) -> np.ndarray:
        """Each (r, t) point's distance from the envelope (0 inside): exact for the stack of annuli."""
        return self.box_gap(r, r, z, z)

    def holds(self, r, z, tol: float = 1e-9) -> np.ndarray:
        return self.gap(r, z) <= tol


def _rectangle_gap(box, rectangle) -> np.ndarray:
    """The distance of (r, t) boxes from rectangles, each `(least r, greatest r, least t, greatest t)` arrays."""
    (r0, r1, z0, z1), (rmin, rmax, lo, hi) = box, rectangle
    return np.hypot(np.maximum(0.0, np.maximum(rmin - r1, r0 - rmax)), np.maximum(0.0, np.maximum(lo - z1, z0 - hi)))


def meshed(shape) -> tuple[np.ndarray, np.ndarray, bool]:
    """`shape`'s nodes, triangles and whether every face meshed (`body_mesh`), to `DEFLECTION`."""
    return body_mesh(shape, DEFLECTION, ANGULAR)


def _segment_gap(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Each 2D segment p-q's least distance from the origin."""
    d = q - p
    dd = (d * d).sum(-1)
    s = np.clip(-(p * d).sum(-1) / np.where(dd > 0, dd, 1.0), 0.0, 1.0)
    return np.linalg.norm(p + s[..., None] * d, axis=-1)


def least_r(tri: np.ndarray) -> np.ndarray:
    """Each triangle's (k, 3, 3: x, y, t) least distance from the axis (the t line): 0 when the axis passes through
    it (the origin inside its projection square to the axis), else its nearest edge's."""
    a, b, c = tri[:, 0, :2], tri[:, 1, :2], tri[:, 2, :2]

    def cross(p, q):
        return p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]

    area = cross(b - a, c - a)
    s1, s2, s3 = cross(b - a, -a), cross(c - b, -b), cross(a - c, -c)
    eps = 1e-12 * np.maximum(1.0, np.abs(area))
    inside = (np.abs(area) > 1e-12) & (((s1 >= -eps) & (s2 >= -eps) & (s3 >= -eps))
                                         | ((s1 <= eps) & (s2 <= eps) & (s3 <= eps)))
    edge = np.minimum(np.minimum(_segment_gap(a, b), _segment_gap(b, c)), _segment_gap(c, a))
    return np.where(inside, 0.0, edge)


def _levels(t: np.ndarray) -> np.ndarray:
    """The band levels: the nodes' heights (rounded to 1e-6mm; at most `MAX_BANDS + 1` of them, by quantile), every
    gap longer than `FILL` of the height split evenly."""
    levels = np.unique(np.round(t, 6))
    if len(levels) > MAX_BANDS + 1:
        levels = np.unique(np.concatenate([np.quantile(t, np.linspace(0, 1, MAX_BANDS + 1)), levels[[0, -1]]]))
    if len(levels) < 2:
        levels = np.array([levels[0] - GROW, levels[0] + GROW])
    longest = max((levels[-1] - levels[0]) * FILL, 1e-6)
    out = [levels[0]]
    for a, b in zip(levels[:-1], levels[1:]):
        k = max(1, math.ceil((b - a) / longest - 1e-9))
        out += [a + (b - a) * j / k for j in range(1, k + 1)]
    return np.array(out)


def envelope(shape, axis: SpinAxis, inside=None) -> Envelope:
    """`shape`'s revolved envelope about `axis` (the module docstring). `inside(points)`: whether each point (world)
    lies in `shape` (default: classified against its solids). `whole` False when a face failed to mesh."""
    nodes, tris, whole = meshed(shape)
    loc = axis.local(nodes)
    r, t = np.hypot(loc[:, 0], loc[:, 1]), loc[:, 2]
    b = _levels(t)
    nb = len(b) - 1
    rmax = np.full(nb, -np.inf)
    # the nodes, each in the band holding its height (on a level: both bands)
    np.maximum.at(rmax, np.clip(np.searchsorted(b, t, "right") - 1, 0, nb - 1), r)
    np.maximum.at(rmax, np.clip(np.searchsorted(b, t, "left") - 1, 0, nb - 1), r)
    # the edges' crossings of the levels between their ends
    e = np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1), axis=0)
    ta, tb = t[e[:, 0]], t[e[:, 1]]
    low, high = np.where(ta <= tb, e[:, 0], e[:, 1]), np.where(ta <= tb, e[:, 1], e[:, 0])
    j0, j1 = np.searchsorted(b, t[low], "right"), np.searchsorted(b, t[high], "left")
    count = np.maximum(j1 - j0, 0)
    if count.sum():
        which = np.repeat(np.arange(len(e)), count)
        j = np.repeat(j0, count) + (np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count))
        p, q = loc[low[which]], loc[high[which]]
        s = (b[j] - p[:, 2]) / np.where(q[:, 2] > p[:, 2], q[:, 2] - p[:, 2], 1.0)
        x = p[:, :2] + s[:, None] * (q[:, :2] - p[:, :2])
        rx = np.hypot(x[:, 0], x[:, 1])
        np.maximum.at(rmax, np.clip(j - 1, 0, nb - 1), rx)
        np.maximum.at(rmax, np.clip(j, 0, nb - 1), rx)
    # the least r: each triangle's, over the bands it reaches into
    tri = loc[tris]
    least = least_r(tri)
    tlo, thi = tri[:, :, 2].min(1), tri[:, :, 2].max(1)
    k0 = np.clip(np.searchsorted(b, tlo, "left") - 1, 0, nb - 1)
    k1 = np.clip(np.searchsorted(b, thi, "right") - 1, 0, nb - 1)
    span = k1 - k0 + 1
    rmin = np.full(nb, np.inf)
    ks = np.repeat(k0, span) + (np.arange(span.sum()) - np.repeat(np.cumsum(span) - span, span))
    np.minimum.at(rmin, ks, np.repeat(least, span))
    filled = np.isfinite(rmax)
    # the axis inside the solid over a run of bands no triangle meets it in: one point per run, classified
    meets = np.zeros(nb, bool)
    meets[ks[np.repeat(least, span) <= 0.0]] = True
    mids = (b[:-1] + b[1:]) / 2
    runs, start = [], None
    for k in range(nb + 1):
        if k < nb and filled[k] and not meets[k] and rmin[k] > 0:
            start = k if start is None else start
        elif start is not None:
            runs.append((start, k))
            start = None
    if runs:
        points = [axis.origin + axis.n * mids[(a + z - 1) // 2] for a, z in runs]
        held = (inside or _inside_of(shape))(points)
        for (a, z), h in zip(runs, held):
            if h:
                rmin[a:z] = 0.0
    keep = filled
    return Envelope(b[:-1][keep] - GROW, b[1:][keep] + GROW, np.maximum(rmin[keep] - GROW, 0.0), rmax[keep] + GROW,
                    whole)


def _in_or_on(solids, tol: float):
    """`held(point: gp_Pnt)`: whether the point lies in or on one of `solids`, each classifier loaded once and guarded
    by its solid's box (OCCT-045: a classifier skips its own box test for a solid it loads as a hole in space, and
    calls every point off it IN), as `Unit.holds`."""
    loaded = []
    for solid in solids:
        classifier = BRepClass3d_SolidClassifier()
        classifier.Load(solid)
        box = Bnd_Box()
        BRepBndLib.Add_s(solid, box, False)
        box.Enlarge(max(tol, 1e-6))
        loaded.append((classifier, box))

    def held(q) -> bool:
        for classifier, box in loaded:
            if box.IsOut(q):
                continue
            classifier.Perform(q, tol)
            if classifier.State() in (TopAbs_IN, TopAbs_ON):
                return True
        return False

    return held


def _inside_of(shape):
    held = _in_or_on(solids_of(shape), 1e-7)

    def inside(points) -> list:
        return [held(gp_Pnt(*p)) for p in points]

    return inside


def _boxes(tri: np.ndarray) -> tuple:
    """Each triangle's (k, 3, 3: x, y, t) (r, t) box, grown by `GROW`: r from its least to its greatest corner's."""
    r = np.hypot(tri[:, :, 0], tri[:, :, 1])
    return (np.maximum(least_r(tri) - GROW, 0.0), r.max(1) + GROW, tri[:, :, 2].min(1) - GROW,
            tri[:, :, 2].max(1) + GROW)


def _split(tri: np.ndarray) -> np.ndarray:
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    return np.concatenate([np.stack(x, 1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])


@dataclass(frozen=True)
class EnvelopeGap:
    """A still unit's gap to an envelope: `bound` (mm, a lower bound: the triangles' boxes), `near` (the closest node's
    distance, an upper bound) and `at` (that node, world)."""

    bound: float
    near: float
    at: tuple


def gap(profile: Envelope, axis: SpinAxis, nodes: np.ndarray, tris: np.ndarray, clear: float,
        closest: float = math.inf) -> EnvelopeGap:
    """A still mesh's gap to `profile` (the module docstring); no closer than it takes to say the mesh is clear and farther
    than `closest`, another unit's `near`."""
    if not len(tris):
        return EnvelopeGap(math.inf, math.inf, (0.0, 0.0, 0.0))
    loc = axis.local(nodes)
    tri = loc[tris]
    r0, r1, z0, z1 = _boxes(tri)
    # the profile's bounding box first: a triangle farther from it than the best node is never the closest
    whole = Envelope(np.array([profile.lo.min()]), np.array([profile.hi.max()]), np.array([profile.rmin.min()]),
                    np.array([profile.rmax.max()]))
    far = whole.box_gap(r0, r1, z0, z1)
    enough = max(clear, closest)
    if far.min() > enough:
        return EnvelopeGap(float(far.min()), math.inf, tuple(nodes[tris[far.argmin(), 0]]))
    order = np.argsort(far)
    first = np.unique(tris[order[:2000]].ravel())
    near_d = profile.gap(np.hypot(loc[first, 0], loc[first, 1]), loc[first, 2])
    best = int(np.argmin(near_d))
    near, at = float(near_d[best]), tuple(nodes[first[best]])
    keep = far <= max(near, clear)
    tri = tri[keep]
    bound = profile.box_gap(*(x[keep] for x in (r0, r1, z0, z1)))
    for _ in range(DEPTH):
        if near <= clear or not len(tri) or bound.min() > enough:
            break
        pick = (bound < near - GROW - TOL) | (bound <= clear)  # a box is grown by GROW past its nodes
        n = int(pick.sum())
        if not n or n * 4 > CAP:
            break
        child = _split(tri[pick])
        child_bound = profile.box_gap(*_boxes(child))
        mids = child[:, :, :].reshape(-1, 3)
        d = profile.gap(np.hypot(mids[:, 0], mids[:, 1]), mids[:, 2])
        k = int(np.argmin(d))
        if d[k] < near:
            near = float(d[k])
            p = mids[k]
            at = tuple(axis.origin + p[0] * axis.u + p[1] * axis.w + p[2] * axis.n)
        tri = np.concatenate([tri[~pick], child])
        bound = np.concatenate([bound[~pick], child_bound])
    return EnvelopeGap(float(bound.min()) if len(bound) else math.inf, near, at)


def _without(nodes: np.ndarray, tris: np.ndarray, axis: SpinAxis, volumes) -> np.ndarray:
    """`tris` less those whose three nodes lie in one of `volumes` (`(radius, from, to)` along `axis`)."""
    if not volumes or not len(tris):
        return tris
    loc = axis.local(nodes)
    r, t = np.hypot(loc[:, 0], loc[:, 1]), loc[:, 2]
    drop = np.zeros(len(tris), bool)
    for radius, t0, t1 in volumes:
        held = (r <= radius + 1e-3) & (t >= t0 - 1e-3) & (t <= t1 + 1e-3)
        drop |= held[tris].all(axis=1)
    return tris[~drop]


class _Shaped:
    """A placed unit standing for `built` with another shape (a motor less its shaft), for a `Unit`."""

    def __init__(self, built, shape):
        self.built, self.shape, self.part = built, shape, built.part

    def solids(self) -> list:
        return solids_of(self.shape)

    def to_world(self, point):
        return self.built.to_world(point)


def _less(built, axis: SpinAxis, volumes):
    """`built`'s placed shape less each cylinder of `volumes`, as a `Unit`."""
    shape = built.shape
    for radius, t0, t1 in volumes:
        base = axis.origin + axis.n * t0
        cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*base), gp_Dir(*axis.n)), radius + 0.005, t1 - t0).Shape()
        shape = nd_cut(shape, cyl).Shape()
    return Unit(_Shaped(built, shape))


def _repeats(units: list, axis: SpinAxis, period: float) -> bool:
    """Whether the rotor repeats every `period` deg (the module docstring): first each vertex of its units, turned by
    it, in or on one (cheap, and enough to refuse most); then the rotor turned, cut by the rotor, and the rotor cut by
    it turned, both near empty. A boolean that fails says no (the whole turn is swept)."""
    if abs(period - 360.0) < 1e-9:
        return True
    trsf = axis.turn(period)
    solids = [s for u in units for s in solids_of(u.shape)]
    held = _in_or_on(solids, 1e-6)
    for u in units:
        for v in vertices_of(u.shape):
            if not held(BRep_Tool.Pnt_s(v).Transformed(trsf)):
                return False
    builder, rotor = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(rotor)
    for s in solids:
        builder.Add(rotor, s)
    turned = rotor.Moved(TopLoc_Location(trsf))
    whole = abs(volume(rotor))
    try:
        return all(abs(volume(nd_cut(a, b).Shape())) <= SAME * whole for a, b in ((turned, rotor), (rotor, turned)))
    except BooleanFailed:
        return False


def _swept(ux: Unit, uy: Unit, axis: SpinAxis, period: float, reach: float, clear: float) -> tuple:
    """`(angle, distance, where, failed, within)`: the pair over `period` deg, stepped by its distance and bisected
    near contact (the module docstring): the first sample at `clear` or closer (failed), else the closest; `within`
    True when a step was left unproved at `FINE` (clear to within `FINE`/2)."""
    reach = max(reach, 1e-9)
    best = [0.0, math.inf, None, False]
    within = False

    def sample(theta: float) -> float:
        d, pairs = ux.distance(uy, mine=axis.turn(theta))
        if d <= clear or d < best[1]:
            best[:] = [theta, d, midpoint(pairs) if pairs else None, d <= clear]
        return d

    def proved(t0: float, d0: float, t1: float, d1: float) -> bool:
        """Whether the step t0 to t1 (deg) is apart: by its ends' distances, bisected to `FINE` of rim travel."""
        nonlocal within
        stack = [(t0, d0, t1, d1)]
        while stack:
            a, da, b, db = stack.pop()
            s = math.radians(b - a) * reach
            if (da + db - s) / 2 > clear:
                continue
            if s <= FINE:
                within = True
                continue
            m = (a + b) / 2
            dm = sample(m)
            if dm <= clear:
                return False
            stack += [(m, dm, b, db), (a, da, m, dm)]
        return True

    theta = 0.0
    d = sample(theta)
    if d <= clear:
        return (*best, within)
    while theta < period - 1e-9:
        free = d - clear
        if free >= RESOLUTION:  # this sample alone proves the pair apart to the next
            nxt = min(theta + math.degrees(free / reach), period)
            d, theta = sample(nxt), nxt
            if d <= clear:
                return (*best, within)
            continue
        nxt = min(theta + math.degrees(RESOLUTION / reach), period)
        dn = sample(nxt)
        if dn <= clear or not proved(theta, d, nxt, dn):
            return (*best, within)
        d, theta = dn, nxt
    return (*best, within)


def _corners(shape) -> np.ndarray:
    """The corners of `shape`'s bounding box, the least first and the greatest last."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    ends = zip(*((p.X(), p.Y(), p.Z()) for p in (box.CornerMin(), box.CornerMax())))
    return np.array(list(itertools.product(*ends)))


def _box_reach(shape, axis: SpinAxis) -> float:
    """The greatest distance from `axis` of any corner of `shape`'s bounding box: no point of it lies farther."""
    loc = axis.local(_corners(shape))
    return float(np.hypot(loc[:, 0], loc[:, 1]).max())


def _box_gap(profile: Envelope, axis: SpinAxis, rotor: np.ndarray, shape, clear: float) -> EnvelopeGap:
    """The gap to `profile` of the box around `shape`, no more than `shape`'s own; none where the box holds one of `rotor`, a point
    of each turning solid."""
    corners = _corners(shape)
    if ((rotor >= corners[0]) & (rotor <= corners[-1])).all(axis=1).any():
        return EnvelopeGap(0.0, 0.0, tuple(corners[0]))
    return gap(profile, axis, corners, BOX, clear)


def run_revolved(node, decl, call):
    frame = port_frame(node, decl.about)
    axis = SpinAxis.of(frame.origin, frame.n)
    clear = decl.clear.value
    units: dict = {}
    profiles, points, meshes, pieces = {}, {}, {}, []
    for m, s in decl.pairs:
        for x in units_of(unit_of(node, m, decl)):
            for y in units_of(unit_of(node, s, decl)):
                pieces.append((x, y, s))
    turning = {id(p): [(r, a, b) for q, r, a, b in decl.turning if q is p] for p, *_ in decl.turning}
    boxed = []
    for i, (x, y, _) in enumerate(pieces):
        ux = placed_unit(units, x)
        if id(x) not in profiles:
            profiles[id(x)] = envelope(ux.shape, axis)
            points[id(x)] = [BRep_Tool.Pnt_s(vertices_of(sol)[0]) for sol in ux.solids]
        rotor = np.array([(p.X(), p.Y(), p.Z()) for p in points[id(x)]])
        boxed.append((_box_gap(profiles[id(x)], axis, rotor, placed_unit(units, y).shape, clear), i))
    proved, swept, nearest = [], [], math.inf
    for g, i in sorted(boxed, key=lambda b: b[0].bound):  # nearest first, so what only a box shows to be farther needs no mesh
        x, y, s = pieces[i]
        prof = profiles[id(x)]
        if not (prof.whole and g.bound > max(clear, nearest)):
            if id(y) not in meshes:
                nodes, tris, whole = meshed(placed_unit(units, y).shape)
                meshes[id(y)] = (nodes, _without(nodes, tris, axis, turning.get(id(s), ())), whole)
            nodes, tris, whole = meshes[id(y)]
            if not (prof.whole and whole):  # a face left unmeshed: the envelope or the gap may miss it, so swept
                swept.append(i)
                continue
            g = gap(prof, axis, nodes, tris, clear, nearest)
            if g.bound <= clear or placed_unit(units, y).holds(points[id(x)]):
                swept.append(i)
                continue
            nearest = min(nearest, g.near)
        proved.append((i, g))
    proved = [(*pieces[i][:2], g) for i, g in sorted(proved, key=lambda p: p[0])]
    swept = [pieces[i] for i in sorted(swept)]
    expected = f"> {decl.clear} at every angle"
    shaft = "".join(f"; {q.path}'s shaft turns with it (left out of {q.path})" for q, *_ in decl.turning
                    if any(s is q for _, _, s in pieces))
    words = (f"by its revolved envelope (the solid {decl.rotor} sweeps about its axis, every angle at once; "
             f"{len(proved)} of {len(pieces)} pairs)")
    if not swept:
        x, y, g = min(proved, key=lambda p: p[2].bound)
        return check_result(node, decl, PASS, f"clear at every angle, {words}: closest {x.part.path} and {y.part.path}, at "
                       f"least {g.bound * mm}{shaft}", g.bound * mm, expected, location=g.at,
                       closest=(x.part.path, y.part.path, g.bound * mm, "every angle"))
    movers = list({id(x): placed_unit(units, x) for x, _, _ in pieces}.values())
    period = decl.period
    note = ""
    if decl.symmetry > 1 and not _repeats(movers, axis, period):
        note = (f" ({decl.rotor} does not repeat every {period:g}deg as symmetry={decl.symmetry} says: turned "
                f"that far it is not itself, so the whole turn)")
        period = 360.0
    how = (f"swept over {'one period, ' if period < 360.0 else 'the whole turn, '}{period:g}deg{note}, stepped by "
           f"each pair's distance, bisected near contact to {FINE:g}mm of the rim's travel")
    reach = max(p.reach if p.whole else _box_reach(placed_unit(units, x).shape, axis) for x, p in
                ((u, profiles[id(u)]) for u, _, _ in pieces))
    closest, fine = None, False
    for x, y, s in swept:
        ux = placed_unit(units, x)
        uy = placed_unit(units, y) if id(s) not in turning else _less(y, axis, turning[id(s)])
        theta, d, where, failed, within = _swept(ux, uy, axis, period, reach, clear)
        fine = fine or within
        if failed:
            inside = (f"{y.part.path} reaches inside the revolved envelope, so the turn was {how}")
            return check_result(node, decl, FAIL, f"at {decl.rotor} at {theta:.3g}deg, {x.part.path} and {y.part.path} "
                           f"touch or overlap ({inside}): {decl.fix}", d * mm, expected, location=where)
        if closest is None or d < closest[3]:
            closest = (x, y, theta, d, where)
    x, y, theta, d, where = closest
    unmeshed = sum(1 for a, b, _ in swept if not (profiles[id(a)].whole and meshes[id(b)][2]))
    lead = (f"clear at every angle: {len(proved)} of {len(pieces)} pairs by its revolved envelope (the solid "
            f"{decl.rotor} sweeps about its axis), {len(swept)} reaching inside it"
            f"{f' or with a face that would not mesh ({unmeshed})' if unmeshed else ''} {how}"
            f"{f'; a step near contact proved only to within {FINE / 2:g}mm' if fine else ''}")
    tail = ""
    if proved:
        px, py, g = min(proved, key=lambda p: p[2].bound)
        tail = f"; closest by the envelope {px.part.path} and {py.part.path}, at least {g.bound * mm}"
        if g.bound < d:
            return check_result(node, decl, PASS, f"{lead}: closest swept {x.part.path} and {y.part.path}, {d * mm} at "
                           f"{decl.rotor} at {theta:.4g}deg{tail}{shaft}", g.bound * mm, expected, location=g.at,
                           closest=(px.part.path, py.part.path, g.bound * mm, "every angle"))
    return check_result(node, decl, PASS, f"{lead}: closest {x.part.path} and {y.part.path}, {d * mm} at {decl.rotor} at "
                   f"{theta:.4g}deg{tail}{shaft}", d * mm, expected, location=where,
                   closest=(x.part.path, y.part.path, d * mm, f"{decl.rotor} at {theta:.4g}deg"))
