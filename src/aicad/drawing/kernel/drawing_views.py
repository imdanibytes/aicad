"""The drawing views (M9 spec §1, §2): a made part's shape projected by OpenCascade's hidden-line removal into the
pure drawing model (`aicad.drawing.model`), and the centre lines and cosmetic threads its hole features draw. Kernel.

- `VIEWS`: the standard views in the shop frame (spec §2), each a viewing direction and an up. The screen's right
  is up x (toward the viewer), so `front` (looking +Y) has +X right and +Z up, `top` (looking -Z) +X right and +Y
  up, `right` (looking -X) +Y right and +Z up, `left` -Y right, `back` -X right, `bottom` (looking +Z) +X right and
  -Y up: each view is the one ISO 5456-2 turns about the front view's edges, and first and third angle differ only
  in where the views go (`aicad.drawing.sheet`, Task 4). `iso` looks from +X -Y +Z, Z up.
- `project`: the exact HLR (`HLRBRep_Algo`) of a shape already in its shop frame: visible sharp edges and
  silhouettes (`outline`), hidden ones (`hidden`); smooth (`Rg1`) and seam lines left out. Lines stay segments,
  circles and arcs stay arcs, the rest become polylines at 0.01mm. A silhouette or hidden line keeps only the
  pieces that no line already drawn covers (within 0.01mm, sampled every 0.5mm): a through hole's back circle goes,
  a hidden line behind a gap in a visible one keeps the gap's piece, and of two overlapping hidden lines the longer
  is drawn whole. The projected shop origin is the view's (0, 0). `exact=False` uses `HLRBRep_PolyAlgo` on a mesh
  (its coverage tolerance the mesh's 0.05mm), and the view's label says `(approximate: polygonal HLR)`.
- `project_views`: several views of one shape, all polygonal when the shape has over `HEAVY` faces (the roadmap's
  kill). *Spec deviation:* spec §1 kills a view by its time (over 5s); a face count stands for it so the bytes are the
  same on every machine, and since OpenCascade's HLR holds the GIL and has no user break, and a fork with the kernel
  loaded is unsafe (`aicad.supervise`), a running view could not be cut short anyway.
- `shop_body`: a made part's own body moved into its shop frame (`kernel.shop_frame`), as `write_parts` writes it.
- `hole_sites` and `annotations`: each hole of the part's `Holes` features and its clips' mount holes, from
  `hole_axes` and the specs (never the B-rep), in the shop frame; and per view their centre lines (ISO 128-2: a
  cross end on, an axis line side on, a pattern's pitch circle) and cosmetic threads (ISO 6410-1: a 3/4 circle end
  on, two thin lines and a wide end line side on)."""
import bisect
import itertools
import math
from dataclasses import dataclass, fields

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_Transform
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import (
    HLRBRep_Algo,
    HLRBRep_HLRToShape,
    HLRBRep_PolyAlgo,
    HLRBRep_PolyHLRToShape,
)
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.drawing.model import (
    Arc,
    Poly,
    Seg,
    View2D,
    canon,
    canonical,
    distance,
    samples,
    sort_key,
)
from aicad.traits import has

VIEWS = {
    "front": ((0, 1, 0), (0, 0, 1)),
    "back": ((0, -1, 0), (0, 0, 1)),
    "top": ((0, 0, -1), (0, 1, 0)),
    "bottom": ((0, 0, 1), (0, -1, 0)),
    "right": ((-1, 0, 0), (0, 0, 1)),
    "left": ((1, 0, 0), (0, 0, 1)),
    "iso": ((-1, 1, -1), (0, 0, 1)),
}
DEFLECTION = 0.01  # mm: the chordal deflection a curve that is no line or circle is drawn at
COINCIDE = 0.01  # mm: a stretch of a hidden line or silhouette this close to a line already drawn is left out
MESH = 0.05  # mm: the polygonal HLR's mesh deflection, and its views' COINCIDE
STEP = 0.5  # mm: a line's coverage by others is sampled this often along it, its ends included
PIECE = 0.05  # mm: a covered or uncovered stretch of a line shorter than this is ignored
# faces: a shape with more is drawn with polygonal HLR: the spec's kill (5s a view) as a face count, never a wall
# time, so a drawing's bytes match on every machine. The router's heaviest made part has 156 faces (0.15s a view).
# Exact HLR's time grows about as the square of the faces: on the 4-CPU cloud box a plate of 400 through holes
# (406 faces) takes 1.8s for its iso view, of 900 (906 faces) 8.8s, of 2025 (2031) 43s. 600 faces is about where
# an iso view reaches 5s there, and four times the router's heaviest part.
HEAVY = 600
APPROXIMATE = "(approximate: polygonal HLR)"
CENTRE_PAST = 2.0  # mm: a centre line runs this far past its circle or its hole's ends (ISO 128-2)
THREAD_GAP = (90.0, 360.0)  # the cosmetic thread's 3/4 circle, open at the upper right (ISO 6410-1)


# --- the projection ---------------------------------------------------------------------------------------------


def view_axes(direction, up) -> tuple:
    """`(right, up, toward)`: the view's screen axes in the model's, unit, with `toward` (= -direction) at the viewer;
    `up` made square to the direction (refused when parallel to it)."""
    n = -np.asarray(direction, float)
    n /= np.linalg.norm(n)
    u = np.asarray(up, float)
    right = np.cross(u, n)
    if np.linalg.norm(right) < 1e-9:
        raise ValueError(  # builtin-ok: the views are `VIEWS`, fixed
            f"a view's up {tuple(up)} is parallel to its direction {tuple(direction)}")
    right /= np.linalg.norm(right)
    return right, np.cross(n, right), n


def to_view(point, axes) -> tuple:
    """A shop-frame point in a view's 2D coordinates (`axes` from `view_axes`)."""
    p = np.asarray(point, float)
    return (float(p @ axes[0]), float(p @ axes[1]))


def _edges(compound):
    if compound is None or compound.IsNull():
        return
    ex = TopExp_Explorer(compound, TopAbs_EDGE)
    while ex.More():
        yield TopoDS.Edge(ex.Current())
        ex.Next()


def _xy(p) -> tuple:
    return (p.X(), p.Y())


def _line_of(points, kind):
    """A polyline whose points all lie on one line is that line's segment between its extremes, else None."""
    a, b = min(points), max(points)
    pts = np.array(points)
    d = np.array(b) - np.array(a)
    n = float(np.hypot(*d))
    if n < 1e-9:
        return None
    off = np.abs((pts[:, 0] - a[0]) * d[1] - (pts[:, 1] - a[1]) * d[0]) / n
    if off.max() > 1e-6:
        return None
    t = ((pts - np.array(a)) @ d) / n
    return Seg(tuple(np.array(a) + d / n * t.min()), tuple(np.array(a) + d / n * t.max()), kind)


def _prim(edge, kind):
    """One projected edge as a `Seg`, `Arc` or `Poly` of `kind` (None when degenerate)."""
    c = BRepAdaptor_Curve(edge)
    t0, t1 = c.FirstParameter(), c.LastParameter()
    kind_of = c.GetType()
    if kind_of == GeomAbs_Line:
        a, b = _xy(c.Value(t0)), _xy(c.Value(t1))
        return None if math.dist(a, b) < 1e-9 else Seg(a, b, kind)
    if kind_of == GeomAbs_Circle:
        circ = c.Circle()
        o = circ.Location()
        centre, r = (o.X(), o.Y()), circ.Radius()
        sweep = math.degrees(t1 - t0)
        if sweep < 1e-6:  # no line (model.canon drops it)
            return None
        if sweep >= 360 - 1e-7:
            return Arc(centre, r, 0.0, 360.0, kind)

        def ang(t):
            p = c.Value(t)
            return math.degrees(math.atan2(p.Y() - o.Y(), p.X() - o.X()))

        start = ang(t0) if circ.Axis().Direction().Z() > 0 else ang(t1)
        return Arc(centre, r, start, start + sweep, kind)
    sampler = GCPnts_QuasiUniformDeflection(c, DEFLECTION)
    if not sampler.IsDone() or sampler.NbPoints() < 2:
        return None
    pts = [_xy(sampler.Value(k)) for k in range(1, sampler.NbPoints() + 1)]
    return _line_of(pts, kind) or Poly(tuple(pts), kind)


class _Grid:
    """Line primitives bucketed by the cells they pass through, for the coverage test: a point is `near` one when
    within `tol` mm of it (plus `DEFLECTION` for a polyline, which is bucketed segment by segment)."""

    CELL = 1.0

    def __init__(self, prims, tol: float = COINCIDE):
        self.cells: dict = {}
        self.tol = tol
        for p in prims:
            self.add(p)

    def add(self, p) -> None:
        if isinstance(p, Poly):
            for a, b in itertools.pairwise(p.points):
                if a != b:
                    self._put(Seg(a, b, p.kind), DEFLECTION)
        else:
            self._put(p, 0.0)

    def _put(self, p, slack: float) -> None:
        # points along p at most CELL/2 apart: every point of p is within CELL/4 of one, so the cells round each
        # point by CELL/4 (and the tolerance) hold every cell p passes near
        if isinstance(p, Seg):
            n = math.ceil(math.dist(p.a, p.b) / (self.CELL / 2)) + 1
        else:
            n = math.ceil(p.r * math.radians(p.a1 - p.a0) / (self.CELL / 2)) + 1
        pad = self.CELL / 4 + self.tol + slack
        cells = set()
        for q in samples(p, max(n, 2)):
            for i in range(self._i(q[0] - pad), self._i(q[0] + pad) + 1):
                for j in range(self._i(q[1] - pad), self._i(q[1] + pad) + 1):
                    cells.add((i, j))
        for c in cells:
            self.cells.setdefault(c, []).append((p, slack))

    def _i(self, x: float) -> int:
        return math.floor(x / self.CELL)

    def near(self, q) -> bool:
        for p, slack in self.cells.get((self._i(q[0]), self._i(q[1])), ()):
            if distance(q, p) <= self.tol + slack + 1e-9:
                return True
        return False


class _Path:
    """A line primitive by the length `s` along it from its start: its `length`, `at(s)`, and `piece(s0, s1)` (a
    `Seg` of a segment, an `Arc` of an arc, a `Poly` of a polyline). A full circle or a closed polyline `wraps`: an
    `s` past its length goes on round it."""

    def __init__(self, p):
        self.p = p
        if isinstance(p, Seg):
            self.length, self.wraps = math.dist(p.a, p.b), False
        elif isinstance(p, Arc):
            self.length, self.wraps = p.r * math.radians(p.a1 - p.a0), p.full
        else:
            self.cum = list(itertools.accumulate((math.dist(a, b) for a, b in itertools.pairwise(p.points)),
                                                 initial=0.0))
            self.length = self.cum[-1]
            self.wraps = len(p.points) > 2 and p.points[0] == p.points[-1]

    def _deg(self, s: float) -> float:
        return self.p.a0 + (self.p.a1 - self.p.a0) * s / self.length

    def at(self, s: float) -> tuple:
        p = self.p
        if isinstance(p, Seg):
            t = s / self.length
            return (p.a[0] + (p.b[0] - p.a[0]) * t, p.a[1] + (p.b[1] - p.a[1]) * t)
        if isinstance(p, Arc):
            return p.point(self._deg(s))
        if self.wraps and s > self.length:
            s -= self.length
        k = min(max(bisect.bisect_right(self.cum, s) - 1, 0), len(self.cum) - 2)
        a, b = p.points[k], p.points[k + 1]
        n = self.cum[k + 1] - self.cum[k]
        t = 0.0 if n == 0 else (s - self.cum[k]) / n
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def piece(self, s0: float, s1: float):
        p = self.p
        if isinstance(p, Seg):
            return Seg(self.at(s0), self.at(s1), p.kind)
        if isinstance(p, Arc):
            return Arc(p.c, p.r, self._deg(s0), self._deg(s1), p.kind)
        if s1 > self.length:  # on round a closed polyline's start
            return Poly(self.piece(s0, self.length).points + self.piece(0.0, s1 - self.length).points[1:], p.kind)
        inner = tuple(q for q, c in zip(p.points, self.cum) if s0 < c < s1)
        return Poly((self.at(s0), *inner, self.at(s1)), p.kind)


def _uncovered(p, grid) -> list:
    """The pieces of `p` the lines in `grid` do not cover, sampled every `STEP` mm along it (its ends included) and
    each boundary bisected to 1e-4mm: `[p]` itself when nothing covers it, `[]` when it is covered all along. A
    covered stretch under `PIECE` mm is a crossing or a corner, which leaves the line whole, and an uncovered one
    under `PIECE` is dropped."""
    path = _Path(p)
    if path.length < 1e-9:
        return []
    n = max(2, math.ceil(path.length / STEP) + 1)
    ss = [path.length * k / (n - 1) for k in range(n)]
    cover = [grid.near(path.at(s)) for s in ss]
    if not any(cover):
        return [p]
    if all(cover):
        return []
    runs = [[0.0, path.length, cover[0]]]  # [start, end, covered]
    for k in range(n - 1):
        if cover[k] != cover[k + 1]:
            lo, hi = ss[k], ss[k + 1]
            while hi - lo > 1e-4:
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if grid.near(path.at(mid)) == cover[k] else (lo, mid)
            runs[-1][1] = (lo + hi) / 2
            runs.append([(lo + hi) / 2, path.length, cover[k + 1]])

    def join(runs):
        out = []
        for r in runs:
            if out and out[-1][2] == r[2]:
                out[-1][1] = r[1]
            else:
                out.append(r)
        if path.wraps and len(out) > 1 and out[0][2] == out[-1][2]:  # one run on round the start
            out[-1][1] = out.pop(0)[1] + path.length
        return out

    runs = join(runs)
    for r in runs:
        if r[2] and r[1] - r[0] < PIECE:
            r[2] = False
    runs = join(runs)
    if not any(r[2] for r in runs):
        return [p]
    return [path.piece(r[0], r[1]) for r in runs if not r[2] and r[1] - r[0] >= PIECE]


def _longest_first(p) -> tuple:
    c = canon(p)
    return (-round(_Path(p).length, 6), sort_key(c), tuple(getattr(c, f.name) for f in fields(c)))


def _dedupe(prims, grid) -> list:
    """`prims` less what `grid` draws already and what a longer one of them draws (longest first, ties in canonical
    order): each one's uncovered pieces (`_uncovered`), added to `grid` as they are kept."""
    out = []
    for p in sorted(prims, key=_longest_first):
        for q in _uncovered(p, grid):
            out.append(q)
            grid.add(q)
    return out


def _projector(direction, up) -> HLRAlgo_Projector:
    right, _, toward = view_axes(direction, up)
    return HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*map(float, toward)), gp_Dir(*map(float, right))))


def _exact(shape, direction, up, hidden: bool) -> list:
    algo = HLRBRep_Algo()
    algo.Add(shape)
    algo.Projector(_projector(direction, up))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)
    out = [("visible", h.VCompound()), ("outline", h.OutLineVCompound())]
    if hidden:
        out += [("hidden", h.HCompound()), ("hidden", h.OutLineHCompound())]
    return out


def _polygonal(shape, direction, up, hidden: bool) -> list:
    shape = BRepBuilderAPI_Copy(shape, True, False).Shape()  # its own mesh: the render's stays as it meshed it
    BRepMesh_IncrementalMesh(shape, MESH, False, 0.35, False)
    algo = HLRBRep_PolyAlgo()
    algo.Load(shape)
    algo.Projector(_projector(direction, up))
    algo.Update()
    h = HLRBRep_PolyHLRToShape()
    h.Update(algo)
    out = [("visible", h.VCompound()), ("outline", h.OutLineVCompound())]
    if hidden:
        out += [("hidden", h.HCompound()), ("hidden", h.OutLineHCompound())]
    return out


def project(shape, direction, up, *, hidden: bool = True, exact: bool = True, name: str = "",
            label: str = "") -> View2D:
    """`shape` (in its shop frame) seen along `direction` with `up` up, as a `View2D` named `name`: the module
    docstring's lines, the shop origin at (0, 0). `exact=False`: polygonal HLR, the label saying so."""
    raw = (_exact if exact else _polygonal)(shape, direction, up, hidden)
    lines = {"visible": [], "outline": [], "hidden": []}
    for kind, compound in raw:
        for e in _edges(compound):
            p = _prim(e, kind)
            if p is not None:
                lines[kind].append(p)
    grid = _Grid(lines["visible"], COINCIDE if exact else MESH)
    outline = _dedupe(lines["outline"], grid)
    hidden_lines = _dedupe(lines["hidden"], grid)
    if not exact:
        label = f"{label} {APPROXIMATE}".strip()
    return View2D.of(name, lines["visible"] + outline + hidden_lines, label, approximate=not exact)


def face_count(shape) -> int:
    """The number of distinct faces of `shape`."""
    faces = ShapeMap()
    TopExp.MapShapes_s(shape, TopAbs_FACE, faces)
    return faces.Extent()


def project_views(shape, names, *, hidden: bool = True, exact: bool = True, heavy: int = HEAVY) -> dict:
    """`{name: View2D}` for the `VIEWS` named, in order: all polygonal (`project(exact=False)`) when `exact` is False
    or `shape` has over `heavy` faces (`face_count`)."""
    exact = exact and face_count(shape) <= heavy
    return {name: project(shape, *VIEWS[name], hidden=hidden, exact=exact, name=name) for name in names}


def shop_body(node, profile, frame=None):
    """`node`'s own body (`local_body.shape`) moved into its shop frame (`frame`, else `shop_frame(node, profile)`)."""
    from aicad.kernel.shop_frame import shop_frame

    frame = frame or shop_frame(node, profile)
    return BRepBuilderAPI_Transform(node.local_body.shape, frame.trsf(), True).Shape()


# --- the holes' centre lines and threads ------------------------------------------------------------------------


@dataclass(frozen=True)
class HoleSite:
    """One hole in the shop frame: its `feature` (a `Holes` path, or a clip's `<clip> mount`), its `mouth` and unit
    `axis` (into the material), its largest `radius` (seat, thread and bore), its `length` from the mouth, whether
    it goes `through`, a tapped hole's `thread` `(major radius, length)`, a slot's `(unit direction, half length)`,
    and the `group` key of the pattern it belongs to (a `Holes` feature's holes on one plane), None for a mount."""

    feature: str
    mouth: tuple
    axis: tuple
    radius: float
    length: float
    through: bool
    thread: tuple | None = None
    slot: tuple | None = None
    group: tuple | None = None


@dataclass(frozen=True)
class PitchCircle:
    """A pattern's pitch circle: its `centre` and `axis` in the shop frame, its `radius`."""

    feature: str
    centre: tuple
    axis: tuple
    radius: float


def _mm(x) -> float:
    return float(getattr(x, "value", x))


def _run(rays, axis, radius: float, frame_len: float) -> float:
    """The material along the hole from its mouth, read just outside its widest radius (a through hole stops where it
    first comes out): the median of the rays that start in material; `frame_len` when none does."""
    from aicad.hole.kernel.hole_checks import OFF, STEP

    runs = []
    for k in range(8):
        start = axis.at(STEP, radius + OFF, k * math.pi / 4)
        got = rays.run(start, axis.direction)
        if got is not None:
            runs.append(got + STEP)
    return float(np.median(runs)) if runs else frame_len


def hole_sites(node, frame, profile, assembly=None) -> list[HoleSite]:
    """Each hole of `node`'s `Holes` features (`hole_axes`, sizes from each spec resolved for the part's process),
    then of the mounts of the clips screwed to it (`assembly`, the `Built` holding them: `clips.mount_hole`), in
    `frame`, in that order."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import Rays, hole_axes
    from aicad.hole.kernel.holes import slot_vector
    from aicad.process import process_of

    rot = np.array(frame.rotation, float)

    def turn(v) -> tuple:
        return tuple(float(c) + 0.0 for c in rot @ np.asarray(v, float))

    rays, out = None, []
    for holes in node.part.features:
        if not isinstance(holes, Holes):
            continue
        spec = holes.spec
        if spec is not None:
            resolved = spec.resolve(process_of(node.part, profile).value, profile)
            radius = max(max(s.d, s.d_end or 0.0) for s in resolved.segments) / 2
        else:
            radius = holes.r
        major = _mm(spec.item.d) / 2 if spec is not None and spec.purpose == "tapped" and spec.thread else None
        for a in hole_axes(node, holes):
            axis = turn(a.direction)
            if holes.depth is not None:
                length, through = holes.depth, False
            else:
                if rays is None:
                    rays = Rays(node.local_body.shape)
                k = int(np.argmax(np.abs(axis)))
                length, through = _run(rays, a, max(radius, major or 0.0), frame.size[k]), True
            thread = None
            if major is not None:
                tl = _mm(spec.thread_length) if spec.thread_length is not None else length
                thread = (major, min(tl, length))
            slot = slot_vector(a, spec) if spec is not None else None
            if slot is not None:
                slot = (turn(slot[0]), slot[1])
            mouth = frame.apply(a.point)
            plane = round(float(np.dot(axis, mouth)), 3) + 0.0
            group = (holes.path, tuple(round(c, 6) + 0.0 for c in axis), plane)
            out.append(HoleSite(holes.path, mouth, axis, max(radius, major or 0.0), length, through, thread, slot,
                                group))
    if assembly is not None:
        from aicad.cables.kernel.clip_bodies import mount_hole

        for child in assembly.children.values():
            clip = child.part
            if has(clip, "clip") and clip.host.path == node.part.path:
                mount = mount_hole(assembly, clip)
                if mount is not None:
                    out.append(HoleSite(f"{clip.path} mount", frame.apply(mount.point), turn(mount.axis),
                                        mount.drill / 2, mount.depth, False))
    return out


def _circle_of(points) -> tuple | None:
    """`(centre, radius)` of the circle through the first three of `points` (3D, coplanar), None if collinear."""
    a, b, c = (np.asarray(p, float) for p in points[:3])
    ab, ac = b - a, c - a
    n = np.cross(ab, ac)
    nn = float(n @ n)
    if nn < 1e-12:
        return None
    centre = a + (np.cross(n, ab) * float(ac @ ac) + np.cross(ac, n) * float(ab @ ab)) / (2 * nn)
    return centre, float(np.linalg.norm(a - centre))


def pitch_circles(sites) -> list[PitchCircle]:
    """The pitch circles of the hole patterns among `sites`: a `Holes` feature's holes on one plane, 3 or 5 and more,
    that lie on one circle (within 1e-3mm) evenly spaced round it, or (5 or more) evenly spaced along an arc of it,
    every gap but one equal within 0.01deg. Three holes are always on some circle, and a rectangle's four too: the
    even spacing tells a bolt circle from them, except for four, which a square's corners (a NEMA motor's screws)
    space evenly too. `Holes` keeps no record of a `polar()` layout (`at=` holds only the offsets), so four holes
    never get a pitch circle."""
    groups: dict = {}
    for s in sites:
        if s.group is not None:
            groups.setdefault(s.group, []).append(s)
    out = []
    for key in sorted(groups):
        group = groups[key]
        if len(group) < 3:
            continue
        pts = sorted({tuple(round(c, 6) for c in s.mouth) for s in group})
        if len(pts) < 3 or len(pts) == 4:
            continue
        got = _circle_of(pts)
        if got is None:
            continue
        centre, r = got
        if r < 1e-6 or any(abs(float(np.linalg.norm(np.asarray(p) - centre)) - r) > 1e-3 for p in pts):
            continue
        axis = np.asarray(group[0].axis, float)
        u = np.asarray(pts[0], float) - centre
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)
        angles = sorted(math.degrees(math.atan2(float((np.asarray(p) - centre) @ v),
                                                float((np.asarray(p) - centre) @ u))) % 360 for p in pts)
        gaps = sorted([b - a for a, b in itertools.pairwise(angles)] + [angles[0] + 360 - angles[-1]])
        even = gaps[-1] - gaps[0] < 0.01
        arc = len(pts) >= 5 and gaps[-2] - gaps[0] < 0.01
        if even or arc:
            out.append(PitchCircle(key[0], tuple(float(c) + 0.0 for c in centre), group[0].axis, r))
    return out


def _sign_toward(axis, toward) -> float:
    return float(np.dot(axis, toward))


def site_lines(site: HoleSite, axes, *, hidden: bool = True, sectioned: bool = False, axis_line: bool = True) -> list:
    """`site`'s centre lines and cosmetic thread in a view (`axes` from `view_axes`): end on (its axis square to the
    view), a centre cross `CENTRE_PAST` past its largest circle (a slot's ends) and a thread's 3/4 circle at the major
    diameter (hidden when the hole opens away from the viewer and stops short of the near side, unless `sectioned`:
    the cut opens it); side on (its axis in the view), the axis line `CENTRE_PAST` past its ends (unless not
    `axis_line`) and a thread's two thin lines at the major diameter over its length with its end line wide (drawn
    hidden unless `sectioned`, and left out when hidden lines are); an oblique hole (iso) draws nothing."""
    right, up, toward = axes
    axis = np.asarray(site.axis, float)
    mouth = np.asarray(site.mouth, float)
    c = to_view(mouth, axes)
    along = float(axis @ toward)
    out = []
    if abs(abs(along) - 1) < 1e-6:
        sx = sy = 0.0
        if site.slot is not None:
            d, half = np.asarray(site.slot[0], float), site.slot[1]
            sx, sy = abs(float(d @ right)) * half, abs(float(d @ up)) * half
        ex, ey = site.radius + CENTRE_PAST + sx, site.radius + CENTRE_PAST + sy
        out += [Seg((c[0] - ex, c[1]), (c[0] + ex, c[1]), "centre"),
                Seg((c[0], c[1] - ey), (c[0], c[1] + ey), "centre")]
        if site.thread is not None:
            opens = along < 0 or site.through or sectioned  # the mouth looks at the viewer, or the hole is open
            if opens or hidden:
                out.append(Arc(c, site.thread[0], *THREAD_GAP, "thread" if opens else "hidden"))
    elif abs(along) < 1e-6:
        a = to_view(mouth - CENTRE_PAST * axis, axes)
        b = to_view(mouth + (site.length + CENTRE_PAST) * axis, axes)
        if axis_line:
            out.append(Seg(a, b, "centre"))
        if site.thread is not None and (hidden or sectioned):
            r, tl = site.thread
            perp = np.cross(toward, axis)
            end = mouth + tl * axis
            thin, wide = ("thread", "visible") if sectioned else ("hidden", "hidden")
            for s in (-1.0, 1.0):
                out.append(Seg(to_view(mouth + s * r * perp, axes), to_view(end + s * r * perp, axes), thin))
            if not (site.through and tl >= site.length - 1e-6):  # a thread that runs out of the hole has no end line
                out.append(Seg(to_view(end - r * perp, axes), to_view(end + r * perp, axes), wide))
    return out


def annotations(node, frame, profile, view: str, *, assembly=None, hidden: bool = True,
                sectioned: bool = False) -> list:
    """The centre lines, pitch circles and cosmetic threads of `node`'s holes (`hole_sites`) in the `VIEWS` named
    `view`, in its coordinates (those of `project` of `shop_body`), canonical (`model.canonical`)."""
    sites = hole_sites(node, frame, profile, assembly)
    return view_annotations(sites, view, hidden=hidden, sectioned=sectioned)


def view_annotations(sites, view: str, *, hidden: bool = True, sectioned: bool = False) -> list:
    """`annotations` from `hole_sites` already read (a drawing reads them once for all its views), canonical."""
    axes = view_axes(*VIEWS[view])
    out = []
    for s in sites:
        out += site_lines(s, axes, hidden=hidden, sectioned=sectioned)
    for pc in pitch_circles(sites):
        if abs(abs(float(np.dot(pc.axis, axes[2]))) - 1) < 1e-6:
            out.append(Arc(to_view(pc.centre, axes), pc.radius, 0.0, 360.0, "centre"))
    return list(canonical(out))


# --- external threads, drawn cosmetic (ISO 6410-1) --------------------------------------------------------------


@dataclass(frozen=True)
class ThreadSite:
    """One external `Thread` in the shop frame (drawings, round two): its `feature` path, its `start` (on the axis,
    where it stands on its face) and unit `axis` toward its free end, its `length`, its `major` and `minor` radii,
    and whether `free` is its end's (False: neither its start nor its end face was found, the end assumed)."""

    feature: str
    start: tuple
    axis: tuple
    length: float
    major: float
    minor: float
    free: bool = True

    def end(self) -> np.ndarray:
        return np.asarray(self.start, float) + self.length * np.asarray(self.axis, float)


def _face_bounds(face, trsf) -> tuple:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(BRepBuilderAPI_Transform(face, trsf, True).Shape(), box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return np.array([lo.X(), lo.Y(), lo.Z()]), np.array([hi.X(), hi.Y(), hi.Z()])


def thread_sites(node, frame) -> list[ThreadSite]:
    """Each external `Thread` of `node`'s part, read from its core (`side`, a cylinder at the minor diameter) in
    `node`'s own body, in `frame`: its axis along a shop axis (an oblique one is left out), its extent along it, its
    free end where its `end` face is (else away from its `start` face, else the end farther from the blank's
    middle)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder

    from aicad.thread.feature import Thread

    body = node.local_body
    if body is None:
        return []
    trsf = frame.trsf()
    rot = np.array(frame.rotation, float)
    out = []
    for f in node.part.features:
        if not isinstance(f, Thread):
            continue
        roles: dict = {}
        for key, tags in body.table.faces.items():
            for t in tags:
                if t.feature is f:
                    roles.setdefault(t.role, []).append(getattr(key, "face", key))
        sides = [s for s in roles.get("side", ()) if BRepAdaptor_Surface(s).GetType() == GeomAbs_Cylinder]
        if not sides:
            continue
        cyl = BRepAdaptor_Surface(sides[0]).Cylinder()
        d = cyl.Axis().Direction()
        u = rot @ np.array([d.X(), d.Y(), d.Z()])
        k = int(np.argmax(np.abs(u)))
        if abs(abs(float(u[k])) - 1) > 1e-9:
            continue
        u = np.eye(3)[k]
        boxes = [_face_bounds(s, trsf) for s in sides]
        lo, hi = min(b[0][k] for b in boxes), max(b[1][k] for b in boxes)
        loc = cyl.Location()  # on its axis: a side split by a flat or a cross hole has its box off it
        centre = np.array(frame.apply((loc.X(), loc.Y(), loc.Z())), float)
        free, toward_hi = True, None
        for role, sign in (("end", 1.0), ("start", -1.0)):
            if roles.get(role):
                b = _face_bounds(roles[role][0], trsf)
                at = (b[0][k] + b[1][k]) / 2
                toward_hi = (abs(at - hi) < abs(at - lo)) == (sign > 0)
                break
        if toward_hi is None:
            free, toward_hi = False, abs(hi - frame.size[k] / 2) > abs(lo - frame.size[k] / 2)
        axis = u if toward_hi else -u
        start = np.array(centre, float)
        start[k] = lo if toward_hi else hi
        out.append(ThreadSite(f.path, tuple(float(c) + 0.0 for c in start), tuple(float(c) + 0.0 for c in axis),
                              float(hi - lo), float(f.spec.major_d.value) / 2, float(cyl.Radius()), free))
    return out


COSMETIC_GAP = 0.05  # mm: the core kept inside the minor diameter when the thread's band is filled


def _cylinder(site: ThreadSite, r: float, pad: float = 0.0):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder

    a = np.asarray(site.axis, float)
    p = np.asarray(site.start, float) - pad * a
    ax = gp_Ax2(gp_Pnt(*p), gp_Dir(*a))
    return BRepPrimAPI_MakeCylinder(ax, r, site.length + 2 * pad).Shape()


def cosmetic_body(shape, sites):
    """`shape` (in the shop frame) with each thread of `sites` drawn cosmetic (ISO 6410-1; the step-dims carry-over:
    the helix was drawn, dense at a small scale): its band from the core to the major diameter made a plain cylinder
    (what lies inside the core, a bore, kept), so the views show its major diameter as a solid outline; the thin
    minor-diameter lines are `thread_lines`'. A thread whose booleans fail, or leave other than one solid, is left
    drawn as modelled."""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopAbs import TopAbs_SOLID

    from aicad.kernel.nondestructive import nd_common, nd_cut, nd_fuse

    def solids(s) -> int:
        ex, n = TopExp_Explorer(s, TopAbs_SOLID), 0
        while ex.More():
            n += 1
            ex.Next()
        return n

    out = shape
    for site in sites:
        try:
            outer = nd_cut(out, _cylinder(site, site.major + 0.05))
            inner = nd_common(out, _cylinder(site, site.minor - COSMETIC_GAP))
            band = nd_cut(_cylinder(site, site.major), _cylinder(site, site.minor - COSMETIC_GAP, 1.0))
            if not (outer.IsDone() and inner.IsDone() and band.IsDone()):
                continue
            joined = nd_fuse(outer.Shape(), band.Shape())
            if not joined.IsDone():
                continue
            got = joined.Shape()
            if solids(inner.Shape()):
                again = nd_fuse(got, inner.Shape())
                if not again.IsDone():
                    continue
                got = again.Shape()
            unify = ShapeUpgrade_UnifySameDomain(got, True, True, False)
            unify.Build()
            got = unify.Shape()
            if solids(got) != solids(shape):
                continue
            out = got
        except Exception:  # noqa: BLE001 - OCCT's booleans on a helix: drawn as modelled at worst
            continue
    return out


def thread_lines(sites, view: str) -> list:
    """Each thread of `sites` in the view `view` (ISO 6410-1): side on, the two thin lines at its minor diameter over
    its length; end on and seen from its free end, the thin 3/4 circle at its minor diameter."""
    axes = view_axes(*VIEWS[view])
    toward = axes[2]
    out = []
    for s in sites:
        a = np.asarray(s.axis, float)
        along = float(a @ toward)
        if abs(along) < 1e-6:
            perp = np.cross(toward, a)
            p, q = np.asarray(s.start, float), s.end()
            for sign in (-1.0, 1.0):
                out.append(Seg(to_view(p + sign * s.minor * perp, axes), to_view(q + sign * s.minor * perp, axes),
                               "thread"))
        elif along > 1 - 1e-6:
            out.append(Arc(to_view(s.end(), axes), s.minor, *THREAD_GAP, "thread"))
    return out
