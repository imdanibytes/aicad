"""The drawing views (M9 spec §1, §2): a made part's shape projected by OpenCascade's hidden-line removal into the
pure drawing model (`aicad.drawing.model`), and the centre lines and cosmetic threads its hole features draw. Kernel.

- `VIEWS`: the standard views in the shop frame (spec §2), each a viewing direction and an up. The screen's right
  is up x (toward the viewer), so `front` (looking +Y) has +X right and +Z up, `top` (looking -Z) +X right and +Y
  up, `right` (looking -X) +Y right and +Z up, `left` -Y right, `back` -X right, `bottom` (looking +Z) +X right and
  -Y up: each view is the one ISO 5456-2 turns about the front view's edges, and first and third angle differ only
  in where the views go (`aicad.drawing.sheet`, Task 4). `iso` looks from +X -Y +Z, Z up.
- `project`: the exact HLR (`HLRBRep_Algo`) of a shape already in its shop frame: visible sharp edges and
  silhouettes (`outline`), hidden ones (`hidden`); smooth (`Rg1`) and seam lines left out. Lines stay segments,
  circles and arcs stay arcs, the rest become polylines at 0.01mm. A hidden line whose samples all lie within
  0.01mm of visible lines is dropped (a through hole's back circle), as is a silhouette on a visible edge. The
  projected shop origin is the view's (0, 0). `exact=False` uses `HLRBRep_PolyAlgo` on a mesh, and the view's label
  says `(approximate: polygonal HLR)`.
- `project_views`: several views of one shape; once an exact view has taken over `SLOW` seconds the rest of that
  shape's views are polygonal (the roadmap's kill). OpenCascade's HLR holds the GIL and has no user break, and a fork
  with the kernel loaded is unsafe (`aicad.supervise`), so a running view cannot be cut short: the first slow view
  is kept exact and the ones after it switch.
- `shop_body`: a made part's own body moved into its shop frame (`kernel.shop_frame`), as `write_parts` writes it.
- `hole_sites` and `annotations`: each hole of the part's `Holes` features and its clips' mount holes, from
  `hole_axes` and the specs (never the B-rep), in the shop frame; and per view their centre lines (ISO 128-2: a
  cross end on, an axis line side on, a pattern's pitch circle) and cosmetic threads (ISO 6410-1: a 3/4 circle end
  on, two thin lines and a wide end line side on)."""
import itertools
import math
import time
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_Transform
from OCP.BRepMesh import BRepMesh_IncrementalMesh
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
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.drawing.model import Arc, Poly, Seg, View2D, canonical, distance, samples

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
COINCIDE = 0.01  # mm: a hidden line this close to visible ones everywhere is dropped
SLOW = 5.0  # s: past this, the shape's next views use polygonal HLR
MESH = 0.05  # mm: the polygonal HLR's mesh deflection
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
    """Line primitives bucketed by their boxes, for the coincidence test."""

    CELL = 5.0

    def __init__(self, prims):
        self.cells: dict = {}
        for p in prims:
            pts = samples(p, 5) if not isinstance(p, Arc) else [p.point(a) for a in range(0, 361, 15)] + [p.c]
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            if isinstance(p, Arc):
                xs, ys = [p.c[0] - p.r, p.c[0] + p.r], [p.c[1] - p.r, p.c[1] + p.r]
            pad = 2 * COINCIDE
            for i in range(self._i(min(xs) - pad), self._i(max(xs) + pad) + 1):
                for j in range(self._i(min(ys) - pad), self._i(max(ys) + pad) + 1):
                    self.cells.setdefault((i, j), []).append(p)

    def _i(self, x: float) -> int:
        return math.floor(x / self.CELL)

    def near(self, q) -> bool:
        for p in self.cells.get((self._i(q[0]), self._i(q[1])), ()):
            if distance(q, p) <= COINCIDE + (DEFLECTION if isinstance(p, Poly) else 0.0) + 1e-9:
                return True
        return False


def _coincident(p, grid) -> bool:
    pts = list(p.points) if isinstance(p, Poly) else samples(p, 9)
    return all(grid.near(q) for q in pts)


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
    grid = _Grid(lines["visible"])
    outline = [p for p in lines["outline"] if not _coincident(p, grid)]
    grid = _Grid(lines["visible"] + outline)
    hidden_lines = [p for p in lines["hidden"] if not _coincident(p, grid)]
    if not exact:
        label = f"{label} {APPROXIMATE}".strip()
    return View2D.of(name, lines["visible"] + outline + hidden_lines, label, approximate=not exact)


def project_views(shape, names, *, hidden: bool = True, exact: bool = True, slow: float = SLOW) -> dict:
    """`{name: View2D}` for the `VIEWS` named, in order; once an exact view took over `slow` seconds, the rest are
    polygonal (`project(exact=False)`)."""
    out, polygonal = {}, not exact
    for name in names:
        direction, up = VIEWS[name]
        t = time.perf_counter()
        out[name] = project(shape, direction, up, hidden=hidden, exact=not polygonal, name=name)
        if not polygonal and time.perf_counter() - t > slow:
            polygonal = True
    return out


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
    from aicad.kernel.hole_checks import OFF, STEP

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
    from aicad.kernel.hole_checks import Rays, hole_axes
    from aicad.kernel.holes import slot_vector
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
        from aicad.kernel.clips import mount_hole
        from aicad.parts.clips import is_clip

        for child in assembly.children.values():
            clip = child.part
            if is_clip(clip) and clip.host.path == node.part.path:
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
    """The pitch circles of the hole patterns among `sites`: a `Holes` feature's holes on one plane (3 or more) that
    lie on one circle (within 1e-3mm) evenly spaced round it, or (4 or more) evenly spaced along an arc of it, every
    gap but one equal within 0.01deg. Three holes are always on some circle, and a rectangle's four too: the even
    spacing tells a bolt circle from them."""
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
        if len(pts) < 3:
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
        arc = len(pts) >= 4 and gaps[-2] - gaps[0] < 0.01
        if even or arc:
            out.append(PitchCircle(key[0], tuple(float(c) + 0.0 for c in centre), group[0].axis, r))
    return out


def _sign_toward(axis, toward) -> float:
    return float(np.dot(axis, toward))


def site_lines(site: HoleSite, axes, *, hidden: bool = True, sectioned: bool = False) -> list:
    """`site`'s centre lines and cosmetic thread in a view (`axes` from `view_axes`): end on (its axis square to the
    view), a centre cross `CENTRE_PAST` past its largest circle (a slot's ends) and a thread's 3/4 circle at the major
    diameter (hidden when the hole opens away from the viewer and stops short of the near side); side on (its axis in
    the view), the axis line `CENTRE_PAST` past its ends and a thread's two thin lines at the major diameter over its
    length with its end line wide (drawn hidden unless `sectioned`, and left out when hidden lines are); an oblique
    hole (iso) draws nothing."""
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
            opens = along < 0 or site.through  # the mouth looks at the viewer, or the hole is open at both faces
            if opens or hidden:
                out.append(Arc(c, site.thread[0], *THREAD_GAP, "thread" if opens else "hidden"))
    elif abs(along) < 1e-6:
        a = to_view(mouth - CENTRE_PAST * axis, axes)
        b = to_view(mouth + (site.length + CENTRE_PAST) * axis, axes)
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
