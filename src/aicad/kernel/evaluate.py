"""Evaluate a recorded Part into tagged geometry.

Each part's features run in timeline order against its body; child parts are
evaluated on their own and then placed by the parent's mates. Tags point at
feature-graph nodes, so references resolve by identity, never by name.

Progress hooks: `on_part` and `on_feature` are ContextVars holding a
callback (or None): `on_part(part)` is called before each part is evaluated
(its own body, from the cache or not, then its children), and
`on_feature(feature)` just before each feature is applied. The build worker
(`aicad.worker`) reports them, so a crash inside OpenCascade can name the
feature it happened in (spec §5.6)."""
import math
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field

from OCP.gp import gp_Pnt, gp_Trsf

from aicad.core.datums import Datum, DatumRef, FrameRef, Origin, frame_refs
from aicad.core.features import Chamfer, Extrude, Fillet, Holes, Shell, _EdgeFeature
from aicad.core.directions import direction_name
from aicad.core.graph import Feature, ModelError, Ref, SelectorRef
from aicad.core.placement import Placement, instances
from aicad.core.part import Mate, Part, Port, mate_target
from aicad.kernel.datums import datum_frames, datum_keys
from aicad.kernel.faces import edges_of_keys, is_planar, plane_normal, shared_edges
from aicad.kernel.frames import WORLD, Frame, face_frame, mate_transform
from aicad.kernel.ops import (
    DERIVED_ROLES, _overlapping_groups, chamfer, compound, extrude, extrude_cut, fillet, fuse, holes, moved, shell,
)
from aicad.kernel.sketch import sketch_face
from aicad.kernel.serialize import prune_frames
from aicad.kernel.tagged import KernelOpError, LocalBody, TaggedShape
from aicad.errors import AicadError
from aicad.profile import active_profile
from aicad.refs.faceset import (
    FaceSet, ReferenceCardinalityError, ReferenceDiagnostic, SelectorError, UnknownReferenceError, resolve,
)
from aicad.refs.tags import Tag

on_part: ContextVar[Callable[[Part], None] | None] = ContextVar("on_part", default=None)
on_feature: ContextVar[Callable[[Feature], None] | None] = ContextVar("on_feature", default=None)


# An add extrude's canonical roles that face each other: the sibling a
# missing face's "did you mean" names (a placed box's `bottom`, its `start`,
# is fused away; its `top`, its `end`, is the face on the far side).
_OPPOSITE = {"start": "end", "end": "start"}


@dataclass
class Built:
    """An evaluated part: its own body plus evaluated, placed children.

    `body` is placed (in the parent's world, after every mate that moved
    this part or an ancestor); `local_body` is the same body as modelled, in
    the part's own frame, before any mate moved it. Each part is printed as
    modelled, so lints and the print checks use `local_body`; interference
    and fit use `body`. `placement` maps local to world (None: not moved).
    `datums` holds this part's datum frames by `(datum, index)`, placed as
    `body` is (`frame_of` finds any datum, origin or face in the tree).
    `roles` holds, by `(feature, index)`, the normal of every face role each
    feature produced when it was applied, in the part's own axes
    (`record_roles`): what scoped selectors choose from."""

    part: Part
    body: TaggedShape | None
    children: dict[str, "Built"] = field(default_factory=dict)
    local_body: TaggedShape | None = None
    placement: gp_Trsf | None = None
    datums: dict[tuple[Datum, int | None], Frame] = field(default_factory=dict)
    roles: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.local_body is None:
            self.local_body = self.body

    def to_world(self, point) -> tuple[float, float, float]:
        """A point on `local_body` in world coordinates."""
        if self.placement is None:
            return tuple(float(c) for c in point)
        p = gp_Pnt(*point).Transformed(self.placement)
        return (p.X(), p.Y(), p.Z())

    def owner_of(self, ref: Ref) -> "Built":
        built = self._find_owner(ref)
        if built is None:
            raise ModelError(
                f"not part of {self.part.path}", path=str(ref), code="foreign-reference", source=ref.node._source
            )
        return built

    def _find_owner(self, ref: "Ref | DatumRef") -> "Built | None":
        if ref.node.owner is self.part:
            return self
        for child in self.children.values():
            found = child._find_owner(ref)
            if found is not None:
                return found
        return None

    def frame_of(self, ref: FrameRef) -> Frame:
        """The placed frame of `ref`: a face ref's (its nominal frame, else
        its centroid frame; a curved face is `not-planar`), an origin's (its
        part's placement applied to the identity), a datum's or a datum
        pattern instance's (`levels[2]`). A whole pattern is
        `bad-feature-args`; a node outside this tree is `foreign-reference`."""
        if isinstance(ref, Ref):
            built = self.owner_of(ref)
            role = built.selected(ref)
            return _flat_frame(built.body, built.faces(role), role, ref.node)
        refs = frame_refs(ref, "frame_of", None)
        if len(refs) != 1:
            hint = f"use {ref.name}[i]" if isinstance(ref, Datum) else "pass one of them"
            raise ModelError(
                f"{len(refs)} frames, where one is needed: {hint}", path=str(ref), code="bad-feature-args",
            )
        dref = refs[0]
        built = self._find_owner(dref)
        if built is None:
            raise ModelError(
                f"not part of {self.part.path}", path=str(dref), code="foreign-reference", source=dref.datum._source
            )
        if isinstance(dref.datum, Origin):
            return WORLD if built.placement is None else WORLD.transformed(built.placement)
        frame = built.datums.get((dref.datum, dref.index))
        if frame is None:
            raise ModelError(f"{dref} has no frame in {built.part.path}", path=str(dref), code="foreign-reference")
        return frame

    def selected(self, ref: Ref) -> Ref:
        """The role ref a scoped selector (`post.face("-z")`) resolves to,
        against its part's local body, as modelled (spec §3.4): a mate or
        placement that turns the part never changes it. Any other ref is
        returned as is (`concrete_ref`)."""
        built = self.owner_of(ref)
        if isinstance(ref, SelectorRef) and built.local_body is None:
            raise ModelError(f"{built.part.path} has no body", path=str(ref), code="needs-body",
                             source=ref.node._source)
        return concrete_ref(built.local_body, ref, built.roles)

    def body_of(self, ref: Ref) -> TaggedShape | None:
        """The body of the part in this tree that owns `ref`."""
        return self.owner_of(ref).body

    def faces(self, ref: Ref) -> FaceSet:
        """Resolve a reference anywhere in this part tree to its faces."""
        built = self.owner_of(ref)
        if built.body is None:
            raise ModelError(f"{built.part.path} has no body", path=str(ref), code="needs-body", source=ref.node._source)
        return resolve(built.body.table, built.selected(ref).tag)

    def why_no_face(self, ref: Ref) -> str:
        """Why `ref`, a role its feature has, resolves to no faces, as the
        tail of `<ref> has no face in the result: <tail>` (see
        `no_face_message`). A role its feature never made (a through
        hole's `bottom`) is `never produced (...)`."""
        if isinstance(ref, SelectorRef):  # the role it selects, whether or not that has a face now
            ref = _choose(self.owner_of(ref).roles, ref)
        return _why_no_face(self.faces, ref)

    def no_face_message(self, ref: Ref, name: str | None = None) -> str:
        """`<name> has no face in the result: <why>` for a `ref` that
        resolves to no faces; `name` defaults to `str(ref)`."""
        return f"{name or ref} has no face in the result: {self.why_no_face(ref)}"

    def solids(self) -> list[TaggedShape]:
        own = [self.body] if self.body is not None else []
        return own + [s for child in self.children.values() for s in child.solids()]

    @property
    def shape(self):
        return compound(self.solids()).shape

    def moved(self, trsf) -> "Built":
        """This subtree moved by `trsf`; every `local_body` stays as modelled."""
        return Built(
            self.part,
            moved(self.body, trsf) if self.body is not None else None,
            {name: child.moved(trsf) for name, child in self.children.items()},
            self.local_body,
            trsf if self.placement is None else trsf.Multiplied(self.placement),
            {key: frame.transformed(trsf) for key, frame in self.datums.items()},
            self.roles,
        )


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
        if cut and role == "start":
            return "never produced (a cut Extrude's start is its opening, which has no face)"
        return f"never produced ({feature} made no {ref.role} face)"
    cause = faces.cause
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
        other = Ref(feature, sibling)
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
    return resolve(body.table, _concrete(body, ref, feature, roles).tag)


def _flat_frame_on(body: TaggedShape | None, ref: Ref, feature: Feature, roles: dict) -> Frame:
    """The flat frame (`_flat_frame`) of `ref`, a selector resolved first, on `body`."""
    ref = _concrete(body, ref, feature, roles)
    return _flat_frame(body, _face(body, ref, feature, roles), ref, feature)


# --- scoped selectors (spec §3.4, §5.2) ----------------------------------------------------------------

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
        raise SelectorError(f"{sel}: selects {ref}, which has no face in the result: {_why_no_face(faces_of, ref)}")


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
        chosen = _choose(roles, ref)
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
_DERIVED_OPS = {Holes: "holes", Fillet: "fillet", Chamfer: "chamfer", Shell: "shell", Extrude: "extrude_cut"}


def _derived_op(feature) -> str | None:
    """The derived op that evaluates `feature`, or None: an add `Extrude`
    makes primitive faces, a cut one derived faces (`extrude_cut`)."""
    if isinstance(feature, Extrude) and not feature.cut:
        return None
    return _DERIVED_OPS.get(type(feature))


def _is_derived(tag: Tag) -> bool:
    """A face made by a derived op (holes, fillet, chamfer, shell, a cut
    extrude), which has no primitive nominal frame: its feature's op lists
    its role in `ops.DERIVED_ROLES`, or it names the faces it came from
    (`source`)."""
    if tag.source is not None:
        return True
    op = _derived_op(tag.feature)
    return op is not None and tag.role in DERIVED_ROLES[op]


def _flat_frame(tagged: TaggedShape, faces: FaceSet, ref: Ref, owner, source: str | None = None) -> Frame:
    """Frame of the single flat face `ref` resolves to in `tagged`. Placement,
    holes and mates need a flat face; a curved one is a `not-planar` error
    naming `ref`. A primitive's face anchors at its nominal frame, so edits
    elsewhere on the face never shift it (spec §5.2). So does a shell's inner
    face offset from a primitive face (its source's frame, moved in by the
    thickness). Any other derived face (hole bottom, fillet, shell rim or
    blend) has none and anchors at its current centroid frame.
    A primitive face without a frame is a `missing-frame` error: the
    geometry lost it (e.g. a cache load that dropped frames), and falling
    back to the centroid would silently move whatever is anchored there."""
    face = faces.one().face
    if not is_planar(face):
        raise KernelOpError(owner, f"{ref} is curved; this needs a flat face", code="not-planar", source=source)
    nominal = tagged.frames.get(ref.tag)
    if nominal is not None:
        return nominal
    if not _is_derived(ref.tag):
        raise KernelOpError(
            owner,
            f"{ref} has no nominal frame; a primitive face always has one "
            "(the geometry lost it, e.g. a cache load that dropped frames)",
            code="missing-frame", source=source,
        )
    return face_frame(face)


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
    return base.placed(placement.offset, placement.lift, placement.turn)


def _sketch_face(feature: Extrude, frame: Frame):
    sketch = feature.sketch
    try:
        return sketch_face(sketch.kind, sketch.dims, frame)
    except AicadError as err:
        raise KernelOpError(feature, err.message, code=err.code) from err


def _placed_frames(
    new: TaggedShape, feature: Feature, frame: Frame, height: float, start: str, end: str, index: int | None = None,
) -> TaggedShape:
    """`new` with the nominal frames of its placed ends taken from the
    placement `frame` (M2 decision, 2026-09-28; spec §5.2): `end` is the
    frame moved `height` along n, `start` the frame `flipped()` (n and u
    reversed, v kept), as a cut's floor and ceiling are. So a turned
    feature's end faces turn with it, and an offset on them runs along the
    feature, not the world. With no turn this is the face-frame rule's
    frame, as before. Sides keep the face-frame rule. Only a frame the op
    made is replaced: a face the op gave no frame gets none here either.
    `index` is the pattern instance the faces belong to (None: none)."""
    frames = dict(new.frames)
    ends = ((Tag(feature, end, index=index), frame.moved_along(height)),
            (Tag(feature, start, index=index), frame.flipped()))
    for tag, placed in ends:
        if tag in frames:
            frames[tag] = placed
    return TaggedShape(new.shape, new.table, frames)


# Whether a pattern's instances are joined to the body in one boolean
# (`_apply_extrude`); False applies them one at a time, the reference the
# batching tests compare against.
BATCH_PATTERNS = True


def _batchable(body: TaggedShape | None, placements: list, roles: dict) -> bool:
    """Whether every instance's frame is independent of the instances
    before it, so all can be resolved on the body as it is before the
    feature and joined in one boolean: each is on the owner's origin, a
    datum, or a face with a nominal frame (which no later edit moves, spec
    §5.2). A face without one (a derived face, anchored at its current
    centroid) could move as earlier instances change it, so such a
    pattern is applied one instance at a time."""
    for placement in placements:
        ref = None if placement is None else placement.ref
        if isinstance(ref, Ref) and (body is None or concrete_ref(body, ref, roles).tag not in body.frames):
            return False
    return True


def _apply_extrude(feature: Extrude, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """An `Extrude` (a `Box`, a `Cylinder`), each pattern instance its own
    application in index order, its faces tagged with its `index` (spec
    §3.5, §5.2). The instances are built one by one and, where their frames
    do not depend on each other (`_batchable`), joined to the body in one
    boolean: the same result as one fuse or cut per instance, in linear
    rather than quadratic time."""
    if feature.cut and body is None:
        raise ModelError(
            "a cut Extrude needs an existing body to cut into", path=feature.path, code="needs-body",
            source=feature._source,
        )
    placed = instances(feature.placement)
    if len(placed) > 1 and BATCH_PATTERNS and _batchable(body, [p for _, p in placed], roles):
        frames = [(index, placement_frame(body, datums, p, feature, roles)) for index, p in placed]
        if feature.cut:
            return extrude_cut(body, [(_sketch_face(feature, f), i) for i, f in frames], feature.depth, feature)
        tools = [_placed_frames(extrude(feature, _sketch_face(feature, f), feature.depth, index=i), feature, f,
                                feature.depth, "start", "end", i) for i, f in frames]
        for tool in tools:  # each instance's own roles, before a fuse merges its start away
            record_roles(roles, tool, feature)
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
    for index, placement in placed:
        frame = placement_frame(body, datums, placement, feature, roles)
        sf = _sketch_face(feature, frame)
        try:
            if feature.cut:
                body = extrude_cut(body, sf, feature.depth, feature, index=index)
                continue
            new = _placed_frames(extrude(feature, sf, feature.depth, index=index), feature, frame, feature.depth,
                                 "start", "end", index)
            record_roles(roles, new, feature)
            body = new if body is None else fuse(body, new, feature)
        except KernelOpError as err:
            if err.code == "no-effect" and index is not None:
                err.path = f"{feature}[{index}]"  # the instance that changed nothing, as the batched route names it
            raise
    return body


def _apply(feature: Feature, body: TaggedShape | None, datums: dict | None = None,
           roles: dict | None = None) -> TaggedShape:
    """`body` after `feature`. A pattern (spec §3.5, §5.2) applies each
    instance as its own application, its faces tagged with its `index`
    (`_apply_extrude`). A `Holes` pattern drills every instance's holes in
    one cut, so overlapping holes of different instances merge as a single
    face's do."""
    datums = {} if datums is None else datums
    roles = {} if roles is None else roles
    if isinstance(feature, Extrude):
        return _apply_extrude(feature, body, datums, roles)
    if isinstance(feature, Holes):
        frames = [_flat_frame_on(body, face, feature, roles) for face in feature.faces]
        if not feature.pattern:
            return holes(body, frames[0], feature.r, feature.at, feature, depth=feature.depth)
        return holes(body, frames, feature.r, feature.at, feature, depth=feature.depth)
    if isinstance(feature, _EdgeFeature):
        if feature.edges_of is not None:
            edges = edges_of_keys(_nonempty(_face(body, feature.edges_of, feature, roles)))
        else:
            a, b = (_nonempty(_face(body, ref, feature, roles)) for ref in feature.edges_between)
            edges = shared_edges(a, b)
            if not edges:
                names = " and ".join(map(str, feature.edges_between))
                raise KernelOpError(feature, f"{names} share no edge", code="no-effect")
        if isinstance(feature, Chamfer):
            return chamfer(body, edges, feature.d, feature)
        return fillet(body, edges, feature.r, feature)
    if isinstance(feature, Shell):
        return shell(body, _nonempty(_face(body, feature.openings, feature, roles)), feature.thickness, feature)
    raise ModelError(
        f"unsupported feature type {type(feature).__name__}", path=feature.path, code="unsupported-feature",
        source=feature._source,
    )


def _mate_order(part: Part) -> list[Mate]:
    """`part`'s mates in dependency order: a mate runs after the mate (if
    any) that places its anchor's part, so a chain lands where its anchor
    ends up regardless of declaration order. An anchor on `part`'s own port
    has nothing placing it (it's `part`'s fixed body). A cycle is a
    ModelError."""
    placing = {id(mate_target(part, m.moving)): m for m in part.mates}
    order: list[Mate] = []
    done: set[int] = set()

    def visit(m: Mate, chain: list[Mate]) -> None:
        if id(m) in done:
            return
        if m in chain:
            loop = chain[chain.index(m):] + [m]
            chain_text = " -> ".join(mate_target(part, x.moving).path for x in loop)
            raise ModelError(f"mate cycle: {chain_text}", path=part.path, code="mate-cycle", source=m._source)
        anchor_child = mate_target(part, m.anchor)
        before = placing.get(id(anchor_child)) if anchor_child is not None else None
        if before is not None:
            visit(before, chain + [m])
        done.add(id(m))
        order.append(m)

    for m in part.mates:
        visit(m, [])
    return order


def _port_frame(built: Built, port: Port) -> Frame:
    """The flat frame of a mate's port face. A reference error (the port's
    face was consumed, split, ...) or a curved face is reported on the port
    itself: its path (`enc.case.rim: ...`) and the line that declared it."""
    try:
        ref = built.selected(port.ref)
        return _flat_frame(built.body_of(ref), built.faces(ref), ref, port, port._source)
    except ReferenceDiagnostic as err:
        raise err.for_consumer(port, port._source).with_traceback(err.__traceback__) from None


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


def _own_body(part: Part) -> LocalBody:
    """`part`'s own features, run in timeline order: its local body, and the
    frames of its datums, each computed when the timeline reaches it."""
    body = None
    datums: dict[tuple[Datum, int | None], Frame] = {}
    roles: dict = {}
    hook = on_feature.get()
    for feature in part.features:
        if hook is not None:
            hook(feature)
        try:
            if isinstance(feature, Datum):
                frames = datum_frames(feature, lambda ref: _local_frame(body, datums, ref, feature, roles))
                datums.update(zip(((feature, i) for i in datum_keys(feature)), frames))
            else:
                body = _apply(feature, body, datums, roles)
                record_roles(roles, body, feature)
        except ReferenceDiagnostic as err:
            raise err.for_consumer(feature).with_traceback(err.__traceback__) from None
    return LocalBody(body, datums, roles)


def _cached_body(part: Part, cache, stats: dict | None, memo: dict) -> LocalBody:
    """`part`'s local body and datum frames from `cache` if its key hits,
    else evaluated and stored. Records `part.path` in `stats["hits"]` or `stats["misses"]`
    (a miss before its body is evaluated, so a failing part is listed).

    The key uses the profile `part` was recorded under; a part recorded
    under another profile than the active one is evaluated, never cached.
    A miss returns its frames pruned as a hit's are, so both look alike.
    A part whose inputs changed in place after it was recorded, or whose
    external state or class data is not plain data (`cache.unkeyable`), is
    not cached either; it is listed in `stats["uncacheable"]` as `(part,
    reason)`, the reason None for an in-place change."""
    recorded = part.__dict__.get("_profile")
    key = None
    if part.inputs_changed():
        if stats is not None:
            stats.setdefault("uncacheable", []).append((part, None))
    elif recorded == active_profile():
        unkeyable = getattr(cache, "unkeyable", None)
        reason = unkeyable(part, memo) if unkeyable is not None else None
        if reason is not None:
            if stats is not None:
                stats.setdefault("uncacheable", []).append((part, reason))
        else:
            key = cache.key(part, recorded, memo)
    hit, local = cache.load(part, key) if key is not None else (False, None)
    # Listed before its own body runs, so a part whose body fails is a miss.
    if stats is not None:
        stats["hits" if hit else "misses"].append(part.path)
    if not hit:
        local = _own_body(part)
        if local.body is not None:
            local = LocalBody(prune_frames(local.body), local.datums, local.roles)
        if key is not None:
            cache.store(part, key, local)
    return local


def evaluate(part: Part, cache=None, *, stats: dict | None = None, _memo: dict | None = None) -> Built:
    """Evaluate `part` and its descendants. With a `cache` (an
    `aicad.cache.BuildCache`), each part whose key hits takes its local body
    from the cache instead of running its features; `stats` (a dict of
    `"hits"`/`"misses"` lists) then receives each part's path. Mates are
    always re-applied."""
    part.record()
    hook = on_part.get()
    if hook is not None:
        hook(part)
    if cache is None:
        local = _own_body(part)
    else:
        _memo = {} if _memo is None else _memo
        local = _cached_body(part, cache, stats, _memo)
    built = Built(part, local.body, datums=dict(local.datums), roles=dict(local.roles))
    for name, child in part.children.items():
        built.children[name] = evaluate(child) if cache is None else evaluate(child, cache, stats=stats, _memo=_memo)
    for m in _mate_order(part):
        moving_child = mate_target(part, m.moving)
        moving_built = built.children[moving_child.name]
        anchor = _port_frame(built, m.anchor)
        moving = _port_frame(moving_built, m.moving)
        built.children[moving_child.name] = moving_built.moved(mate_transform(anchor, moving))
    return built
