"""The fab pack's moulds (mould tooling, 2026-10-28): for each moulded part (`process = "mould"`), the pieces of its
mould, `mould/<id>-<part>-<piece>.step` in the part's own axes, its parting surface, `mould/<id>-<part>-parting.step`
(a two-plate mould's), and `mould.md`, what each mould is.

**The pieces** (`pieces`) are cut from a block round the part scaled up by `[mould] shrinkage` about its origin (the
mould is cut that much larger: the part shrinks as it cools), the part's box grown by `max(10mm, 20%)` of its largest
side each way (`margin`). A piece is the block's share it fills less the part and its **shadow** along the piece's way
out (`shadow`: the points whose ray along it meets the part, the union of the prisms back along the way of the faces
that face against it), so it can be drawn off:

- a two-plate mould: the half drawn along the pull is the block above the parting surface (`Mould.two_plate(parting=
  ...)`, else the plane through the part's origin square to the pull) less the part, its shadow along the pull and
  every slide and lifter; the half drawn against it is the rest of the block less the part and those. A stepped
  parting surface's risers (its shut-offs) lean `[mould] shutoff` (Protolabs' least, 3deg) off the pull, widening
  from each step's region (its top) to the plane.
- each `mould_slide()`: the convex hull of its faces' outline seen along its way, run from their deepest point out of the
  block, less the part; each `mould_lifter()`: the same along its rod, run down from its faces at its angle off the pull.
- a segmented mould (a tire's): each tread segment is its sector of the block beyond the split radius less the part;
  the side plates are the block inside it, above and below the plane through the origin square to the axis, each less
  the part and its shadow along its way out; what neither plate nor segment fills inside the split is the core's
  (`cored()`'s name: the tire's bladder). `segments=None` (the idealised mould) cuts no segments: one ring.

The pieces' volumes and the scaled part's are summed against the block's in `mould.md`, a check on the split. Its
limits, said there and as gaps: no gates, runners, ejector pins, cooling or vents (the toolmaker's); one shrinkage for
the whole part; a slide's or lifter's body outside the part is a hull of its faces' outline, not the toolmaker's shape;
a piece whose boolean fails is a gap and the rest are written."""
import math
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform)
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset, BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.fab.gaps import FabGap
from aicad.kernel.common import quiet
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.nondestructive import BooleanFailed, nd_common, nd_cut, nd_fuse
from aicad.core.graph import walk as _nodes

DIR = "mould"
INDEX = "mould.md"
README = (("mould/", "each moulded part's mould (STEP, its own axes): its pieces (two halves, or a tire's segments and "
                     "side plates; its slides and lifters) cut round the part scaled up by the [mould] shrinkage, and a "
                     "two-plate mould's parting surface"),
          ("mould.md", "each mould: its pull, parting surface, shrinkage, pieces (way out, volume), slides, lifters, "
                       "core pins and cores"))
SPLIT_EPS = 1e-6
FACING = math.sin(math.radians(0.5))  # a face whose normal leans this far against a way casts a shadow along it


@dataclass
class MouldPiece:
    """One piece of a mould: its `name` (for files: `half-along`, `segment-3`, `slide-entry`), what it is (`what`), its
    way out (a unit vector, None for a core), its `shape` (None where its boolean failed) and its volume (mm3)."""

    name: str
    what: str
    way: tuple | None
    shape: object
    volume: float = 0.0


@dataclass
class Tooling:
    """A moulded part's mould as cut (`pieces`): its block (`lo`, `hi`, its shape), the part scaled (`part`), its
    pieces, a two-plate mould's parting surface (`parting`, faces, or None), notes and gaps."""

    mould: object
    shrinkage: float
    lo: np.ndarray
    hi: np.ndarray
    block: object
    part: object
    pieces: list = field(default_factory=list)
    parting: object = None
    notes: list = field(default_factory=list)
    failed: list = field(default_factory=list)
    formed: set = field(default_factory=set)


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return abs(props.Mass())


def _box(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return np.array((lo.X(), lo.Y(), lo.Z())), np.array((hi.X(), hi.Y(), hi.Z()))


def margin(lo, hi) -> float:
    """How far the block stands off the part each way: 20% of its largest side, at least 10mm."""
    return max(10.0, 0.2 * float(np.max(hi - lo)))


def _compound(shapes):
    c = TopoDS_Compound()
    b = BRep_Builder()
    b.MakeCompound(c)
    for s in shapes:
        b.Add(c, s)
    return c


def _op(kind, a, tools):
    """`a` less (or with, or common to) every one of `tools` in one boolean, non-destructive; None if it fails."""
    tools = [t for t in tools if t is not None]
    if not tools:
        return a
    try:
        return {"cut": nd_cut, "common": nd_common, "fuse": nd_fuse}[kind](a, *tools).Shape()
    except BooleanFailed:
        return None


def _solid_box(lo, hi):
    return BRepPrimAPI_MakeBox(gp_Pnt(*map(float, lo)), gp_Pnt(*map(float, hi))).Shape()


def _frame(d):
    """A right-handed frame with Z along the unit `d`: (x, y)."""
    d = np.asarray(d, float)
    ref = np.array((1.0, 0.0, 0.0)) if abs(d[0]) < 0.9 else np.array((0.0, 1.0, 0.0))
    x = ref - float(ref @ d) * d
    x /= np.linalg.norm(x)
    return x, np.cross(d, x)


def _halfspace(d, height: float, size: float):
    """The solid below the plane square to the unit `d` at `height` along it (a box `size` across)."""
    d = np.asarray(d, float)
    x, _ = _frame(d)
    corner = height * d - size * d - size * x - size * np.cross(d, x)
    ax = gp_Ax2(gp_Pnt(*map(float, corner)), gp_Dir(*map(float, d)), gp_Dir(*map(float, x)))
    return BRepPrimAPI_MakeBox(ax, 2 * size, 2 * size, size).Shape()


def _points_of(faces, n: int = 16) -> np.ndarray:
    """Points along every edge of `faces` (`n` a edge, ends included)."""
    pts = []
    for face in faces:
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            curve = BRepAdaptor_Curve(TopoDS.Edge(explorer.Current()))
            t0, t1 = curve.FirstParameter(), curve.LastParameter()
            for k in range(n + 1):
                p = curve.Value(t0 + (t1 - t0) * k / n)
                pts.append((p.X(), p.Y(), p.Z()))
            explorer.Next()
    return np.array(pts)


def _hull2(pts):
    """The convex hull of 2D points, counterclockwise (Andrew's monotone chain)."""
    pts = sorted(set((round(float(a), 6), round(float(b), 6)) for a, b in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _polygon_face(points3):
    poly = BRepBuilderAPI_MakePolygon()
    for p in points3:
        poly.Add(gp_Pnt(*map(float, p)))
    poly.Close()
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()


def hull_prism(faces, d, length: float, start_at_max: bool = False):
    """The prism of the convex hull of `faces`' outline seen along the unit `d`, from their deepest point along `d`
    (their farthest with `start_at_max`) `length` on along `d`; None for an outline with no area."""
    d = np.asarray(d, float)
    pts = _points_of(faces)
    if len(pts) == 0:
        return None
    x, y = _frame(d)
    t = pts @ d
    hull = _hull2(np.stack((pts @ x, pts @ y), axis=1))
    if len(hull) < 3:
        return None
    h = float(t.max() if start_at_max else t.min())
    ring = [a * x + b * y + h * d for a, b in hull]
    face = _polygon_face(ring)
    return BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, length * d))).Shape()


def shadow(shape, d, length: float, keep=None) -> list:
    """The prisms whose union, with `shape`, is the part's shadow along the unit `d` (the points whose ray along `d`
    meets it): each face of `shape` facing against `d` somewhere, swept `length` back along `d`; `keep(face)` filters
    the faces read."""
    from aicad.kernel import cnc_brep as brep

    d = np.asarray(d, float)
    out = []
    for face in faces_of(shape):
        if keep is not None and not keep(face):
            continue
        found = brep.samples(face, 4)
        if not found or min(float(n @ d) for _, n in found) > -FACING:
            continue
        try:
            prism = BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, -length * d))).Shape()
        except Exception:  # noqa: BLE001: a face OCCT cannot sweep: its shadow is left out (said as a gap)
            continue
        out.append(prism)
    return out


def _offset_ring(points3, normal, distance: float):
    """The closed polygon `points3` (in a plane square to `normal`) offset outward by `distance`, as a wire."""
    poly = BRepBuilderAPI_MakePolygon()
    for p in points3:
        poly.Add(gp_Pnt(*map(float, p)))
    poly.Close()
    wire = poly.Wire()
    if distance <= SPLIT_EPS:
        return wire
    op = BRepOffsetAPI_MakeOffset(BRepBuilderAPI_MakeFace(wire, True).Face(), GeomAbs_Intersection)
    op.Perform(distance)
    return TopoDS.Wire(op.Shape()) if op.Shape().ShapeType().name == "TopAbs_WIRE" else _first_wire(op.Shape())


def _first_wire(shape):
    from OCP.TopAbs import TopAbs_WIRE

    explorer = TopExp_Explorer(shape, TopAbs_WIRE)
    return TopoDS.Wire(explorer.Current())


def below_surface(mould, lo, hi, shutoff: float, scale: float = 1.0):
    """The solid below `mould`'s parting surface (two-plate), as big as the block (`lo`, `hi`) needs, scaled by
    `scale` about the origin as the part is (1 + its shrinkage): the surface follows the scaled part's rim."""
    from aicad.kits.mould.mould import parting_axes

    d = np.array(mould.pull, float)
    size = 4.0 * float(np.linalg.norm(hi - lo)) + 10.0
    parting = mould.parting
    base = scale * parting.at if parting is not None else 0.0
    below = _halfspace(d, base, size)
    if parting is None or not parting.steps:
        return below
    k, i, j = parting_axes(mould.pull)
    sign = 1.0 if mould.pull[k] > 0 else -1.0
    adds, pits = [], []
    for step in parting.steps:
        at = scale * step.at
        rise = at - base
        if abs(rise) < SPLIT_EPS:
            continue

        def ring(h):
            pts = []
            for a, b in step.points:
                p = np.zeros(3)
                p[i], p[j], p[k] = scale * a, scale * b, sign * h
                pts.append(p)
            return pts

        lean = abs(rise) * math.tan(math.radians(shutoff))
        # the step's region at its own height; the plane's end of its risers `lean` wider
        own, other = ring(at), ring(base)
        loft = BRepOffsetAPI_ThruSections(True, True)
        wires = (_offset_ring(other, d, lean), _offset_ring(own, d, 0.0))
        for w in wires:
            loft.AddWire(w)
        loft.Build()
        if not loft.IsDone():
            raise RuntimeError(f"the parting surface's step at {step.at:g}mm could not be lofted to its riser "
                               f"(its region too narrow for the shut-off's lean, {lean:.3g}mm)")
        (adds if rise > 0 else pits).append(loft.Shape())
    if adds:
        below = _op("fuse", below, adds)
    if pits and below is not None:
        below = _op("cut", below, pits)
    return below


def _action_faces(node, act):
    from aicad.core.part_joints import allow_covers

    table = node.local_body.table.faces
    return [f for f in faces_of(node.local_body.shape)
            if any(allow_covers(act.target, tag) for tag in table.get(FaceKey(f), ()))]


def _scaler(shape, shrinkage: float):
    """`BRepBuilderAPI_Transform` scaling `shape` up by `1 + shrinkage` about the origin (a copy): its `Shape()` the
    part as the mould is cut round it, `ModifiedShape(face)` each face's image."""
    t = gp_Trsf()
    t.SetScale(gp_Pnt(0, 0, 0), 1.0 + shrinkage)
    return BRepBuilderAPI_Transform(shape, t, True)


def action_groups(actions) -> list:
    """`[(kind, label, acts)]`: a part's slides and lifters, one group per kind, name and way (two slides left at the
    default name but drawn different ways are two pieces: the second labelled `slide-2`), in order."""
    groups: dict = {}
    for act in actions:
        way = act.way if act.kind == "slide" else (act.toward, act.angle)
        groups.setdefault((act.kind, act.name, tuple(way) if way is not None else None), []).append(act)
    out, seen = [], {}
    for (kind, name, _), acts in groups.items():
        seen[(kind, name)] = seen.get((kind, name), 0) + 1
        out.append((kind, name if seen[(kind, name)] == 1 else f"{name}-{seen[(kind, name)]}", acts))
    return out


def pieces(node, profile) -> Tooling:
    """`node`'s moulded part's mould, cut (the module's docstring)."""
    from aicad.kits.mould.mould import lifter_way
    from aicad.kits.mould.mould import mould_of

    mould = mould_of(node.part, profile).value
    shrink = float(profile.settings("mould").shrinkage)
    scaler = _scaler(node.local_body.shape, shrink)
    part = scaler.Shape()
    plo, phi = _box(part)
    m = margin(plo, phi)
    lo, hi = plo - m, phi + m
    block = _solid_box(lo, hi)
    tool = Tooling(mould, shrink, lo, hi, block, part)
    length = 2.0 * float(np.linalg.norm(hi - lo))
    actions, raw, formed = [], [], set()
    for kind, name, acts in action_groups(node.part.actions):  # a piece per slide or lifter, of all its faces
        act = acts[0]
        faces = [TopoDS.Face(scaler.ModifiedShape(f)) for a in acts for f in _action_faces(node, a)]
        formed.update(FaceKey(f) for f in faces)
        if not faces:
            continue
        if kind == "slide":
            prism, way = hull_prism(faces, act.way, length), act.way
            what = f"slide {name!r}, drawn along {_dir(act.way)}"
        else:
            pull = np.array(mould.pull if mould.kind == "two_plate" else mould.axis, float)
            side = np.array(lifter_way(mould, act.toward, act.angle), float)
            a = math.radians(act.angle)
            rod = math.cos(a) * pull + math.sin(a) * side  # the lifter pushes up along its rod, toward its side
            prism, way = hull_prism(faces, -rod, length), tuple(side)
            what = (f"lifter {name!r}, its rod {act.angle:g}deg off the pull, moving {_dir(side)} off the part "
                    f"as the ejectors push")
        inside = None if prism is None else _op("common", prism, [block])
        # the halves are cut by the prism itself, not by the piece: the piece's faces lie on the part's, and OCCT's
        # cut by two tools sharing faces leaves a stray solid
        raw.append(inside)
        shape = None if inside is None else _op("cut", inside, [part])
        actions.append(MouldPiece(f"{kind}-{_slug(name)}", what, tuple(float(c) for c in way), shape))
    action_shapes = [r for r in raw if r is not None]
    tool.formed = formed  # the faces slides and lifters form: they cast no shadow on the halves
    if mould.kind == "two_plate":
        _two_plate(tool, profile, length, action_shapes)
    else:
        _segmented(tool, node, length, action_shapes)
    tool.pieces += actions
    for p in tool.pieces:
        if p.shape is None:
            tool.failed.append(p.name)
        else:
            p.volume = _volume(p.shape)
    return tool


def _two_plate(tool, profile, length, action_shapes):
    mould, block, part = tool.mould, tool.block, tool.part
    pull = np.array(mould.pull, float)
    shutoff = float(profile.settings("mould").shutoff.value)
    below = below_surface(mould, tool.lo, tool.hi, shutoff, 1.0 + tool.shrinkage)
    above = None if below is None else _op("cut", block, [below])
    up = None if above is None else _op("cut", above, [part, *shadow(part, pull, length, lambda f: FaceKey(f) not in tool.formed),
                                                      *action_shapes])
    tool.pieces.append(MouldPiece("half-along", f"the half drawn along the pull ({_dir(mould.pull)})", tuple(mould.pull), up))
    down = None if up is None else _op("cut", block, [part, up, *action_shapes])
    tool.pieces.append(MouldPiece("half-against", f"the half drawn against the pull ({_dir(tuple(-pull))})",
                             tuple(float(c) for c in -pull), down))
    if below is not None:
        tool.parting = parting_faces(below, block, part, tool.lo, tool.hi)
    if mould.parting is None:
        tool.notes.append("no parting surface is given (Mould.two_plate(parting=...)): the halves part on the plane "
                          "through the part's origin square to the pull")


def parting_faces(below, block, part, lo, hi):
    """The parting surface inside the block less the part: the faces of `below` common to the block that do not lie
    on the block's own sides; None if the booleans fail."""
    inside = _op("common", below, [block])
    if inside is None:
        return None
    keep = []
    for face in faces_of(inside):
        flo, fhi = _box(face)
        on_side = any(abs(flo[k] - lo[k]) < 1e-5 and abs(fhi[k] - lo[k]) < 1e-5 or
                      abs(flo[k] - hi[k]) < 1e-5 and abs(fhi[k] - hi[k]) < 1e-5 for k in range(3))
        if not on_side:
            keep.append(face)
    if not keep:
        return None
    return _op("cut", _compound(keep), [part])


def _segmented(tool, node, length, action_shapes):
    from aicad.kernel import cnc_brep as brep

    mould, part = tool.mould, tool.part
    axis = np.array(mould.axis, float)
    x, y = _frame(axis)
    # the block: a cylinder round the axis past the part's farthest point, as long as the part's box along it
    corners = [np.array((a, b, c)) for a in (tool.lo[0], tool.hi[0]) for b in (tool.lo[1], tool.hi[1])
               for c in (tool.lo[2], tool.hi[2])]
    along = [float(c @ axis) for c in corners]
    plo, phi = _box(part)
    pc = [np.array((a, b, c)) for a in (plo[0], phi[0]) for b in (plo[1], phi[1]) for c in (plo[2], phi[2])]
    radius = max(float(np.linalg.norm(c - float(c @ axis) * axis)) for c in pc) + margin(plo, phi)
    h0, h1 = min(along), max(along)
    base = gp_Ax2(gp_Pnt(*map(float, h0 * axis)), gp_Dir(*map(float, axis)), gp_Dir(*map(float, x)))
    block = BRepPrimAPI_MakeCylinder(base, radius, h1 - h0).Shape()
    tool.block = block
    inner = BRepPrimAPI_MakeCylinder(base, mould.split * (1 + tool.shrinkage), h1 - h0).Shape()
    ring = _op("cut", block, [inner])
    if mould.segments is None:
        tool.notes.append("segments=None (the idealised mould): the tread ring is cut as one piece")
        shape = None if ring is None else _op("cut", ring, [part, *action_shapes])
        tool.pieces.append(MouldPiece("segments", "the tread ring (an idealised mould: a segment per face)", None, shape))
    else:
        width = 2 * math.pi / mould.segments
        for k in range(mould.segments):
            a0 = math.radians(mould.start) + k * width
            xd = math.cos(a0) * x + math.sin(a0) * y
            ax = gp_Ax2(gp_Pnt(*map(float, h0 * axis)), gp_Dir(*map(float, axis)), gp_Dir(*map(float, xd)))
            wedge = BRepPrimAPI_MakeCylinder(ax, radius, h1 - h0, width).Shape()
            mid = a0 + width / 2
            way = math.cos(mid) * x + math.sin(mid) * y
            sector = None if ring is None else _op("common", ring, [wedge])
            shape = None if sector is None else _op("cut", sector, [part, *action_shapes])
            tool.pieces.append(MouldPiece(f"segment-{k + 1}", f"tread segment {k + 1} of {mould.segments}, drawn out along "
                                                         f"its centre line", tuple(float(c) for c in way), shape))
    split = mould.split * (1 + tool.shrinkage)

    def within(face):
        if FaceKey(face) in tool.formed:
            return False
        found = brep.samples(face, 4)
        return any(float(np.linalg.norm(p - float(p @ axis) * axis)) < split for p, _ in found)

    plates = []
    for sign, name in ((1.0, "plate-along"), (-1.0, "plate-against")):
        d = sign * axis
        half = _halfspace(-d, 0.0, 4.0 * radius + abs(h1) + abs(h0))  # the side of the mid plane `d` points to
        region = _op("common", inner, [half])
        shape = None if region is None else _op("cut", region, [part, *shadow(part, d, length, within), *action_shapes])
        plates.append(shape)
        tool.pieces.append(MouldPiece(name, f"the side plate drawn {'along' if sign > 0 else 'against'} the axis "
                                       f"({_dir(tuple(d))})", tuple(float(c) for c in d), shape))
    if all(s is not None for s in plates):
        core = _op("cut", inner, [part, *plates, *action_shapes])
        if core is not None and _volume(core) > 1e-3:
            names = sorted({c for _, c, _ in node.part.cored_faces}) or ["core"]
            tool.pieces.append(MouldPiece(f"core-{_slug(names[0])}", f"the core inside the side plates ({', '.join(names)})",
                                     None, core))


def _dir(v) -> str:
    from aicad.core.directions import direction_name

    return direction_name(tuple(round(float(c), 9) + 0.0 for c in v))


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in name.strip().lower()) or "piece"


def pins_of(node, profile) -> list:
    """`[(diameter, depth, ratio, limit)]`: the core pins `mould_lints` reads, for `mould.md`."""
    from aicad.kernel import cnc_brep as brep
    from aicad.kits.mould.kernel import mould_lints as ml
    from aicad.kits.cast.kernel.cast_lints import cored_test, machined_test
    from aicad.kits.mould.mould_rules import PIN_BLIND, PIN_SMALL
    from aicad.kits.mould.mould import mould_of

    body = brep.read(node)
    mould = mould_of(node.part, profile).value
    out = []
    for faces, a, c, lo, hi, r, holes in ml._bores(node, body, mould, machined_test(node), cored_test(node),
                                                   ml._inserted_test(node)):
        _, air = ml._ends(body, a, c, lo, hi)
        if not air or r <= 0:
            continue
        limit = (PIN_SMALL.value if 2 * r < 5 else PIN_BLIND.value) * (2 if air == 2 else 1)
        out.append((round(2 * r, 3), round(hi - lo, 3), (hi - lo) / (2 * r), limit, air == 2))
    return out


def write_moulds(root, rows, members, out: Path, profile) -> tuple[list, str, list]:
    """`(files, mould.md's text, gaps)` for each made row whose part is moulded."""
    from aicad.kernel.export import _step, _write
    from aicad.kits.mould.mould import lifter_stroke
    from aicad.process import process_of

    by_path = {}
    for node in _nodes(root):
        by_path.setdefault(node.part.path, node)
    files, gaps = [], []
    lines = ["# Moulds", "",
             "Each moulded part's mould, its pieces cut from a block round the part scaled up by the `[mould] "
             "shrinkage` (the part shrinks as it cools), in the part's own axes (`mould/<id>-<part>-<piece>.step`), "
             "and a two-plate mould's parting surface (`mould/<id>-<part>-parting.step`). Each piece is its share of "
             "the block less the part and the part's shadow along the piece's way out, so it draws off. Not "
             "modelled: gates, runners, ejector pins, cooling and vents (the toolmaker's).", ""]
    for row in rows:
        path = members[row.id][0]
        node = by_path.get(path)
        if node is None or node.local_body is None or process_of(node.part, profile).value != "mould":
            continue
        try:
            tool = pieces(node, profile)
        except Exception as exc:  # an OCCT failure in one mould is a gap, not the pack's end
            gaps.append(FabGap(path, f"{row.id} mould: not cut ({type(exc).__name__}: {exc})",
                            "cut its pieces by hand from the part's STEP"))
            lines += [f"## {row.id} {row.designation}", "", f"- not cut: {type(exc).__name__}: {exc} (see GAPS.md)", ""]
            continue
        stem = Path(row.file).stem
        size = tool.hi - tool.lo
        lines += [f"## {row.id} {row.designation}", "",
                  f"- material: {row.material}; {tool.mould.describe()}",
                  f"- shrinkage: {tool.shrinkage * 100:g}% (the cavity is the part scaled up by "
                  f"{1 + tool.shrinkage:g} about its origin)",
                  f"- block: {size[0]:.4g} x {size[1]:.4g} x {size[2]:.4g}mm round the part "
                  f"({margin(*_box(tool.part)):.3g}mm each way)" if tool.mould.kind == "two_plate" else
                  "- block: a cylinder round the axis past the part's farthest point", "",
                  "| piece | way out | volume (cm3) | file |", "|---|---|---|---|"]
        total = 0.0
        for p in tool.pieces:
            if p.shape is None:
                lines.append(f"| {p.what} | {_dir(p.way) if p.way else '-'} | failed | - |")
                gaps.append(FabGap(path, f"{row.id} mould: the {p.name} piece's boolean failed; it is not written",
                                "cut it by hand from the block and the part's STEP"))
                continue
            name = f"{stem}-{p.name}"
            data = _step([(SimpleNamespace(part=SimpleNamespace(path=f"{row.id} {row.designation} {p.name}")),
                           SimpleNamespace(shape=p.shape))], name)
            file = out / DIR / f"{name}.step"
            _write(file, data)
            files.append(file)
            total += p.volume
            lines.append(f"| {p.what} | {_dir(p.way) if p.way else '-'} | {p.volume / 1000:.4g} | `{DIR}/{name}.step` |")
        part_volume, block_volume = _volume(tool.part), _volume(tool.block)
        filled = abs(total + part_volume - block_volume) <= 1e-3 * block_volume
        lines += ["", f"- the pieces and the part fill the block: {(total + part_volume) / 1000:.5g} of "
                      f"{block_volume / 1000:.5g} cm3" + ("" if filled else " (they do not: see the gaps)")]
        if not filled and not tool.failed:
            gaps.append(FabGap(path, f"{row.id} mould: the pieces and the part make {(total + part_volume) / 1000:.5g} "
                                  f"of the block's {block_volume / 1000:.5g} cm3: pieces overlap or leave a void",
                            "check the pieces' STEPs against the part before cutting steel"))
        if tool.parting is not None:
            name = f"{stem}-parting"
            data = surface_step(tool.parting, f"{row.id} {row.designation} parting")
            file = out / DIR / f"{name}.step"
            _write(file, data)
            files.append(file)
            lines.append(f"- parting surface: `{DIR}/{name}.step`")
        for kind, name, acts in action_groups(node.part.actions):
            act = acts[0]
            depth = _undercut_depth(node, acts, tool.mould)
            if kind == "lifter":
                lines.append(f"- lifter {name!r}: {act.angle:g}deg off the pull; the faces it forms reach {depth:.3g}mm "
                             f"along its way off the part, so the ejectors must push it at least "
                             f"{lifter_stroke(depth, act.angle):.3g}mm")
            else:
                lines.append(f"- slide {name!r}: drawn along {_dir(act.way)}, at least {depth:.3g}mm (the faces it "
                             f"forms reach that far along it)")
        pins = pins_of(node, profile)
        if pins:
            over = sum(1 for p in pins if p[2] > p[3] + 1e-6)
            lines.append(f"- core pins: {len(pins)}" + (f", {over} deeper than the source allows (mould-core-pin)"
                                                       if over else ""))
            counted: dict = {}
            for pin in pins:
                counted[(pin[0], pin[1], pin[3], pin[4])] = counted.get((pin[0], pin[1], pin[3], pin[4]), 0) + 1
            for (d, depth, limit, through), k in counted.items():
                lines.append(f"  - {k} x d {d:.3g}mm, {depth:.3g}mm {'through' if through else 'blind'}: "
                             f"{depth / d:.2g} x d (at most {limit:g} x)")
        cores = sorted({c for _, c, _ in node.part.cored_faces})
        if cores:
            lines.append(f"- cores: {', '.join(cores)} (cored(): not cut as pieces in a two-plate mould)")
        for note in tool.notes:
            lines.append(f"- note: {note}")
        lines.append("")
    return files, "\n".join(lines) + "\n", gaps


def surface_step(shape, name: str) -> bytes:
    """A STEP file of `shape`'s faces (a parting surface: no solid), its product named `name`."""
    import os

    from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    from OCP.StepBasic import StepBasic_Product
    from OCP.TCollection import TCollection_HAsciiString

    from aicad.kernel.export import _REPORT, STEP_TIME_STAMP, ExportFailed, _scratch, _step_settings
    from aicad.kernel.step_body import unwritten, writable

    with quiet(), _step_settings():
        writer, shape = STEPControl_Writer(), writable(shape)
        if writer.Transfer(shape, STEPControl_AsIs) != IFSelect_RetDone:
            raise ExportFailed(f"{name}: STEP transfer failed")
        model = writer.Model()
        for e in (model.Value(i) for i in range(1, model.NbEntities() + 1)):
            if isinstance(e, StepBasic_Product):
                e.SetId(TCollection_HAsciiString(name))
                e.SetName(TCollection_HAsciiString(name))
        header = APIHeaderSection_MakeHeader(model)
        header.SetName(TCollection_HAsciiString(f"{name}.step"))
        header.SetTimeStamp(TCollection_HAsciiString(STEP_TIME_STAMP))
        file = _scratch(".step")
        try:
            if writer.Write(file) != IFSelect_RetDone:
                raise ExportFailed(f"{name}: STEPControl_Writer failed")
            data = Path(file).read_bytes()
        finally:
            os.unlink(file)
    if wrong := unwritten(data.decode("latin-1"), [shape]):
        raise ExportFailed(f"{name}: {wrong}; {_REPORT}")
    return data


def _undercut_depth(node, acts, mould) -> float:
    """How far the faces a slide or lifter forms (`acts`, its every naming) reach along its way: their extent along it
    (mm)."""
    from aicad.kits.mould.mould import lifter_way

    act = acts[0]
    pts = _points_of([f for a in acts for f in _action_faces(node, a)], 8)
    if len(pts) == 0:
        return 0.0
    way = act.way if act.kind == "slide" else lifter_way(mould, act.toward, act.angle)
    t = pts @ np.asarray(way, float)
    return float(t.max() - t.min())


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `mould.md`, None: none written; whether the pack's README lists it; gaps)`."""
    made = [r for r in bom.rows if r.kind == "made"]
    files, text, gaps = write_moulds(root, made, bom.members, out, profile)
    return (text if files else None), bool(files), gaps

