"""Holes cut from a `HoleSpec` (M6a spec §3). The spec is resolved once, for its part's effective process; each
hole's tool is one solid named from its builder's history: a stack of circles and cones (a bore, a counterbore, a
countersink) is one revolve of its half-section about the hole's axis (`sweeps.revolve`), a D or a teardrop one
prism of its section (`ops._prism`). Faces: `start` (the opening), `seat` (a counterbore's wall and floor, a
countersink's cone), `wall`, `bottom` (blind only), each with its pattern `index`. The tools are cut as
`ops.holes` cuts its cylinders: overlapping tools fused first, and the opening's ceiling kept where material stands
over it. A spec hole with no depth goes through the material it starts in and stops where it first comes out
(`_through_length`), never on through every wall behind it, as a diameter hole does.

On FDM a plain round bore whose axis lies within `TEARDROP_WITHIN` of horizontal (perpendicular to the profile's
`print_direction`, in the part's own frame, as the lints judge) is a teardrop: two sides tangent to the circle,
`max_overhang` off the print direction, and its point clipped flat `TEARDROP_CLIP` radii above the centre, a short
bridge whose face is tagged `wall` with key `"clip"` (`is_clip`): the overhang lint and check leave it out."""
import dataclasses
import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.gp import gp_Pln

from aicad.hole.spec import TEARDROP_CLIP, TEARDROP_WITHIN, HoleError, ResolvedSegment
from aicad.kernel.faces import bounds
from aicad.kernel.frames import Frame
from aicad.kernel.ops import _ceiling, _fuse_tools, _note_tool, _overlapping_groups, _prism, compound, cut
from aicad.kernel.sketch import SketchFace, _arc, _line
from aicad.kernel.sweeps import revolve
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.process import process_of
from aicad.refs.tags import Tag, TagTable

Vec = tuple[float, float, float]
CLIP = "clip"  # the key of a teardrop's clip face


def is_clip(tag: Tag) -> bool:
    """Whether `tag` is a teardrop's clip: a spec hole's `wall` keyed `"clip"`."""
    return tag.role == "wall" and tag.key == CLIP and getattr(tag.feature, "spec", None) is not None


def cut_radius(feature, owner, profile) -> float:
    """The widest radius (mm) `feature` (a `Holes`) is cut at on its part `owner`: a diameter hole's `r`; a spec's
    widest segment resolved for `owner`'s effective process under `profile` (on FDM with its allowance). A
    teardrop's point lies outside it; every hole edge passes within it of the axis."""
    if feature.spec is None:
        return feature.r
    resolved = feature.spec.resolve(process_of(owner, profile).value, profile)
    return max(s.d for s in resolved.segments) / 2


def spec_holes(target: TaggedShape, frame, feature, profile) -> TaggedShape:
    """`target` with `feature` (a `Holes` whose `spec` is set) cut at each of its `at` offsets on `frame` (a list of
    frames for a pattern, instance i tagged `index=i`), the spec resolved for the part's effective process under
    `profile`. A refusal (`hole.tapped` on FDM) is `bad-hole` at the feature's line."""
    process = process_of(feature.owner, profile).value
    try:
        resolved = feature.spec.resolve(process, profile)
    except HoleError as err:
        raise HoleError(err.message, path=feature.path, source=feature._source) from None
    drilled = [(f, i) for i, f in enumerate(frame)] if isinstance(frame, (list, tuple)) else [(frame, None)]
    blind = feature.depth is not None
    if blind:
        fitted = _fitted(list(resolved.segments), feature.depth, feature)
    else:
        x0, y0, z0, x1, y1, z1 = bounds(target.shape)
        everything = math.dist((x0, y0, z0), (x1, y1, z1)) + 2
    tools = []
    for f, i in drilled:
        point = _teardrop_toward(f, profile.print_direction) if resolved.teardrop and feature.teardrop else None
        for u, v in feature.at:
            centre = f.point(u, v)
            segments = fitted if blind else _fitted(
                list(resolved.segments), _through_length(target, f, centre, resolved.segments, everything, feature),
                feature)
            if point is not None or segments[0].shape == "d":
                tool = _prism_tool(feature, f, centre, segments, blind, i, point, resolved.max_overhang)
            else:
                tool = _revolved_tool(feature, f, centre, segments, blind, i)
            tools.append(tool)
            _note_tool(feature, i, tool.shape)
    tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    result = cut(target, tool, feature)
    for f, i in drilled:
        result = _ceiling(result, Tag(feature, "start", index=i), f)
    return result


EXIT_MARGIN = 0.5  # mm: how far a through hole's tool runs past where it comes out (less in a narrower gap)


def _through_length(target: TaggedShape, f: Frame, centre: Vec, segments, everything: float, feature) -> float:
    """How long a spec hole with no depth is (M6a final fix P1): through the material it starts in, and no
    further. A cylinder of the bore's radius `everything` long down the axis, in common with the body, falls into
    pieces; the one touching the drilled face is the material the hole starts in, and the hole runs to that
    piece's far side plus `EXIT_MARGIN` (at most half the gap to the next piece along the axis). A hole whose
    mouth touches no material (or a boolean OCCT cannot do) goes through everything, as a diameter hole does. A
    seat deeper than that material is `bad-hole` at the feature's line."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from aicad.kernel.faces import extent_along

    axis = tuple(-c for c in f.n)
    seat = sum(s.length for s in segments[:-1])
    x0, y0, z0, x1, y1, z1 = bounds(target.shape)
    length, thick = everything, sum(abs(n) * e for n, e in zip(f.n, (x1 - x0, y1 - y0, z1 - z0)))  # a ceiling
    try:
        probe = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*centre), gp_Dir(*axis)), segments[-1].d / 2,
                                         everything).Shape()
        common = BRepAlgoAPI_Common(target.shape, probe)
        pieces = []
        if common.IsDone():
            explorer = TopExp_Explorer(common.Shape(), TopAbs_SOLID)
            while explorer.More():
                pieces.append(extent_along(explorer.Current(), centre, axis))
                explorer.Next()
    except Exception:  # builtin-ok: an OCCT failure falls back to a hole through everything, as before
        pieces = []
    starting = [hi for lo, hi in pieces if lo <= 1e-4]
    if starting:
        thick = max(starting)
        beyond = [lo for lo, _ in pieces if lo > thick + 1e-6]
        margin = EXIT_MARGIN if not beyond else min(EXIT_MARGIN, (min(beyond) - thick) / 2)
        length = thick + margin
    if seat and thick <= seat + 1e-9:
        raise HoleError(
            f"the body is {thick:g}mm thick at this hole but {feature.spec}'s seat is {seat:g}mm deep: "
            f"thicken the body to more than {seat:g}mm, use a smaller screw, or a shallower seat "
            f"(a counterbore)",
            path=feature.path, source=feature._source)
    return length


def _fitted(segments: list[ResolvedSegment], length: float, feature) -> list[ResolvedSegment]:
    """`segments` with the last running to `length`, the whole hole's depth (a through hole's: past the body)."""
    fixed = sum(s.length for s in segments[:-1])
    if not length - fixed > 1e-9:
        raise KernelOpError(feature, f"the hole is {length:g}mm deep, no deeper than its seat ({fixed:g}mm)")
    return [*segments[:-1], dataclasses.replace(segments[-1], length=length - fixed)]


def _unit(v) -> Vec:
    n = math.sqrt(sum(float(c) ** 2 for c in v))
    return tuple(float(c) / n for c in v)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _teardrop_toward(f: Frame, direction) -> tuple[float, float] | None:
    """The teardrop's point as a unit (u, v) on `f` when the hole's axis (-n) lies within `TEARDROP_WITHIN` of
    horizontal (perpendicular to the print `direction`), else None: the print direction, in the face's plane."""
    d = _unit(direction)
    if abs(_dot(f.n, d)) > math.sin(math.radians(TEARDROP_WITHIN)):
        return None
    pu, pv = _dot(d, f.u), _dot(d, f.v)
    n = math.hypot(pu, pv)
    return pu / n, pv / n


def _section(frame: Frame, keyed: list, feature) -> SketchFace:
    """A planar face in `frame` bounded by `keyed` `(key, edge)` in order, its edges by key (as the wire holds
    them, which a sweep's history is asked about). A wire that fails is a `KernelOpError` at `feature`'s line."""
    wire, edges = BRepBuilderAPI_MakeWire(), {}
    for key, edge in keyed:
        wire.Add(edge)
        if not wire.IsDone():
            raise KernelOpError(feature, f"hole section: edge {key!r} does not join the wire")
        edges[key] = wire.Edge()
    maker = BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), wire.Wire(), True)
    if not maker.IsDone():
        raise KernelOpError(feature, "hole section: the wire bounds no face")
    return SketchFace(maker.Face(), edges, frame)


def _revolved_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index) -> TaggedShape:
    """A stack of circles and cones as one revolve of its half-section, drawn in a frame on the hole's axis: u the
    face's u (the radius), v into the material (the axis); keys `top`, `seg<k>`, `step<k>` (a counterbore's floor),
    `bottom`, `axis`."""
    section = Frame(centre, f.u, tuple(-c for c in f.n), f.v)
    edges, roles = [("top", (0.0, 0.0), (segments[0].d / 2, 0.0))], {"top": "start"}
    z, r_prev = 0.0, segments[0].d / 2
    for k, s in enumerate(segments):
        r0 = s.d / 2
        if abs(r0 - r_prev) > 1e-9:  # a step between two segments: a counterbore's floor
            edges.append((f"step{k}", (r_prev, z), (r0, z)))
            roles[f"step{k}"] = segments[k - 1].role
        r1 = s.d_end / 2 if s.shape == "cone" else r0
        edges.append((f"seg{k}", (r0, z), (r1, z + s.length)))
        roles[f"seg{k}"] = s.role
        z, r_prev = z + s.length, r1
    edges += [("bottom", (r_prev, z), (0.0, z)), ("axis", (0.0, z), (0.0, 0.0))]
    roles["bottom"] = "bottom" if blind else None
    swept = revolve(feature, _section(section, [(key, _line(section, a, b)) for key, a, b in edges], feature), "v", 360)
    faces = {}
    for key, tags in swept.table.faces.items():
        role = next((roles.get(t.key) for t in tags if t.role == "side"), None)
        faces[key] = frozenset() if role is None else frozenset({Tag(feature, role, index=index)})
    return TaggedShape(swept.shape, TagTable(faces))


def _prism_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index, point, overhang) -> TaggedShape:
    """A D or a teardrop (one segment): its section on the drilled face at the hole's centre, swept into the
    material."""
    if len(segments) != 1:
        raise KernelOpError(feature, "a D-bore or teardrop is one segment; a seat is never one")
    s = segments[0]
    frame = Frame(centre, f.u, f.v, f.n)
    keyed = _d_section(frame, s.d / 2, s.flat) if s.shape == "d" else \
        _teardrop_section(frame, s.d / 2, point, overhang)
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-c * s.length for c in f.n), None, "hole")
    faces = {}
    for key, tag in roles.items():
        if tag.role == "start":
            new = Tag(feature, "start", index=index)
        elif tag.role == "end":
            new = Tag(feature, "bottom", index=index) if blind else None
        else:
            new = Tag(feature, "wall", key=CLIP if tag.key == CLIP else None, index=index)
        faces[key] = frozenset() if new is None else frozenset({new})
    return TaggedShape(shape, TagTable(faces))


def _d_section(frame: Frame, r: float, flat: float) -> list:
    """A circle of radius `r` cut by a flat facing +v, `flat` from the far side (as `Sketch.d_shape`)."""
    c = flat - r  # the flat's v
    x = math.sqrt(r * r - c * c)
    return [("arc", _arc(frame, (x, c), (0.0, -r), (-x, c))), ("flat", _line(frame, (-x, c), (x, c)))]


def _teardrop_section(frame: Frame, r: float, point: tuple[float, float], overhang: float) -> list:
    """A circle of radius `r` whose top, toward `point` (a unit (u, v)), rises in two tangent sides `overhang`
    degrees off it, clipped flat `TEARDROP_CLIP`·r above the centre (an apex below that stays a point)."""
    pu, pv = point

    def at(a: float, b: float) -> tuple[float, float]:  # `a` across the point, `b` along it
        return a * pv + b * pu, -a * pu + b * pv

    alpha = math.radians(overhang)
    ta, tb = r * math.cos(alpha), r * math.sin(alpha)  # the tangent points (±ta, tb)
    apex, h = r / math.sin(alpha), TEARDROP_CLIP * r
    if apex <= h + 1e-9:
        top = [("side_r", _line(frame, at(ta, tb), at(0.0, apex))),
               ("side_l", _line(frame, at(0.0, apex), at(-ta, tb)))]
    else:
        w = (apex - h) * math.tan(alpha)
        top = [("side_r", _line(frame, at(ta, tb), at(w, h))), (CLIP, _line(frame, at(w, h), at(-w, h))),
               ("side_l", _line(frame, at(-w, h), at(-ta, tb)))]
    return [*top, ("arc", _arc(frame, at(-ta, tb), at(0.0, -r), at(ta, tb)))]
