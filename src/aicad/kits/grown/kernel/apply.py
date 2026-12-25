"""A `Grow` built (grown bodies spec §3, plan T3): its brief read in the plane, laid out and drawn (cached), and the
drawn region swept into a solid with its roles.

- **The brief** (`brief_of`): each sketch's outline sampled in the plane's (u, v) to `CHORD` (so a keep's arc and an
  avoid's circle on one radius stay within the form's tolerance of each other), a ring's sector likewise, each port
  read where its frame's origin falls on the plane; a bearing's load spread over its loaded half as the cosine of the
  angle from `toward`, a pressure shared to the points of its edge. A part direction (`"-z"`) is projected onto the
  plane and must lie in it (to `IN_PLANE`). A port's stated `load=` must agree with the load put at it to
  `LOAD_AGREES`, else `grow-load-direction`.
- **The solve** (`grown`): the layout (`aicad.kits.grown.kernel.layout`) and the region (`aicad.kits.grown.kernel.form`), kept by
  the digest of the brief, the rules, the form and the solver's own source (`VERSION`: the layout's, the form's, the
  plain types' and this module's): in-process, and in the solve store's `grown/` (`aicad.kernel.solve_store`), the
  layout whole (its reactions too), so a rebuild of the part does not lay it out again and reads what a fresh solve
  would.
- **The solid** (`grown_solid`): the region's loops as one planar face, its segments as exact edges (lines, three-point
  arcs, and each spline the very cubic `segment_points` samples: the not-a-knot or natural B-spline of its points
  open, the periodic one closed, both chord-length), swept `thickness` along the plane's normal by `ops.extrude`
  with the rules' taper (narrower away from the plane). `side[k]` is region segment k's face (outer loop first, then
  the holes, in order); `keep[i]` the side faces whose segment lies on keep i's outline (to `ON_KEEP`).

`grown_how` is what `aicad inspect` shows of it: the members, their forces and widths, the mass against the solid
envelope's."""
import dataclasses
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
from OCP.gp import gp_Pln
from OCP.TopAbs import TopAbs_EDGE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from aicad.core import grow_types
from aicad.core.graph import ModelError, Ref
from aicad.kits.grown import grown_types
from aicad.kits.grown.grow import Grow, GrowKeep, GrowLoad
from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, Flanged, GrownLoop, GrownMember, Layout, Region
from aicad.core.part import Port
from aicad.errors import AicadError
from aicad.kits.grown.kernel import check_plane
from aicad.kits.grown.kernel import flange as grow_flange
from aicad.kits.grown.kernel import form as grow_form
from aicad.kits.grown.kernel import layout as grow_layout
from aicad.kits.grown.kernel import plane_fe as grow_plane_fe
from aicad.kits.grown.kernel.draft_outline import (
    keeps_of_segments,
    run_on_keeps,
    split_at_keeps,
)
from aicad.kernel import ops as ops_module
from aicad.kernel import solve_store
from aicad.kernel.feature_apply import join_solid, local_frame, placed_frames
from aicad.kernel.frames import Frame
from aicad.kits.grown.kernel.draft import drafted, edge_of
from aicad.kernel.op_guards import kernel_errors, shape_or_raise
from aicad.kernel.ops import cut_body, extrude
from aicad.kernel.serialize import SerializeError, dump_tagged, load_tagged
from aicad.kernel.sketch import SketchFace, sketch_face
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.process import grow_rules_of
from aicad.profile import active_profile
from aicad.refs.tags import Tag, TagTable

CHORD = 0.001        # mm: a sketch's curves sampled this close (under the form's TOL/2, 0.005mm)
IN_PLANE = math.radians(1.0)    # a part direction given for the plane lies within this of it
LOAD_AGREES = math.radians(10.0)  # a port's stated load and the load put at it agree within this
GRID = 24            # a circle's grid of angles is a multiple of this many steps round
DEFAULT_FORM = "soft"  # until a process names its own (plan T4): the casting's
STORE_KIND = "grown"
PIN_CONTACTS = (((1.0, 0.0), "u+"), ((0.0, 1.0), "v+"), ((-1.0, 0.0), "u-"), ((0.0, -1.0), "v-"))  # Grow.pin


def _version(*files: Path) -> str:
    return hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:16]


# the solver's own sources: the plain data and every module of this folder, which lays a grown body out and draws it
_SOURCES = (Path(grow_types.__file__), Path(grown_types.__file__), *sorted(Path(__file__).parent.glob("*.py")))
VERSION = _version(*_SOURCES)
_memo: dict = {}  # digest -> (Layout, Region): this process's solves


@dataclasses.dataclass(frozen=True)
class Grown:
    """A `Grow` solved: its `brief`, `rules`, `form`, `layout`, drawn `region`, the `plane` frame it lies in, and the
    solve's `digest`; its `section` ("flat" or "flanged") and a flanged one's sized `flanged` (its web and rims; None
    where the section is flat, or flanged but no web and rims meet the margin: then drawn flat, `flat_why` says so)."""

    brief: Brief2D
    rules: GrowRules
    form: str
    layout: Layout
    region: Region
    plane: Frame
    digest: str
    section: str = "flat"
    flanged: Flanged | None = None
    flat_why: str | None = None


def _error(feature: Grow, message: str, *, load: bool = False) -> ModelError:
    """The feature's refusal: `bad-feature-args`, or `grow-load-direction` (`load`) for a force against its port's."""
    if load:
        return ModelError(message, path=feature.path, code="grow-load-direction", source=feature._source)
    return ModelError(message, path=feature.path, code="bad-feature-args", source=feature._source)


# --- the brief ---------------------------------------------------------------------------------------------------


def _flat_frame(offset=(0.0, 0.0), turn: float = 0.0) -> Frame:
    """A frame in the plane's own (u, v) as x and y: a sketch drawn in it reads its (u, v) as (x, y)."""
    a = math.radians(turn)
    c, s = math.cos(a), math.sin(a)
    return Frame((offset[0], offset[1], 0.0), (c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0))


def _outline(sketch, offset=(0.0, 0.0)) -> list:
    """The sketch's outline as (u, v) points, `CHORD` apart at most off its curves, placed by its own `.at()` and
    moved by `offset`. A circular edge is sampled on its radius's grid of angles (`_arc_points`)."""
    p = sketch.placement
    at = (offset[0] + (p.offset[0] if p else 0.0), offset[1] + (p.offset[1] if p else 0.0))
    sf = sketch_face(sketch.kind, sketch.dims, _flat_frame(at, p.turn if p else 0.0))
    wire = BRepTools.OuterWire_s(sf.face)
    explorer = BRepTools_WireExplorer(wire, sf.face)
    out: list = []
    while explorer.More():
        edge = explorer.Current()
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        reverse = edge.Orientation() == TopAbs_REVERSED
        if curve.GetType() == GeomAbs_Circle:
            circ = curve.Circle()
            c = (circ.Location().X(), circ.Location().Y())
            q0, q1 = curve.Value(first), curve.Value(last)
            ends = [(q0.X(), q0.Y()), (q1.X(), q1.Y())]
            ccw = circ.Axis().Direction().Z() > 0
            if reverse:
                ends.reverse()
                ccw = not ccw
            a0 = math.atan2(ends[0][1] - c[1], ends[0][0] - c[0])
            a1 = math.atan2(ends[1][1] - c[1], ends[1][0] - c[0])
            sweep = (a1 - a0) % (2 * math.pi) if ccw else -((a0 - a1) % (2 * math.pi))
            if abs(sweep) < 1e-12:
                sweep = 2 * math.pi if ccw else -2 * math.pi
            pts = _arc_points(c, circ.Radius(), a0, a0 + sweep)
        else:
            if curve.GetType() == GeomAbs_Line:
                params = [first, last]
            else:
                sampler = GCPnts_QuasiUniformDeflection(curve, CHORD, first, last)
                params = [sampler.Parameter(i) for i in range(1, sampler.NbPoints() + 1)]
            if reverse:
                params.reverse()
            pts = [(curve.Value(t).X(), curve.Value(t).Y()) for t in params]
        for pt in pts[:-1]:
            if not out or math.dist(out[-1], pt) > 1e-9:
                out.append(pt)
        explorer.Next()
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-9:
        out.pop()
    return out


def _arc_points(c, r: float, a0: float, a1: float) -> list:
    """Points on the arc radius `r` about `c` from angle `a0` to `a1` (radians, either way), ends included: between
    them the angles of the radius's own grid (a whole number of steps round, a multiple of `GRID`, each `CHORD` off
    the arc at most, from +u: so a circle about a symmetric brief's centre is as symmetric as the brief), so two arcs on one circle (a ring keep's bore and the avoid's) share their vertices and the booleans meet
    no crossing chords."""
    n = math.ceil(2 * math.pi / (2 * math.acos(max(-1.0, 1 - CHORD / r))))
    n = GRID * math.ceil(n / GRID)  # a multiple of 24: the grid maps onto itself under every mirror through +u and
    #                                 every turn of order 2, 3, 4, 6, 8, 12 (a circle sampled on it stays symmetric)
    step = 2 * math.pi / n
    lo, hi = min(a0, a1), max(a0, a1)
    grid = [k * step for k in range(math.floor(lo / step) + 1, math.ceil(hi / step))]
    grid = [a for a in grid if lo + 1e-9 < a < hi - 1e-9]
    angles = [a0, *(grid if a1 >= a0 else grid[::-1]), a1]
    return [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in angles]


def _ring(c, keep: GrowKeep) -> list:
    """A ring keep's outline: its outer arc counter-clockwise, then its inner arc back (a full ring joined at +u)."""
    a0, a1 = (math.radians(a) for a in keep.span) if keep.span is not None else (0.0, 2 * math.pi)
    outer = _arc_points(c, keep.inner + keep.wall, a0, a1)
    inner = _arc_points(c, keep.inner, a1, a0)
    return outer + inner


class _Plane:
    """The plane's frame, and points and directions of the part read in its (u, v)."""

    def __init__(self, feature: Grow, frame_of):
        self.feature, self.frame_of = feature, frame_of
        self.frame = frame_of(feature.plane)

    def point(self, at):
        if not isinstance(at, Port):
            return at
        o = self.frame_of(at.ref).origin
        d = [a - b for a, b in zip(o, self.frame.origin)]
        return (sum(x * y for x, y in zip(d, self.frame.u)), sum(x * y for x, y in zip(d, self.frame.v)))

    def direction(self, given, what: str) -> tuple:
        kind, d = given
        if kind == "plane":
            return d
        u = sum(a * b for a, b in zip(d, self.frame.u))
        v = sum(a * b for a, b in zip(d, self.frame.v))
        n = sum(a * b for a, b in zip(d, self.frame.n))
        if abs(n) > math.sin(IN_PLANE) or math.hypot(u, v) == 0:
            raise _error(self.feature, f"{what} {_shown(d)} does not lie in the grown body's plane (normal "
                                       f"{_shown(self.frame.n)}): give it as (du, dv) in the plane")
        h = math.hypot(u, v)
        return (u / h, v / h)

    def agrees(self, port, along: tuple, what: str) -> None:
        """A port's stated load against the load put at it (`along`, a unit (u, v))."""
        if not isinstance(port, Port) or port.load is None:
            return
        f = [along[0] * a + along[1] * b for a, b in zip(self.frame.u, self.frame.v)]
        cos = sum(a * b for a, b in zip(f, port.load)) / math.sqrt(sum(c * c for c in port.load))
        angle = math.degrees(math.acos(max(-1.0, min(1.0, cos))))
        if angle > math.degrees(LOAD_AGREES):
            raise _error(self.feature, f"{what} at port {port} pushes {angle:.0f}deg off the load that port states "
                                       f"({_shown(port.load)}): the two must agree within "
                                       f"{math.degrees(LOAD_AGREES):g}deg", load=True)


def _shown(v) -> str:
    return "(" + ", ".join(f"{round(c, 4):g}" for c in v) + ")"


def _loads(plane: _Plane, load: GrowLoad, thickness: float) -> list:
    """`[((u, v), (fu, fv)), ...]`: one load as point forces."""
    if load.kind == "force":
        h = math.hypot(*load.force)
        plane.agrees(load.at, (load.force[0] / h, load.force[1] / h), "Grow.force")
        return [(plane.point(load.at), load.force)]
    if load.kind == "bearing":
        c = plane.point(load.at)
        t = plane.direction(load.toward, "Grow.bearing toward")
        plane.agrees(load.at, t, "Grow.bearing")
        angles = [math.radians(-90 + 180 * (k + 0.5) / load.nodes) for k in range(load.nodes)]
        weights = [math.cos(a) for a in angles]
        scale = load.total / sum(w * math.cos(a) for w, a in zip(weights, angles))
        out = []
        for a, w in zip(angles, weights):
            d = (t[0] * math.cos(a) - t[1] * math.sin(a), t[0] * math.sin(a) + t[1] * math.cos(a))
            out.append(((c[0] + load.r * d[0], c[1] + load.r * d[1]), (scale * w * d[0], scale * w * d[1])))
        return out
    pts = load.points
    shares = {p: [0.0, 0.0] for p in pts}
    for a, b in zip(pts, pts[1:]):
        length = math.dist(a, b)
        left = (-(b[1] - a[1]) / length, (b[0] - a[0]) / length)
        f = load.p * thickness * length / 2
        for q in (a, b):
            shares[q][0] += f * left[0]
            shares[q][1] += f * left[1]
    return [(p, tuple(f)) for p, f in shares.items()]


def _merged(forces: list) -> tuple:
    """Point forces at one point (to 1e-9mm) summed, in first-seen order."""
    out: list = []
    for p, f in forces:
        for i, (q, g) in enumerate(out):
            if math.dist(p, q) <= 1e-9:
                out[i] = (q, (g[0] + f[0], g[1] + f[1]))
                break
        else:
            out.append((tuple(map(float, p)), tuple(map(float, f))))
    return tuple(out)


def hole_ring(keep: GrowKeep, wall: float, taper: float, square: bool) -> tuple[float, float]:
    """`(bore, outer)`: a stated hole's radii as cast (`Grow.hole`). The bore its finished radius less its stock; the
    ring's outer radius such that its thinnest wall, at the far face where the process's taper (`taper`, mm over the
    thickness, its `thickness · tan(taper)`) has narrowed the ring and opened the bore, still holds `wall` from the
    larger of the finished bore and the bore as cast there; `square` (the keep machined, `machined(g.keep[i])`)
    draws the bore square. The ring's outside is drafted either way (`_bored_on`: a machined hole is bored, its ring
    cast)."""
    d = 0.0 if square else taper
    bore = keep.inner - keep.stock
    inner = max(keep.inner, bore + d) if keep.stock > 0 else bore + d
    return bore, inner + wall + taper


def brief_of(feature: Grow, frame_of, wall: float = 0.0, taper: float = 0.0) -> tuple[Brief2D, Frame]:
    """`(brief, plane frame)`: the feature's brief in its plane's (u, v); `frame_of(ref)` gives a frame ref's frame in
    the part's own axes as the feature applies. A stated hole (`Grow.hole`) is a whole ring kept (its wall, or
    `wall` where it gives none: the process's least member, held at the thinnest after `taper`, `hole_ring`), its
    bore as cast avoided (after the feature's own avoids) and listed in `holes`."""
    plane = _Plane(feature, frame_of)
    keeps, bores, holes = [], [], []
    square = _machined_keeps(feature) if feature.owner is not None else set()
    for i, k in enumerate(feature.keeps):
        if k.kind == "hole":
            c = plane.point(k.at)
            bore, outer = hole_ring(k, k.wall or wall, taper, i in square)
            ring = dataclasses.replace(k, inner=bore, wall=outer - bore, span=None)
            keeps.append(_ring(c, ring))
            bores.append(tuple(_arc_points(c, bore, 0.0, 2 * math.pi)[:-1]))
            holes.append((tuple(map(float, c)), float(bore), float(outer)))
        elif k.kind == "ring":
            keeps.append(_ring(plane.point(k.at), k))
        elif k.kind == "boss":
            keeps.append(_outline(k.sketch, plane.point(k.at)))
        else:
            keeps.append(_outline(k.sketch))
    supports = []
    for s in feature.supports:
        if s.kind == "pin":  # four outward contacts on the pin's circle: no moment about its centre
            c = plane.point(s.at)
            supports += [((float(c[0] + s.r * du), float(c[1] + s.r * dv)), fixes)
                         for (du, dv), fixes in PIN_CONTACTS]
            continue
        fixes = "uv"
        if s.kind == "guided":
            d = plane.direction(s.along, "Grow.guided along")
            if abs(abs(d[0]) - 1) <= 1 - math.cos(IN_PLANE):
                fixes = "v"
            elif abs(abs(d[1]) - 1) <= 1 - math.cos(IN_PLANE):
                fixes = "u"
            else:
                raise _error(feature, f"Grow.guided along {_shown(d)}: a guide runs along the plane's u or v")
        elif s.kind == "contact":  # pushes the body one way across the face: a signed reaction (layout's "u+" ...)
            d = plane.direction(s.along, "Grow.contact push")
            if abs(abs(d[0]) - 1) <= 1 - math.cos(IN_PLANE):
                fixes = "u+" if d[0] > 0 else "u-"
            elif abs(abs(d[1]) - 1) <= 1 - math.cos(IN_PLANE):
                fixes = "v+" if d[1] > 0 else "v-"
            else:
                raise _error(feature, f"Grow.contact push {_shown(d)}: a contact pushes along the plane's u or v")
        supports.append((tuple(map(float, plane.point(s.at))), fixes))
    cases = tuple(_merged([f for load in case for f in _loads(plane, load, feature.thickness)])
                  for case in feature.cases)
    brief = Brief2D(space=(tuple(_outline(feature.space)),), keep=tuple(tuple(k) for k in keeps),
                    avoid=tuple(tuple(_outline(a)) for a in feature.avoid) + tuple(bores), cases=cases,
                    supports=tuple(supports), thickness=feature.thickness, margin=feature.margin, holes=tuple(holes))
    return brief, plane.frame


def rules_of(feature: Grow, profile, plane: Frame) -> GrowRules:
    """The process's rules for the feature's part (`aicad.process.grow_rules_of`, in the plane `plane` at the feature's
    thickness), with the feature's `min_member` and `round` laid over them."""
    rules = grow_rules_of(feature.owner, profile, plane.n, plane_u=plane.u, thickness=feature.thickness)
    if feature.min_member is not None:
        rules = dataclasses.replace(rules, min_member=feature.min_member)
    if feature.round is not None:
        rules = dataclasses.replace(rules, inside_r=feature.round, outside_r=feature.round)
    return rules


def _frame_key(feature: Grow, ref):
    """`(feature, None)` for the plane, `(feature, i)` for its port `i` (`Grow.ports`, in order), None for neither."""
    if ref is feature.plane:
        return (feature, None)
    for i, port in enumerate(feature.ports()):
        if ref is port.ref:
            return (feature, i)
    return None


def recording(feature: Grow, frame_of, into: dict):
    """`frame_of`, each frame it gives for the feature's plane or a port kept in `into` (`Built.drilled`, by
    `_frame_key`): the frames the build read the brief in, which `recorded` gives back."""

    def read(ref):
        frame = frame_of(ref)
        key = _frame_key(feature, ref)
        if key is not None:
            into[key] = frame
        return frame

    return read


def recorded(feature: Grow, drilled: dict):
    """A `frame_of` giving the frames the feature's build read (`recording`), so a check reads the brief where the
    build did, never off the finished body (a later cut moves a face's centroid). A frame its build never recorded (a
    hand-built node) is `not-measurable`."""

    def read(ref):
        key = _frame_key(feature, ref)
        if key is None or key not in drilled:
            raise ModelError(f"{feature.path} was not grown in its part's build", path=feature.path,
                             code="not-measurable", source=feature._source)
        return drilled[key]

    return read


# --- the solve and its store ------------------------------------------------------------------------------------


def _plain(x):
    if isinstance(x, (tuple, list)):
        return [_plain(c) for c in x]
    if isinstance(x, (float, int, np.floating, np.integer)) and not isinstance(x, bool):
        return float(x)
    return x


def digest(brief: Brief2D, rules: GrowRules, form: str, section: str = "flat") -> str:
    """The solve's key: the brief, the rules, the form, the section and `VERSION`."""
    body = json.dumps([_plain(dataclasses.astuple(brief)), _plain(dataclasses.astuple(rules)), form, section],
                      separators=(",", ":"))
    return solve_store.digest("grow", VERSION, body)


def _tupled(x):
    return tuple(_tupled(c) for c in x) if isinstance(x, list) else x


def _dumped(lay: Layout, region: Region, flanged: Flanged | None = None, why: str | None = None) -> str:
    members = [[list(m.a), list(m.b), m.force, list(m.forces), m.width] for m in lay.members]
    loops = [[[_plain(s) for s in loop.segments] for loop in group] for group in (region.outer, region.holes)]
    return json.dumps({"members": members, "volume": lay.volume, "envelope": lay.envelope_volume,
                       "residual": lay.residual, "reactions": _plain(lay.reactions), "loops": loops,
                       "flanged": None if flanged is None else [flanged.web, flanged.rim], "flat_why": why})


def _loaded(text: str) -> tuple:
    got = json.loads(text)
    members = tuple(GrownMember(a=tuple(a), b=tuple(b), force=f, forces=tuple(fs), width=w)
                    for a, b, f, fs, w in got["members"])
    lay = Layout(members=members, volume=got["volume"], envelope_volume=got["envelope"], residual=got["residual"],
                 reactions=_tupled(got["reactions"]))
    outer, holes = (tuple(GrownLoop(tuple(_segment(s) for s in loop)) for loop in group) for group in got["loops"])
    f = got.get("flanged")
    return lay, Region(outer=outer, holes=holes), (Flanged(*f) if f else None), got.get("flat_why")


def _segment(s: list) -> tuple:
    if s[0] == "spline":
        return ("spline", _tupled(s[1]), bool(s[2]))
    if s[0] == "arc":
        return ("arc", tuple(s[1]), tuple(s[2]), tuple(s[3]), bool(s[4]))
    return ("line", tuple(s[1]), tuple(s[2]))


def grown(feature: Grow, frame_of, profile) -> Grown:
    """The feature solved (see the module): from this process's memo, else the solve store, else laid out, drawn and
    stored. A brief no layout can meet is the layout's `GrowError` (its code), a form that cannot be drawn its
    `GrowFormError`, each as the feature's error."""
    brief, plane = brief_of(feature, frame_of)
    rules = rules_of(feature, profile, plane)
    if any(k.kind == "hole" for k in feature.keeps):
        brief, plane = brief_of(feature, frame_of, wall=rules.min_member,
                                taper=feature.thickness * math.tan(math.radians(rules.taper_deg)))
    form = feature.form if feature.form is not None else DEFAULT_FORM
    if form not in grow_form.FORMS:
        raise _error(feature, f"Grow form {form!r} is not a form; the forms are {', '.join(sorted(grow_form.FORMS))}")
    section = feature.section if feature.section is not None else rules.section
    key = digest(brief, rules, form, section)
    hit = _memo.get(key)
    if hit is None:
        stored = solve_store.get(STORE_KIND, key)
        if stored is not None and "json" in stored:
            try:
                hit = _loaded(str(stored["json"]))
            except (ValueError, KeyError, TypeError, IndexError):
                hit = None
    if hit is None:
        try:
            lay = grow_layout.layout(brief, rules)
            # a flanged section is sized on the flat outline as the evening fits it, its inside corners unchecked
            # (`strict`): the outline drawn is checked either way (`flanged_region`)
            region = grow_form.draw(lay, brief, rules, form, strict=section != "flanged")
            flanged, why = None, None
            if section == "flanged":
                region, flanged, why = flanged_region(lay, brief, rules, form, region)
        except AicadError as err:
            raise AicadError(err.message, code=err.code, path=feature.path, source=feature._source) from None
        hit = (lay, region, flanged, why)
        solve_store.put(STORE_KIND, key, {"json": _dumped(*hit)})
    _memo[key] = hit
    return Grown(brief, rules, form, hit[0], hit[1], plane, key, section, hit[2], hit[3])


def flanged_region(lay: Layout, brief: Brief2D, rules: GrowRules, form: str, region: Region) -> tuple:
    """`(region, flanged, why)`: a flanged section's outline and its web and rims (grown bodies spec §5d). The web
    and rims are sized on the flat body's far face (`flange.size`: least volume at the margin, the rims' free edges'
    concentration held too), the form drawn again evening the rims' stress at that section (`form.draw(flanged=)`),
    and the section sized again on that outline; the lighter of the two flanged bodies is kept. Where no web and rims
    meet the margin on the flat outline the body stays flat (`flanged` None, `why` the reason). `region` is the flat
    outline drawn with `strict` False; whichever flat outline is kept is drawn strict (no inside corner under the
    process's radius), sized again when flanged, and the unchecked one kept only where the strict one sizes no
    flange."""

    def kt(sol) -> float:
        return check_plane.worst_kt(sol, brief)

    def sized(r: Region) -> tuple:
        near = grow_form.region_polygon(r)
        f, _ = grow_flange.size(grow_flange.far_face(near, brief, rules), brief, rules, kt=kt)
        if f is None:
            return None, math.inf
        return f, grow_flange.volume(near, grow_flange.pockets(near, brief, rules, f), brief, f)

    f0, v0 = sized(region)
    if f0 is None:
        return grow_form.draw(lay, brief, rules, form), None, (
            "no web and rims meet the margin on its outline (or none leaves a pocket worth making): drawn flat")
    evened = grow_form.draw(lay, brief, rules, form, flanged=f0)
    f1, v1 = sized(evened)
    if f1 is not None and v1 < v0:
        return evened, f1, None
    strict = grow_form.draw(lay, brief, rules, form)
    fs, _ = sized(strict)
    if fs is not None:
        return strict, fs, None
    return region, f0, None


# --- the solid ---------------------------------------------------------------------------------------------------


def region_face(feature: Grow, region: Region, frame: Frame) -> SketchFace:
    """The region as one planar face in `frame` (its (u, v) the plane's), each segment's edge keyed by its index
    (the outer loop's first, then the holes', in order)."""
    edges: dict = {}
    wires = []
    for loop in (*region.outer, *region.holes):
        maker = BRepBuilderAPI_MakeWire()
        for seg in loop.segments:
            maker.Add(edge_of(frame, seg))
            if not maker.IsDone():
                raise KernelOpError(feature, f"grow failed: the region's segment {len(edges)} does not join its "
                                             "loop")
            edges[len(edges)] = maker.Edge()
        wires.append(maker.Wire())
    face = BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), wires[0], True)
    for w in wires[1:]:
        face.Add(w)
    if not face.IsDone():
        raise KernelOpError(feature, "grow failed: the region's loops do not bound a face")
    return SketchFace(face.Face(), edges, frame)


def _machined_keeps(feature: Grow) -> set:
    """The keeps whose faces the part marks machined (`machined(self.g.keep[i])`, `self.g.keep` or the feature
    itself): cut square after casting, so drawn without the taper."""
    every = set(range(len(feature.keeps)))
    out = set()
    for target in (m.target for m in feature.owner.machining):
        if target is feature:
            return every
        if isinstance(target, Ref) and target.node is feature and target.role == "keep":
            out |= every if target.key is None else {target.key}
    return out


def apply(feature: Grow, body: TaggedShape | None, datums: dict, roles: dict, drilled: dict | None) -> TaggedShape:
    """`body` with the feature's solid (`grown_solid`) fused on (`Grow.applied_by`). The plane's frame and its ports'
    as it read them go in `drilled` (`recording`), where `grown_ok` reads them back, never off the finished body."""
    def frame_of(ref):
        return local_frame(body, datums, ref, feature, roles)

    if drilled is not None:
        frame_of = recording(feature, frame_of, drilled)
    new = grown_solid(feature, frame_of, active_profile(),
                      lambda solid, plane: placed_frames(solid, feature, plane, feature.thickness, "start", "end"))
    return join_solid(body, new, feature, roles)


def grown_solid(feature: Grow, frame_of, profile, place) -> TaggedShape:
    """The feature's solid in the part's own axes (see the module), its faces tagged `start`, `end`, `side[k]` and
    `keep[i]`; `start` and `end` framed on the plane by `place(solid, plane)` (the caller's, as an Extrude's are on its
sketch's frame)."""
    g = grown(feature, frame_of, profile)
    head = f"grow thickness={feature.thickness:g}mm taper={g.rules.taper_deg:g}deg failed"
    machined = _machined_keeps(feature) if g.rules.taper_deg else set()
    region = split_at_keeps(g.region, g.brief) if machined else g.region
    on = keeps_of_segments(region, g.brief)
    milled = run_on_keeps(region, _bored_on(feature, g.brief, region, on), machined)   # the square faces, each
    # with the machined keeps it is cut with
    key = solid_key(g, machined)
    new = _stored_solid(feature, key)
    if new is None:
        with kernel_errors(feature, head):
            sf = region_face(feature, region, g.plane)
            if g.rules.taper_deg:
                square = frozenset(milled)
                new = drafted(feature, region, g.plane, sf.edges, sf.face, feature.thickness, g.rules.taper_deg,
                              head, square)
            else:
                new = extrude(feature, sf, feature.thickness)
            if g.flanged is not None:
                new = _pocketed(feature, g, new, head)
        _store_solid(feature, key, new)
    new = place(new, g.plane)
    faces = {}
    frames = dict(new.frames)
    for key, tags in new.table.faces.items():
        side = next((t for t in tags if t.role == "side"), None)
        keeps = (*on.get(side.key, ()), *milled.get(side.key, ())) if side is not None else ()
        more = {Tag(feature, "keep", key=i) for i in keeps}
        faces[key] = frozenset(tags | more)
    for i in {i for keeps in on.values() for i in keeps}:
        keyed = [k for k, tags in faces.items() if Tag(feature, "keep", key=i) in tags]
        if len(keyed) == 1:
            side = next(t for t in faces[keyed[0]] if t.role == "side")
            if side in frames:
                frames[Tag(feature, "keep", key=i)] = frames[side]
    table = TagTable(faces, new.table.last_change, new.table.history)
    return TaggedShape(new.shape, table, frames)



def _bored_on(feature: Grow, brief: Brief2D, region: Region, on: dict) -> dict:
    """`on` (`keeps_of_segments`) with a stated hole's keep (`Grow.hole`) left only on its bore: machined, a hole is
    bored, its ring's outside cast (drafted, as `hole_ring` sizes it)."""
    holes = iter(brief.holes)
    bores = {i: next(holes) for i, k in enumerate(feature.keeps) if k.kind == "hole"}
    segments = [seg for loop in (*region.outer, *region.holes) for seg in loop.segments]

    def bore(seg, i) -> bool:
        c, r, _ = bores[i]
        return (seg[0] == "arc" and math.dist(seg[3], c) <= 1e-6 * (1 + r)
                and abs(math.dist(seg[1], seg[3]) - r) <= 1e-6 * (1 + r))

    out = {}
    for k, keeps in on.items():
        kept = tuple(i for i in keeps if i not in bores or bore(segments[k], i))
        if kept:
            out[k] = kept
    return out


SOLID_KIND = "grown"  # the drawn solid's store kind: the solve store's own, under a key of its own (`solid_key`)
# the kernel the solid is made by: whole, as `ops` alone draws on a dozen of its modules
_SOLID_SOURCES = tuple(sorted(Path(ops_module.__file__).parent.glob("*.py")))
SOLID_VERSION = _version(*_SOLID_SOURCES)


def solid_key(g: Grown, machined: set) -> str:
    """The drawn solid's key: the solve's `digest` (brief, rules, form, section and the sources' `VERSION`), the
    plane's frame it is drawn in, the keeps drawn square (`machined`) and the kernel's own sources (`SOLID_VERSION`):
    a body whose pockets' booleans cost a minute is made once, then read back (a part whose later feature changed or
    failed does not make it again)."""
    frame = [round(float(c), 9) + 0.0 for v in (g.plane.origin, g.plane.u, g.plane.v, g.plane.n) for c in v]
    return solve_store.digest("grow-solid", SOLID_VERSION, g.digest, json.dumps([frame, sorted(machined)]))


def _stored_solid(feature: Grow, key: str) -> TaggedShape | None:
    """The drawn solid stored under `key` (`_store_solid`), its tags the feature's; None on a miss or an entry that
    does not read (the store only saves time)."""
    hit = solve_store.get(SOLID_KIND, key)
    if hit is None or "brep" not in hit:
        return None
    try:
        return load_tagged(np.asarray(hit["brep"], np.uint8).tobytes(), lambda path: feature)
    except (SerializeError, ValueError, TypeError):
        return None


def _store_solid(feature: Grow, key: str, solid: TaggedShape) -> None:
    """Keep the drawn solid (its tags all the feature's) under `key`: bytes of `serialize.dump_tagged`."""
    try:
        data = dump_tagged(solid, lambda node: "grow")
    except SerializeError:
        return
    solve_store.put(SOLID_KIND, key, {"brep": np.frombuffer(data, np.uint8)})


POCKET_LEAD = grow_flange.LEAD   # mm: each pocket's tool starts this far outside its face (no face shared)
# the floor's fillet tried at these x the inside radius (OCCT-783), never under it: the cast-inside-corner lint's least
# radius; `flange.candidates` keeps only pockets deep enough for the largest (`flange.FILLET_MAX`)
FILLET_STEPS = (1.0, 1.02, 1.05, grow_flange.FILLET_MAX)
POCKET_STEP = 0.75  # mm: a pocket's spline through its outline's points this far apart


def _pocketed(feature: Grow, g: Grown, body: TaggedShape, head: str) -> TaggedShape:
    """A flanged body (grown bodies spec §5d): `body` with each face's pockets cut down to the web (`pocket_faces`),
    each pocket drafted narrower toward the web by the rules' taper (drawn from the mould along the plane's normal)
    and its floor filleted to the process's inside radius where the web meets the rims (the pocket at least
    `flange.FLOOR_FILLET` deep for it). The faces the pockets make are tagged `pocket`."""
    t, taper = g.brief.thickness, g.rules.taper_deg
    tan = math.tan(math.radians(taper))
    dp = grow_flange.depth(g.brief, g.flanged)
    fillet = g.rules.inside_r
    near, far = pocket_faces(g)
    # the far face's frame: on the far face, its normal back into the body, (u, v) -> (u, -v) (right-handed)
    back = Frame(g.plane.point(0.0, 0.0, t), g.plane.u, tuple(-x for x in g.plane.v), tuple(-x for x in g.plane.n))
    tools = []
    for pocket, frame, flip in ((near, g.plane, False), (far, back, True)):
        for piece in grow_plane_fe._sorted_polys(pocket):
            if flip:
                piece = Polygon([(u, -v) for u, v in piece.exterior.coords],
                                [[(u, -v) for u, v in r.coords] for r in piece.interiors])
            if tan > 0:   # its opening at the lead's start, so the face's cut is the pocket drawn
                piece = piece.buffer(POCKET_LEAD * tan, join_style="mitre", mitre_limit=1e3)
            region = _pocket_region(piece)
            start = frame.moved_along(-POCKET_LEAD)
            sf = region_face(feature, region, start)
            if tan > 0:
                tool = drafted(feature, region, start, sf.edges, sf.face, dp + POCKET_LEAD, taper, head)
            else:
                tool = extrude(feature, sf, dp + POCKET_LEAD)
            tools.append(_floor_filleted(feature, tool, fillet, head))
    if not tools:
        return body
    return cut_body(body, tools, Tag(feature, "pocket"))


def _pocket_region(piece: Polygon) -> Region:
    """A pocket's outline as one periodic spline per loop, through its polygon's points `POCKET_STEP` apart: the
    pocket (an opening, then a closing, `flange.pockets`) is tangent-continuous, and a fit to lines and arcs left
    1-1.5deg kinks where two arcs met, round which the floor's fillet failed (OCCT-783)."""
    piece = orient(piece, 1.0)

    def loop(ring):
        pts = grow_form._resample(grow_plane_fe.canonical_ring(grow_plane_fe._ring_xy(ring)), POCKET_STEP, True)
        return GrownLoop((("spline", tuple(map(tuple, pts)), True),))

    return Region((loop(piece.exterior),), tuple(loop(r) for r in piece.interiors))


def _floor_filleted(feature: Grow, tool: TaggedShape, r: float, head: str):
    """The pocket's tool with its floor's edges (its `end` face's) rounded to `r`: a concave fillet in the body. A
    fillet OCCT fails or makes invalid (OCCT-783) is made again at the next of `FILLET_STEPS` x it, never under it."""
    if r <= 0:
        return tool.shape
    floors = [k.face for k, tags in tool.table.faces.items() if any(x.role == "end" for x in tags)]
    if len(floors) != 1:
        raise KernelOpError(feature, f"{head}: a pocket's tool has {len(floors)} floors")
    message = f"{head}: a pocket's floor fillet ({r:g}mm) failed"
    for k in FILLET_STEPS:
        try:
            with kernel_errors(feature, message):
                maker = BRepFilletAPI_MakeFillet(tool.shape)
                explorer = TopExp_Explorer(floors[0], TopAbs_EDGE)
                while explorer.More():
                    maker.Add(k * r, TopoDS.Edge(explorer.Current()))
                    explorer.Next()
            return shape_or_raise(maker, feature, message)
        except KernelOpError as err:
            failed = err
    raise failed


def volumes(g: Grown) -> tuple[float, float]:
    """`(body, envelope)` in mm^3. The body: the drawn region swept, the taper counted: Simpson's rule over its near
    section (the region), its middle and its far one (the region eroded by half and all of `thickness · tan(taper)`,
    mitred, as `draft` offsets it), exact while the offset's area is quadratic in its distance (no feature closing).
    The envelope: the space less the avoids', times the thickness, a square block (no taper)."""
    region = grow_form.region_polygon(g.region)
    t = g.brief.thickness
    d = t * math.tan(math.radians(g.rules.taper_deg))
    areas = [region.buffer(-k * d / 2, join_style="mitre", mitre_limit=1e3).area if k else region.area
             for k in range(3)]
    body = t * (areas[0] + 4 * areas[1] + areas[2]) / 6
    return body - pockets_volume(g), grow_form._allowed(g.brief).area * t


def pocket_faces(g: Grown) -> tuple:
    """A flanged body's pockets at its two faces, `(near, far)` shapely geometries in the plane's (u, v) (each made
    from its own face's outline, so the rims are their width at both faces); two empty ones for a flat body."""
    if g.flanged is None:
        return Polygon(), Polygon()
    near = grow_form.region_polygon(g.region)
    far = grow_flange.far_face(near, g.brief, g.rules)
    return (grow_flange.pockets(near, g.brief, g.rules, g.flanged),
            grow_flange.pockets(far, g.brief, g.rules, g.flanged))


def pockets_volume(g: Grown) -> float:
    """What a flanged body's pockets take out (mm^3): each its depth times its section half way down (the draft
    narrows it), 0 for a flat body."""
    if g.flanged is None:
        return 0.0
    dp = grow_flange.depth(g.brief, g.flanged)
    shrink = dp * math.tan(math.radians(g.rules.taper_deg)) / 2
    return sum(dp * (p.buffer(-shrink, join_style="mitre", mitre_limit=1e3).area if shrink > 0 else p.area)
               for p in pocket_faces(g) if not p.is_empty)


def grown_how(g: Grown, density: float | None, built: float | None = None) -> dict:
    """What inspect shows of a grown body: its form, its members (each one's ends, governing force in N, tension +,
    and width in mm), and its volume and mass against the solid envelope's (`density` g/cm3; None: no mass). `built`:
    the part's body's volume as built (mm^3), what the volume and mass then are; None, the drawn body's (`volumes`)."""
    drawn, envelope = volumes(g)
    body = drawn if built is None else built
    out = {"form": g.form, "members": [{"from": [round(c, 3) for c in m.a], "to": [round(c, 3) for c in m.b],
                                        "force": round(m.force, 1), "width": round(m.width, 3)}
                                       for m in g.layout.members],
           "volume": round(body, 1), "envelope_volume": round(envelope, 1), "section": g.section}
    if g.flanged is not None:
        out["web"], out["rim"] = g.flanged.web, g.flanged.rim
        out["flat_volume"] = round(drawn + pockets_volume(g), 1)
    elif g.flat_why is not None:
        out["flat_why"] = g.flat_why
    if density is not None:
        out["mass"] = f"{body * density / 1000:.4g}g"
        if "flat_volume" in out:
            out["flat_mass"] = f"{out['flat_volume'] * density / 1000:.4g}g"
        out["envelope_mass"] = f"{envelope * density / 1000:.4g}g"
    return out

