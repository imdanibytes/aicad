"""A `Spine` (`aicad.core.spine`) as OCCT geometry: its wire, the place and tangent at a length along it, the frame
a sweep's profile has there, and where a guide rail crosses the plane square to it.

- A `lines` spine is its straight legs (`GC_MakeSegment`) and its bends (three-point `GC_MakeArcOfCircle`), resolved
  in pure Python (`Spine.legs`, `Spine.bends`); a leg under `SHORT` (two bends all but meeting) is left out, the
  next arc starting where the last one ended.
- A `spline` is `GeomAPI_Interpolate` through its points (chord-length parameters, the end tangents unit and not
  rescaled, as a sketch spline's are, OCCT-040), periodic when closed.

The profile's frame is carried along by the least rotation (`frames_at`): exactly through a `lines` spine's bends
(`core.spine.transport`, which OCCT's corrected Frenet sweep agrees with to 1e-4mm), and on a spline by the
double-reflection method (Wang et al. 2008) over `SAMPLES` steps, the approximation of the same rotation-minimising
frame that OCCT's corrected Frenet makes."""
import math

import numpy as np
import shapely
from OCP.BRepAdaptor import BRepAdaptor_CompCurve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.collections import HArray1_gp_Pnt
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopoDS import TopoDS_Wire
from scipy.spatial import cKDTree

from aicad.core.spine import Spine, cross, dot, norm, square_to, transport, unit
from aicad.core.vec import face_axes
from aicad.errors import AicadError

SHORT = 1e-4  # mm: a leg shorter than this (two bends all but meeting) is left out of the wire, not built as a sliver
MOST_STATIONS = 20000  # outlines set down along a spine at most (`meets_itself`)
SHRUNK = 0.999  # an outline is read this much smaller against another: touching is not meeting
SAMPLES = 400  # steps of the rotation-minimising frame along a spline
_TOL = 1e-7  # GeomAPI_Interpolate's confusion distance (as `kernel.sketch`'s)

Vec = tuple[float, float, float]


def _pnt(p) -> gp_Pnt:
    return gp_Pnt(*(float(c) for c in p))


def wire(spine: Spine, owner: str = "sweep") -> TopoDS_Wire:
    """The spine's wire, its edges in order from its start."""
    edges = []
    try:
        if spine.kind == "lines":
            legs, bends = spine.legs(), spine.bends()
            last = legs[0][0]
            for i, (a, b) in enumerate(legs):
                if norm(tuple(y - x for x, y in zip(last, b))) > SHORT:
                    edges.append(BRepBuilderAPI_MakeEdge(GC_MakeSegment(_pnt(last), _pnt(b)).Value()).Edge())
                    last = b
                if i < len(bends):  # an arc starts where the last edge ended (a leg under SHORT is left out)
                    k = bends[i]
                    edges.append(BRepBuilderAPI_MakeEdge(
                        GC_MakeArcOfCircle(_pnt(last), _pnt(k.mid), _pnt(k.b)).Value()).Edge())
                    last = k.b
        else:
            edges.append(BRepBuilderAPI_MakeEdge(_spline(spine)).Edge())
        maker = BRepBuilderAPI_MakeWire()
        for e in edges:
            maker.Add(e)
            if not maker.IsDone():
                raise AicadError(f"{owner}: its spine's edges do not join", code="feature-failed")
        return maker.Wire()
    except AicadError:
        raise
    except Exception as err:
        raise AicadError(f"{owner}: the kernel could not build its spine ({spine.describe()}): "
                         f"{type(err).__name__}", code="feature-failed") from err


def _spline(spine: Spine):
    pts = HArray1_gp_Pnt(1, len(spine.points))
    for i, p in enumerate(spine.points):
        pts.SetValue(i + 1, _pnt(p))
    interp = GeomAPI_Interpolate(pts, spine.closed, _TOL)
    if spine.t0 is not None or spine.t1 is not None:
        from OCP.collections import Array1_gp_Vec, HArray1_bool

        n = len(spine.points)
        tangents, given = Array1_gp_Vec(1, n), HArray1_bool(1, n)
        for i in range(1, n + 1):
            tangents.SetValue(i, gp_Vec(0, 0, 0))
            given.SetValue(i, False)
        for i, t in ((1, spine.t0), (n, spine.t1)):
            if t is not None:
                tangents.SetValue(i, gp_Vec(*t))
                given.SetValue(i, True)
        interp.Load(tangents, given, False)
    interp.Perform()
    if not interp.IsDone():
        raise AicadError("the kernel could not interpolate the spline spine", code="feature-failed")
    return interp.Curve()


class Track:
    """A spine's wire read by length: `length` (mm), `at(s)` the point and unit tangent `s` mm along it."""

    def __init__(self, spine: Spine, w: TopoDS_Wire):
        self.spine, self.wire = spine, w
        self.curve = BRepAdaptor_CompCurve(w)
        self.t0, self.t1 = self.curve.FirstParameter(), self.curve.LastParameter()
        self.length = GCPnts_AbscissaPoint.Length_s(self.curve)

    def param(self, s: float) -> float:
        if s <= 0:
            return self.t0
        if s >= self.length:
            return self.t1
        return GCPnts_AbscissaPoint(self.curve, s, self.t0).Parameter()

    def at(self, s: float) -> tuple[Vec, Vec]:
        return self.at_param(self.param(s))

    def piece(self, a: float, b: float) -> TopoDS_Wire:
        """The wire of the spine from `a` to `b` mm along it: its edges between, the ends trimmed."""
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.BRepTools import BRepTools_WireExplorer

        maker = BRepBuilderAPI_MakeWire()
        at = 0.0
        explorer = BRepTools_WireExplorer(self.wire)
        while explorer.More():
            edge = explorer.Current()
            c = BRepAdaptor_Curve(edge)
            f, l = c.FirstParameter(), c.LastParameter()
            n = GCPnts_AbscissaPoint.Length_s(c)
            lo, hi = max(a, at), min(b, at + n)
            if hi - lo > 1e-9:
                t0 = f if lo <= at + 1e-12 else GCPnts_AbscissaPoint(c, lo - at, f).Parameter()
                t1 = l if hi >= at + n - 1e-12 else GCPnts_AbscissaPoint(c, hi - at, f).Parameter()
                curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
                maker.Add(BRepBuilderAPI_MakeEdge(curve, t0, t1).Edge())
            at += n
            explorer.Next()
        return maker.Wire()

    def at_param(self, t: float) -> tuple[Vec, Vec]:
        p, d = gp_Pnt(), gp_Vec()
        self.curve.D1(t, p, d)
        return (p.X(), p.Y(), p.Z()), unit((d.X(), d.Y(), d.Z()))


def start_u(n: Vec, up: Vec | None) -> Vec:
    """The profile's u where the sweep starts (its n the spine's first tangent): by the face-frame rule
    (`face_axes`), v toward `up` where given."""
    if up is not None:
        if square_to(up, n) is None:
            raise AicadError(f"Sweep up= {up} runs along the spine where it starts: give a direction across it",
                             code="bad-feature-args")
    return face_axes(n, up)[0]


def frames_at(track: Track, ss: list[float], u0: Vec) -> list[tuple[Vec, Vec, Vec]]:
    """`(origin, u, n)` of the profile's frame at each length in `ss` (increasing): n the tangent there, u carried
    from `u0` by the least rotation (exact on a `lines` spine, double reflection on a spline)."""
    spine = track.spine
    out = []
    if spine.kind == "lines":
        # each leg's (tangent, u), and the length along the spine where each bend starts
        legs, bends = spine.legs(), spine.bends()
        starts, at = [], 0.0
        for i, (a, b) in enumerate(legs):
            at += norm(tuple(y - x for x, y in zip(a, b)))
            if i < len(bends):
                starts.append(at)
                at += bends[i].radius * bends[i].angle
        leg_frames = spine.frames(u0)
        for s in ss:
            p, n = track.at(s)
            i = sum(1 for b0 in starts if s > b0 + 1e-12)  # bends begun before s
            d, u = leg_frames[max(i - 1, 0)]  # in bend i-1 or on leg i: carried from the leg before that bend
            u = transport(u, d, n)
            u = square_to(u, n) or u
            out.append((p, u, n))
        return out
    # a spline: double reflection over fine steps, read off at each s
    steps = sorted(set([track.length * k / SAMPLES for k in range(SAMPLES + 1)] + list(ss)))
    p_prev, n_prev = track.at(0.0)
    u = square_to(u0, n_prev) or u0
    frames = {0.0: (p_prev, u, n_prev)}
    for s in steps[1:]:
        p, n = track.at(s)
        v1 = tuple(b - a for a, b in zip(p_prev, p))
        c1 = dot(v1, v1)
        if c1 < 1e-24:
            frames[s] = (p, u, n)
            continue
        u_l = tuple(x - 2 / c1 * dot(v1, u) * w for x, w in zip(u, v1))
        n_l = tuple(x - 2 / c1 * dot(v1, n_prev) * w for x, w in zip(n_prev, v1))
        v2 = tuple(b - a for a, b in zip(n_l, n))
        c2 = dot(v2, v2)
        u = u_l if c2 < 1e-24 else tuple(x - 2 / c2 * dot(v2, u_l) * w for x, w in zip(u_l, v2))
        u = square_to(u, n) or u
        frames[s] = (p, u, n)
        p_prev, n_prev = p, n
    return [frames[s] if s in frames else frames[min(frames, key=lambda k: abs(k - s))] for s in ss]


def crossing(rail: Track, p: Vec, n: Vec, after: float, owner: str) -> float:
    """The rail's parameter where it crosses the plane through `p` square to `n`: the first crossing at or past
    `after` (the last station's), found among `SAMPLES` steps and refined by bisection. None crossing it is
    `feature-failed`."""
    def f(t):
        q, _ = rail.at_param(t)
        return dot(tuple(a - b for a, b in zip(q, p)), n)

    lo_t, hi_t = rail.t0, rail.t1
    ts = [lo_t + (hi_t - lo_t) * k / SAMPLES for k in range(SAMPLES + 1)]
    values = [f(t) for t in ts]
    roots = []
    for k in range(SAMPLES):
        a, b = values[k], values[k + 1]
        if a == 0:
            roots.append(ts[k])
        elif a * b < 0:
            x0, x1, f0 = ts[k], ts[k + 1], a
            for _ in range(60):
                mid = (x0 + x1) / 2
                fm = f(mid)
                if (fm < 0) == (f0 < 0):
                    x0, f0 = mid, fm
                else:
                    x1 = mid
            roots.append((x0 + x1) / 2)
    if values[-1] == 0:
        roots.append(ts[-1])
    ahead = [t for t in roots if t >= after - 1e-9 * (hi_t - lo_t)]
    if not ahead:
        where = ", ".join(f"{c:.4g}" for c in p)
        raise AicadError(f"{owner}: its guide never crosses the plane square to the spine at ({where})mm: a guide "
                         f"runs beside the spine from where the sweep starts to where it ends", code="feature-failed")
    return min(ahead)


def meets_itself(track: Track, u0: Vec, sections: list) -> tuple[float, float] | None:
    """The two lengths along the spine where the swept profile first runs into itself, else None. `sections` is each
    section's `(length, outline)`, the outline a closed loop of points (u, v) in the spine's own frame there, the
    same number in each; between two it is the one blended into the other, as the sweep does.

    The outline is set down along the spine every eighth of its reach. A point of one that lies inside another, in the
    slab the other stands for, is material counted twice. Two places nearer along the spine than half a turn of the
    tightest bend the profile allows are the same stretch (`turning_radius` guards that fold)."""
    if len({len(loop) for _, loop in sections}) > 1:
        return None  # sections that blend into nothing: the sweep refuses them (`sweeps.sweep`)
    at = np.array([s for s, _ in sections])
    loops = np.array([loop for _, loop in sections], float)  # section x point x 2
    reach = float(np.linalg.norm(loops, axis=2).max())
    count = min(MOST_STATIONS, max(8, math.ceil(8 * track.length / reach)))
    step = track.length / count
    lengths = (np.arange(count) + 0.5) * step
    apart = math.pi * reach + 2 * step
    if track.length <= apart:
        return None
    frames = np.array(frames_at(track, list(lengths), u0))  # station x (origin, u, n) x 3
    p, u, n = frames[:, 0], frames[:, 1], frames[:, 2]
    v = np.cross(n, u)
    near = cKDTree(p).query_pairs(2 * reach, output_type="ndarray")
    along = np.abs(lengths[near[:, 0]] - lengths[near[:, 1]])
    if track.spine.closed:
        along = np.minimum(along, track.length - along)
    near = near[along > apart]
    if not len(near):
        return None
    k = np.clip(np.searchsorted(at, lengths, side="right") - 1, 0, len(at) - 1)
    after = np.minimum(k + 1, len(at) - 1)
    part = np.where(after > k, (lengths - at[k]) / np.where(after > k, at[after] - at[k], 1.0), 0.0)[:, None, None]
    shapes = loops[k] * (1 - part) + loops[after] * part
    middle = shapes.mean(axis=1, keepdims=True)
    drawn = middle + (shapes - middle) * SHRUNK  # two turns that touch do not meet
    for i, j in (*near, *near[:, ::-1]):
        d = p[i] + drawn[i] @ np.array((u[i], v[i])) - p[j]
        flat = np.stack((d @ u[j], d @ v[j]), axis=1)[np.abs(d @ n[j]) <= step / 2]
        if len(flat) and shapely.contains_xy(shapely.Polygon(shapes[j]), flat).any():
            return tuple(sorted((float(lengths[i]), float(lengths[j]))))
    return None


def turning_radius(track: Track) -> float:
    """The tightest radius of curvature along the spine (mm), read at `SAMPLES` places (inf when straight)."""
    if track.spine.kind == "lines":
        bends = track.spine.bends()
        return min((b.radius for b in bends), default=math.inf)
    least = math.inf
    for k in range(SAMPLES + 1):
        t = track.t0 + (track.t1 - track.t0) * k / SAMPLES
        p, d1, d2 = gp_Pnt(), gp_Vec(), gp_Vec()
        track.curve.D2(t, p, d1, d2)
        a, b = (d1.X(), d1.Y(), d1.Z()), (d2.X(), d2.Y(), d2.Z())
        speed = norm(a)
        k_ = norm(cross(a, b)) / speed ** 3 if speed > 1e-12 else 0.0
        if k_ > 1e-12:
            least = min(least, 1 / k_)
    return least
