"""Holes cut from a `HoleSpec` (M6a spec §3). The spec is resolved once, for its part's effective process; each
hole's tool is one solid named from its builder's history: a stack of circles and cones (a bore, a counterbore, a
countersink) is one revolve of its half-section about the hole's axis (`sweeps.revolve`), a D or a teardrop one
prism of its section (`ops._prism`). Faces: `start` (the opening), `seat` (a counterbore's wall and floor, a
countersink's cone), `wall`, `bottom` (blind only), each with its pattern `index`. The tools are cut as
`ops.holes` cuts its cylinders: overlapping tools fused first, and the opening's ceiling kept where material stands
over it. A belt clamp (G2b, `hole.belt_clamp`) is one prism of its slot's outline, its ridges notched in from one
wall (`belt_clamp_tool`): faces `start`, `bottom`, `clamp` (its walls) and `teeth` (its ridges, which the wall lints
leave out, `is_clamp_tooth`). A spec hole with no depth goes through the material it starts in and stops where it first comes out
(`_through_length`), never on through every wall behind it, as a diameter hole does.

On FDM a plain round bore whose axis lies within `TEARDROP_WITHIN` of horizontal (perpendicular to the part's
print direction, in its own frame, as the lints judge: L1, its own, an ancestor's or the profile's,
`print_direction_of`) is a teardrop: two sides tangent to the circle, `max_overhang` off the print direction, and its point clipped flat `TEARDROP_CLIP` radii above the centre, a short
bridge whose face is tagged `wall` with key `"clip"` (`is_clip`): the overhang lint and check leave it out. A D
there turns its flat toward the print direction and is the teardrop clipped at its flat, the flat keyed `"clip"`
too (just the D, still flat up, when its flat lies below the tangent points; a plain D, its flat on +v, across
any other axis). The one section (`Outline`, `hole_outline`) is cut here and read by the hole checks."""
import dataclasses
import math
from dataclasses import dataclass

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.gp import gp_Pln

from aicad.errors import ADDRESSING
from aicad.hole.spec import TEARDROP_CLIP, TEARDROP_WITHIN, HoleError, ResolvedSegment
from aicad.kernel.faces import bounds
from aicad.kernel.frames import Frame
from aicad.kernel.points import hole_offsets
from aicad.kernel.ops import _ceiling, _fuse_tools, _note_tool, _overlapping_groups, _prism, compound, cut
from aicad.kernel.sketch import SketchFace, _arc, _line
from aicad.kernel.sweeps import revolve
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.parts.clip_rules import BRIDGE_SPAN
from aicad.process import print_direction_of, process_of
from aicad.refs.tags import Tag, TagTable
from aicad.thread.spec import ThreadError

Vec = tuple[float, float, float]
CLIP = "clip"  # the key of a teardrop's clip face
# mm: a flat or clip keyed CLIP (a short bridge the lint leaves out) spans at most this. Its source is the fdm skill's
# "bridge (a flat roof): up to about 10mm with ordinary settings, longer with good cooling, typical" (the guide's, in
# designing-for-fdm/resources/numbers.md), as `parts.clip_rules.FDM_BRIDGE`; a clip's mount roof (W2: the
# overhang lint's `_overhang`, by `kernel.lint._roof_span`) is judged by it too
CLIP_BRIDGE_MAX = BRIDGE_SPAN.value
SLOT_RUN = 1000.0  # mm: a slot runs out of any part aicad builds (through all material in its direction)
SLOT_DIRS = {"+u": (1, 0), "-u": (-1, 0), "+v": (0, 1), "-v": (0, -1)}  # a nut trap's slot, on the drilled face
BRIDGE = "bridge"  # the key of a nut trap's sacrificial layer's top face (D1, `is_bridge_layer`)
STOPS_CODE = "hole-stops-at-wall"  # info: a through spec hole stopped short of more material on its axis
THROUGH_CODE = "hole-through-everything"  # info: its material not measured, it went through everything
FLAT_CODE = "hole-flat-turned"  # info: an FDM D's flat turned to the print direction, not the face's +v


def is_clip(tag: Tag) -> bool:
    """Whether `tag` is a teardrop's clip: a spec hole's `wall` (or a nut trap's `pocket` or `slot`, D1: its hex's
    flat facing the print direction, its bridged floor, its slot's ceiling) keyed `"clip"`."""
    return tag.role in ("wall", "pocket", "slot") and tag.key == CLIP and getattr(tag.feature, "spec", None) is not None


def is_bridge_layer(tags_a, tags_b) -> bool:
    """Whether two faces' tags bound a nut trap's sacrificial bridge (D1, `roof="bridge"`): one the layer's top
    (`pocket` keyed `BRIDGE`), the other a `pocket` (or, merged with it, `slot`) face of the same trap hole. One layer
    thick on purpose and drilled out after printing, so `thin-wall` and `min_wall()` leave it out."""
    for a, b in ((tags_a, tags_b), (tags_b, tags_a)):
        for top in a:
            if top.role == "pocket" and top.key == BRIDGE and any(
                    t.role in ("pocket", "slot") and t.feature is top.feature and t.index == top.index
                    and t.key != BRIDGE
                    for t in b):
                return True
    return False


def is_clamp_tooth(tags_a, tags_b) -> bool:
    """Whether two faces bound one of a belt clamp's ridges (G2b, `hole.belt_clamp`): both a clamp's `teeth`, of one
    feature. A ridge is sized to the belt's teeth, not a wall: the wall lints and `min_wall` leave it out."""
    a = {(t.feature, t.index) for t in tags_a if t.role == "teeth"}
    return bool(a & {(t.feature, t.index) for t in tags_b if t.role == "teeth"})


RIDGE_H, RIDGE_W = 0.75, 1.0  # mm: a clamp's ridge, the belt's tooth height tall, half the 2mm pitch wide (typical)


def belt_clamp_tool(feature, f: Frame, centre: Vec, segments: list, index) -> TaggedShape:
    """A belt clamp's tool (G2b): the slot's outline on the drilled face, `along` its u or v, the resolved gap
    across, its ridges notched in from the `teeth_on` wall, extruded along -n its depth. Faces: the mouth `start`, the
    floor `bottom`, the ridges' `teeth`, the rest `clamp`."""
    spec = feature.spec
    (slot,) = segments
    L, h, depth = spec.clamp_length.value, slot.d / 2, slot.length
    from aicad.hole.make import clamp_axes

    a, c, side = clamp_axes(spec, f.u, f.v)  # a x c = n; the ridged wall at c = side * h
    pts = [(-L / 2, -h)]
    keys = []
    for k in range(spec.teeth or 0):  # canonical: the ridged wall at c = -h, the ridges rising into the slot
        x = -L / 2 + 2 * k + 1
        pts += [(x - RIDGE_W / 2, -h), (x - RIDGE_W / 2, -h + RIDGE_H), (x + RIDGE_W / 2, -h + RIDGE_H),
                (x + RIDGE_W / 2, -h)]
        keys += [f"w{k}", f"t{k}a", f"t{k}b", f"t{k}c"]
    pts += [(L / 2, -h), (L / 2, h), (-L / 2, h)]
    keys += ["wall", "end_b", "back", "end_a"]
    edges = [(key, pts[i], pts[(i + 1) % len(pts)]) for i, key in enumerate(keys)]
    if side > 0:  # mirrored across the slot's centre line, reversed to stay counterclockwise
        edges = [(key, (q[0], -q[1]), (p[0], -p[1])) for key, p, q in reversed(edges)]
    frame = Frame(centre, a, c, f.n)
    keyed = [(key, _line(frame, p, q)) for key, p, q in edges]
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-x * depth for x in f.n), None, "hole")
    faces = {}
    for key, tag in roles.items():
        if tag.role == "start":
            faces[key] = frozenset({Tag(feature, "start", index=index)})
        elif tag.role == "end":
            faces[key] = frozenset({Tag(feature, "bottom", index=index)})
        elif tag.key is not None and str(tag.key).startswith("t"):
            faces[key] = frozenset({Tag(feature, "teeth", index=index)})
        else:
            faces[key] = frozenset({Tag(feature, "clamp", index=index)})
    return TaggedShape(shape, TagTable(faces))


def cut_radius(feature, owner, profile) -> float:
    """The widest radius (mm) `feature` (a `Holes`) is cut at on its part `owner`: a diameter hole's `r`; a spec's
    widest segment resolved for `owner`'s effective process under `profile` (on FDM with its allowance). A
    teardrop's point lies outside it; every hole edge passes within it of the axis."""
    if feature.spec is None:
        return feature.r
    resolved = feature.spec.resolve(process_of(owner, profile).value, profile)
    if feature.spec.purpose == "belt_clamp":  # G2b: the slot's half diagonal
        return math.hypot(feature.spec.clamp_length.value / 2, resolved.segments[0].d / 2)
    if resolved.slot is not None:  # W3 fix batch 14: a slot's half length past its widest radius
        return resolved.slot[0] / 2 + max(s.d for s in resolved.segments) / 2
    # a nut trap's hex: across its corners (D1)
    return max(s.d / (math.cos(math.pi / 6) if s.shape == "hex" else 1.0) for s in resolved.segments) / 2


def spec_holes(target: TaggedShape, frame, feature, profile, notes: list | None = None) -> TaggedShape:
    """`target` with `feature` (a `Holes` whose `spec` is set) cut at each of its `at` offsets on `frame` (a list of
    frames for a pattern, instance i tagged `index=i`), the spec resolved for the part's effective process under
    `profile`. A refusal (`hole.tapped(..., modelled=False)` on FDM `bad-hole`, a thread below M5 there
    `bad-thread`) is at the feature's line. A modelled tapped hole's thread is cut after its bore
    (`kernel.threads.tapped_threads`), an M5 one noting `printed-thread-small`. Its info notes go in `notes`
    as `(feature, code, message)`, one per code: a through hole that stopped short of more material on its axis
    (`STOPS_CODE`), or whose material could not be measured (`THROUGH_CODE`); a D whose flat turned to the print
    direction (`FLAT_CODE`). The print direction is the owner's own (L1: `print_direction_of`)."""
    process = process_of(feature.owner, profile).value
    direction = print_direction_of(feature.owner, profile).value
    try:
        resolved = feature.spec.resolve(process, profile)
    except (HoleError, ThreadError) as err:
        raise type(err)(err.message, path=feature.path, source=feature._source) from None
    drilled = [(f, i) for i, f in enumerate(frame)] if isinstance(frame, (list, tuple)) else [(frame, None)]
    blind = feature.depth is not None
    if blind:
        fitted = _fitted(list(resolved.segments), feature.depth, feature)
    else:
        x0, y0, z0, x1, y1, z1 = bounds(target.shape)
        everything = math.dist((x0, y0, z0), (x1, y1, z1)) + 2
    tools, said, axes, rays = [], {}, [], None
    for f, i in drilled:
        try:
            outline = hole_outline(f, resolved, feature.teardrop, direction, feature._source)
        except HoleError as err:  # hole.bore(flat=) along the axis
            raise HoleError(err.message, path=feature.path, source=feature._source) from None
        turned = _turned_flat(f, outline, feature)
        if turned is not None:
            said.setdefault(FLAT_CODE, turned)
        for u, v in hole_offsets(feature, f):
            centre = f.point(u, v)
            if not blind:
                if rays is None:
                    rays = AxialRays(target.shape)
                length, note = _through_length(target, f, centre, resolved.segments, everything, feature, rays)
                if note is not None:
                    said.setdefault(*note)
                thread = getattr(feature.spec, "thread_length", None)  # R2: within the hole, as with depth=
                if thread is not None and thread.value > length + 1e-6:
                    raise HoleError(f"{feature.spec}'s thread ({thread}) is longer than the hole ({length:.3g}mm "
                                    f"through the material it starts in, its exit margin included): give a thread_length within it, or none "
                                    f"(a through tap's thread runs the whole hole)", path=feature.path,
                                    source=feature._source)
            segments = fitted if blind else _fitted(list(resolved.segments), length, feature)
            axes.append((f, i, centre, feature.depth if blind else length, blind))
            if feature.spec.purpose == "belt_clamp":  # G2b: blind, its spec's depth
                tool = belt_clamp_tool(feature, f, centre, segments, i)
            elif resolved.slot is not None:  # W3 fix batch 14: a slotted clearance hole
                tool = slotted_tool(feature, f, centre, segments, blind, i, outline)
            elif feature.spec.purpose == "nut_trap":
                tool = nut_trap_tool(feature, f, centre, segments, blind, i, resolved, direction,
                                     profile.layer_height.value)
            elif outline.toward is not None:
                tool = _prism_tool(feature, f, centre, segments, blind, i, outline)
            else:
                tool = _revolved_tool(feature, f, centre, segments, blind, i)
            tools.append(tool)
            _note_tool(feature, i, tool.shape)
    tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    result = cut(target, tool, feature)
    for f, i in drilled:
        result = _ceiling(result, Tag(feature, "start", index=i), f)
    if resolved.thread is not None:  # G2a: a modelled tapped hole's thread, after its bore
        from aicad.kernel.threads import PRINTED_THREAD_SMALL, tapped_threads

        result = tapped_threads(result, feature, resolved.thread, axes)
        if resolved.thread.warning is not None:
            said.setdefault(PRINTED_THREAD_SMALL, resolved.thread.warning)
    if notes is not None:
        notes.extend((feature, code, message) for code, message in said.items())
    return result


def _direction(v) -> str:
    """A unit vector as `+z` along an axis, else `(0.6, 0, 0.8)`."""
    i = max(range(3), key=lambda k: abs(v[k]))
    if abs(v[i]) > 1 - 1e-6:
        return f"{'+' if v[i] > 0 else '-'}{'xyz'[i]}"
    return "(" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in v) + ")"


def _turned_flat(f: Frame, outline: "Outline", feature) -> str | None:
    """The note for a D across a horizontal FDM axis whose flat `hole_outline` turned to the print direction away
    from the face's +v, where a D's flat otherwise faces (a shaft modelled flat on +v meets its round side)."""
    if outline.overhang is None or outline.flat is None or feature.spec.segments[-1].shape != "d":
        return None
    tu, tv = outline.toward
    if tv > 1 - 1e-6:
        return None
    facing = tuple(tu * a + tv * b for a, b in zip(f.u, f.v))
    return (f"{feature.spec}'s D across this horizontal axis on FDM: its flat faces the print direction, "
            f"{_direction(facing)}, not the face's +v ({_direction(f.v)}), so it prints as a short bridge; turn the "
            f"shaft (or panel part) to match, or Holes(..., teardrop=False) keeps the flat on +v")


EXIT_MARGIN = 0.5  # mm: how far a through hole's tool runs past where it comes out (less in a narrower gap)
RAY_RING = 0.5  # share of the bore's radius: the ring of axial rays round the centre ray (inside a D's flat)
RAY_COUNT = 8  # rays on that ring
RAY_STEP = 1e-3  # mm: how far inside the drilled face a ray starts, so it starts in the material
NAMED_BEYOND = 3  # how many faces of the material beyond a note names


class AxialRays:
    """Rays along a hole's axis through one body (`IntCurvesFace_ShapeIntersector`, loaded once per `Holes`): where
    each leaves the material it starts in and where it next meets material, with that face."""

    def __init__(self, shape):
        from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

        self.shape = shape
        self.hits = IntCurvesFace_ShapeIntersector()
        self.hits.Load(shape, 1e-6)

    def _inside(self, point) -> bool:
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.TopAbs import TopAbs_IN
        from OCP.gp import gp_Pnt

        return BRepClass3d_SolidClassifier(self.shape, gp_Pnt(*point), 1e-6).State() == TopAbs_IN

    def runs(self, start: Vec, direction: Vec) -> list | None:
        """The runs of material along the ray from `start` (mm along it), in order: `[(lo, hi, face), ...]`, the
        first from 0 (where it starts), each later one entered on `face`; None when `start` is outside the body.
        Each stretch between two crossings is classified at its middle: a ray grazing a face is not taken for a way
        out."""
        from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

        if not self._inside(start):
            return None
        self.hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), 1e-9, 1e7)
        found = sorted(((self.hits.WParameter(k), k) for k in range(1, self.hits.NbPnt() + 1)), key=lambda h: h[0])
        crossings = []
        for t, k in found:
            if not crossings or t - crossings[-1][0] > 1e-7:
                crossings.append((t, self.hits.Face(k)))
        out, lo, face = [], 0.0, None  # the run being read: from lo, entered on face
        for j, (t, hit) in enumerate(crossings):
            if j + 1 == len(crossings):
                inside = False
            else:
                mid = (t + crossings[j + 1][0]) / 2
                inside = self._inside(tuple(s + mid * d for s, d in zip(start, direction)))
            if lo is not None and not inside:
                out.append((lo, t, face))
                lo = None
            elif lo is None and inside:
                lo, face = t, hit
        if lo is not None:  # never left (no crossing found): the material runs to the start alone
            out.append((lo, lo, face))
        return out


def _ray_starts(f: Frame, centre: Vec, axis: Vec, r: float) -> list[Vec]:
    """Where the axial rays start: the centre and `RAY_COUNT` points on a ring `RAY_RING`·r round it, each
    `RAY_STEP` inside the drilled face."""
    out = []
    for k in range(RAY_COUNT + 1):
        a, b = (0.0, 0.0) if k == 0 else (RAY_RING * r * math.cos(2 * math.pi * k / RAY_COUNT),
                                           RAY_RING * r * math.sin(2 * math.pi * k / RAY_COUNT))
        out.append(tuple(c + a * u + b * v + RAY_STEP * n for c, u, v, n in zip(centre, f.u, f.v, axis)))
    return out


def _axis_pieces(shape, centre: Vec, axis: Vec, radius: float, length: float) -> list[tuple[float, float]]:
    """`(lo, hi)` along `axis` from `centre` of each solid piece a cylinder of `radius`, `length` long down the
    axis, has in common with `shape`; none when OCCT cannot do the boolean."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from aicad.kernel.faces import extent_along

    pieces = []
    try:
        probe = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*centre), gp_Dir(*axis)), radius, length).Shape()
        common = BRepAlgoAPI_Common(shape, probe)
        if common.IsDone():
            explorer = TopExp_Explorer(common.Shape(), TopAbs_SOLID)
            while explorer.More():
                pieces.append(extent_along(explorer.Current(), centre, axis))
                explorer.Next()
    except Exception:  # builtin-ok: an OCCT failure reads as no material; the caller falls back
        return []
    return pieces


def datum_start(target: TaggedShape, frame: Frame, feature, profile) -> Frame:
    """The frame a `Holes` drilled from a datum (D1: `Holes.through(<a datum>)`) cuts from: the datum's own when
    its holes meet material at or under its plane; else that frame moved along -n to where they first meet it
    (each hole's bore, down its axis), so a seat, a nut trap's pocket or a blind depth starts in the material, as
    drilled from the face. The checks and ports read the moved frame. Holes that first meet material at different
    depths, or an xyz that gives the coordinate along n (the datum's plane, which they no longer start on), are
    `bad-feature-args` at the feature's line."""
    from aicad.core.graph import ModelError
    from aicad.core.xyz import PointError

    def refuse(message: str) -> ModelError:
        return ModelError(message, path=feature.path, code="bad-feature-args", source=feature._source)

    if feature.spec is None:
        radius = feature.r
    else:
        radius = feature.spec.resolve(process_of(feature.owner, profile).value, profile).segments[-1].d / 2
    axis = tuple(-c for c in frame.n)
    x0, y0, z0, x1, y1, z1 = bounds(target.shape)
    middle = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    gaps = []
    for u, v in hole_offsets(feature, frame):
        centre = frame.point(u, v)
        length = math.dist((x0, y0, z0), (x1, y1, z1)) + math.dist(centre, middle) + 2
        pieces = _axis_pieces(target.shape, centre, axis, radius, length)
        if pieces:  # a hole that meets no material is left to the cut (no-effect) as before
            gaps.append(max(0.0, min(lo for lo, _ in pieces)))
    if not gaps or max(gaps) <= 1e-4:
        return frame
    if max(gaps) - min(gaps) > 1e-6:
        shown = ", ".join(f"{round(g, 3):g}mm" for g in gaps)
        raise refuse(f"the holes first meet material at different depths under {feature.target} ({shown}): put the "
                     f"datum on the face's plane, or drill each depth from its own datum" + ADDRESSING)
    moved = Frame(frame.point(dn=-gaps[0]), frame.u, frame.v, frame.n)
    try:
        hole_offsets(feature, moved)
    except PointError as err:
        raise refuse(f"{err.message.split(' is ')[0]} gives the coordinate along {feature.target}'s normal, but the "
                     f"holes start where they meet material, {round(gaps[0], 3):g}mm under its plane: leave that "
                     f"coordinate out" + ADDRESSING) from None
    return moved


def _through_length(target: TaggedShape, f: Frame, centre: Vec, segments, everything: float,
                    feature, rays: "AxialRays | None" = None) -> tuple[float, tuple[str, str] | None]:
    """How long a spec hole with no depth is (M6a final fix P1, G2a final fixes P1): through the material it
    starts in, and no further. A cylinder of the bore's radius `everything` long down the axis, in common with the
    body, falls into pieces; the material the hole starts in lies in the one touching the drilled face. Within it,
    the hole comes out where the deepest of its axial `rays` (the centre and a ring at half the radius) leaves the
    material, a re-entry within one bore diameter counted as the same material (a cross bore or a channel does
    not end the hole; G2a final fixes round 2): so a rib under part of the hole is cut through, and a side wall
    that only grazes the bore, outside the rays, and joins the drilled wall to the far one (the after-probe's
    housing: one connected piece in the cylinder) does not carry the hole through the whole part. The hole runs
    there plus `EXIT_MARGIN` (at most half the gap to the next material along the axis). (A hole drilled from a
    datum off the body starts at the material: `datum_start`, D1.) A hole whose mouth touches no material (or a
    boolean OCCT cannot do) goes through everything, as a diameter hole does. A seat deeper than that material is
    `bad-hole` at the feature's line. Returns the length
    and a note `(code, message)` or None: more material further on the axis, or material of the starting piece
    running on past the hole beside the rays (`STOPS_CODE`, naming the faces where the rays meet it; not for a
    panel part, which mounts in one wall), or the fallback through everything
    (`THROUGH_CODE`). One boolean per hole: a cost a large pattern of through spec holes pays."""
    from aicad.kernel.explain import face_name

    axis = tuple(-c for c in f.n)
    seat = sum(s.length for s in segments[:-1])
    x0, y0, z0, x1, y1, z1 = bounds(target.shape)
    length, thick = everything, sum(abs(n) * e for n, e in zip(f.n, (x1 - x0, y1 - y0, z1 - z0)))  # a ceiling
    # an OCCT failure falls back to a hole through everything, as before
    pieces = _axis_pieces(target.shape, centre, axis, segments[-1].d / 2, everything)
    starting = [hi for lo, hi in pieces if lo <= 1e-4]
    note = None
    if starting:
        thick = max(starting)
        bore_d = segments[-1].d
        met = []  # (depth, face) where a ray meets material again past where the hole comes out
        if rays is not None:
            exits = []
            for found in (rays.runs(p, axis) for p in _ray_starts(f, centre, axis, bore_d / 2)):
                if not found:
                    continue
                end, k = found[0][1], 1
                while k < len(found) and found[k][0] - end < bore_d:  # a cross bore or a channel: the same material
                    end, k = max(end, found[k][1]), k + 1
                exits.append(RAY_STEP + end)
                if k < len(found):
                    met.append((RAY_STEP + found[k][0], found[k][2]))
            if exits:
                thick = max(exits)  # the deepest: no ray's material is left in the hole's path
        met = sorted((m for m in met if m[0] > thick + 1e-6), key=lambda m: m[0])
        beyond = sorted([lo for lo, _ in pieces if lo > thick + 1e-6] + [t for t, _ in met])
        margin = EXIT_MARGIN if not beyond else min(EXIT_MARGIN, (beyond[0] - thick) / 2)
        length = thick + margin
        runs_on = max(starting) > length + 1e-6  # material beside the rays, joined to the wall, runs on past it
        if (beyond or runs_on) and feature.spec.purpose != "panel":
            span = max(hi for _, hi in pieces)
            names = []
            for _, face in met:
                name = face_name(target.table, face)
                if name is not None and name not in names:
                    names.append(name)
            what = f" ({', '.join(names[:NAMED_BEYOND])})" if names else ""
            further = (f"has more material {round(beyond[0] - thick, 2):g}mm further on its axis{what}" if beyond
                       else "has material joined to that wall running on beside the bore along its axis (a wall or "
                            "rib grazing it)")
            note = (STOPS_CODE, f"{feature.spec} stops where it first comes out, {round(thick, 2):g}mm in; the part "
                                f"{further}: give depth= the full span (≥ {round(span, 2):g}mm) to go through it "
                                f"all, or drill each wall from its own face")
    else:
        note = (THROUGH_CODE, f"{feature.spec}: aicad could not measure the material it starts in, so it goes "
                              f"through everything on its axis, as Holes(diameter) does; give depth= to stop it")
    if seat and thick <= seat + 1e-9:
        seam = _seam_plate(feature)
        if feature.spec.purpose == "nut_trap":  # D1: its pocket (and any inset) where a seat would be
            raise HoleError(
                f"the body is {thick:g}mm thick at this hole but {feature.spec}'s pocket reaches {seat:g}mm deep: "
                + (seam or f"thicken the body to more than {seat:g}mm, use a smaller screw, or a shallower inset="),
                path=feature.path, source=feature._source)
        raise HoleError(
            f"the body is {thick:g}mm thick at this hole but {feature.spec}'s seat is {seat:g}mm deep: "
            + (seam or f"thicken the body to more than {seat:g}mm, use a smaller screw, or a shallower seat "
                       f"(a counterbore)"),
            path=feature.path, source=feature._source)
    return length, note


def _seam_plate(feature) -> str | None:
    """For a seam hole of an fdm.split piece (`seam_screws_<k>`, `seam_nuts_<k>`), the plate its seam was sized for and
    the fix, in place of thickening the body: the seam's plies and screws come from the split's extent (the A1
    after-probe 3's stuck point 9); None for any other hole."""
    piece = getattr(type(feature.owner), "fdm_split", None)
    kind, _, k = feature.path.rpartition(".")[2].rpartition("_")
    if piece is None or kind not in ("seam_screws", "seam_nuts") or not k.isdigit():
        return None
    seam = next((s for s in piece[1] if s.index == int(k)), None)
    if seam is None:
        return None
    return (f"fdm.split sized seam {seam.index} for a plate {seam.z1 - seam.z0:g}mm thick (z {seam.z0:g} to "
            f"{seam.z1:g}mm, its extent), and the plate is thinner here: give fdm.split the plate's own "
            f"extent=((x0, y0, z0), (x1, y1, z1)) in the part's axes, or a plate that thick")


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


def _toward(f, direction) -> tuple[float, float] | None:
    """The print `direction` as a unit (u, v) on `f` (anything with `n`, `u`, `v`) when the hole's axis (-n) lies
    within `TEARDROP_WITHIN` of horizontal (perpendicular to it), else None."""
    d = _unit(direction)
    if abs(_dot(f.n, d)) > math.sin(math.radians(TEARDROP_WITHIN)):
        return None
    pu, pv = _dot(d, f.u), _dot(d, f.v)
    n = math.hypot(pu, pv)
    return pu / n, pv / n


@dataclass(frozen=True)
class Outline:
    """A spec hole's section as cut, round its axis, on the drilled face's u, v (mm): a circle of radius `r`;
    with `toward` (a unit (u, v)) cut flat `flat` above the centre that way (a D's flat, or a teardrop's clip at
    `TEARDROP_CLIP`·r); with `overhang` (deg) too, a teardrop pointing `toward`, its sides tangent to the circle
    `overhang` off it, up to the flat (a D on FDM across a horizontal axis: the teardrop clipped at its flat).
    The one shape `spec_holes` cuts and the hole checks read (`hole_outline`)."""

    r: float
    toward: tuple | None = None
    overhang: float | None = None
    flat: float | None = None
    slot: tuple | None = None  # W3 fix batch 14: a slot's `(su, sv, half length)`: its direction on the face, unit

    def _at(self, a: float, b: float) -> tuple[float, float]:
        """(u, v) of `a` across `toward` and `b` along it."""
        tu, tv = self.toward
        return a * tv + b * tu, -a * tu + b * tv

    def extent(self, angle: float) -> float:
        """How far the hole's side lies from the axis at `angle` (rad from u). The section is convex: the nearer of
        its circle (or, before the tangent points, its side) and its flat. A slot (W3 fix batch 14): its stadium's
        side, `r` from the segment `half` each way along `(su, sv)`."""
        if self.slot is not None:
            su, sv, half = self.slot
            c = abs(math.cos(angle) * su + math.sin(angle) * sv)
            q = math.sqrt(max(0.0, 1.0 - c * c))
            if q > 1e-12 and self.r / q * c <= half:
                return self.r / q
            return half * c + math.sqrt(max(self.r * self.r - half * half * q * q, 0.0))
        if self.toward is None:
            return self.r
        cos_b = max(-1.0, min(1.0, math.cos(angle) * self.toward[0] + math.sin(angle) * self.toward[1]))
        side = self.r
        if self.overhang is not None:
            tangent = math.pi / 2 - math.radians(self.overhang)  # the tangent points, off `toward`
            beta = math.acos(cos_b)
            if beta < tangent:
                side = self.r / math.cos(tangent - beta)
        if self.flat is not None and cos_b > 1e-12:
            return min(side, self.flat / cos_b)
        return side

    @property
    def widest(self) -> float:
        """The farthest its side lies from the axis: the flat's corners on the teardrop's sides, an unclipped
        apex, else the circle."""
        if self.slot is not None:
            return self.r + self.slot[2]
        if self.overhang is None:
            return self.r
        alpha = math.radians(self.overhang)
        apex, h = self.r / math.sin(alpha), self.flat
        if h >= apex - 1e-9:
            return apex
        if h <= self.r * math.sin(alpha) + 1e-9:
            return self.r
        return math.hypot(h, (apex - h) * math.tan(alpha))

    def section(self, frame: Frame) -> list:
        """Its `(key, edge)`s in `frame`, in order: a D's `arc` and `flat` (`CLIP` on a teardrop: a short bridge
        the overhang lint leaves out); a teardrop's `side_r`, `CLIP` (or an apex), `side_l` and `arc`. A flat or
        clip wider than `CLIP_BRIDGE_MAX` is keyed `flat`: a real bridge, which the lint judges."""
        at, r = self._at, self.r
        if self.overhang is not None:
            alpha = math.radians(self.overhang)
            ta, tb = r * math.cos(alpha), r * math.sin(alpha)  # the tangent points (±ta, tb)
        if self.overhang is None or self.flat <= tb + 1e-9:  # a D: its flat at or below the tangent points
            c = self.flat
            x = math.sqrt(r * r - c * c)
            bridge = self.overhang is not None and 2 * x <= CLIP_BRIDGE_MAX + 1e-9
            return [("arc", _arc(frame, at(x, c), at(0.0, -r), at(-x, c))),
                    (CLIP if bridge else "flat", _line(frame, at(-x, c), at(x, c)))]
        apex, h = r / math.sin(alpha), self.flat
        if apex <= h + 1e-9:
            top = [("side_r", _line(frame, at(ta, tb), at(0.0, apex))),
                   ("side_l", _line(frame, at(0.0, apex), at(-ta, tb)))]
        else:
            w = (apex - h) * math.tan(alpha)
            top = [("side_r", _line(frame, at(ta, tb), at(w, h))),
                   (CLIP if 2 * w <= CLIP_BRIDGE_MAX + 1e-9 else "flat", _line(frame, at(w, h), at(-w, h))),
                   ("side_l", _line(frame, at(-w, h), at(-ta, tb)))]
        return [*top, ("arc", _arc(frame, at(-ta, tb), at(0.0, -r), at(ta, tb)))]


def flat_toward(f, name: str, source: str | None = None) -> tuple[float, float]:
    """A unit (u, v) on the drilled face `f` for a D-bore's `flat=` (`hole.bore`): `"+u"`..`"-v"` of the face, or
    `"+x"`..`"-z"` the part's own axis as it lies in the face's plane (the turn of the sketch that made the face
    does not move it). A direction along the hole's axis has no such part: a `HoleError` at `source` (the hole's line,
    where the caller has it)."""
    sign = -1.0 if name[0] == "-" else 1.0
    if name[1] in "uv":
        return (sign, 0.0) if name[1] == "u" else (0.0, sign)
    k = "xyz".index(name[1])
    pu, pv = sign * f.u[k], sign * f.v[k]
    n = math.hypot(pu, pv)
    if n < 1e-6:
        raise HoleError(f"hole.bore flat={name!r} lies along the hole's axis {_direction(tuple(-c for c in f.n))}, "
                        f"so the flat has no direction in the drilled face: give an axis across it, such as "
                        f"{'+y' if k == 0 else '+x'}, or '+u', '-u', '+v', '-v' of the face", source=source)
    return pu / n, pv / n


def slot_toward(f, along: str, source: str | None = None) -> tuple[float, float]:
    """A slotted clearance hole's direction (W3 fix batch 14, `hole.clearance(..., slot=, along=)`) as a unit (u, v)
    on the drilled face `f`: "+u", "+v" of the face, or the part's "+x" to "+z" as it lies in the face's plane. An
    axis along the hole's own has no direction in the face: a `HoleError` naming one that does, at `source` (the
    hole's line: W3 fix batch 15, the review's M7)."""
    try:
        return flat_toward(f, along)
    except HoleError:
        k = "xyz".index(along[1])
        raise HoleError(f"hole.clearance along={along[1]!r} lies along the hole's axis, so the slot has no direction "
                        f"in the drilled face: give an axis across it, such as {'y' if k == 0 else 'x'!r}, or 'u', "
                        f"'v' of the face", source=source) from None


def slot_vector(f, spec) -> tuple | None:
    """A slotted clearance hole's `(direction, half length)` on `f` (anything with `u`, `v` as 3-vectors: a frame or
    a `hole_checks.HoleAxis`, in that frame's axes), None for a hole that is not slotted."""
    length = getattr(spec, "slot_length", None)
    if length is None:
        return None
    su, sv = slot_toward(f, spec.slot_along)
    return tuple(su * a + sv * b for a, b in zip(f.u, f.v)), length.value / 2


def slotted_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index, outline: Outline) -> TaggedShape:
    """A slotted clearance hole's tool (W3 fix batch 14): each segment (a counterbore, the bore) a prism of its
    stadium, its own diameter wide, its centres `outline.slot`'s half length each way along the slot, stacked from
    the surface down. Faces: the first's top `start`; a counterbore's walls and floor `seat`; the bore's walls
    `wall`; a blind one's floor `bottom`."""
    su, sv, h = outline.slot
    pu, pv = -sv, su
    axis = tuple(-c for c in f.n)
    tools, z = [], 0.0
    for k, s in enumerate(segments):
        if s.shape != "circle":
            raise KernelOpError(feature, "a slotted hole is round segments (a bore and a counterbore)")
        r = s.d / 2
        frame = Frame(tuple(c + z * a for c, a in zip(centre, axis)), f.u, f.v, f.n)

        def at(a: float, b: float) -> tuple[float, float]:  # a along the slot, b across it
            return a * su + b * pu, a * sv + b * pv

        keyed = [("side_a", _line(frame, at(-h, r), at(h, r))),
                 ("end_a", _arc(frame, at(h, r), at(h + r, 0.0), at(h, -r))),
                 ("side_b", _line(frame, at(h, -r), at(-h, -r))),
                 ("end_b", _arc(frame, at(-h, -r), at(-h - r, 0.0), at(-h, r)))]
        shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-c * s.length for c in f.n), None,
                              "hole")
        last = k == len(segments) - 1
        faces = {}
        for key, tag in roles.items():
            if tag.role == "start":
                new = Tag(feature, "start", index=index) if k == 0 else None
            elif tag.role == "end":
                new = (Tag(feature, "bottom", index=index) if blind else None) if last else \
                    Tag(feature, s.role, index=index)
            else:
                new = Tag(feature, s.role, index=index)
            faces[key] = frozenset() if new is None else frozenset({new})
        tools.append(TaggedShape(shape, TagTable(faces)))
        z += s.length
    return compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])


def hole_outline(f, resolved, teardrop: bool, direction, source: str | None = None) -> Outline:
    """The section `resolved` is cut at on `f` (the drilled face's frame: anything with `n`, `u`, `v`), its bore
    (a seat's segments are revolved round it): a circle; a D, its flat facing +v; on FDM, with `teardrop` (the
    feature's), across an axis within `TEARDROP_WITHIN` of horizontal, a plain round bore is a teardrop clipped at
    `TEARDROP_CLIP`·r and a D is turned with its flat toward the print direction and cut as the teardrop clipped at
    its flat (M6a final fix P2: no `allow()` for a panel D in an upright wall). `direction` is the part's print
    direction (L1: `print_direction_of`, never the profile's on its own)."""
    s = resolved.segments[-1]
    r = s.d / 2
    if resolved.slot is not None:  # W3 fix batch 14: a slot, never a teardrop
        su, sv = slot_toward(f, resolved.slot[1], source)
        return Outline(r, slot=(su, sv, resolved.slot[0] / 2))
    if len(resolved.segments) != 1:
        return Outline(r)
    aimed = s.shape == "d" and s.flat_toward is not None  # hole.bore(flat=): the user's, whatever the print direction
    point = _toward(f, direction) if resolved.process == "fdm" and teardrop and not aimed else None
    if s.shape == "d":
        if point is None:
            return Outline(r, flat_toward(f, s.flat_toward, source) if aimed else (0.0, 1.0), None, s.flat - r)
        return Outline(r, point, resolved.max_overhang, s.flat - r)
    if resolved.teardrop and point is not None:
        return Outline(r, point, resolved.max_overhang, TEARDROP_CLIP * r)
    return Outline(r)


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


def _prism_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index, outline: Outline) -> TaggedShape:
    """A D or a teardrop (one segment): `outline`'s section on the drilled face at the hole's centre, swept into
    the material."""
    if len(segments) != 1:
        raise KernelOpError(feature, "a D-bore or teardrop is one segment; a seat is never one")
    s = segments[0]
    frame = Frame(centre, f.u, f.v, f.n)
    keyed = outline.section(frame)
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


def nut_trap_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index, resolved, direction,
                  layer: float) -> TaggedShape:
    """A nut trap's tool (D1): the bore to a buried pocket (`inset`), the hex pocket, a slot out of the part, and
    the clearance bore on through, along −n from `centre`. The hex turns a flat toward the print direction across a
    horizontal FDM axis (that roof keyed `CLIP` up to `CLIP_BRIDGE_MAX`: a short bridge), else two flats run along
    the slot or the face's u (a slot first: the nut slides in along two flats, the slot its roof). With
    `roof="bridge"` on an FDM part, a pocket face that prints as a ceiling over the bore gets one `layer` between
    them: drilled up the print direction, the bore starts a layer above the pocket's floor; a buried pocket drilled
    down it, the bore to it stops a layer above its top. That ceiling is keyed `CLIP` while the hex spans at most
    `CLIP_BRIDGE_MAX` across its corners (a short bridge), the layer's top `BRIDGE`, both `pocket`
    (`is_bridge_layer`: the wall lints leave the layer out)."""
    spec = feature.spec
    *head, pocket, bore = segments
    axis = tuple(-c for c in f.n)
    inset = head[0].length if head else 0.0
    toward = _toward(f, direction) if resolved.process == "fdm" else None
    if spec.slot is not None:  # two flats along the slot, so the nut slides in: the slot is its roof
        su, sv = SLOT_DIRS[spec.slot]
        theta = math.atan2(sv, su) + math.pi / 2
    elif toward is not None:  # a flat toward the print direction: a short bridge
        theta = math.atan2(toward[1], toward[0])
    else:
        theta = math.pi / 2
    at = tuple(c + inset * a for c, a in zip(centre, axis))
    frame = Frame(at, f.u, f.v, f.n)
    apothem = pocket.d / 2
    corner = apothem / math.cos(math.pi / 6)
    points = [(corner * math.cos(theta - math.pi / 6 + k * math.pi / 3), corner * math.sin(theta - math.pi / 6 +
               k * math.pi / 3)) for k in range(6)]
    keyed = [(f"p{k}", _line(frame, points[k], points[(k + 1) % 6])) for k in range(6)]
    # flat k (vertices k to k + 1) faces theta + k·60deg: the one facing the print direction is a short bridge
    rising = None if toward is None else math.atan2(toward[1], toward[0])
    roof = next((f"p{k}" for k in range(6) if rising is not None and math.cos(theta + k * math.pi / 3 - rising) > 0.99
                 and pocket.d <= CLIP_BRIDGE_MAX + 1e-9), None)
    up = _unit(direction)
    printed = spec.roof == "bridge" and resolved.process == "fdm"
    along = _dot(axis, up)
    # the bridge layer: under the bore's mouth where the pocket's floor is a ceiling (drilled up the print), or, for
    # a buried pocket drilled down it, over the bore to the pocket where the pocket's top is a ceiling
    bridged = printed and along > math.cos(math.radians(1.0)) and bore.length > layer + 1e-9
    roofed = printed and head and along < -math.cos(math.radians(1.0)) and inset > layer + 1e-9
    short = corner * 2 <= CLIP_BRIDGE_MAX + 1e-9  # the hex bridged across its corners
    gap = layer if bridged else 0.0
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-c * pocket.length for c in f.n), None,
                          "hole")
    faces = {}
    for key, tag in roles.items():
        if tag.role == "start" and not head:
            faces[key] = frozenset({Tag(feature, "start", index=index)})
        else:
            clip = CLIP if (tag.role == "side" and tag.key == roof) or (
                short and ((tag.role == "end" and bridged) or (tag.role == "start" and roofed))) else None
            faces[key] = frozenset({Tag(feature, "pocket", key=clip, index=index)})
    tools = [TaggedShape(shape, TagTable(faces))]
    if roofed:  # the bore to the pocket stops a layer short of it: its floor is the layer's top
        tools.append(_bridge_top(_revolved_tool(feature, f, centre, [dataclasses.replace(head[0], length=inset -
                                                                                         layer)], True, index),
                                 Tag(feature, "bottom", index=index)))
    elif head:
        tools.append(_revolved_tool(feature, f, centre, [dataclasses.replace(head[0], length=inset +
                                                                             pocket.length / 2)], False, index))
    if spec.slot is not None:
        tools.append(_slot_tool(feature, frame, spec.slot, pocket, index,
                                _unit(direction) if resolved.process == "fdm" else None))
    start = tuple(c + (inset + pocket.length + gap) * a for c, a in zip(centre, axis))
    rest = _revolved_tool(feature, f, start, [dataclasses.replace(bore, length=bore.length - gap)], blind, index)
    if bridged:  # the bore's mouth is the bridge layer's top, not an opening
        rest = _bridge_top(rest, Tag(feature, "start", index=index))
    tools.append(rest)
    return compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])


def _bridge_top(tool: TaggedShape, tag: Tag) -> TaggedShape:
    """`tool` with its face tagged `tag` retagged the bridge layer's top: its trap's `pocket` keyed `BRIDGE`."""
    top = Tag(tag.feature, "pocket", key=BRIDGE, index=tag.index)
    return TaggedShape(tool.shape, TagTable({k: frozenset(top if t == tag else t for t in tags)
                                             for k, tags in tool.table.faces.items()}))


def _slot_tool(feature, frame: Frame, slot: str, pocket, index, up: Vec | None = None) -> TaggedShape:
    """A nut trap's drop-in slot: the pocket's across-flats wide, its depth deep, from the pocket's centre out
    along `slot` far past the part (`SLOT_RUN`: through all material that way, not stopped at the part's first face);
    every face tagged `slot`. With `up` (an FDM part's print
    direction), the face that prints as the slot's ceiling is keyed `CLIP` when the slot spans at most
    `CLIP_BRIDGE_MAX` under it (a short bridge, as a teardrop's clip)."""
    su, sv = SLOT_DIRS[slot]
    w = pocket.d / 2
    pu, pv = -sv, su
    corners = [(pu * w, pv * w), (pu * w + su * SLOT_RUN, pv * w + sv * SLOT_RUN),
               (-pu * w + su * SLOT_RUN, -pv * w + sv * SLOT_RUN), (-pu * w, -pv * w)]
    keyed = [(f"s{k}", _line(frame, corners[k], corners[(k + 1) % 4])) for k in range(4)]
    shape, roles = _prism(feature, _section(frame, keyed, feature), tuple(-c * pocket.length for c in frame.n), None,
                          "hole")
    # each tool face's outward normal (the slot's surface faces the other way): a ceiling where it points up
    plane = {"s0": (pu, pv), "s1": (su, sv), "s2": (-pu, -pv), "s3": (-su, -sv)}
    span = {"s0": pocket.length, "s2": pocket.length, "start": 2 * w, "end": 2 * w}

    def normal(tag: Tag) -> Vec:
        if tag.role == "side":
            a, b = plane[tag.key]
            return tuple(a * x + b * y for x, y in zip(frame.u, frame.v))
        return frame.n if tag.role == "start" else tuple(-c for c in frame.n)

    faces = {}
    for k, tag in roles.items():
        ceiling = up is not None and _dot(normal(tag), up) > math.cos(math.radians(1.0)) and \
            span.get(tag.key if tag.role == "side" else tag.role, math.inf) <= CLIP_BRIDGE_MAX + 1e-9
        faces[k] = frozenset({Tag(feature, "slot", key=CLIP if ceiling else None, index=index)})
    return TaggedShape(shape, TagTable(faces))
