"""Booleans between parts (spec M2d §1): `apply_cut` subtracts a `Cut`'s
tools from its target, inside an assembly's evaluation, through
`ops.cut_body`'s tagged boolean (`ops._cut`, which also returns the
removed region).

A cut runs in the target's own frame: each tool's body (after every cut
applied to the tool) is moved there by its placement relative to the
target's, the target's local body is cut, and the placed body is that
moved by the target's placement. So the target's own body stays exact (no
round trip through the assembly's frame), and the relative placement is
what the cut's cache key holds (`aicad.cache.cut_key`).

Every face a tool makes on the target is tagged `Tag(<the Cut>, "cut_by",
key=<the tool's name in the assembly>)`; the target's own faces keep their
tags (a face the cut splits keeps them on each piece), through
`BRepAlgoAPI_Cut`'s `Modified` history read with `shapes_of`. Guards (spec
§5.5's, on tool-sized shapes only, OCCT-029): each tool, in list order,
must remove more than the noise floor (`no-effect`, naming it); the result
must leave some of the target (`feature-failed`, `<tool> removes all of
<target>`), be one solid (`invalid-solid`, naming the pieces' volumes), lie
within the target, and leave no material inside the tools."""
import math
from dataclasses import dataclass, field

from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.core.boolean import (Cut, MadeFrame, Meeting, MeetingFrame, RegionGeometry, RegionInfo, RegionRef,
                                slab_count)
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.kernel.faces import faces_of, is_planar, plane_normal, surface_props, volume_props
from aicad.kernel.frames import Frame
from aicad.kernel.ops import _cut, moved
from aicad.kernel.op_guards import _done, _guard_volume, _kernel_errors, _noise
from aicad.kernel.serialize import prune_frames, share_local, shared_local
from aicad.kernel.history import propagate
from aicad.kernel.tagged import KernelOpError, LocalBody, TaggedShape
from aicad.refs.tags import Tag
from aicad.kernel.common import compound as _compound
from aicad.traits import has
from aicad.core.boolean import opposite_faces as _opposite

__all__ = ["MeetingResult", "apply_cut", "cut_key", "edge_frame", "evaluate_meeting", "made_frame", "meeting_records",
           "meeting_region", "removed_region", "removed_volume", "removed_volumes"]


def cut_key(target_key, tool_keys, relative, clearance, name: str = "") -> str | None:
    """`aicad.cache.cut_key`, imported when called: `aicad.cache` imports
    `aicad.project`, which imports `aicad._build`, which imports this
    module, so a module-level import would be a cycle."""
    from aicad.cache import cut_key as key

    return key(target_key, tool_keys, relative, clearance, name=name)


# --- in an assembly ----------------------------------------------------------------------------------


def _inverse(trsf: gp_Trsf | None) -> gp_Trsf:
    return gp_Trsf() if trsf is None else trsf.Inverted()


def _matrix(trsf: gp_Trsf) -> list[list[float]]:
    """`trsf` as a 4 x 4 row-major matrix."""
    rows = [[trsf.Value(r, c) for c in range(1, 5)] for r in range(1, 4)]
    return [*rows, [0.0, 0.0, 0.0, 1.0]]


def _mm3(value: float) -> str:
    return f"{round(value, 3) + 0.0:.12g}mm³"


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _reworded(err: KernelOpError, cut: Cut) -> KernelOpError:
    """`err` from `_cut`, its message naming the cut, its target and the tool."""
    target = cut.target.path
    if err.code == "no-effect" and hasattr(err, "tool_index"):
        tool = cut.tools[err.tool_index].path
        earlier = getattr(err, "earlier", None)
        why = (f"{tool} overlaps it only where earlier cuts ({_listed(earlier)}) already removed material"
               if not err.overlap and earlier
               else f"{tool} does not overlap it" if not err.overlap
               else f"{tool} overlaps it only where the tools before it already removed material")
        err.message = f"{cut.path} removes nothing from {target}: {why}"
    elif getattr(err, "swallowed", False):
        tools = _listed([t.path for t in cut.tools])
        err.message = (f"{cut.path}: {tools} {'removes' if len(cut.tools) == 1 else 'remove'} all of {target}; "
                       f"a Cut must leave material: shrink or move the tool so part of {target} stays")
    elif err.code == "invalid-solid" and hasattr(err, "pieces"):
        volumes = _listed([_mm3(v) for v in err.pieces])
        err.message = (f"{cut.path} cuts {target} into {len(err.pieces)} pieces ({volumes}); a Cut must leave one "
                       f"solid: make the tool stop short of the far side")
    else:
        err.message = f"{cut.path} cutting {target}: {err.message}"
    err.args = (err.message,)
    err.path = cut.path
    return err


def _earlier_overlap(target, shape, cut: Cut) -> list[str]:
    """The paths of the cuts already applied to `target` (a `Built`) whose
    removed region `shape` (a tool of `cut`, in the target's own frame)
    overlaps: a tool that misses the target as it stands may still have
    overlapped it before those cuts (final review A-m1)."""
    paths = []
    for (other, _), boxes in target.tools.items():
        if isinstance(other, Cut) and other is not cut and boxes and boxes[0].solid is not None:
            common = _done(nd_common(boxes[0].solid, shape), cut, "cut")
            if volume_props(common).Mass() > _noise(_guard_volume(shape)):
                paths.append(other.path)
    return paths


def _relative(inverse: gp_Trsf, placement: gp_Trsf | None) -> gp_Trsf:
    return inverse.Multiplied(placement if placement is not None else gp_Trsf())


def apply_cut(built, cut: Cut, cache=None, stats: dict | None = None, shared: dict | None = None) -> None:
    """Apply `cut` to its target in `built` (an `aicad.kernel.evaluate.Built`
    of the assembly that recorded it, its children placed): the target
    child's `local_body`, `body` and tag table are replaced by the cut ones,
    and its `tools` gain `(cut, None)`: the removed region (a `ToolBox`
    holding it, in the target's own frame), which `removed`, `bbox()` and
    the tree read. With a `cache`, the result is looked up and stored under
    `cut_key` (the target's and tools' effective keys, their relative
    placements, the clearance and the cut's name); `stats` lists the cut's
    path among `"hits"` or `"misses"`. The target's effective key
    (`Built.key`) becomes the cut's key.

    A tool that is a meeting's region is evaluated with the
    meeting, in its `a`'s frame (`meeting_region`), and moved into the
    target's: its key holds the meeting's parts' own keys and their
    relative placement, and its faces are tagged with the region's key
    (`fl_meeting.slabs`).

    With `shared` (the build's shared bodies, `evaluate.shared_bodies`), the
    first cut of a key in the build is kept there and each later cut of the
    key takes its result from it, the same shapes (M6c Task 3b)."""
    from aicad.cache import cut_paths

    target = built.children[cut.target.name]
    nodes = [built.children[t.name] for t in cut.parts if not has(t, "clip")]  # W2: a clip cuts with its mount, not a body
    for node in (target, *nodes):
        if node.local_body is None:
            raise ModelError(f"{cut.path}: {node.part.path} has no body", path=cut.path, code="needs-body",
                             source=cut._source)
    inverse = _inverse(target.placement)
    relative, tool_keys, shapes, tags, owners = [], [], [], [], []
    for index, tool in enumerate(cut.tools):
        if isinstance(tool, RegionRef):
            result = _result_of(built, tool.meeting)
            a, b = built.children[tool.meeting.a.name], built.children[tool.meeting.b.name]
            rel = _relative(inverse, a.placement)
            own = None if a.own_key is None or b.own_key is None else (
                f"{tool.name}:{tool.code(result.counts_view())}:{a.own_key}:{b.own_key}:"
                f"{[[round(c, 9) + 0.0 for c in row] for row in _matrix(result.b_relative)]}")
            for other in tool.also:  # a made region reads these meetings too: their parts and places
                o_res = _result_of(built, other)
                oa, ob = built.children[other.a.name], built.children[other.b.name]
                own = None if own is None or oa.own_key is None or ob.own_key is None else (
                    f"{own}:{oa.own_key}:{ob.own_key}:{_matrix(_relative(_inverse(a.placement), oa.placement))}:"
                    f"{[[round(c, 9) + 0.0 for c in row] for row in _matrix(o_res.b_relative)]}")
            regions = meeting_region(built, tool, cut.clearance, cut)
            for region in regions:
                shapes.append(region.Moved(TopLoc_Location(rel)))
                tags.append(Tag(cut, "cut_by", key=tool.name))
                owners.append(index)
            relative.append(rel)
            tool_keys.append(own)
        elif has(tool, "clip"):  # W2: its mount (`kernel.clips.mount_solid`), keyed by what sizes it
            from aicad.cables.kernel.clip_bodies import mount_key, mount_solid

            node = built.children[tool.name]
            solid = mount_solid(built, tool)
            if solid is None:  # no feature (an adhesive base, a T-slot clip): nothing to cut
                continue
            rel = _relative(inverse, node.placement)
            shapes.append(solid.Moved(TopLoc_Location(rel)))
            tags.append(Tag(cut, "cut_by", key=tool.name))
            owners.append(index)
            relative.append(rel)
            tool_keys.append(None if node.key is None else f"{tool.name}:{node.key}:{mount_key(built, tool)}")
        else:
            node = built.children[tool.name]
            rel = _relative(inverse, node.placement)
            if getattr(cut, "_may_miss", False) and not _reaches(target.local_body.shape,
                                                               node.local_body.shape.Moved(TopLoc_Location(rel))):
                continue  # a tool the kit only offered (`Cut._may_miss`): it misses the target, so it cuts nothing
            shapes.append(node.local_body.shape.Moved(TopLoc_Location(rel)))
            tags.append(Tag(cut, "cut_by", key=tool.name))
            owners.append(index)
            relative.append(rel)
            tool_keys.append(None if node.key is None else f"{tool.name}:{node.key}")
    if not shapes:  # W2: a clip whose mount makes no feature in this host
        return
    key = None
    if cache is not None:
        key = cut_key(target.key, tool_keys, [_matrix(r) for r in relative], cut.clearance, name=cut.name)
    load = getattr(cache, "load_cut", None)
    shared = shared if key is not None and load is not None else None
    local = None if shared is None else shared_local(shared, ("shared", key), cut_paths(cut)[1])
    hit = local is not None
    if not hit:
        hit, local = (False, None) if key is None or load is None else load(cut, key)
    if stats is not None:
        stats["hits" if hit else "misses"].append(cut.path)
    if not hit:
        try:
            body, region = _cut(*_owned(target.local_body, shapes, cut), tags)
        except KernelOpError as err:
            if hasattr(err, "tool_index"):
                if err.code == "no-effect" and not err.overlap:
                    err.earlier = _earlier_overlap(target, shapes[err.tool_index], cut)
                err.tool_index = owners[err.tool_index]
            raise _reworded(err, cut).with_traceback(err.__traceback__) from None
        local = LocalBody(prune_frames(body), tools={(cut, None): (region,)})
        store = getattr(cache, "store_cut", None)
        if key is not None and store is not None:
            store(cut, key, local)
    if shared is not None:
        share_local(shared, ("shared", key), local, cut_paths(cut)[0])
    target.local_body = local.body
    target.body = local.body if target.placement is None else moved(local.body, target.placement)
    target.tools = {**target.tools, **local.tools}
    target.key = key


def _reaches(target, tool) -> bool:
    """Whether `tool` overlaps `target` by more than the noise floor: its boxes first, then their common volume.
    The common is at most the smaller of the two, so its noise is the smaller one's (`op_guards._noise`), as the cut
    guard reads it (`op_guards._no_effect`): a large plate grazing a small bead by 0.0027mm shares 0.0007mm3 with
    it, under the plate's noise (1e-6 of 1141mm3) but 9 times the bead's (weld-tab fuzz)."""
    a, b = Bnd_Box(), Bnd_Box()
    BRepBndLib.Add_s(target, a)
    BRepBndLib.Add_s(tool, b)
    if a.IsOut(b):
        return False
    op = nd_common(target, tool)
    if not op.IsDone():
        return False
    common = volume_props(op.Shape()).Mass()
    tool_volume = _guard_volume(tool)
    if common > _noise(tool_volume):
        return True
    return common > _noise(min(tool_volume, _guard_volume(target)))


def _owned(body: TaggedShape, shapes: list, cut: Cut) -> tuple[TaggedShape, list]:
    """Copies of a cut's target `body` (its tags carried over) and tool `shapes` for `ops._cut` to cut: its
    booleans run destructive, storing in each argument's edges their pcurves on the other's faces (OCCT-082: a
    tool face flush with the target's, a counterbore over a hole), and a target or tool may share its `TShape` with
    every instance of its key (`evaluate.SHARE_INSTANCES`), so a cut on one instance changed the others in place.
    The copies keep the geometry exactly, so the cut is the same."""
    copier = BRepBuilderAPI_Copy(body.shape, True, False)
    shape = copier.Shape()
    owned = TaggedShape(shape, propagate(body.table, copier, shape, cut), dict(body.frames))
    return owned, [BRepBuilderAPI_Copy(s, True, False).Shape() for s in shapes]


def removed_region(built, cut: Cut):
    """The region `cut` removed, placed as its target now stands in `built`
    (a `Built` holding the target), or None when it was not applied."""
    target = _target_node(built, cut)
    boxes = None if target is None else target.tools.get((cut, None))
    if not boxes:
        return None
    solid = boxes[0].solid
    return solid if target.placement is None else solid.Moved(TopLoc_Location(target.placement))


def removed_volume(built, cut: Cut) -> float | None:
    """The volume `cut` removed (mm3; exact on analytic shapes, else to
    `faces.EXACT_EPS`), or None when it was not applied."""
    region = removed_region(built, cut)
    return None if region is None else max(volume_props(region).Mass(), 0.0)


def _target_node(built, cut: Cut):
    """The `Built` of `cut`'s target in `built`'s tree, or None."""
    if built.part is cut.owner:
        return built.children.get(cut.target.name)
    for child in built.children.values():
        found = _target_node(child, cut)
        if found is not None:
            return found
    return None


def removed_volumes(built) -> dict[str, float]:
    """`{cut path: removed volume}` of every cut applied in `built`'s tree."""
    out = {}
    stack = [built]
    while stack:
        node = stack.pop()
        for cut in getattr(node.part, "cuts", ()) if node.part.kind == "assembly" else ():
            value = removed_volume(node, cut)
            if value is not None and not math.isnan(value):
                out[cut.path] = value
        stack.extend(node.children.values())
    return out


# --- meetings ---------------------------------------------------------------------------

_AXES = "xyz"
_FACES = ("+x", "-x", "+y", "-y", "+z", "-z")
OVERLAP_MIN = 1e-6  # mm3: less is no overlap
CONTACT_MIN = 1e-6  # mm2: less is no contact
_ON = 1e-6  # mm: a region face this close to a box face lies on it


@dataclass
class MeetingResult:
    """An evaluated meeting, in its `a`'s own frame: `info` (what its rule
    saw), `region` (the overlap's solid, or a contact's shared faces),
    `box` (its tight bounds, `(lo, hi)`), `boxed` (the region fills its
    box), `touched_a` and `touched_b` (the faces of the box each part's
    rest touches), `b_relative` (`b`'s placement in `a`'s frame) and
    `counts` (each slab pattern's evaluated count, by its key)."""

    meeting: Meeting
    info: RegionInfo
    region: object
    box: tuple
    boxed: bool
    touched_a: tuple
    touched_b: tuple
    b_relative: gp_Trsf
    counts: dict = field(default_factory=dict)
    a_box: tuple = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))  # `a`'s own body's box, in its own axes
    b_box: tuple = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))  # `b`'s body's box, as placed in `a`'s axes

    def counts_view(self) -> dict:
        """`{meeting path: counts}`, as `RegionRef.code` reads it."""
        return {self.meeting.path: self.counts}


def _bounds(shape) -> tuple[list[float], list[float]]:
    """`shape`'s tight bounds (its own geometry, no tolerance gap)."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return [lo.X(), lo.Y(), lo.Z()], [hi.X(), hi.Y(), hi.Z()]


def _make_box(lo, hi):
    return BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()


def _mm(value: float) -> str:
    return f"{round(value, 6) + 0.0:g}mm"


def _contact(a_shape, b_shape, feature) -> list:
    """The faces `a_shape` and `b_shape` share: each pair of planar faces
    on one plane with opposite normals, and their common part."""
    out = []
    for fa in faces_of(a_shape):
        if not is_planar(fa):
            continue
        na = plane_normal(fa)
        pa = surface_props(fa).CentreOfMass()
        for fb in faces_of(b_shape):
            if not is_planar(fb):
                continue
            nb = plane_normal(fb)
            if sum(x * y for x, y in zip(na, nb)) > -1 + 1e-9:
                continue
            pb = surface_props(fb).CentreOfMass()
            if abs((pb.X() - pa.X()) * na[0] + (pb.Y() - pa.Y()) * na[1] + (pb.Z() - pa.Z()) * na[2]) > _ON:
                continue
            common = _done(nd_common(fa, fb), feature, "meeting")
            out += [f for f in faces_of(common) if surface_props(f).Mass() > 0]
    return out


def _touched(shape, lo, hi, feature) -> tuple[str, ...]:
    """The faces of the box `(lo, hi)` that `shape` has material just
    outside of (a slab outside each face, 0.01mm thick or less)."""
    extents = [h - l for l, h in zip(lo, hi)]
    thin = min(0.01, 0.1 * min(e for e in extents if e > 0))
    out = []
    for name in _FACES:
        i, sign = _AXES.index(name[1]), 1 if name[0] == "+" else -1
        a, b = list(lo), list(hi)
        if sign > 0:
            a[i], b[i] = hi[i], hi[i] + thin
        else:
            a[i], b[i] = lo[i] - thin, lo[i]
        face = math.prod(extents[k] for k in range(3) if k != i)
        common = _done(nd_common(shape, _make_box(a, b)), feature, "meeting")
        if volume_props(common).Mass() > 0.01 * face * thin:
            out.append(name)
    return tuple(out)


def _lateral(shape, lo, hi, feature) -> tuple[str, ...]:
    """For a contact (a flat region, its plane across one axis): the faces
    of the region's box, across the plane's edges, beyond which `shape`
    continues; the box is thickened across the plane so its side slabs
    straddle it. A board whose end sits on the other's face has none."""
    extents = [h - l for l, h in zip(lo, hi)]
    n = min(range(3), key=lambda i: extents[i])
    if extents[n] > _ON or sorted(extents)[1] <= _ON:  # not a flat region across an axis
        return ()
    thin = min(0.01, 0.1 * min(e for e in extents if e > _ON))
    a, b = list(lo), list(hi)
    a[n], b[n] = lo[n] - thin, hi[n] + thin
    return tuple(f for f in _touched(shape, a, b, feature) if f[1] != _AXES[n])


def _squareness(rel: gp_Trsf) -> tuple[bool, float]:
    """`(square, angle)`: whether `rel`'s rotation takes each axis to one
    of the axes (a multiple of 90deg about each), and its angle (deg)."""
    rows = [[rel.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]
    square = all(min(abs(v), abs(abs(v) - 1)) <= 1e-9 for row in rows for v in row)
    trace = rows[0][0] + rows[1][1] + rows[2][2]
    angle = math.degrees(math.acos(max(-1.0, min(1.0, (trace - 1) / 2))))
    return square, round(angle, 6) + 0.0


def _result_of(built, meeting: Meeting) -> MeetingResult:
    result = built.meetings.get(meeting)
    if result is None:  # the evaluation order puts a meeting before every cut by its regions
        raise AicadError(f"{meeting.path} was not evaluated before its regions were used",  # an aicad bug
                         path=meeting.path, source=meeting._source)
    return result


def evaluate_meeting(built, meeting: Meeting) -> MeetingResult:
    """Evaluate `meeting` in `built` (the `Built` of the assembly that
    recorded it, both parts placed), from the parts' own bodies (before any
    cut of the assembly), in `a`'s own frame; run its rule; keep the result
    in `built.meetings`. A rule's string is `bad-joinery` at the rule
    owner's line (the kit call's), path the kit call's (`box.fl`), else the
    meeting's."""
    a_node, b_node = built.children[meeting.a.name], built.children[meeting.b.name]
    for node in (a_node, b_node):
        if node.own is None:
            raise ModelError(f"{meeting.path}: {node.part.path} has no body", path=meeting.path,
                             code="needs-body", source=meeting._source)
    rel = _relative(_inverse(a_node.placement), b_node.placement)
    a_shape = a_node.own.shape
    b_shape = b_node.own.shape.Moved(TopLoc_Location(rel))
    names = (meeting.a.name, meeting.b.name)
    with _kernel_errors(meeting, "meeting failed"):
        overlap = _done(nd_common(a_shape, b_shape), meeting, "meeting")
        volume = volume_props(overlap).Mass() if faces_of(overlap) else 0.0
        if volume > OVERLAP_MIN:
            kind, region = "overlap", overlap
            area = sum(surface_props(f).Mass() for f in faces_of(overlap))
        else:
            shared = _contact(a_shape, b_shape, meeting)
            area = sum(surface_props(f).Mass() for f in shared)
            if area <= CONTACT_MIN:
                dist = BRepExtrema_DistShapeShape(a_shape, b_shape)
                apart = dist.Value() if dist.IsDone() else float("nan")
                kind = None
            else:
                kind, region, volume = "contact", _compound(shared), 0.0
    if kind is None:
        if apart <= _ON:
            raise ModelError(
                f"{meeting.call_text()}: {names[0]} and {names[1]} touch only along an edge or a curve (no shared "
                f"face, no overlap): a meeting needs them to overlap or share a face; move one so they share a "
                f"face or overlap",
                path=meeting.path, code="reference-cardinality", source=meeting._source,
            )
        raise ModelError(
            f"{meeting.call_text()}: {names[0]} and {names[1]} do not meet; they are {_mm(apart)} apart at the "
            f"closest: a meeting needs them to overlap or touch",
            path=meeting.path, code="reference-cardinality", source=meeting._source,
        )
    with _kernel_errors(meeting, "meeting failed"):
        lo, hi = _bounds(region)
        extents = tuple(max(h - l, 0.0) + 0.0 for l, h in zip(lo, hi))
        a_lo, a_hi = _bounds(a_shape)
        b_lo, b_hi = _bounds(b_node.own.shape)
        a_ext = [h - l for l, h in zip(a_lo, a_hi)]
        b_ext = [h - l for l, h in zip(b_lo, b_hi)]
        b_in_lo, b_in_hi = _bounds(b_shape)
        b_in_a = tuple(h - l + 0.0 for l, h in zip(b_in_lo, b_in_hi))
        along = max(range(3), key=lambda i: (extents[i], -i))
        thin = min(range(3), key=lambda i: (a_ext[i], i))
        a_faces = []
        for i, ax in enumerate(_AXES):
            if abs(hi[i] - a_hi[i]) <= _ON:
                a_faces.append(f"+{ax}")
            if abs(lo[i] - a_lo[i]) <= _ON:
                a_faces.append(f"-{ax}")
        boxed = kind == "overlap" and abs(volume - math.prod(extents)) <= 1e-6 * max(1.0, math.prod(extents))
        touched_a = touched_b = ()
        corner, meet = False, "contact"
        if kind == "overlap":
            touched_a = _touched(a_shape, lo, hi, meeting)
            touched_b = _touched(b_shape, lo, hi, meeting)
            corner = len(touched_a) == 1 and len(touched_b) == 1 and touched_a[0][1] != touched_b[0][1]
            meet = "corner" if corner else "tee" if _opposite(touched_a) or _opposite(touched_b) else "other"
            a_rest, b_rest = touched_a, touched_b
        else:
            a_rest, b_rest = _lateral(a_shape, lo, hi, meeting), _lateral(b_shape, lo, hi, meeting)
    square, angle = _squareness(rel)
    info = RegionInfo(kind=kind, extents=extents, along=f"+{_AXES[along]}", depth=extents[thin],
                      a_thickness=min(a_ext), b_thickness=min(b_ext), a_faces=tuple(a_faces), corner=corner,
                      volume=volume, area=area, meet=meet, a_rest=a_rest, b_rest=b_rest,
                      a_extents=tuple(e + 0.0 for e in a_ext), b_extents=b_in_a, square=square, angle=angle,
                      up=_up_in(a_node.placement))
    result = MeetingResult(meeting, info, region, (lo, hi), boxed, touched_a, touched_b, rel,
                           a_box=(tuple(a_lo), tuple(a_hi)), b_box=(tuple(b_in_lo), tuple(b_in_hi)))
    built.meetings[meeting] = result
    if meeting.rule is not None:
        refusal = meeting.rule(info)
        if refusal is not None:
            if not isinstance(refusal, str):
                raise ModelError(f"{meeting.path}: its rule returned {refusal!r}; a rule returns a string (why the "
                                 f"joint is refused) or None", path=meeting.path, code="bad-feature-args",
                                 source=meeting._source)
            raise ModelError(refusal, path=meeting.rule_path(), code="bad-joinery", source=meeting._source)
    return result


def _up_in(placement: gp_Trsf | None) -> str:
    """The assembly's +z in the axes of a part placed by `placement`, as a
    direction name (`"+z"`), or "" when it is along none of them."""
    up = gp_Vec(0, 0, 1)
    if placement is not None:
        up = up.Transformed(_inverse(placement))
    for i, c in enumerate((up.X(), up.Y(), up.Z())):
        if abs(abs(c) - 1) <= 1e-9:
            return ("+" if c > 0 else "-") + _AXES[i]
    return ""


def edge_frame(built, ref: MeetingFrame) -> Frame:
    """The frame of `meeting.edge_frame(end, inset)` in `built` (the `Built`
    of the meeting's assembly, the meeting evaluated), in the assembly's
    coordinates: on the contact's plane at the face of `a` that `b` is flush
    with, along the edge at its middle or `inset` in from an end; `n` out of
    that face, `v` from `a` toward `b`, `u = v x n`. A meeting that is not a
    contact on an edge of `a`, `b` flush with one of `a`'s faces across it,
    is `bad-joinery` at the line that placed on it."""
    if isinstance(ref, MadeFrame):
        return made_frame(built, ref)
    m = ref.meeting
    result = _result_of(built, m)
    info, (lo, hi) = result.info, result.box

    def refuse(why: str) -> ModelError:
        return ModelError(f"{m.path}.edge_frame(): {why}", path=m.rule_path(), code="bad-joinery",
                          source=ref.source or m._source)

    if info.kind != "contact":
        raise refuse(f"{m.b.name} overlaps {m.a.name}: an edge frame is where {m.b.name} rests on an edge of "
                     f"{m.a.name}; move {m.b.name} so they only touch")
    n_ax = min(range(3), key=lambda i: info.extents[i])
    t_ax = min(range(3), key=lambda i: (info.a_extents[i], i))
    if n_ax == t_ax:
        raise refuse(f"{m.b.name} rests on {m.a.name}'s face, not on its edge")
    e_ax = 3 - n_ax - t_ax
    sides = [s for s in "+-" if f"{s}{_AXES[n_ax]}" in info.a_faces]
    if len(sides) != 1:
        raise refuse(f"{m.b.name} does not rest on an edge of {m.a.name}'s own box")
    side = sides[0]
    out = [s for s in "+-" if f"{s}{_AXES[t_ax]}" not in info.b_rest]
    if len(out) != 1 or abs(info.extents[t_ax] - info.a_extents[t_ax]) > 1e-6:
        raise refuse(f"{m.b.name} is not flush with one face of {m.a.name} across its "
                     f"{_mm(info.a_extents[t_ax])} edge")
    o = list((l + h) / 2 for l, h in zip(lo, hi))
    o[n_ax] = hi[n_ax] if side == "+" else lo[n_ax]
    o[t_ax] = hi[t_ax] if out[0] == "+" else lo[t_ax]
    if ref.end:
        o[e_ax] = hi[e_ax] - ref.inset if ref.end > 0 else lo[e_ax] + ref.inset
    n = [0.0, 0.0, 0.0]
    n[t_ax] = 1.0 if out[0] == "+" else -1.0
    v = [0.0, 0.0, 0.0]
    v[n_ax] = 1.0 if side == "+" else -1.0
    u = [v[1] * n[2] - v[2] * n[1], v[2] * n[0] - v[0] * n[2], v[0] * n[1] - v[1] * n[0]]
    placement = built.children[m.a.name].placement
    if placement is None:
        return Frame(tuple(o), tuple(u), tuple(v), tuple(n))
    p = gp_Pnt(*o).Transformed(placement)

    def turned(d):
        w = gp_Vec(*d).Transformed(placement)
        return (w.X(), w.Y(), w.Z())

    return Frame((p.X(), p.Y(), p.Z()), turned(u), turned(v), turned(n))


def _cannot_cut(cut: Cut, ref: RegionRef, why: str) -> ModelError:
    return ModelError(why, path=cut.path if cut is not None else ref.meeting.path, code="bad-feature-args",
                      source=cut._source if cut is not None else ref.source)


def _grown(lo, hi, gap: float):
    return [v - gap for v in lo], [v + gap for v in hi]


def meeting_region(built, ref: RegionRef, clearance: float = 0.0, cut: Cut | None = None) -> list:
    """The solids of `ref` (a meeting's region) in its meeting's `a`'s own
    frame, each box grown by `clearance` on every face (spec M2d §2): the
    whole overlap, one or several slabs, or a half. A contact cannot be cut
    by or sliced, a clearance needs a box-shaped region, and a half needs a
    corner: each `bad-feature-args`, at `cut`'s line."""
    m = ref.meeting
    result = _result_of(built, m)
    info, (lo, hi) = result.info, result.box
    if info.kind == "contact":
        raise _cannot_cut(cut, ref, f"{m.call_text()} is where they touch (a face, no overlap): it cannot cut; a "
                                    f"joint needs the boards to overlap")
    if ref.kind == "made":
        if clearance:
            raise _cannot_cut(cut, ref, f"{ref.path} is a kit's made region: its maker sizes it (with the kit's "
                                        f"clearance); leave the Cut's clearance out")
        return _made(built, ref, result, cut)
    if clearance and (ref.kind == "half" or not result.boxed):
        what = "a half is not a box" if ref.kind == "half" else (
            f"{ref.path} is not a box (its parts meet at an angle, or are not boxes)")
        raise _cannot_cut(cut, ref, f"clearance grows a box-shaped region; {what}: leave clearance out")
    if ref.kind == "whole":
        if not clearance:
            return [result.region]
        return [_make_box(*_grown(lo, hi, clearance))]
    if ref.kind == "half":
        return [_half(result, ref, cut)]
    pattern = ref.pattern
    name = pattern.along or info.along
    if name == "edge":
        if not info.corner:
            how = "meet in a tee" if info.meet == "tee" else "do not meet at a corner"
            raise _cannot_cut(cut, ref, f"{m.call_text()} is not a corner: {m.a.name} and {m.b.name} {how}, so it "
                                        f"has no corner edge for slabs(along=\"edge\"): give an axis, along=\"+z\"")
        name = f"+{_AXES[_edge_axis(result)]}"
    axis, sign = _AXES.index(name[1]), 1 if name[0] == "+" else -1
    length = hi[axis] - lo[axis]
    pitch = pattern.pitch if pattern.pitch is not None else min(info.extents)
    n = slab_count(length, pitch, pattern.count, pattern.odd)
    result.counts[pattern.key] = n
    if isinstance(ref.select, slice):
        chosen = list(range(n))[ref.select]
        if not chosen:
            raise _cannot_cut(cut, ref, f"{ref.path}{ref.selection_text()} selects none of the {n} slabs")
    else:
        if not -n <= ref.select < n:
            raise _cannot_cut(cut, ref, f"{ref.path}[{ref.select}]: there are {n} slabs (0-{n - 1})")
        chosen = [ref.select % n]
    edges = [lo[axis] + length * k / n for k in range(n + 1)]
    edges[-1] = hi[axis]
    out = []
    for i in chosen:
        k = i if sign > 0 else n - 1 - i
        a, b = list(lo), list(hi)
        a[axis], b[axis] = edges[k], edges[k + 1]
        if result.boxed:
            out.append(_make_box(*_grown(a, b, clearance)))
        else:
            with _kernel_errors(m, "meeting slab failed"):
                out.append(_done(nd_common(result.region, _make_box(a, b)), m, "meeting"))
    return out


def geometry(built, meeting: Meeting, also=()) -> RegionGeometry:
    """The `RegionGeometry` of evaluated `meeting` (and of each of `also`) a kit's maker reads."""
    result = _result_of(built, meeting)
    others = tuple(geometry(built, m) for m in also)
    return RegionGeometry(result.info, tuple(tuple(c) for c in result.box), result.a_box, result.b_box,
                          result.boxed, others)


def _made_refusal(ref, why: str, cut: Cut | None) -> ModelError:
    kit = getattr(cut, "_kit", None) if cut is not None else None
    path = kit.path if kit is not None and kit.path else ref.meeting.rule_path()
    return ModelError(why, path=path, code="bad-joinery", source=kit.source if kit is not None else ref.source)


def solid_of(spec, meeting: Meeting):
    """The solid of one of a maker's plain tuples (`Meeting.made`), in the meeting's `a`'s axes."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir

    kind = spec[0]
    if kind == "box":
        return _make_box(spec[1], spec[2])
    if kind == "prism":
        polygon = BRepBuilderAPI_MakePolygon()
        for p in spec[1]:
            polygon.Add(gp_Pnt(*p))
        polygon.Close()
        face = BRepBuilderAPI_MakeFace(polygon.Wire()).Face()
        return BRepPrimAPI_MakePrism(face, gp_Vec(*spec[2])).Shape()
    if kind == "cylinder":
        _, base, axis, radius, height = spec
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*base), gp_Dir(*axis)), radius, height).Shape()
    if kind == "minus":
        out = solid_of(spec[1], meeting)
        for tool in spec[2]:
            out = _done(nd_cut(out, solid_of(tool, meeting)), meeting, "meeting")
        return out
    raise AicadError(f"{meeting.path}: a made region's solid is a box, prism, cylinder or minus, got {kind!r}",
                     path=meeting.path)  # an aicad bug: a kit's maker returned a bad spec


def _made(built, ref: RegionRef, result: MeetingResult, cut: Cut | None) -> list:
    """The solids of a kit's made region (`Meeting.made`): its maker on the meetings' geometry; a string is the
    joint's refusal (`bad-joinery`, at the kit call)."""
    specs = ref.maker(geometry(built, ref.meeting, ref.also))
    if isinstance(specs, str):
        raise _made_refusal(ref, specs, cut)
    with _kernel_errors(ref.meeting, "made region failed"):
        return [solid_of(spec, ref.meeting) for spec in specs]


def made_frame(built, ref: MadeFrame) -> Frame:
    """The frame of `meeting.frame_at(maker, ...)` in `built` (the meeting's assembly's), in the assembly's axes:
    the maker's `(origin, u, v, n)` in `a`'s axes, carried by `a`'s placement."""
    m = ref.meeting
    made = ref.maker(geometry(built, m))
    if isinstance(made, str):
        raise ModelError(made, path=m.rule_path(), code="bad-joinery", source=ref.source or m._source)
    o, u, v, n = made
    placement = built.children[m.a.name].placement
    if placement is None:
        return Frame(tuple(o), tuple(u), tuple(v), tuple(n))
    p = gp_Pnt(*o).Transformed(placement)

    def turned(d):
        w = gp_Vec(*d).Transformed(placement)
        return (w.X(), w.Y(), w.Z())

    return Frame((p.X(), p.Y(), p.Z()), turned(u), turned(v), turned(n))


def _edge_axis(result: MeetingResult) -> int:
    """A corner's edge: the axis neither rest's face lies across."""
    return 3 - _AXES.index(result.touched_a[0][1]) - _AXES.index(result.touched_b[0][1])


def _half(result: MeetingResult, ref: RegionRef, cut: Cut | None):
    """The half of the overlap box next to `ref.toward`'s rest (a mitre):
    a prism on the triangle of the box's cross-section between the corner
    edge both rests touch, its diagonal, and the corner on `toward`'s side."""
    m = ref.meeting
    if not result.boxed:
        raise _cannot_cut(cut, ref, f"{m.call_text()} is not a box (its parts meet at an angle, or are not boxes): "
                                    f"it has no half")
    if not result.info.corner:
        how = "meet in a tee" if result.info.meet == "tee" else "do not meet at a corner"
        raise _cannot_cut(cut, ref, f"{m.call_text()} is not a corner: {m.a.name} and {m.b.name} {how}")
    lo, hi = result.box
    fa, fb = result.touched_a[0], result.touched_b[0]
    ia, ib = _AXES.index(fa[1]), _AXES.index(fb[1])
    k = _edge_axis(result)
    ca, oa = (hi[ia], lo[ia]) if fa[0] == "+" else (lo[ia], hi[ia])
    cb, ob = (hi[ib], lo[ib]) if fb[0] == "+" else (lo[ib], hi[ib])
    third = (oa, cb) if ref.toward is m.b else (ca, ob)

    def point(u: float, v: float) -> gp_Pnt:
        p = [0.0, 0.0, 0.0]
        p[ia], p[ib], p[k] = u, v, lo[k]
        return gp_Pnt(*p)

    with _kernel_errors(m, "meeting half failed"):
        polygon = BRepBuilderAPI_MakePolygon(point(ca, cb), point(*third), point(oa, ob), True)
        face = BRepBuilderAPI_MakeFace(polygon.Wire()).Face()
        vector = [0.0, 0.0, 0.0]
        vector[k] = hi[k] - lo[k]
        return BRepPrimAPI_MakePrism(face, gp_Vec(*vector)).Shape()


def meeting_shape(built, meeting: Meeting):
    """`(region, centre)`: `meeting`'s region placed as its `a` now stands
    in `built` (a `Built` holding the meeting's assembly), and the centre of
    its box in `a`'s axes (its frame's origin), placed; None when it was not
    evaluated."""
    owner = _owner_node(built, meeting)
    result = None if owner is None else owner.meetings.get(meeting)
    if result is None:
        return None
    a = owner.children[meeting.a.name]
    lo, hi = result.box
    centre = gp_Pnt(*[(l + h) / 2 for l, h in zip(lo, hi)])
    if a.placement is None:
        return result.region, (centre.X(), centre.Y(), centre.Z())
    centre = centre.Transformed(a.placement)
    return result.region.Moved(TopLoc_Location(a.placement)), (centre.X(), centre.Y(), centre.Z())


def meeting_result(built, meeting: Meeting) -> MeetingResult | None:
    owner = _owner_node(built, meeting)
    return None if owner is None else owner.meetings.get(meeting)


def _owner_node(built, meeting: Meeting):
    if built.part is meeting.owner:
        return built
    for child in built.children.values():
        found = _owner_node(child, meeting)
        if found is not None:
            return found
    return None


def meeting_records(built) -> dict[str, dict]:
    """`{meeting path: {"kind", "volume", "area", "counts"}}` of every
    meeting evaluated in `built`'s tree, for the tree (`aicad.tree`)."""
    out = {}
    stack = [built]
    while stack:
        node = stack.pop()
        for meeting, result in node.meetings.items():
            out[meeting.path] = {"kind": result.info.kind, "volume": result.info.volume, "area": result.info.area,
                                 "counts": dict(result.counts)}
        stack.extend(node.children.values())
    return out
