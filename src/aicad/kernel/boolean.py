"""Booleans between parts (spec M2d §1): `apply_cut` subtracts a `Cut`'s
tools from its target, inside an assembly's evaluation, and `cut_body` is
the tagged boolean underneath it.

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
must be one solid (`invalid-solid`, naming the pieces' volumes), lie within
the target, and leave no material inside the tools."""
import math

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.gp import gp_Trsf
from OCP.TopLoc import TopLoc_Location

from aicad.core.boolean import Cut
from aicad.core.graph import ModelError
from aicad.kernel.faces import FaceKey, faces_of, is_valid, solids_of, volume, volume_props
from aicad.kernel.history import propagate
from aicad.kernel.ops import (
    _box, _common_volume, _done, _fuse_tools, _guard_volume, _instance_effect, _kernel_errors, _noise,
    _overlapping_groups, _require_within, _shape_or_raise, compound, moved,
)
from aicad.kernel.serialize import prune_frames
from aicad.kernel.tagged import KernelOpError, LocalBody, TaggedShape, ToolBox
from aicad.refs.tags import Tag, TagTable

__all__ = ["apply_cut", "cut_body", "cut_key", "removed_region", "removed_volume"]


def _tagged_tool(shape, tag: Tag) -> TaggedShape:
    """`shape` with every face tagged `tag`: its images in the cut body are
    the faces the tool made."""
    return TaggedShape(shape, TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)}))


def _cut(body: TaggedShape, shapes: list, tags: list[Tag]) -> tuple[TaggedShape, ToolBox]:
    """`(cut body, removed region)`: `body` cut by every shape in `shapes`
    (tagged `tags`), and the region it lost (`body ∩ tools`) as a `ToolBox`
    (its tight box, holding the region's solid)."""
    feature = tags[0].feature
    tools = [_tagged_tool(s, t) for s, t in zip(shapes, tags)]
    before = body.shape
    with _kernel_errors(feature, "boolean cut failed"):
        for n, tool in enumerate(tools):  # each tool removes something, as applied in list order
            if _instance_effect(before, tools, n, feature, "cut") <= _noise(_guard_volume(tool.shape)):
                err = KernelOpError(feature, "cut had no effect", code="no-effect")
                err.tool_index = n
                err.overlap = _common_volume(before, tool.shape, feature, "cut") > _noise(_guard_volume(tool.shape))
                raise err
        groups = [_fuse_tools(group, feature) for group in _overlapping_groups(tools)]
        tool = groups[0] if len(groups) == 1 else compound(groups)
        op = BRepAlgoAPI_Cut(before, tool.shape)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False, check=False)
        pieces = solids_of(shape)
        if len(pieces) > 1:
            err = KernelOpError(feature, f"the cut leaves {len(pieces)} pieces", code="invalid-solid")
            err.pieces = [volume_props(p).Mass() for p in pieces]
            raise err
        if not is_valid(shape) or volume(shape) <= 0:
            raise KernelOpError(feature, "boolean cut failed: result is not a valid solid")
        _require_within(before, tool.shape, shape, feature, "cut")
        removed = _done(BRepAlgoAPI_Common(before, tool.shape), feature, "cut")
        material = _guard_volume(removed)
        defect = _common_volume(shape, tool.shape, feature, "cut")
        if defect > _noise(material):
            raise KernelOpError(feature, f"boolean cut failed: the cut left material inside the tools "
                                         f"({defect:.3g}mm3 of {material:.3g}mm3)")
        table = propagate(body.table.union(tool.table), op, shape, feature)
        region = ToolBox(_box(removed, optimal=True), removed)
    return TaggedShape(shape, table, dict(body.frames)), region


def cut_body(body: TaggedShape, tool, tag: "Tag | list[Tag]") -> TaggedShape:
    """`body` cut by `tool` (a shape, or a list of shapes cut in one
    boolean), every face the tool makes tagged `tag` (one per shape, for a
    list). The body's own faces keep their tags, split ones on each piece.
    `no-effect` when a tool removes nothing (in list order: what the tools
    before it took does not count), `invalid-solid` when the body is left
    in pieces (the error's `pieces` holds their volumes), `feature-failed`
    when the result fails the boolean guards."""
    shapes = tool if isinstance(tool, list) else [tool]
    tags = tag if isinstance(tag, list) else [tag] * len(shapes)
    shapes = [s.shape if isinstance(s, TaggedShape) else s for s in shapes]
    return _cut(body, shapes, tags)[0]


def cut_key(target_key, tool_keys, relative, clearance, name: str = "") -> str | None:
    """`aicad.cache.cut_key` (imported when called: the cache imports the
    project loader, which imports the evaluator, which imports this module)."""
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
    return f"{round(value, 3) + 0.0:.12g}mm3"


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _reworded(err: KernelOpError, cut: Cut) -> KernelOpError:
    """`err` from `_cut`, its message naming the cut, its target and the tool."""
    target = cut.target.path
    if err.code == "no-effect" and hasattr(err, "tool_index"):
        tool = cut.tools[err.tool_index].path
        why = (f"{tool} does not overlap it" if not err.overlap
               else f"{tool} overlaps it only where the tools before it already removed material")
        err.message = f"{cut.path} removes nothing from {target}: {why}"
    elif err.code == "invalid-solid" and hasattr(err, "pieces"):
        volumes = _listed([_mm3(v) for v in err.pieces])
        err.message = (f"{cut.path} cuts {target} into {len(err.pieces)} pieces ({volumes}); a Cut must leave one "
                       f"solid: make the tool stop short of the far side")
    else:
        err.message = f"{cut.path} cutting {target}: {err.message}"
    err.args = (err.message,)
    err.path = cut.path
    return err


def apply_cut(built, cut: Cut, cache=None, stats: dict | None = None) -> None:
    """Apply `cut` to its target in `built` (an `aicad.kernel.evaluate.Built`
    of the assembly that recorded it, its children placed): the target
    child's `local_body`, `body` and tag table are replaced by the cut ones,
    and its `tools` gain `(cut, None)`: the removed region (a `ToolBox`
    holding it, in the target's own frame), which `removed`, `bbox()` and
    the tree read. With a `cache`, the result is looked up and stored under
    `cut_key` (the target's and tools' effective keys, their relative
    placements, the clearance and the cut's name); `stats` lists the cut's
    path among `"hits"` or `"misses"`. The target's effective key
    (`Built.key`) becomes the cut's key."""
    target = built.children[cut.target.name]
    tools = [built.children[t.name] for t in cut.tools]
    for node in (target, *tools):
        if node.local_body is None:
            raise ModelError(f"{cut.path}: {node.part.path} has no body", path=cut.path, code="needs-body",
                             source=cut._source)
    inverse = _inverse(target.placement)
    relative = [inverse.Multiplied(t.placement) if t.placement is not None else inverse for t in tools]
    key = None
    if cache is not None:
        tool_keys = [None if t.key is None else f"{t.part.name}:{t.key}" for t in tools]
        key = cut_key(target.key, tool_keys, [_matrix(r) for r in relative], cut.clearance, name=cut.name)
    load = getattr(cache, "load_cut", None)
    hit, local = (False, None) if key is None or load is None else load(cut, key)
    if stats is not None:
        stats["hits" if hit else "misses"].append(cut.path)
    if not hit:
        shapes = [t.local_body.shape.Moved(TopLoc_Location(r)) for t, r in zip(tools, relative)]
        tags = [Tag(cut, "cut_by", key=t.part.name) for t in tools]
        try:
            body, region = _cut(target.local_body, shapes, tags)
        except KernelOpError as err:
            raise _reworded(err, cut).with_traceback(err.__traceback__) from None
        local = LocalBody(prune_frames(body), tools={(cut, None): (region,)})
        store = getattr(cache, "store_cut", None)
        if key is not None and store is not None:
            store(cut, key, local)
    target.local_body = local.body
    target.body = local.body if target.placement is None else moved(local.body, target.placement)
    target.tools = {**target.tools, **local.tools}
    target.key = key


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
