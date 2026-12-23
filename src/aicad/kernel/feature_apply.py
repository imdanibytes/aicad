"""How a Part's features apply to its body: one `_apply_<kind>` per feature kind, the batched patterns and the
face selection they share. Split out of `evaluate`, which re-exports these names."""
import dataclasses
import math
import time
from collections.abc import Callable

from OCP.gp import gp_Pnt, gp_Trsf

from aicad.core.boolean import Cut
from aicad.core.datums import Datum, DatumRef, FrameRef, Origin, frame_refs
from aicad.core.multibody import Combine, Knit, Offset, Surface, Thicken, Trim
from aicad.core.features import (
    Chamfer, Draft, Extrude, Fillet, HelicalSweep, Holes, Loft, Revolve, Shell, Split, Sweep, Wrap, _EdgeFeature,
)
from aicad.core.directions import direction_name
from aicad.core.graph import Feature, ModelError, Ref, SelectorRef, WholeRef
from aicad.core.placement import Placement, instances
from aicad.kernel.embedded import require_apart
from aicad.kernel.faces import (
    bounds, centroid, edges_of_keys, extent_along, faces_of, is_planar, plane_normal, shared_edges, smooth_edges,
)
from aicad.kernel.frames import WORLD, Frame, face_frame
from aicad.kernel.points import hole_offsets, uv_of
from aicad.kernel.ops import (
    DERIVED_ROLES, _ceiling, _class_roles, _cut_tool, _instance_named, _overlapping_groups, compound, extrude, extrude_cut, fuse,
    holes, loft_cut, revolve_cut, sweep_cut,
)
from aicad.kernel.bodywork import apply_bodies
from aicad.kernel.blend_ops import chamfer, fillet, shell
from aicad.kernel.op_guards import _kernel_errors, _note_tool, cut as cut_body, trial_tools
from aicad.kernel import faceops, helix, sweeps
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError, TaggedShape, is_stale
from aicad.errors import ADDRESSING, AicadError
from aicad.process import named, processes
from aicad.profile import active_profile
from aicad.refs.faceset import (
    FaceSet, ReferenceCardinalityError, ReferenceDiagnostic, SelectorError, UnknownReferenceError, resolve,
)
from aicad.refs.tags import Tag
from aicad.thread.feature import Thread
from aicad.core.flats import WrenchFlats
from aicad.core.freeform import Skin
from aicad.core.grow import Grow
from aicad.step_file import StepFile
from aicad.kernel.grow.apply import grown_solid, recording
from aicad.kernel.step_import import step_solid
from aicad.core.wording import and_list as _listed


# An add extrude's canonical roles that face each other: the sibling a
# missing face's "did you mean" names (a placed box's `bottom`, its `start`,
# is fused away; its `top`, its `end`, is the face on the far side).
_OPPOSITE = {"start": "end", "end": "start"}


def _why_no_face(faces_of: Callable[[Ref], FaceSet], ref: Ref) -> str:
    """`Built.why_no_face` for a role ref, its faces found by `faces_of`."""
    feature = ref.node
    role = ref.tag.role  # canonical: a Box's `bottom` is its `start`
    cut = isinstance(feature, Extrude) and feature.cut
    try:
        faces = faces_of(ref)
    except UnknownReferenceError:
        if isinstance(feature, Holes) and ref.role == "bottom" and feature.depth is None:
            return "never produced (through holes have no bottom)"
        if isinstance(feature, Holes) and ref.role == "start":
            return "never produced (a hole's start is its opening, which has no face)"
        if isinstance(feature, Holes) and ref.role == "seat":
            return ("never produced (the hole has no seat: hole.clearance(..., seat='counterbore' or 'countersink') "
                    "makes one)")
        if cut and role == "start":
            return "never produced (a cut Extrude's start is its opening, which has no face)"
        if isinstance(feature, Revolve) and feature.cut and role in ("start", "end"):
            return "never produced (the cap is the groove's opening, which has no face)"
        if isinstance(feature, (Loft, Sweep, Skin)) and feature.cut and role in ("start", "end"):
            return "never produced (the cap is the pocket's opening, which has no face)"
        if isinstance(feature, Sweep) and feature.along.closed and role in ("start", "end"):
            return "never produced (a sweep along a closed spine is a ring, with no start or end)"
        if isinstance(feature, Skin) and role in ("start", "end") and feature.tips[role == "end"]:
            return f"never produced (the skin's {role} is a tip, a point, with no face)"
        if isinstance(feature, Skin) and role in feature.absent():
            return (f"never produced (the skin is open at its {role}: its rim is rim)" if role == feature.open else
                    f"never produced (only a hollow skin, wall=, has {role}" + (", and only an open one rim)" if role == "rim" else ")"))
        if isinstance(feature, Split) and ref.source is not None:
            return (f"never produced ({feature} splits {_listed(str(r) for r in feature.faces)}; {ref.source} is not "
                    "among them)")
        if isinstance(feature, StepFile):
            return (f"never produced ({feature.file} has no flat face at its {ref.role}; name the face you mean, "
                    'faces={"pad": (x, y, z)})')
        return f"never produced ({feature} made no {ref.role} face)"
    cause = faces.cause
    if (cause is feature and isinstance(feature, Revolve) and role == "side" and ref.key is not None
            and feature.on_axis(ref.key)):
        return f"never produced (edge {ref.key} lies on the revolve axis, so it makes no face)"
    placed_on = getattr(feature, "on_ref", None)
    # the face a placed add Extrude (a Box or Cylinder too) stands on: its start (a primitive's bottom)
    merged = (cause is feature and placed_on is not None and isinstance(feature, Extrude) and role == "start"
              and ref.source is None and not cut)
    if merged:
        # a placed primitive's bottom lies on the face it was placed on, and fused into it
        why = f"it was merged into {placed_on.node.path} when the feature was placed"
    elif cause is feature and cut and role == "end" and feature.depth is None:
        why = "never produced (a through cut has no floor)"
    elif cause is feature and cut and role == "end":
        why = "never produced (the cut is at least as deep as the body, so it goes through)"
    elif cause is feature and isinstance(feature, Holes) and ref.role == "bottom":
        why = "never produced (the holes are at least as deep as the body, so they go through)"
    elif cause is not None and cause is not feature:
        why = f"it was consumed by a later feature, {cause}"
    elif cause is not None:
        why = f"it was consumed when {feature} was added"
    else:
        why = "it was consumed"
    # Only a face fused away on placement suggests its opposite: the role
    # names followed the placement, so the face the user meant (the one
    # pointing the way they expected) is most likely the other one. A face
    # a later feature consumed was there once; its opposite is no answer.
    sibling = _OPPOSITE.get(role) if merged else None
    if sibling is not None:
        other = Ref(feature, sibling, index=ref.index)  # an instance's own opposite (`standoffs[2].top`)
        try:
            if faces_of(other):
                why += f"; did you mean {other}?"
        except ReferenceDiagnostic:
            pass
    return why


def _concrete(body: TaggedShape | None, ref: Ref, feature: Feature, roles: dict) -> Ref:
    """`ref` on `body` as a feature uses it in the timeline: a selector
    resolved to its role (`concrete_ref`, from the `roles` recorded so
    far), after the `needs-body` check."""
    if body is None:
        raise ModelError(
            f"needs an existing body to use {ref}", path=feature.path, code="needs-body", source=feature._source
        )
    return concrete_ref(body, ref, roles)


def _face(body: TaggedShape | None, ref: Ref, feature: Feature, roles: dict):
    ref = _concrete(body, ref, feature, roles)
    if isinstance(ref, WholeRef):
        return FaceSet(ref.tag, tuple(k for k, tags in body.table.faces.items()
                                      if any(t.feature is ref.node for t in tags)), body.table.last_change.get(ref.tag))
    try:
        return resolve(body.table, ref.tag)
    except UnknownReferenceError as err:
        why = _why_no_face(lambda r: resolve(body.table, r.tag), ref).removeprefix("never produced ")
        raise UnknownReferenceError(err.ref, why) from None


def _all_faces(body: TaggedShape | None, refs: tuple, feature: Feature, roles: dict) -> FaceSet:
    """The faces of every one of `refs` as one set, each naming at least one."""
    found = [_nonempty(_face(body, ref, feature, roles)) for ref in refs]
    if len(found) == 1:
        return found[0]
    return dataclasses.replace(found[0], keys=tuple(dict.fromkeys(k for f in found for k in f)))


def _flat_frame_on(body: TaggedShape | None, ref: Ref, feature: Feature, roles: dict) -> Frame:
    """The flat frame (`_flat_frame`) of `ref`, a selector resolved first, on `body`."""
    ref = _concrete(body, ref, feature, roles)
    return _flat_frame(body, _face(body, ref, feature, roles), ref, feature)


_CONE = math.pi / 4  # a selector's cone: 45deg either side of its direction, inclusive


_TIE = 1e-9  # radians: two roles this close in angle are equally close


def _angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    cross = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return math.atan2(math.sqrt(sum(c * c for c in cross)), dot)


def _shown(v) -> str:
    """A normal as it reads in a message: `+x`, or the rounded tuple."""
    return direction_name(tuple(round(c, 9) + 0.0 for c in v))


def _role_normals(body: TaggedShape, feature, index: int | None) -> dict:
    """`{(role, key): normal | "curved" | "several normals"}` for the role
    tags of `feature` (no `source`) of instance `index` with a face in
    `body`: a tag's nominal frame's n, else, for a role with no nominal
    frame, the one planar normal all its faces share."""
    faces: dict[Tag, list] = {}
    for key, tags in body.table.faces.items():
        for tag in tags:
            if tag.feature is feature and tag.source is None and tag.index == index:
                faces.setdefault(tag, []).append(key)
    out = {}
    for tag, keys in faces.items():
        frame = body.frames.get(tag)
        if frame is not None:
            out[(tag.role, tag.key)] = tuple(float(c) for c in frame.n)
        elif not all(is_planar(k.face) for k in keys):
            out[(tag.role, tag.key)] = "curved"
        else:
            normals = [plane_normal(k.face) for k in keys]
            one = all(_angle(n, normals[0]) < _TIE for n in normals)
            out[(tag.role, tag.key)] = tuple(float(c) for c in normals[0]) if one else "several normals"
    return out


def record_roles(roles: dict, body: TaggedShape, feature) -> None:
    """Add to `roles` (`{(feature, index): {(role, key): normal}}`) every
    face role of `feature` on `body` that it has no entry for yet, with its
    normal as `_role_normals` reads it. Called with each add tool before
    it is fused (so a start merged on placement is still a role) and with
    the body just after the feature is applied: the roles the feature
    itself produced, as they were then, whatever later features consume
    (spec §3.4, M2 decision 2026-09-29)."""
    indices = {tag.index for tags in body.table.faces.values() for tag in tags
               if tag.feature is feature and tag.source is None}
    for index in indices:
        entry = roles.setdefault((feature, index), {})
        for rk, normal in _role_normals(body, feature, index).items():
            entry.setdefault(rk, normal)


def _role_name(feature, role: str, key) -> str:
    """How a role reads in a selector message: the alias a `Box` or
    `Cylinder` shows (`right`), else `side[+u]`."""
    full = str(Tag(feature, role, key=key))
    return full[len(str(feature)) + 1:]


def _order(feature, roles):
    names = [n for n in getattr(feature, "role_names", lambda: [])()]

    def key(rk):
        role, k = rk
        canonical = role if k is None else f"{role}[{k}]"
        return (names.index(canonical) if canonical in names else len(names), canonical)

    return sorted(roles, key=key)


def _select_one(roles: dict, sel: SelectorRef, index: int | None, shown: str) -> tuple[str, object]:
    """`(role, key)` of the one role of `sel.node`'s instance `index` whose
    recorded normal is closest to `sel.direction` within 45deg (inclusive;
    `shown` is the selector as the message names it)."""
    normals = roles.get((sel.node, index), {})
    ranked = sorted(
        ((_angle(n, sel.direction), rk) for rk, n in normals.items() if not isinstance(n, str)),
        key=lambda a: a[0],
    )
    ranked = [(a, rk) for a, rk in ranked if a <= _CONE + _TIE]
    feature = sel.node
    if not ranked:
        listed = ", ".join(
            f"{_role_name(feature, *rk)}: {n if isinstance(n, str) else _shown(n)}"
            for rk, n in ((rk, normals[rk]) for rk in _order(feature, normals))
        ) or "it made no faces"
        raise SelectorError(f"{shown}: no face role points within 45deg of {sel.text} ({listed})")
    close = [rk for a, rk in ranked if a - ranked[0][0] < _TIE]
    if len(close) > 1:
        count = {2: "two", 3: "three", 4: "four"}.get(len(close), str(len(close)))
        listed = ", ".join(f"{_role_name(feature, *rk)} ({_shown(normals[rk])})" for rk in _order(feature, close))
        raise SelectorError(f"{shown}: {count} roles point equally close to {sel.text}: {listed}")
    return ranked[0][1]


def _choose(roles: dict, sel: SelectorRef) -> Ref:
    """The role `sel` selects from `roles`, whether or not it has a face now."""
    feature = sel.node
    if sel.whole is not None:  # an instance of a set selector expanded by `.on(pattern)`
        whole = _choose(roles, sel.whole)
        return Ref(feature, whole.role, key=whole.key, index=sel.index)
    count = getattr(feature, "pattern_count", None)
    if sel.index is not None or count is None:
        role, key = _select_one(roles, sel, sel.index, str(sel))
        return Ref(feature, role, key=key, index=sel.index)
    picks = [_select_one(roles, sel, i, f"{feature}[{i}].face({sel.text})") for i in range(count)]
    if any(p != picks[0] for p in picks):
        listed = ", ".join(f"[{i}] {_role_name(feature, *p)}" for i, p in enumerate(picks))
        raise SelectorError(f"{sel}: the instances select different roles: {listed}; "
                            f"select on one instance, as in {feature}[i].face({sel.text})")
    return Ref(feature, picks[0][0], key=picks[0][1])


def _require_face(body: TaggedShape, sel: SelectorRef, chosen: Ref) -> None:
    """A selected role (each instance's, for a whole pattern) with no face
    in `body` is `reference-cardinality` saying why (`_why_no_face`: merged
    on placement, consumed by a later feature, ...). It never falls through
    to another role."""
    count = getattr(chosen.node, "pattern_count", None)
    each = [chosen] if chosen.index is not None or count is None else [
        Ref(chosen.node, chosen.role, key=chosen.key, index=i) for i in range(count)]

    def faces_of(ref: Ref) -> FaceSet:
        return resolve(body.table, ref.tag)

    for ref in each:
        try:
            if faces_of(ref):
                continue
        except UnknownReferenceError:
            pass
        err = SelectorError(f"{sel}: selects {ref}, which has no face in the result: {_why_no_face(faces_of, ref)}")
        err.no_face = True
        raise err


def _hint_draft_selector(err: SelectorError, body: TaggedShape | None, sel: SelectorRef) -> None:
    """A draft's one role, `faces`, has several normals when it tilted
    several faces (the post's two), so `draft.face(d)` selects nothing:
    point at the features the faces came from, whose roles have one
    normal each (M2b Task 6): `select on post.stock (post.stock.face("+x"))
    or a piece (post.split.below(post.stock.face("+x")))`."""
    if body is None:
        return
    primitive, piece = None, None
    for key in body.table.faces_with(Tag(sel.node, "faces", index=sel.index)):
        for tag in sorted(body.table.faces.get(key, ()), key=str):
            if tag.source is None and not _is_derived(tag) and primitive is None:
                primitive = tag.feature
            if isinstance(tag.feature, Split) and tag.source is not None and piece is None:
                piece = (tag.feature, tag.role)
    if primitive is None:
        return
    text = f'"{sel.text}"' if sel.text[:1] in "+-" else sel.text
    hint = f"select on {primitive} ({primitive}.face({text}))"
    if piece is not None:
        hint += f" or a piece ({piece[0]}.{piece[1]}({primitive}.face({text})))"
    err.message = f"{err.message}; {hint}"
    err.args = (err.message,)


def concrete_ref(local_body: TaggedShape, ref: Ref, roles: dict) -> Ref:
    """`ref` as a role reference: a scoped selector (`SelectorRef`)
    resolved to the role of its feature whose normal, recorded in `roles`
    when the feature was applied (`record_roles`, in the part's own axes,
    never a placed body's, so a joint cannot retarget it), is closest to its
    direction; and a derived ref's selector sources likewise
    (`round.between(post.face("+z"), ...)`). Any other ref is returned as
    is. A selector that selects no role, two equally close, or different
    roles on a pattern's instances, or whose role has no face in
    `local_body`, is `reference-cardinality` (`SelectorError`)."""
    if isinstance(ref, SelectorRef):
        try:
            chosen = _choose(roles, ref)
        except SelectorError as err:
            if isinstance(ref.node, Draft) and "several normals" in err.message:
                _hint_draft_selector(err, local_body, ref)
            raise
        _require_face(local_body, ref, chosen)
        return chosen
    if ref.source is None:
        return ref
    sources = ref.source if isinstance(ref.source, tuple) else (ref.source,)
    concrete = tuple(concrete_ref(local_body, s, roles) for s in sources)
    if all(c is s for c, s in zip(concrete, sources)):
        return ref
    return Ref(ref.node, ref.role, concrete if isinstance(ref.source, tuple) else concrete[0], ref.key, ref.index)


def _nonempty(faces: FaceSet) -> FaceSet:
    """Edge and opening sets need at least one face; an empty one (the tag
    was consumed earlier) would otherwise reach OCCT as "no input"."""
    if not faces:
        raise ReferenceCardinalityError(faces.ref, ">=1", 0, faces.cause, faces.history)
    return faces


# The op (a `DERIVED_ROLES` key) that evaluates each derived feature type;
# an `Extrude` is derived only as a cut (`_derived_op`).
_DERIVED_OPS = {Holes: "holes", Fillet: "fillet", Chamfer: "chamfer", Shell: "shell", Extrude: "extrude_cut",
                Revolve: "revolve_cut", Loft: "loft_cut", Sweep: "sweep_cut", Split: "split", Draft: "draft", Cut: "cut_body",
                HelicalSweep: "helical", Thread: "thread", Skin: "skin_cut", WrenchFlats: "flats", Wrap: "wrap"}


def _derived_op(feature) -> str | None:
    """The derived op that evaluates `feature`, or None: an add `Extrude`,
    `Revolve` or `Loft` makes primitive faces, a cut one derived faces
    (`extrude_cut`, `revolve_cut`, `loft_cut`)."""
    if isinstance(feature, (Extrude, Revolve, Loft, Sweep, Skin)) and not feature.cut:
        return None
    return _DERIVED_OPS.get(type(feature))


def _is_derived(tag: Tag) -> bool:
    """A face made by a derived op (holes, fillet, chamfer, shell, a cut
    extrude), which has no primitive nominal frame: its feature's op lists
    its role in `ops.DERIVED_ROLES`, or a kit's feature class lists it in
    its `DERIVED_ROLES` (`aicad.process.Process.features`), or it names the
    faces it came from (`source`)."""
    if tag.source is not None:
        return True
    op = _derived_op(tag.feature)
    if op is not None:
        return tag.role in DERIVED_ROLES[op]
    return tag.role in _class_roles(type(tag.feature), "DERIVED_ROLES")


def _is_draft_tag(tag: Tag) -> bool:
    """`Tag(<a Draft>, "faces")`: the mark every drafted face carries."""
    return isinstance(tag.feature, Draft) and tag.role == "faces" and tag.source is None


def _is_tilted(tagged: TaggedShape, tag: Tag) -> bool:
    """Whether `tag` is a tag drafts tilted whole (spec §5.2, M2b Task 6):
    every face carrying it (at least one) also carries some `Tag(<Draft>,
    "faces")`. No face of it lies on its old nominal frame any more, so it
    anchors at its centroid frame, as a derived face does, unless its
    frame still lies on one of its faces (a coplanar fuse gave a face that
    lies on its own frame a draft's tag, fix round 2). A frame that no
    longer holds is dropped (`drop_tilted_frames`, after every feature),
    and `_flat_frame` never reads one that survived (`is_stale`; fix round
    1: a cut that consumed a tag's undrafted face left its frame stale). The mark is in
    the tag table itself, so a cache round trip keeps it."""
    keys = tagged.table.faces_with(tag)
    return bool(keys) and all(any(_is_draft_tag(t) for t in tagged.table.faces.get(k, ())) for k in keys)


def _flat_frame(tagged: TaggedShape, faces: FaceSet, ref: Ref, owner, source: str | None = None) -> Frame:
    """Frame of the single flat face `ref` resolves to in `tagged`. Placement,
    holes and mates need a flat face; a curved one is a `not-planar` error
    naming `ref`. A primitive's face anchors at its nominal frame, so edits
    elsewhere on the face never shift it (spec §5.2). So does a shell's inner
    face offset from a primitive face (its source's frame, moved in by the
    thickness). Any other derived face (hole bottom, fillet, shell rim or
    blend) has none and anchors at its current centroid frame, and so does
    a primitive face a draft tilted whole (`_is_tilted`: its frame no
    longer lies on it).
    A primitive face without a frame is a `missing-frame` error: the
    geometry lost it (e.g. a cache load that dropped frames), and falling
    back to the centroid would silently move whatever is anchored there.

    A face a later cut split into pieces (M2d Task 8: friction 29) still
    anchors at its nominal frame when exactly one piece holds that frame's
    origin; otherwise `reference-cardinality` names each piece's centre
    and the fix (a datum seat)."""
    if len(faces.keys) > 1:
        face = _piece_at_nominal(tagged, faces, ref)
    else:
        face = faces.one().face
    if not is_planar(face):
        raise KernelOpError(owner, f"{ref} is curved; this needs a flat face", code="not-planar", source=source)
    tilted = _is_tilted(tagged, ref.tag)
    nominal = None if is_stale(tagged, ref.tag, _is_draft_tag) else tagged.frames.get(ref.tag)
    if nominal is not None:
        return nominal
    if not _is_derived(ref.tag) and not tilted:
        raise KernelOpError(
            owner,
            f"{ref} has no nominal frame; a primitive face always has one "
            "(the geometry lost it, e.g. a cache load that dropped frames)",
            code="missing-frame", source=source,
        )
    return face_frame(face)


def _piece_at_nominal(tagged: TaggedShape, faces: FaceSet, ref: Ref):
    """The one piece of a split face that holds the face's nominal frame's
    origin (within 1e-6mm), or `reference-cardinality` naming the pieces and
    the uses that take them as they are (L1)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    nominal = None if is_stale(tagged, ref.tag, _is_draft_tag) else tagged.frames.get(ref.tag)
    # a Split's pieces are named on purpose (split.above(...)), and a draft moves its pieces: never chosen
    chosen_by_split = faces.divided_by is not None or any(
        isinstance(f, (Split, Draft)) for f in (*faces.history, faces.cause) if f is not None)
    holding = []
    if nominal is not None and not chosen_by_split:
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*nominal.origin)).Vertex()
        for key in faces.keys:
            dist = BRepExtrema_DistShapeShape(vertex, key.face)
            if dist.IsDone() and dist.Value() <= 1e-6:
                holding.append(key)
    if len(holding) == 1:
        return holding[0].face
    try:
        faces.one()
    except AicadError as err:
        if chosen_by_split:
            raise
        centres = "; ".join("(" + ", ".join(f"{round(c, 4) + 0.0:g}" for c in centroid(key.face)) + ")"
                            for key in faces.keys)
        where = ("its frame's origin lies on none of them" if nominal is not None and not holding else
                 "its frame's origin lies on more than one" if holding else "it has no nominal frame to choose by")
        err.message = (f"{err.message}: the pieces' centres are {centres}, and {where}; anchor it on a datum "
                       "instead (self.seat = Datum.offset(...), and port or place on that); gap(), distance() and "
                       f"aicad measure take its {len(faces.keys)} pieces as they are" + ADDRESSING)
        err.args = (err.message,)
        raise
    return faces.one().face


def placement_frame(
    body: TaggedShape | None, datums: dict[tuple[Datum, int | None], Frame], placement: Placement | None,
    owner: Feature, roles: dict | None = None,
) -> Frame:
    """The frame `placement` puts `owner` in, in the part's own coordinates
    (spec §3.3): its ref's frame (the owner's origin for None or `.at()`;
    an origin is the identity, a datum its frozen frame, a face ref its flat
    frame on `body` as it is now: nominal, else centroid, curved
    `not-planar`), moved `offset` along u and v and `lift` along n, then
    turned `turn` about n. No placement is the identity."""
    if placement is None:
        return WORLD
    if placement.ref is None:
        base = WORLD
    else:
        (ref,) = frame_refs(placement.ref, "on", owner)
        if isinstance(ref, Ref):
            base = _flat_frame_on(body, ref, owner, {} if roles is None else roles)
        elif isinstance(ref.datum, Origin):
            base = WORLD
        else:
            base = datums.get((ref.datum, ref.index))
            if base is None:  # the timeline check at record time rules this out
                raise ModelError(f"{owner.path} is placed on {ref}, which has no frame yet", path=owner.path,
                                 code="timeline-order", source=owner._source)
    offset = placement.offset
    if placement.point is not None:  # L1: xyz, projected onto this frame
        face = str(placement.ref) if placement.ref is not None else str(owner.owner.origin)  # alone: at_each(xyz)
        u, v = uv_of(placement.point, base, face, owner.path, owner)
        offset = (offset[0] + u, offset[1] + v)
    return base.placed(offset, placement.lift, placement.turn, placement.axes)


def _negated(n) -> tuple:
    return tuple(0.0 if c == 0 else -c for c in n)


def _unplaced(placement: Placement | None) -> bool:
    return placement is None or placement.ref is None or isinstance(getattr(placement.ref, "datum", None), Origin) \
        or isinstance(placement.ref, Origin)


def cut_direction(feature: Feature, n, placement: Placement | None) -> str:
    """How an `Extrude(cut=True)` runs (spec §3.4), as `inspect` and its
    `no-effect` say it: `along -z, against its plane's n (+z)`, and for a
    sketch with no `.on()`, that it lies on the part's origin plane (M2d
    Task 8: friction 23, 88), or the height `.at(x, y, z)` lifted it to."""
    text = f"along {direction_name(_negated(n))}, against its plane's n ({direction_name(tuple(n))})"
    if _unplaced(placement) and getattr(placement, "axes", None) is None:  # G2b: an axis= turns the plane
        lift = 0.0 if placement is None else round(placement.lift, 6) + 0.0
        if placement is not None and placement.ref is not None:  # .on(self.origin)
            text += "; the sketch is on the part's origin, so its plane is " + (
                "z=0, n +z" if not lift else f"the origin plane raised to z={lift:g}mm (n +z)")
        else:
            text += ("; the sketch has no .on(), so its plane is the part's origin (z=0, n +z)" if not lift else
                     f"; the sketch has no .on(), so its plane is the part's origin plane raised to z={lift:g}mm (n +z)")
    return text


def _cut_missed(err: KernelOpError, feature: Extrude, frame: Frame, body: TaggedShape, placement) -> None:
    """A cut `Extrude` that removed nothing: its message also names the
    direction it ran and the side of its plane the body lies on."""
    lo_hi = bounds(body.shape)
    centre = [(lo_hi[i] + lo_hi[i + 3]) / 2 for i in range(3)]
    side = sum((c - o) * k for c, o, k in zip(centre, frame.origin, frame.n))
    where = (f"the body lies on the plane's n side ({direction_name(tuple(frame.n))}), behind the cut's start: put "
             "the sketch on a face of the body facing out of it, or turn the plane over" if side > 0 else
             f"the body lies on the side it cut toward ({direction_name(_negated(frame.n))}) but out of reach")
    extra = f"Extrude(cut=True) runs {cut_direction(feature, frame.n, placement)}; {where}"
    err.message = f"{err.message}; {extra}"
    err.args = (err.message,)


def _sketch_face(feature: "Extrude | Revolve | Loft", frame: Frame, sketch=None):
    """The face of `feature`'s sketch (or of `sketch`, a loft section) in
    `frame`; a failure to build it is the feature's `KernelOpError`."""
    sketch = feature.sketch if sketch is None else sketch
    return _sketch_face_of(sketch.kind, sketch.dims, frame, feature)


def _sketch_face_of(kind: str, dims: dict, frame: Frame, feature):
    """`sketch_face(kind, dims, frame)` for `feature`: a failure to build it is the feature's `KernelOpError`."""
    try:
        return sketch_face(kind, dims, frame, owner=str(feature))
    except AicadError as err:
        raise KernelOpError(feature, err.message, code=err.code) from err


def _placed_frames(
    new: TaggedShape, feature: Feature, frame: Frame, height: float, start: str, end: str, index: int | None = None,
    turn: float = 0.0,
) -> TaggedShape:
    """`new` with the nominal frames of its placed ends taken from the
    placement `frame` (M2 decision, 2026-09-28; spec §5.2): `end` is the
    frame moved `height` along n, `start` the frame `flipped()` (n and u
    reversed, v kept), as a cut's floor and ceiling are. So a turned
    feature's end faces turn with it, and an offset on them runs along the
    feature, not the world. With no turn this is the face-frame rule's
    frame, as before. Sides keep the face-frame rule. Only a frame the op
    made is replaced: a face the op gave no frame gets none here either.
    `index` is the pattern instance the faces belong to (None: none).
    `end`'s frame is also turned `turn` degrees about n: a twisted
    extrude's end, G2a."""
    frames = dict(new.frames)
    ends = ((Tag(feature, end, index=index), frame.moved_along(height).turned(turn)),
            (Tag(feature, start, index=index), frame.flipped()))
    for tag, placed in ends:
        if tag in frames:
            frames[tag] = placed
    return TaggedShape(new.shape, new.table, frames)


def _end_turn(feature: Extrude) -> float:
    """How far an extrude's `end` is turned from its sketch (degrees): its twist; 0 for a herringbone, whose
    second half turns the section back."""
    return 0.0 if feature.herringbone else feature.twist


# Whether a pattern's instances are joined to the body in one boolean
# (`_apply_extrude`); False applies them one at a time, the reference the
# batching tests compare against. Both routes place every instance on the
# frames `_instance_frame` reads before the feature.
BATCH_PATTERNS = True


def _note_fallback(feature: Feature, fell: tuple | None, count: int, notes: list | None) -> None:
    """The `batch-fallback` info note (LEGO findings 4): a pattern whose one
    boolean failed (`fell`: the error, the batch's time, when the fallback
    began), so its `count` instances were joined one at a time, a cost that
    grows with their square. The fallback's result is the reference's, so
    the note only says what it cost and why the batch failed."""
    if fell is None:
        return
    err, batch_s, began = fell
    alone_s = time.perf_counter() - began
    if notes is not None:
        why = err.code or type(err).__name__
        notes.append((feature, "batch-fallback",
                      f"its {count} instances' one boolean failed ({why}: {_first_line(err)}), so they were "
                      f"joined one at a time: the batch took {batch_s:.2f}s and the fallback {alone_s:.2f}s, a "
                      f"cost that grows with the square of the count"))


def _first_line(err: Exception) -> str:
    text = str(getattr(err, "message", None) or err).strip()
    return text.splitlines()[0][:160] if text else "no message"


def _instance_frame(before: TaggedShape | None, datums: dict, placement: Placement | None, feature: Feature,
                    roles: dict) -> Frame:
    """The frame a pattern instance is placed in, read on `before`, the
    body as it was before the feature, whatever its earlier instances did
    to it (M6c spec §7). A nominal frame, a datum or an origin never moves,
    but a derived face (no nominal frame) anchors at its current centroid,
    which an earlier instance that cuts or joins that face would move (or
    split the face so it has none): read once, every instance lands where
    the pattern says, and the whole pattern can be one boolean. A
    feature's placement never names a face of the feature itself, so no
    instance's frame can depend on an earlier one's."""
    return placement_frame(before, datums, placement, feature, roles)


def _apply_extrude(feature: Extrude, body: TaggedShape | None, datums: dict, roles: dict,
                   notes: list | None = None) -> TaggedShape:
    """An `Extrude` (a `Box`, a `Cylinder`), each pattern instance its own
    application in index order, its faces tagged with its `index` (spec
    §3.5, §5.2), every instance's frame read on the body before the
    feature (`_instance_frame`). The instances are built one by one and
    joined to the body in one boolean: the same result as one fuse or cut
    per instance, in linear rather than quadratic time. A batch that fails
    in any way is applied again one instance at a time, so its diagnostic
    is the one-at-a-time route's (an instance with no effect is not hidden
    by another's apart solid, or by a later instance's tool that fails to
    build). A batch that failed where the one-at-a-time route succeeds adds a
    `batch-fallback` note to `notes`, with both routes' times
    (`_note_fallback`)."""
    placed = instances(feature.placement)
    before = body
    if feature.sketch.kind == "text":
        return _apply_text(feature, body, datums, roles, placed)
    if feature.until is not None:
        return _apply_until(feature, body, datums, roles, placed)
    fell = None
    if len(placed) > 1 and BATCH_PATTERNS:
        started = time.perf_counter()
        try:
            with trial_tools():
                return _apply_batch(feature, body, datums, roles, placed, notes)
        except AicadError as err:
            fell = (err, time.perf_counter() - started, time.perf_counter())
            # The batch meets every instance's faults at once: several solids, or a later
            # instance's tool failing to build, can hide an instance that alone has no effect,
            # and so can a later instance's frame failing to resolve (reference-cardinality,
            # not-planar: the batch reads every frame first; M6c Task 7 review). Applied one at
            # a time, the first fault in index order is reported, as the reference reports it
            # (only on this failing route; M2b Task 2, fix round 1).
            pass
    said: list = []  # a cut's notes, one per code (`extrude_cut`)
    for index, placement in placed:
        frame = _instance_frame(before, datums, placement, feature, roles)
        sf = _sketch_face(feature, frame)
        try:
            if feature.cut:
                body = extrude_cut(body, sf, feature.depth, feature, index=index, taper=feature.taper,
                                   twist=feature.twist, through=feature.through, notes=said)
                continue
            new = _placed_frames(extrude(feature, sf, feature.depth, index=index, taper=feature.taper,
                                         twist=feature.twist, herringbone=feature.herringbone), feature, frame,
                                 feature.depth, "start", "end", index, turn=_end_turn(feature))
            _note_tool(feature, index, new.shape)
            record_roles(roles, new, feature)
            body = new if body is None else fuse(body, new, feature)
        except KernelOpError as err:
            if err.code == "no-effect" and index is not None:
                err.path = f"{feature}[{index}]"  # the instance that changed nothing, as the batched route names it
            if err.code == "no-effect" and feature.cut:
                _cut_missed(err, feature, frame, body, placement)
            raise
    if notes is not None:
        # one per code, the first instance's; a note that flags its instance (`cut-second-wall`) one per instance
        first: dict = {}
        for note in said:
            first.setdefault((note[1], note[3:]), note)
        notes.extend(first.values())
    _note_fallback(feature, fell, len(placed), notes)
    return body


def _until_faces(feature: Extrude, body: TaggedShape, roles: dict) -> list:
    """The faces an `Extrude(until=...)` runs to: each ref's, in order, once each."""
    refs = feature.until if isinstance(feature.until, tuple) else (feature.until,)
    out: dict = {}
    for ref in refs:
        for key in _nonempty(_face(body, ref, feature, roles)):
            out.setdefault(key, key.face)
    return list(out.values())


def _until_label(feature: Extrude) -> str:
    if feature.until == "next":
        return "the faces it meets first" + (f" moved {feature.offset:g}mm" if feature.offset else "")
    refs = feature.until if isinstance(feature.until, tuple) else (feature.until,)
    return " and ".join(map(str, refs)) + (f" moved {feature.offset:g}mm" if feature.offset else "")


def _apply_until(feature: Extrude, body: TaggedShape | None, datums: dict, roles: dict, placed: list) -> TaggedShape:
    """An `Extrude(..., until=faces, offset=...)`: each instance swept from its sketch to the faces as the body is
    before the feature (`aicad.kernel.until`), then fused to the body, or cut from it."""
    from aicad.kernel import until as upto

    label = _until_label(feature)
    what = "extrude cut" if feature.cut else "extrude"
    head = f"{what} until {label} failed"
    following = feature.until == "next"  # an add's: the faces each instance's section meets first (`walls`)
    if not following:
        targets = _until_faces(feature, body, roles)
        with _kernel_errors(feature, head):
            moved = upto.offset_faces(targets, feature.offset, feature, head)
    before = body
    for index, placement in placed:
        frame = _instance_frame(before, datums, placement, feature, roles)
        sf = _sketch_face(feature, frame)
        direction = -1 if feature.cut else 1
        if following:
            from aicad.kernel.walls import next_faces

            with _instance_named(feature, index), _kernel_errors(feature, head):
                targets = next_faces(before.shape, sf, direction)
                if not targets:
                    raise KernelOpError(feature, head).explained(
                        head, "its section meets no face of the body in front of the sketch: give a depth, or "
                              "until= the face")
                moved = upto.offset_faces(targets, feature.offset, feature, head)
        length = upto.needed_length(sf, moved, direction, feature, label, head)
        if feature.cut:
            prism = _cut_tool(sf, length, length, feature.taper, feature, index, head)
        else:
            prism = extrude(feature, sf, length, index=index, taper=feature.taper)
        with _instance_named(feature, index), _kernel_errors(feature, head):
            tool = upto.until_tool(feature, prism, sf, moved, feature.offset, direction, length, index, label, head)
        _note_tool(feature, index, tool.shape)
        if feature.cut:
            body = cut_body(body, tool, feature)
            body = _ceiling(body, Tag(feature, "start", index=index), frame)
            continue
        start = Tag(feature, "start", index=index)
        tool = TaggedShape(tool.shape, tool.table, {start: frame.flipped()})
        record_roles(roles, tool, feature)
        body = upto.joined(body, tool, feature)
    return body


def _apply_text(feature: Extrude, body: TaggedShape | None, datums: dict, roles: dict, placed: list) -> TaggedShape:
    """An `Extrude` of a `Sketch.text` (lettering, `aicad.kernel.lettering`): each instance's glyphs swept `depth`
    (or until the `until` faces, `aicad.kernel.until`), all joined to the body, or cut from it, in one boolean."""
    from types import SimpleNamespace

    from aicad.kernel import lettering, until as upto

    if feature.twist or feature.herringbone:
        raise ModelError("lettering cannot be twisted", path=feature.path, code="bad-feature-args",
                         source=feature._source)
    if feature.cut and feature.depth is None and feature.until is None:
        raise ModelError("a lettering cut needs a depth or until= (it is not cut through)", path=feature.path,
                         code="bad-feature-args", source=feature._source)
    if feature.until == "next":
        raise ModelError('lettering until="next" is not supported: name the face it rises to (until=body.side)',
                         path=feature.path, code="bad-feature-args", source=feature._source)
    dims = feature.sketch.dims
    what = "lettering cut" if feature.cut else "lettering"
    label = None if feature.until is None else _until_label(feature)
    head = f"{what} {dims['text']!r} failed" if label is None else f"{what} {dims['text']!r} until {label} failed"
    direction = -1 if feature.cut else 1
    moved = None
    if feature.until is not None:
        targets = _until_faces(feature, body, roles)
        with _kernel_errors(feature, head):
            moved = upto.offset_faces(targets, feature.offset, feature, head)
    tools = []
    before = body
    for index, placement in placed:
        frame = _instance_frame(before, datums, placement, feature, roles)
        with _kernel_errors(feature, head):
            glyphs = lettering.glyph_faces(dims["text"], dims["size"], dims["font"], frame)
        here = SimpleNamespace(frame=frame)
        length = feature.depth if moved is None else upto.needed_length(here, moved, direction, feature, label, head)
        mine = len(tools)
        for glyph in glyphs:
            with _kernel_errors(feature, head):
                prism = lettering.glyph_prism(feature, glyph, frame, length, feature.taper, direction, index, head)
                tool = prism if moved is None else upto.until_tool(feature, prism, here, moved, feature.offset,
                                                                   direction, length, index, label, head)
            tools.append(tool)
        _note_tool(feature, index, compound(tools[mine:]).shape)
        if not feature.cut:
            start = Tag(feature, "start", index=index)
            for t in tools[mine:]:
                record_roles(roles, TaggedShape(t.shape, t.table, {start: frame.flipped()}), feature)
    if feature.cut:
        joined = tools[0] if len(tools) == 1 else compound(tools)
        return cut_body(body, joined, feature)
    first, rest = (tools[0], tools[1:]) if body is None else (body, tools)
    return first if not rest else fuse(first, rest, feature)


def _apply_batch(feature: Extrude, body: TaggedShape | None, datums: dict, roles: dict, placed: list,
                 notes: list | None = None) -> TaggedShape:
    """The instances `placed` of a pattern joined to `body` in one boolean
    (`_apply_extrude`)."""
    frames = [(index, _instance_frame(body, datums, p, feature, roles)) for index, p in placed]
    if feature.cut:
        return extrude_cut(body, [(_sketch_face(feature, f), i) for i, f in frames], feature.depth, feature,
                           taper=feature.taper, twist=feature.twist, through=feature.through, notes=notes)
    tools = [_placed_frames(extrude(feature, _sketch_face(feature, f), feature.depth, index=i, taper=feature.taper,
                                    twist=feature.twist, herringbone=feature.herringbone), feature, f, feature.depth,
                            "start", "end", i, turn=_end_turn(feature)) for i, f in frames]
    return _fuse_batch(feature, body, tools, roles)


def _fuse_batch(feature: Feature, body: TaggedShape | None, tools: list[TaggedShape], roles: dict) -> TaggedShape:
    """An add pattern's instance `tools` (each tagged with its index)
    joined to `body` as one at a time joins them (`_apply_batch`)."""
    for tool in tools:  # each instance's own roles, before a fuse merges its start away
        record_roles(roles, tool, feature)
        _note_tool(feature, next(iter(tool.table.all_tags())).index, tool.shape)
    # Instances that touch or overlap each other are fused one at a time, in index order, as
    # the reference does: where their faces meet, the order decides which faces a coplanar
    # merge joins (and so which tags a piece carries). Every other instance touches only the
    # body, and joins it in one boolean.
    groups = _overlapping_groups(tools)
    alone = [g[0] for g in groups if len(g) == 1]
    if alone:
        body = alone[0] if body is None and len(alone) == 1 else (
            fuse(alone[0], alone[1:], feature) if body is None else fuse(body, alone, feature))
    for tool in (t for t in tools if not any(t is g[0] for g in groups if len(g) == 1)):
        try:
            body = tool if body is None else fuse(body, tool, feature)
        except KernelOpError as err:
            if err.code == "no-effect":
                err.path = f"{feature}[{next(iter(tool.table.all_tags())).index}]"
            raise
    return body


def _revolved(feature: Revolve, sf, index: int | None) -> TaggedShape:
    """One instance of an add `Revolve`: its sketch turned about its own
    frame's axis line (`sweeps.revolve`), a failure naming the instance."""
    with _instance_named(feature, index):
        return sweeps.revolve(feature, sf, feature.axis, feature.angle, offset=feature.offset, index=index)


def _apply_revolve(feature: Revolve, body: TaggedShape | None, datums: dict, roles: dict,
                   notes: list | None = None) -> TaggedShape:
    """A `Revolve` (spec §3.4), each pattern instance its own application
    in index order, turned about its own placement frame's axis line and
    tagged with its `index`; batched as `_apply_extrude` batches (every
    instance's frame read on the body before the feature,
    `_instance_frame`, and one boolean; any batched failure applied again
    one at a time, so its diagnostic is that route's)."""
    placed = instances(feature.placement)
    before = body
    fell = None
    if len(placed) > 1 and BATCH_PATTERNS:
        started = time.perf_counter()
        try:
            frames = [(index, _instance_frame(body, datums, p, feature, roles)) for index, p in placed]
            sections = [(_sketch_face(feature, f), i) for i, f in frames]
            with trial_tools():
                if feature.cut:
                    return revolve_cut(body, sections, feature.axis, feature.angle, feature, offset=feature.offset)
                return _fuse_batch(feature, body, [_revolved(feature, sf, i) for sf, i in sections], roles)
        except AicadError as err:  # a boolean's fault or a frame's (`_apply_extrude`)
            # applied one at a time below, which reports the first fault in index order
            fell = (err, time.perf_counter() - started, time.perf_counter())
    for index, placement in placed:
        frame = _instance_frame(before, datums, placement, feature, roles)
        sf = _sketch_face(feature, frame)
        try:
            if feature.cut:
                body = revolve_cut(body, sf, feature.axis, feature.angle, feature, offset=feature.offset, index=index)
                continue
            new = _revolved(feature, sf, index)
            _note_tool(feature, index, new.shape)
            record_roles(roles, new, feature)
            body = new if body is None else fuse(body, new, feature)
        except KernelOpError as err:
            if err.code == "no-effect" and index is not None:
                err.path = f"{feature}[{index}]"  # the instance that changed nothing, as the batched route names it
            raise
    _note_fallback(feature, fell, len(placed), notes)
    return body


def _apply_loft(feature: Loft, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """A `Loft` (spec §3.4): each section's face built in its own placement
    frame (turn included), on the body as it is before the loft; an add
    fused to the body, a cut cut from it (`ops.loft_cut`). A loft is never
    a feature pattern (its repetition is a part pattern)."""
    shared = _shared_params([s.kind for s in feature.sections], [s.dims for s in feature.sections])
    sections = [_sketch_face_of(s.kind, dims, placement_frame(body, datums, s.placement, feature, roles), feature)
                for s, dims in zip(feature.sections, shared)]
    if feature.cut:
        return loft_cut(body, sections, feature.ruled, feature, keyed=feature.keyed)
    new = sweeps.loft(feature, sections, feature.ruled, keyed=feature.keyed)
    _note_tool(feature, None, new.shape)
    record_roles(roles, new, feature)
    return new if body is None else fuse(body, new, feature)


def _shared_params(kinds: list, dims: list) -> list:
    """Each loft section's dims, its splines given parameters every section shares (OCCT-350, as `skins.params`):
    a closed `spline` section's, when every section is one with as many points, the chord-length fractions averaged
    over them (`dims["params"]`); a `path`'s spline segment's, where every section is a path whose segment there is
    a spline of as many points, the same, each scaled to the segment's own chord length (its end tangents are unit
    in chord-length parameters: `kernel.sketch._spline_edge`), as the segment's sixth item. ThruSections makes its
    sections compatible by taking all their knots: through splines of their own chord lengths a loft's surface had
    every section's knots, and booleans on it ran 10 to 100 times longer."""
    from aicad.kernel.skins import params  # noqa: PLC0415

    out = [dict(d) for d in dims]
    if all(k == "spline" for k in kinds) and len({len(d["points"]) for d in dims}) == 1:
        shared = params(tuple(tuple(d["points"]) for d in dims))
        for d in out:
            d["params"] = shared
        return out
    if not all(k == "path" for k in kinds) or len({len(d["segments"]) for d in dims}) != 1:
        return out
    segments = [list(d["segments"]) for d in dims]
    for i in range(len(segments[0])):
        entries = [seg[i] for seg in segments]
        if not all(e[1] == "spline" for e in entries) or len({len(e[2]) for e in entries}) != 1:
            continue
        lengths, fractions = [], []
        for e in entries:
            steps = [math.dist(a, b) for a, b in zip(e[2], e[2][1:])]
            total = sum(steps) or 1.0
            lengths.append(total)
            fractions.append([sum(steps[:k]) / total for k in range(len(e[2]))])
        mean = [sum(f[k] for f in fractions) / len(fractions) for k in range(len(fractions[0]))]
        for seg, e, total in zip(segments, entries, lengths):
            seg[i] = (*e[:5], [m * total for m in mean])
    for d, seg in zip(out, segments):
        d["segments"] = seg
    return out


GUIDE_STATIONS = 24  # sections a guided sweep places along its spine, evenly by length, ends included


def _apply_sweep(feature: Sweep, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """A `Sweep`: its spine's wire (`spines.wire`), each section's face in the profile's frame where it lies along
    the spine (its origin there, n the tangent, u carried from the start by the least rotation; `.at(u, v, turn=)`
    within it), swept (`sweeps.sweep`); with a guide, `GUIDE_STATIONS` sections of the profile, each scaled about
    the spine to reach the rail. An add is fused to the body, a cut cut from it (`ops.sweep_cut`)."""
    from aicad.core.spine import cross, norm
    from aicad.kernel import spines
    owner = str(feature)
    try:
        track = spines.Track(feature.along, spines.wire(feature.along, owner))
        _, n0 = track.at(0.0)
        u0 = spines.start_u(n0, feature.up)
        rail = None if feature.guide is None else spines.Track(feature.guide, spines.wire(feature.guide, owner))
    except AicadError as err:
        raise KernelOpError(feature, err.message, code=err.code) from err
    head = "sweep failed"
    last = feature.sections[-1][0]
    if last > track.length + 1e-6:
        raise KernelOpError(feature, f"{head}: its section {len(feature.sections) - 1} is at {last:g}mm, past the "
                                     f"spine's end ({track.length:.4g}mm along it)")
    if feature.along.kind == "spline":
        reach = max(sk.reach() for _, sk in feature.sections)
        tight = spines.turning_radius(track)
        if reach >= tight:
            raise KernelOpError(feature, f"{head}: its profile reaches {reach:.4g}mm from the spine, past the spine's "
                                         f"tightest radius of curvature ({tight:.4g}mm): the inside of that turn "
                                         f"would fold over itself; smooth the spine or shrink the profile")
    if rail is None:
        places = [(at, sk, 1.0, 1.0) for at, sk in feature.sections]
    else:
        sk = feature.profile
        ss = [track.length * k / (GUIDE_STATIONS - 1) for k in range(GUIDE_STATIONS)]
        reads, after = [], rail.t0
        for p, u, n in spines.frames_at(track, ss, u0):
            try:
                after = spines.crossing(rail, p, n, after, owner)
            except AicadError as err:
                raise KernelOpError(feature, err.message, code=err.code) from err
            g, _ = rail.at_param(after)
            d = tuple(a - b for a, b in zip(g, p))
            v = cross(n, u)
            reads.append((norm(d), sum(a * b for a, b in zip(d, u)), sum(a * b for a, b in zip(d, v))))
        r0, du0, dv0 = reads[0]
        base = {"uniform": r0, "u": du0, "v": dv0}[feature.scale]
        if abs(base) < 1e-6:
            raise KernelOpError(feature, f"{head}: its guide starts on the spine"
                                + ("" if feature.scale == "uniform" else f" along {feature.scale}")
                                + ": the guide sets the profile's size by its reach from the spine, so it starts off "
                                  "it, where the profile's edge is")
        places = []
        for s, (r, du, dv) in zip(ss, reads):
            k = {"uniform": r, "u": du, "v": dv}[feature.scale] / base
            if not k > 1e-6:
                raise KernelOpError(feature, f"{head}: at {s:.4g}mm along the spine its guide crosses to the other "
                                             f"side of the spine (or onto it): the profile would shrink to nothing")
            places.append((s, sk, k if feature.scale != "v" else 1.0, k if feature.scale != "u" else 1.0))
    *frames, last = [Frame(p, u, cross(n, u), n)
                     for p, u, n in spines.frames_at(track, [*(at for at, *_ in places), track.length], u0)]

    def drawn(sk, frame: Frame) -> Frame:
        return frame if sk.placement is None else frame.placed(sk.placement.offset, 0.0, sk.placement.turn)

    sections = [(at, sweeps.scaled_section(_sketch_face_of(sk.kind, sk.dims, drawn(sk, frame), feature), frame, ku, kv))
                for (at, sk, ku, kv), frame in zip(places, frames)]
    met = spines.meets_itself(track, u0, [(at, sweeps.outline(sf, frame))
                                          for (at, sf), frame in zip(sections, frames)])
    if met is not None:
        places = " and ".join(f"{s:.4g}mm (at {', '.join(f'{c:.4g}' for c in track.at(s)[0])})" for s in met)
        raise KernelOpError(feature, f"{head}: it runs into itself: the spine passes {places} along it closer than the "
                                     f"profile is wide; move the two stretches apart")
    new = sweeps.sweep(feature, track.wire, sections, closed=feature.along.closed, keyed=feature.keyed, track=track,
                       smooth=rail is not None, end=drawn(places[-1][1], last))
    require_apart(new.shape, feature, head)
    if feature.cut:
        return sweep_cut(body, new, feature)
    _note_tool(feature, None, new.shape)
    record_roles(roles, new, feature)
    return new if body is None else fuse(body, new, feature)


def _apply_skin(feature: Skin, body: TaggedShape | None) -> TaggedShape:
    """A `Skin` (`aicad.core.freeform`): its rings skinned (`skins.skin`), in the owner's axes; an add fused to the
    body, a cut cut from it (as a cut Sweep is, `ops.sweep_cut`)."""
    from aicad.kernel import skins
    new = skins.skin(feature, feature.rings, feature.inset_rings, feature.open, feature.run)
    if feature.cut:
        return sweep_cut(body, new, feature)
    _note_tool(feature, None, new.shape, curved=True)
    return new if body is None else fuse(body, new, feature)


def _apply_step_file(feature: StepFile, body: TaggedShape | None, datums: dict, roles: dict,
                     notes: list | None) -> TaggedShape:
    """A `StepFile` (`aicad.step_file`): its solid read, placed (`step_import.step_solid`) and fused to the body."""
    new = step_solid(feature, placement_frame(body, datums, feature.placement, feature, roles), notes)
    _note_tool(feature, None, new.shape, curved=True)
    record_roles(roles, new, feature)
    return new if body is None else fuse(body, new, feature)


def _apply_grow(feature: Grow, body: TaggedShape | None, datums: dict, roles: dict,
                drilled: dict | None) -> TaggedShape:
    """A `Grow` (`aicad.core.grow`): its brief laid out and drawn in its plane, swept into a solid
    (`kernel.grow.apply.grown_solid`), fused to the body. The plane's frame and its ports' as it read them go in
    `drilled` (`grow.apply.recording`), where `grown_ok` reads them back, never off the finished body."""
    frame_of = lambda ref: _local_frame(body, datums, ref, feature, roles)  # noqa: E731
    if drilled is not None:
        frame_of = recording(feature, frame_of, drilled)
    new = grown_solid(feature, frame_of, active_profile(),
                      lambda solid, plane: _placed_frames(solid, feature, plane, feature.thickness, "start", "end"))
    _note_tool(feature, None, new.shape, curved=True)
    record_roles(roles, new, feature)
    return new if body is None else fuse(body, new, feature)


def _apply_helical(feature: HelicalSweep, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """A `HelicalSweep` (G2a spec §1.2): the profile in its frame's axial half-plane, the run [0, length] along +n
    (a cut's [-length, 0]) kept 0.01mm inside the body's material along the axis in the annulus the profile
    sweeps (OCCT-043: an end the material bounds moves in by `helix.MARGIN`; a first feature's run is its
    length), swept and joined under the volume guard (`helix.join`)."""
    if body is None and feature.starts > 1:
        raise ModelError(f"a HelicalSweep with {feature.starts} starts needs a body to join: alone its starts are "
                         f"{feature.starts} separate solids; sweep it onto a core (a Cylinder first, as a thread)",
                         path=feature.path, code="needs-body", source=feature._source)
    frame = placement_frame(body, datums, feature.placement, feature, roles)
    profile = feature.profile
    placed = profile.placement
    plane = helix.meridian(frame).placed(placed.offset if placed is not None else (0.0, 0.0))
    try:
        sf = sketch_face(profile.kind, profile.dims, plane, owner=str(feature))
    except AicadError as err:
        raise KernelOpError(feature, err.message, code=err.code) from err
    area, r_c = helix.profile_area(sf, frame)
    (r0, r1), (v0, v1) = feature.span_u, feature.span_v
    lo, hi = (-feature.length, 0.0) if feature.cut else (0.0, feature.length)
    found = None if body is None else helix.axial_range(body, frame, r0, r1)
    if found is not None:
        lo, hi = max(lo, found[0] + helix.MARGIN), min(hi, found[1] - helix.MARGIN)
    s0, s1 = lo - v0, hi - v1
    if s1 <= s0:
        raise KernelOpError(feature, f"helical sweep failed: its run along the axis, {lo:.3g} to {hi:.3g}mm (its "
                                     f"length, within the body's material less 0.01mm at each end), is shorter "
                                     f"than its profile ({v1 - v0:.3g}mm along the axis)")
    right = feature.hand == "right"
    vt = helix.pappus(area, r_c, feature.pitch, s0, s1, feature.starts)

    def build(per_turn: bool) -> TaggedShape:
        tool = helix.swept_tool(feature, sf, frame, feature.pitch, right, s0, s1, starts=feature.starts,
                                per_turn=per_turn)
        record_roles(roles, tool, feature)
        return tool

    return helix.join(body, feature, build, cut=feature.cut, vt=vt)


def _apply_thread(feature: Thread, body: TaggedShape | None, datums: dict, roles: dict, notes: list | None,
                  drilled: dict | None) -> TaggedShape:
    """A `Thread` (G2a spec §2.2): its core (an extrude of a circle at the form's root radius, `length` along
    the frame's n: start, end, side), fused to the body; the tooth swept 0.01mm inside the core under the
    analytic guard (`threads.add_tooth`); the bevels. Its frame goes in `drilled`, where `threads_mate` reads its
    axis."""
    from aicad.thread.kernel import threads

    frame = placement_frame(body, datums, feature.placement, feature, roles)
    if drilled is not None:
        drilled[(feature, None)] = frame
    form = threads.form_for(feature, external=True, notes=notes)
    if feature.spec.tapered:  # R or NPT: its cone, cosmetic (no tooth), under its own analytic guard
        r_start, r_end = threads.cone_radii(feature)
        clear = body is None or helix.axial_range(body, frame, r_end, r_start,
                                                  span=(0.0, feature.length)) is None
        cone_sf = _sketch_face_of("circle", {"r": r_start}, frame, feature)
        cone = _placed_frames(extrude(feature, cone_sf, feature.length, taper=threads.cone_angle(feature.spec)),
                              feature, frame, feature.length, "start", "end")
        record_roles(roles, cone, feature)
        _note_tool(feature, None, cone.shape)
        return threads.join_cone(body, cone, feature, analytic=clear)
    core_sf = _sketch_face_of("circle", {"r": form.root_r}, frame, feature)
    core = _placed_frames(extrude(feature, core_sf, feature.length), feature, frame, feature.length, "start", "end")
    record_roles(roles, core, feature)
    _note_tool(feature, None, core.shape)
    # the start cutter stands proud of a free start, flush where material lies under it (a head): a boolean of a
    # cylinder, so a thread .at() a head is right too, and one passing through a plate stands proud (Fix round 1)
    on_body = feature.beveled and body is not None and helix.axial_range(
        body, frame, 0.0, form.crest_r + 0.5, span=(-0.5, 0.0)) is not None
    # the analytic guard holds while the core is the tooth's only stock: no other material in its annulus
    clear = body is None or helix.axial_range(body, frame, form.root_r, form.crest_r,
                                              span=(0.0, feature.length)) is None
    body = core if body is None else fuse(body, core, feature)
    body = threads.add_tooth(body, feature, frame, form, lambda tool: record_roles(roles, tool, feature),
                             analytic=clear)
    if feature.beveled:
        body = threads.bevel(body, feature, frame, form, on_body=on_body)
    return body


def _label_order(tag: Tag) -> tuple:
    """How a split lists the faces one ref names: by instance, then by path."""
    return (-1 if tag.index is None else tag.index, str(tag))


def _apply_split(feature: Split, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """A `Split` (spec §3.4): every face its refs name (selectors resolved,
    each ref at least one face) split along the plane of `at`, as the part
    is now (a datum's frozen frame, an origin, or a planar face's flat
    frame: nominal, else centroid; curved `not-planar`), in the part's own
    coordinates. Each face is labelled for a `no-effect` by the tag it
    carries that its ref names (`standoffs[2].side` for the pattern set
    role `standoffs.side`, `body.side[+u]` for `body.side`)."""
    plane = _local_frame(body, datums, feature.at, feature, roles)
    faces: list[tuple[str, FaceSet]] = []
    for ref in feature.faces:
        concrete = _concrete(body, ref, feature, roles)
        found = _nonempty(resolve(body.table, concrete.tag))
        tag = concrete.tag
        labelled = []
        for key in found:
            named = sorted((t for t in body.table.faces[key] if t == tag or tag.matches(t)), key=_label_order)
            labelled.append((named[0] if named else concrete.tag, key))
        for named, key in sorted(labelled, key=lambda item: _label_order(item[0])):  # never the table's order
            faces.append((str(named), FaceSet(found.ref, (key,), found.cause, found.history)))
    return faceops.split_faces(body, faces, plane, feature, at_label=str(feature.at))


def _labelled_faces(feature: Feature, body: TaggedShape, refs, roles: dict) -> list[tuple[str, FaceSet]]:
    """Every face `refs` name (selectors resolved, each ref at least one
    face), one per entry, labelled by the most specific tag it carries of
    its ref's feature and role that the ref names (`standoffs[2].side` for
    the pattern set role `standoffs.side`, `body.side[+u]` for `body.side`,
    `split.below[post.stock.side[+u]]` for `split.below`): in instance,
    then path order, never the table's."""
    faces: list[tuple[str, FaceSet]] = []
    for ref in refs:
        concrete = _concrete(body, ref, feature, roles)
        found = _nonempty(resolve(body.table, concrete.tag))
        tag = concrete.tag
        labelled = []
        for key in found:
            named = [t for t in body.table.faces[key] if t == tag or tag.matches(t)
                     or (tag.source is None and t.feature is tag.feature and t.role == tag.role
                         and t.key == tag.key and t.index == tag.index and t.source is not None)]
            best = min(named, key=lambda t: (t.source is None, _label_order(t))) if named else tag
            labelled.append((best, key))
        for named, key in sorted(labelled, key=lambda item: _label_order(item[0])):
            faces.append((str(named), FaceSet(found.ref, (key,), found.cause, found.history)))
    return faces


def _apply_draft(feature: Draft, body: TaggedShape | None, datums: dict, roles: dict,
                 notes: list | None = None) -> TaggedShape:
    """A `Draft` (spec §3.4): every face its refs name tilted about the
    plane of `neutral`, as the part is now (a datum's frozen frame, an
    origin, or a planar face's flat frame), in the part's own coordinates
    (`faceops.draft`). Each face is labelled for its errors by the tag of
    its ref it carries (`_labelled_faces`), and so named when it is the
    face at fault. A face a positive draft moves outward (it already
    leaned further) adds a `draft-reduces` note `(feature, code, message)`
    to `notes`: the warning the build reports (M2b Task 6, fix round 1)."""
    try:
        plane = _local_frame(body, datums, feature.neutral, feature, roles)
    except AicadError as err:  # a face consumed since: its plane as its feature made it (W4, #60.2)
        plane = _made_plane(body, feature.neutral, feature, roles) if err.code == "reference-cardinality" else None
        if plane is None:
            raise
    faces = _labelled_faces(feature, body, feature.face_refs, roles)
    body, faces = _split_merged(body, faces, plane, feature, roles)
    reduced: list = []
    out = faceops.draft(body, faces, feature.angle, plane, feature, neutral_label=str(feature.neutral),
                        drafted_before=_is_draft_tag, notes=reduced)
    if notes is not None:
        notes.extend((feature, "draft-reduces", message) for _, message in reduced)
    return out


def _made_plane(body: TaggedShape, ref, feature: Draft, roles: dict) -> Frame | None:
    """The plane of a Draft's `neutral` face ref no face carries now (a feature's end lying in another's face,
    merged into it, then consumed): the nominal frame its feature gave it, which is a plane whatever became of the
    face; None for a ref with none (a curved face's, a selector's)."""
    if not isinstance(ref, Ref):
        return None
    try:
        tag = _concrete(body, ref, feature, roles).tag
    except AicadError:
        return None
    return body.frames.get(tag)


def _split_merged(body: TaggedShape, faces: list[tuple[str, FaceSet]], plane: Frame, feature: Draft,
                  roles: dict) -> tuple[TaggedShape, list[tuple[str, FaceSet]]]:
    """`faces` (a Draft's), with each planar face the neutral `plane` crosses that has merged with another
    feature's face in its plane (a boss's side flush with its base's) split along the plane and only the piece on
    its own feature's side kept: the side its ref's nominal frame lies on (W4, #60.2). A face of one feature's that
    the plane crosses stays as it is, for `faceops.draft` to refuse as before (the author splits it)."""
    other: dict = {}  # each split face's ref -> its piece's tag on the side not its own
    for _, found in faces:
        key = found.keys[0] if len(found.keys) == 1 else None
        frame = body.frames.get(found.ref) if key is not None else None
        if key is None or frame is None or not is_planar(key.face):
            continue
        tags = body.table.faces.get(key, frozenset())
        merged = any(t.source is None and t.feature is not found.ref.feature for t in tags)
        lo, hi = extent_along(key.face, plane.origin, plane.n)
        side = sum((a - b) * n for a, b, n in zip(frame.origin, plane.origin, plane.n))
        if merged and lo < -faceops.DRAFT_TOL and hi > faceops.DRAFT_TOL and abs(side) > faceops.DRAFT_TOL:
            other[found.ref] = Tag(feature, "below" if side > 0 else "above")
    if not other:
        return body, faces
    body = faceops.split_faces(body, [f for f in faces if f[1].ref in other], plane, feature,
                               at_label=str(feature.neutral))
    return body, [(label, found) for label, found in _labelled_faces(feature, body, feature.face_refs, roles)
                  if other.get(found.ref) not in body.table.faces[found.keys[0]]]


def _apply_wrap(feature: Wrap, body: TaggedShape | None, roles: dict, notes: list | None = None) -> TaggedShape:
    """A `Wrap` (`aicad.kernel.wrap`): its sketch, drawn on the owner's XY, laid by lengths along the one face
    `onto` names and raised off it (fused) or sunk into it (cut). A wrap that stretches lengths by more than
    `WRAP_STRETCH` adds a `wrap-stretch` note saying by how much."""
    from aicad.kernel import lettering, wrap

    key = _nonempty(_face(body, feature.onto, feature, roles)).one()
    face = next((f for f in faces_of(body.shape) if f.IsSame(key.face)), key.face)  # its orientation in the solid
    sketch = feature.sketch
    what = "wrap cut" if feature.cut else "wrap"
    head = f"{what} onto {feature.onto} failed"
    with _kernel_errors(feature, head):
        if sketch.kind == "text":
            dims = sketch.dims
            flats = lettering.glyph_faces(dims["text"], dims["size"], dims["font"], WORLD)
        else:
            flats = [_sketch_face_of(sketch.kind, sketch.dims, WORLD, feature).face]
        if feature.turn:
            from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
            from OCP.gp import gp_Ax1, gp_Dir
            from OCP.TopoDS import TopoDS

            spin = gp_Trsf()
            spin.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(feature.turn))
            flats = [TopoDS.Face(BRepBuilderAPI_Transform(f, spin, True).Shape()) for f in flats]
        tool, stretch = wrap.wrap_tool(feature, face, flats, feature.depth, feature.cut, feature.at, head,
                                       lean=math.tan(math.radians(feature.taper)))
    if notes is not None and stretch > WRAP_STRETCH:
        notes.append((feature, "wrap-stretch", f"lengths along {feature.onto} stretch up to {100 * stretch:.1f}% "
                                               "away from the anchor (the face is not developable there)"))
    _note_tool(feature, None, tool.shape, curved=True)
    with _kernel_errors(feature, head):
        return wrap.joined(body, tool, feature.cut, feature, head)


WRAP_STRETCH = 0.005  # a wrap stretching lengths by more than this (0.5%) says so


# what each feature that works on a body does to it
_WORKS_ON = ((Holes, "drill"), (_EdgeFeature, "work the edges of"), (Shell, "hollow"), (Split, "split"),
             (Draft, "draft"), (Wrap, "wrap onto"), (WrenchFlats, "cut across"))
_ADD_OR_CUT = (Extrude, Revolve, Loft, Sweep, HelicalSweep, Skin)


def _require_body(feature: Feature) -> None:
    """Refuse `feature`, applied before its part has a body, when it works on one (`needs-body`): a feature of
    `_WORKS_ON`, a cut, or an extrude up to a face."""
    does = next((does for kind, does in _WORKS_ON if isinstance(feature, kind)), None)
    if isinstance(feature, _ADD_OR_CUT) and feature.cut:
        does = "cut into"
    elif isinstance(feature, Extrude) and feature.until is not None:
        does = "reach"
    if does is not None:
        raise ModelError(f"{type(feature).__name__} needs an existing body to {does}: make the solid before it",
                         path=feature.path, code="needs-body", source=feature._source)


def _apply(feature: Feature, body: TaggedShape | None, datums: dict | None = None,
           roles: dict | None = None, notes: list | None = None, drilled: dict | None = None,
           others: dict | None = None) -> TaggedShape:
    """`body` after `feature`, `others` the part's other bodies by the feature that made each (`aicad.core.multibody`). A pattern (spec §3.5, §5.2) applies each
    instance as its own application, its faces tagged with its `index`
    (`_apply_extrude`). A `Holes` pattern drills every instance's holes in
    one cut, so overlapping holes of different instances merge as a single
    face's do. The frame each `Holes` instance is drilled on goes in
    `drilled` by `(feature, index)` (`LocalBody.drilled`): what its checks
    read, never the face as the cut leaves it."""
    datums = {} if datums is None else datums
    roles = {} if roles is None else roles
    if body is None:
        _require_body(feature)
    if isinstance(feature, Extrude):
        return _apply_extrude(feature, body, datums, roles, notes)
    if isinstance(feature, Revolve):
        return _apply_revolve(feature, body, datums, roles, notes)
    if isinstance(feature, Loft):
        return _apply_loft(feature, body, datums, roles)
    if isinstance(feature, HelicalSweep):
        return _apply_helical(feature, body, datums, roles)
    if isinstance(feature, Sweep):
        return _apply_sweep(feature, body, datums, roles)
    if isinstance(feature, Skin):
        return _apply_skin(feature, body)
    if isinstance(feature, StepFile):
        return _apply_step_file(feature, body, datums, roles, notes)
    if isinstance(feature, Grow):
        return _apply_grow(feature, body, datums, roles, drilled)
    if isinstance(feature, Thread):
        return _apply_thread(feature, body, datums, roles, notes, drilled)
    if isinstance(feature, Holes):
        # a face's flat frame, or a datum's own (D1: Holes.through(<a datum>), drilled from its plane along -n)
        frames = [_local_frame(body, datums, face, feature, roles) for face in feature.faces]
        hole_offsets(feature, frames[0], on_plane=True)  # an xyz off its plane is refused here
        if isinstance(feature.faces[0], (Datum, DatumRef)):  # D1: from where it meets material
            from aicad.hole.kernel.holes import datum_start

            frames = [datum_start(body, frame, feature, active_profile()) for frame in frames]
        if drilled is not None:
            drilled.update(((feature, i if feature.pattern else None), f) for i, f in enumerate(frames))
        if feature.spec is not None:  # M6a: a HoleSpec, resolved for the part's process
            from aicad.hole.kernel.holes import spec_holes

            return spec_holes(body, frames if feature.pattern else frames[0], feature, active_profile(), notes)
        at = hole_offsets(feature, frames[0])  # L1: an xyz resolved (refused on a pattern when recorded)
        if not feature.pattern:
            return holes(body, frames[0], feature.r, at, feature, depth=feature.depth, through=feature.until,
                         notes=notes)
        return holes(body, frames, feature.r, at, feature, depth=feature.depth, through=feature.until, notes=notes)
    if isinstance(feature, _EdgeFeature):
        if feature.edges_of is not None:
            named_edges = edges_of_keys(_all_faces(body, feature.edges_of, feature, roles))
            why = f"the edges of {' and '.join(map(str, feature.edges_of))} meet their neighbours smoothly, so there is no corner to round"
        else:
            names = " and ".join("/".join(map(str, side)) for side in feature.sides)
            named_edges = shared_edges(*([key for ref in side for key in _nonempty(_face(body, ref, feature, roles))]
                                         for side in feature.sides))
            if not named_edges:
                raise KernelOpError(feature, f"{names} share no edge", code="no-effect")
            why = (f"{names} meet smoothly (in one plane, as the pieces of a split face do until one is drafted, or "
                   "tangent), so the edge between them is no corner to round")
        smooth = smooth_edges(body.shape, named_edges)
        edges = [e for e in named_edges if not smooth.Contains(e)]  # a split's crease is no corner (M2b Task 6)
        if named_edges and not edges:
            what = f"chamfer d={feature.d:g}mm" if isinstance(feature, Chamfer) else f"fillet r={feature.r:g}mm"
            raise KernelOpError(feature, f"{what} failed: {why}")
        if isinstance(feature, Chamfer):
            return chamfer(body, edges, feature.d, feature)
        return fillet(body, edges, feature.r, feature, g2=feature.continuity == "G2", radii=feature.radii,
                      notes=notes, heal=feature.heal)
    if isinstance(feature, Shell):
        return shell(body, _all_faces(body, feature.openings, feature, roles), feature.thickness, feature, notes)
    if isinstance(feature, Split):
        return _apply_split(feature, body, datums, roles)
    if isinstance(feature, Draft):
        return _apply_draft(feature, body, datums, roles, notes)
    if isinstance(feature, WrenchFlats):  # wrench flats across a round (`kernel.flats`)
        from aicad.kernel.flats import flats

        frame = placement_frame(body, datums, feature.placement, feature, roles)
        if drilled is not None:  # its axis, which the drawing's AF callout reads
            drilled[(feature, None)] = frame
        return flats(body, frame, feature)
    if isinstance(feature, Wrap):
        return _apply_wrap(feature, body, roles, notes)
    if isinstance(feature, (Surface, Offset, Thicken, Knit, Trim, Combine)):  # several bodies in a part
        return apply_bodies(feature, body, others or {}, roles)
    kit = _kit_feature(type(feature))
    if kit is not None:  # a kit's feature (the sheet kit's flanges): its process's `features` hook
        return kit(feature, body, datums, roles)
    raise ModelError(
        f"unsupported feature type {type(feature).__name__}", path=feature.path, code="unsupported-feature",
        source=feature._source,
    )


def _kit_features() -> dict:
    """`"module:Class" -> "module:function"`: the feature classes the processes' kits add and what applies each
    (`aicad.process.Process.features`)."""
    return {cls: apply for p in processes().values() for cls, apply in p.features}


def _kit_feature(kind: type) -> Callable | None:
    """What applies a feature of class `kind` from a kit (`aicad.process.Process.features`), read up its bases (a
    `Hem` is applied as the `Flange` it is), else None."""
    every = _kit_features()
    for cls in kind.__mro__:
        apply = every.get(f"{cls.__module__}:{cls.__qualname__}")
        if apply is not None:
            return named(apply)
    return None


def face_set(body: TaggedShape, ref: Ref, feature: Feature, roles: dict) -> FaceSet:
    """The faces `ref` names on `body` as `feature` applies, at least one (a kit's feature hook reads its refs by
    it: a flange's edge)."""
    return _nonempty(_face(body, ref, feature, roles))


def local_frame(body: TaggedShape | None, datums: dict, ref: FrameRef, feature: Feature, roles: dict) -> Frame:
    """The frame `ref` places `feature` on, in the part's own coordinates (`_local_frame`: a kit's feature hook reads
    its face by it, the face a louvre is pressed into)."""
    return _local_frame(body, datums, ref, feature, roles)


def _local_frame(body: TaggedShape | None, datums: dict, ref: FrameRef, datum: Datum, roles: dict) -> Frame:
    """The frame `datum` is built from, in the part's own coordinates, as
    the part is at `datum`'s point in the timeline: an origin is the
    identity, an earlier datum its frozen frame, a face ref its flat frame
    on the body as it is now (nominal, else centroid; curved: `not-planar`)."""
    if isinstance(ref, Ref):
        return _flat_frame_on(body, ref, datum, roles)
    (dref,) = frame_refs(ref, "plane", datum)
    if isinstance(dref.datum, Origin):
        return WORLD
    frame = datums.get((dref.datum, dref.index))
    if frame is None:  # the timeline check at record time rules this out
        raise ModelError(f"{datum.path} uses {dref}, which has no frame yet", path=datum.path,
                         code="timeline-order", source=datum._source)
    return frame
