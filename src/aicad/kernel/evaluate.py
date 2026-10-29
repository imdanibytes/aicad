"""Evaluate a recorded Part into tagged geometry.

Each part's features run in timeline order against its body; child parts are
evaluated on their own and then placed, in dependency order
(`_placement_order`), by the parent's `.at()`/`.on()` placements and joints.
An `Assembly`'s datums are evaluated in that same walk, since one may be
built on a child's port. Tags point at
feature-graph nodes, so references resolve by identity, never by name.

Progress hooks: `on_part` and `on_feature` are ContextVars holding a
callback (or None): `on_part(part)` is called before each part is evaluated
(its own body, from the cache or not, then its children), and
`on_feature(feature)` just before each feature is applied. The build worker
(`aicad.worker`) reports them, so a crash inside OpenCascade can name the
feature it happened in (spec §5.6)."""
import math
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field

from OCP.gp import gp_Pnt, gp_Trsf

from aicad.core.boolean import Cut, Meeting, MeetingFrame, RegionRef
from aicad.core.datums import Datum, DatumRef, FrameRef, Origin, frame_refs
from aicad.core.features import (
    Chamfer, Draft, Extrude, Fillet, HelicalSweep, Holes, Loft, Revolve, Shell, Split, Sweep, Wrap, _EdgeFeature,
)
from aicad.core.directions import direction_name
from aicad.core.graph import Feature, ModelError, Ref, SelectorRef
from aicad.core.placement import Placement, instances
from aicad.core.part import Assembly, Facing, Joint, Part, Port, moved_child, port_origin, relative_name
from aicad.kernel.datums import datum_frames, datum_keys
from aicad.kernel.faces import bounds, centroid, edges_of_keys, is_planar, pierced_at, plane_normal, shared_edges, smooth_edges
from aicad.kernel.frames import (
    WORLD, Frame, any_turn, candidate_turns, face_frame, facing_points, joint_transform, placement_transform,
    spacing_text, turn_fits, turn_text, turns_text,
)
from aicad.kernel.points import hole_offsets, resolved_points, uv_of
from aicad.kernel.ops import (
    DERIVED_ROLES, _ceiling, _cut_tool, _instance_named, _kernel_errors, _note_tool, _overlapping_groups, chamfer,
    compound, cut as cut_body, extrude, extrude_cut, fillet, fuse, holes, loft_cut, moved, revolve_cut, shell, sweep_cut, tool_boxes,
)
from aicad.kernel import faceops, helix, sweeps
from aicad.kernel.boolean import apply_cut, edge_frame, evaluate_meeting
from aicad.kernel.sketch import sketch_face
from aicad.kernel.serialize import graph_paths, prune_frames, share_local, shared_local
from aicad.kernel.tagged import KernelOpError, LocalBody, TaggedShape, ToolBox, drop_tilted_frames, is_stale
from aicad.errors import ADDRESSING, AicadError
from aicad.profile import active_profile
from aicad.refs.faceset import (
    FaceSet, ReferenceCardinalityError, ReferenceDiagnostic, SelectorError, UnknownReferenceError, resolve,
)
from aicad.refs.tags import Tag
from aicad.thread.feature import Thread
from aicad.core.flats import WrenchFlats
from aicad.core.sheet import Corner, Embosses, ExtrudedHoles, Flange, Louvres, Perforation
from aicad.core.freeform import Skin
from aicad.timing import span
from aicad.tree import _q, joint_record, placement_record
from aicad.traits import has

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
    (`record_roles`): what scoped selectors choose from. `tools` holds, by
    `(feature, index)`, the axis-aligned boxes of the tools each feature
    fused or cut (one `ToolBox` per tool, holding the tool solid too when
    the tool does not fill its box and shares a face; harden 3), in the
    part's own frame (`placement` maps them to the world), so `bbox()` of a
    feature measures what it contributed (M2c Task 1 fix rounds 1 and 2). `placed_by`
    holds, by child name, how this part placed each placed child (the §4.3
    placement record, `placement_of`). `drilled` holds, by `(holes, index)`,
    the frame each `Holes` was drilled on when it was cut, in the part's own
    frame (`LocalBody.drilled`, `drilled_frames`). `points` holds, by
    feature, each `xyz` its placement or holes resolved and the (u, v) it
    resolved to (`LocalBody.points`; L1), what inspect shows."""

    part: Part
    body: TaggedShape | None
    children: dict[str, "Built"] = field(default_factory=dict)
    local_body: TaggedShape | None = None
    placement: gp_Trsf | None = None
    datums: dict[tuple[Datum, int | None], Frame] = field(default_factory=dict)
    roles: dict = field(default_factory=dict)
    placed_by: dict[str, dict] = field(default_factory=dict)
    notes: tuple = ()  # `(feature, code, message)` warnings evaluation found (`LocalBody.notes`)
    tools: dict = field(default_factory=dict)  # each feature's tool boxes, in the part's own frame (`LocalBody.tools`)
    # the part's effective cache key: its own part key, or the key of the last cut applied to it (M2d Task 1)
    key: str | None = None
    # the part's own body and key, as its build() made them, before any cut of its assembly: what a
    # meeting reads (M2d Task 2)
    own: TaggedShape | None = None
    own_key: str | None = None
    # an assembly's evaluated meetings, by `Meeting`, each in its `a`'s own frame (`kernel.boolean.MeetingResult`)
    meetings: dict = field(default_factory=dict)
    # each Holes' drilled face frames as cut, in the part's own frame (`LocalBody.drilled`; M6a frames fix)
    drilled: dict = field(default_factory=dict)
    # each xyz a feature's placement or holes resolved, and its (u, v), by feature (`LocalBody.points`; L1)
    points: dict = field(default_factory=dict)
    # A1: the name a check's flat view gives this node (`kernel.units.view`: its path below the checking node)
    unit: str | None = None
    # A1: a flat view's node as evaluated, whose children are the direct children (`kernel.units.view`)
    whole: "Built | None" = None

    def __post_init__(self):
        if self.local_body is None:
            self.local_body = self.body
        if self.own is None:
            self.own = self.local_body
        if self.own_key is None:
            self.own_key = self.key

    def to_world(self, point) -> tuple[float, float, float]:
        """A point on `local_body` in world coordinates."""
        if self.placement is None:
            return tuple(float(c) for c in point)
        p = gp_Pnt(*point).Transformed(self.placement)
        return (p.X(), p.Y(), p.Z())

    def to_local(self, point) -> tuple[float, float, float]:
        """A world point in this part's own frame (the inverse of `to_world`)."""
        if self.placement is None:
            return tuple(float(c) for c in point)
        p = gp_Pnt(*(float(c) for c in point)).Transformed(self.placement.Inverted())
        return (p.X(), p.Y(), p.Z())

    def owner_of(self, ref: Ref) -> "Built":
        built = self._find_owner(ref)
        if built is None:
            raise ModelError(
                f"not part of {self.part.path}", path=str(ref), code="foreign-reference", source=ref.node._source
            )
        return built

    def _find_owner(self, ref: "Ref | DatumRef") -> "Built | None":
        if isinstance(ref.node, Cut):
            # a cut's faces (`box.c1.faces`) are on its target's body (spec M2d §1)
            if ref.node.target is self.part:
                return self
            if ref.node.owner is self.part:
                return self.children.get(ref.node.target.name)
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
        """This part's body and every descendant's, as placed. A `Tool`
        below this part is left out: it only cuts, and carries no material
        (spec M2d §1); a tool's own node keeps its own body."""
        own = [self.body] if self.body is not None else []
        return own + [s for child in self.children.values() if child.part.kind != "tool" for s in child.solids()]

    def bodies(self) -> list[tuple["Built", TaggedShape]]:
        """`(node, body)` for each of `solids()`, in the same order: what
        render and export draw and write."""
        own = [(self, self.body)] if self.body is not None else []
        return own + [pair for child in self.children.values() if child.part.kind != "tool" for pair in child.bodies()]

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
            self.placed_by,
            self.notes,
            self.tools,
            self.key,
            self.own,
            self.own_key,
            self.meetings,
            self.drilled,
            self.points,
            self.unit,
            None if self.whole is None else self.whole.moved(trsf),  # A1: a view's tree moves with it
        )

    def placement_of(self, child_name: str) -> dict:
        """How this part placed its child `child_name` (spec §4.3):
        `{"by": "origin"}` when nothing placed it; `{"by": "at", "at": [q, q,
        q], "turn": q, "source"}`; `{"by": "on", "ref": path, "offset": [q,
        q], "lift": q, "turn": q, "source"}`; or, for a joint (a 1d `mate()`
        is one with no offset), `{"by": "joint", "anchor", "moving",
        "offset": [q, q, q], "turn", "flip", "source"}`. `q` is `{"value", "unit"}`."""
        if child_name not in self.children:
            raise ModelError(f"{self.part.path} has no child part '{child_name}'", path=self.part.path,
                             code="not-a-child")
        return dict(self.placed_by.get(child_name, {"by": "origin"}))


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


def _listed(names) -> str:
    """`a`, `a and b`, `a, b and c`."""
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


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
                HelicalSweep: "helical", Thread: "thread", Louvres: "louvres", Skin: "skin_cut",
                Corner: "corner", Embosses: "embosses", ExtrudedHoles: "extruded_holes", Perforation: "perforation",
                WrenchFlats: "flats", Wrap: "wrap"}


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
    its role in `ops.DERIVED_ROLES`, or it names the faces it came from
    (`source`)."""
    if tag.source is not None:
        return True
    op = _derived_op(tag.feature)
    return op is not None and tag.role in DERIVED_ROLES[op]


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


def cut_direction_of(built: "Built", feature: Extrude) -> str | None:
    """`cut_direction` of a built cut `Extrude` (its first instance), in the
    build's world axes as `inspect`'s frames are; None when its plane's
    frame cannot be read back (a face the build later removed)."""
    placement = instances(feature.placement)[0][1]
    try:
        if _unplaced(placement):  # G2b: laid along an axis= when given
            n = built.frame_of(feature.owner.origin).placed(axes=getattr(placement, "axes", None)).n
        else:
            n = built.frame_of(placement.ref).n
    except (AicadError, AttributeError, TypeError, ValueError):
        return None
    return cut_direction(feature, tuple(round(c, 9) + 0.0 for c in n), placement)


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
    if feature.cut and body is None:
        raise ModelError(
            "a cut Extrude needs an existing body to cut into", path=feature.path, code="needs-body",
            source=feature._source,
        )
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
        notes.extend({code: (f, code, message) for f, code, message in reversed(said)}.values())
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

    if body is None:
        raise ModelError(f"Extrude until={feature.until} needs an existing body holding that face", path=feature.path,
                         code="needs-body", source=feature._source)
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
        body = fuse(body, tool, feature)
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
    if body is None and (feature.cut or feature.until is not None):
        raise ModelError("lettering cut into a body, or raised to a face, needs an existing body", path=feature.path,
                         code="needs-body", source=feature._source)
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
    if feature.cut and body is None:
        raise ModelError(
            "a cut Revolve needs an existing body to cut into", path=feature.path, code="needs-body",
            source=feature._source,
        )
    placed = instances(feature.placement)
    before = body
    fell = None
    if len(placed) > 1 and BATCH_PATTERNS:
        started = time.perf_counter()
        try:
            frames = [(index, _instance_frame(body, datums, p, feature, roles)) for index, p in placed]
            sections = [(_sketch_face(feature, f), i) for i, f in frames]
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
    if feature.cut and body is None:
        raise ModelError(
            "a cut Loft needs an existing body to cut into", path=feature.path, code="needs-body",
            source=feature._source,
        )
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
    if feature.cut and body is None:
        raise ModelError("a cut Sweep needs an existing body to cut into", path=feature.path, code="needs-body",
                         source=feature._source)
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
        reach = max(feature._reach(sk) for _, sk in feature.sections)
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
    frames = spines.frames_at(track, [at for at, *_ in places], u0)
    sections = []
    for (at, sk, ku, kv), (p, u, n) in zip(places, frames):
        frame = Frame(p, u, cross(n, u), n)
        placed = sk.placement
        drawn = frame.placed(placed.offset, 0.0, placed.turn) if placed is not None else frame
        sf = _sketch_face_of(sk.kind, sk.dims, drawn, feature)
        sections.append((at, sweeps.scaled_section(sf, frame, ku, kv)))
    new = sweeps.sweep(feature, track.wire, sections, closed=feature.along.closed, keyed=feature.keyed, track=track,
                       smooth=rail is not None)
    if feature.cut:
        return sweep_cut(body, new, feature)
    _note_tool(feature, None, new.shape)
    record_roles(roles, new, feature)
    return new if body is None else fuse(body, new, feature)


def _apply_skin(feature: Skin, body: TaggedShape | None) -> TaggedShape:
    """A `Skin` (`aicad.core.freeform`): its rings skinned (`skins.skin`), in the owner's axes; an add fused to the
    body, a cut cut from it (as a cut Sweep is, `ops.sweep_cut`)."""
    from aicad.kernel import skins
    if feature.cut and body is None:
        raise ModelError("a cut Skin needs an existing body to cut into", path=feature.path, code="needs-body",
                         source=feature._source)
    new = skins.skin(feature, feature.rings, feature.inset_rings, feature.open)
    if feature.cut:
        return sweep_cut(body, new, feature)
    _note_tool(feature, None, new.shape, curved=True)
    return new if body is None else fuse(body, new, feature)


def _apply_helical(feature: HelicalSweep, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """A `HelicalSweep` (G2a spec §1.2): the profile in its frame's axial half-plane, the run [0, length] along +n
    (a cut's [-length, 0]) kept 0.01mm inside the body's material along the axis in the annulus the profile
    sweeps (OCCT-043: an end the material bounds moves in by `helix.MARGIN`; a first feature's run is its
    length), swept and joined under the volume guard (`helix.join`)."""
    if feature.cut and body is None:
        raise ModelError("a cut HelicalSweep needs an existing body to cut into", path=feature.path,
                         code="needs-body", source=feature._source)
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
    from aicad.kernel import threads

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
    if body is None:
        raise ModelError(f"needs an existing body to split {feature.faces[0]}", path=feature.path,
                         code="needs-body", source=feature._source)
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
    if body is None:
        raise ModelError(f"needs an existing body to draft {feature.face_refs[0]}", path=feature.path,
                         code="needs-body", source=feature._source)
    plane = _local_frame(body, datums, feature.neutral, feature, roles)
    faces = _labelled_faces(feature, body, feature.face_refs, roles)
    reduced: list = []
    out = faceops.draft(body, faces, feature.angle, plane, feature, neutral_label=str(feature.neutral),
                        drafted_before=_is_draft_tag, notes=reduced)
    if notes is not None:
        notes.extend((feature, "draft-reduces", message) for _, message in reduced)
    return out


def _apply_wrap(feature: Wrap, body: TaggedShape | None, roles: dict, notes: list | None = None) -> TaggedShape:
    """A `Wrap` (`aicad.kernel.wrap`): its sketch, drawn on the owner's XY, laid by lengths along the one face
    `onto` names and raised off it (fused) or sunk into it (cut). A wrap that stretches lengths by more than
    `WRAP_STRETCH` adds a `wrap-stretch` note saying by how much."""
    from aicad.kernel import lettering, wrap
    from aicad.kernel.faces import faces_of
    from aicad.kernel.frames import WORLD

    if body is None:
        raise ModelError(f"needs an existing body to wrap onto {feature.onto}", path=feature.path,
                         code="needs-body", source=feature._source)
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


def _apply(feature: Feature, body: TaggedShape | None, datums: dict | None = None,
           roles: dict | None = None, notes: list | None = None, drilled: dict | None = None) -> TaggedShape:
    """`body` after `feature`. A pattern (spec §3.5, §5.2) applies each
    instance as its own application, its faces tagged with its `index`
    (`_apply_extrude`). A `Holes` pattern drills every instance's holes in
    one cut, so overlapping holes of different instances merge as a single
    face's do. The frame each `Holes` instance is drilled on goes in
    `drilled` by `(feature, index)` (`LocalBody.drilled`): what its checks
    read, never the face as the cut leaves it."""
    datums = {} if datums is None else datums
    roles = {} if roles is None else roles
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
    if isinstance(feature, Thread):
        return _apply_thread(feature, body, datums, roles, notes, drilled)
    if isinstance(feature, Holes):
        # a face's flat frame, or a datum's own (D1: Holes.through(<a datum>), drilled from its plane along -n)
        frames = [_local_frame(body, datums, face, feature, roles) for face in feature.faces]
        if body is not None and isinstance(feature.faces[0], (Datum, DatumRef)):  # D1: from where it meets material
            from aicad.kernel.holes import datum_start

            frames = [datum_start(body, frames[0], feature, active_profile())]
        if drilled is not None:
            drilled.update(((feature, i if feature.pattern else None), f) for i, f in enumerate(frames))
        if feature.spec is not None:  # M6a: a HoleSpec, resolved for the part's process
            from aicad.kernel.holes import spec_holes

            return spec_holes(body, frames if feature.pattern else frames[0], feature, active_profile(), notes)
        at = hole_offsets(feature, frames[0])  # L1: an xyz resolved (refused on a pattern when recorded)
        if not feature.pattern:
            return holes(body, frames[0], feature.r, at, feature, depth=feature.depth, through=feature.until,
                         notes=notes)
        return holes(body, frames, feature.r, at, feature, depth=feature.depth, through=feature.until, notes=notes)
    if isinstance(feature, _EdgeFeature):
        if feature.edges_of is not None:
            around = edges_of_keys(_nonempty(_face(body, feature.edges_of, feature, roles)))
            smooth = smooth_edges(body.shape, around)
            edges = [e for e in around if not smooth.Contains(e)]  # a split's crease is no corner (M2b Task 6)
            if around and not edges:
                what = f"chamfer d={feature.d:g}mm" if isinstance(feature, Chamfer) else f"fillet r={feature.r:g}mm"
                raise KernelOpError(feature, f"{what} failed: the edges of {feature.edges_of} meet their neighbours "
                                             "smoothly, so there is no corner to round")
        else:
            a, b = (_nonempty(_face(body, ref, feature, roles)) for ref in feature.edges_between)
            edges = shared_edges(a, b)
            if not edges:
                names = " and ".join(map(str, feature.edges_between))
                raise KernelOpError(feature, f"{names} share no edge", code="no-effect")
            smooth = smooth_edges(body.shape, edges)
            if all(smooth.Contains(e) for e in edges):
                names = " and ".join(map(str, feature.edges_between))
                what = f"chamfer d={feature.d:g}mm" if isinstance(feature, Chamfer) else f"fillet r={feature.r:g}mm"
                raise KernelOpError(
                    feature, f"{what} failed: {names} meet smoothly (in one plane, as the pieces of a split face do "
                             "until one is drafted, or tangent), so the edge between them is no corner to round")
        if isinstance(feature, Chamfer):
            return chamfer(body, edges, feature.d, feature)
        return fillet(body, edges, feature.r, feature, g2=feature.continuity == "G2", radii=feature.radii,
                      notes=notes)
    if isinstance(feature, Shell):
        return shell(body, _nonempty(_face(body, feature.openings, feature, roles)), feature.thickness, feature, notes)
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
    if isinstance(feature, (Flange, Louvres)):  # the PC case: sheet metal (`kernel.sheet`)
        from aicad.kernel import sheet

        if body is None:
            raise ModelError(f"needs an existing sheet to {'bend' if isinstance(feature, Flange) else 'press'} "
                             f"{feature.edge if isinstance(feature, Flange) else feature.face}", path=feature.path,
                             code="needs-body", source=feature._source)
        if isinstance(feature, Flange):
            return sheet.flange(body, _nonempty(_face(body, feature.edge, feature, roles)),
                                _nonempty(_face(body, feature.toward, feature, roles)), feature)
        return sheet.louvres(body, _local_frame(body, datums, feature.face, feature, roles), feature)
    if isinstance(feature, (Corner, Embosses, ExtrudedHoles, Perforation)):  # sheet metal, round two
        from aicad.kernel import sheet

        if body is None:
            raise ModelError("needs an existing sheet", path=feature.path, code="needs-body", source=feature._source)
        if isinstance(feature, Corner):
            return sheet.corner(body, feature)
        frame = _local_frame(body, datums, feature.face, feature, roles)
        op = {Embosses: sheet.embosses, ExtrudedHoles: sheet.extruded_holes, Perforation: sheet.perforation}
        return op[type(feature)](body, frame, feature)
    raise ModelError(
        f"unsupported feature type {type(feature).__name__}", path=feature.path, code="unsupported-feature",
        source=feature._source,
    )


# One step of placing a part's children (`_placement_order`): `("place",
# child)` for a child placed by `.at()`/`.on()`, `("datum", datum)` for an
# assembly's datum, `("joint", joint)` for a joint (or a deprecated mate),
# `("cut", cut)` for an assembly's cut (M2d Task 1), `("meeting", meeting)`
# for an assembly's meeting (M2d Task 2).
Step = tuple[str, object]


def _at_child(part: Part, at) -> Part | None:
    """The direct child of `part` whose placement moves a clip's `at` (W2, fix batch B): a frame port's part, or a
    chain's slot's chain (its bracket's port, `kernel.clips.slot_way`); None for a point in the host's axes, or a port
    of `part`'s own."""
    if getattr(at, "_aicad_slot_port", False):
        at = at.chain.ports[at.end]
    if not isinstance(at, Port):
        return None
    p = moved_child(part, at)
    while p is not None and p.owner is not part:
        p = p.owner
    return p


def _placement_order(part: Part) -> list[Step]:
    """`part`'s placements, assembly datums, joints and cuts in dependency
    order: each step runs after the step that places the child whose port
    it uses (a child's placement or joint) and after the assembly datum it
    is built on, so a chain lands where its anchor ends up regardless of
    declaration order. A cut (M2d Task 1) runs after the placements of its
    target and its tools, after every cut applied to its tools and after
    the cuts recorded on its target before it (cuts on one target apply in
    recording order); a placement, joint or datum that uses a cut's faces
    runs after that cut.
    A meeting (M2d Task 2) runs after the placements of its two parts and
    reads their own bodies, so it never waits for a cut; a cut by one of its
    regions runs after it.
    The owner's origin, its own faces and ports, and a deprecated `Part`'s
    datums (evaluated with its body) need nothing first. A cycle among cuts
    alone is `cut-cycle` (`cut cycle: box.a cut by box.b -> box.b cut by
    box.a`); any other is `joint-cycle`: `joint cycle: a -> b -> a` when
    every step is a joint, else `placement cycle: ...`."""
    children = part.children
    steps: list[Step] = [("place", c) for c in children.values() if c._placement is not None]
    if isinstance(part, Assembly):
        steps += [("datum", f) for f in part.features if isinstance(f, Datum)]
    steps += [("joint", j) for j in part.joints]
    if isinstance(part, Assembly):
        steps += [("meeting", m) for m in part.meetings]
        steps += [("cut", c) for c in part.cuts]
        steps += [("drill", d) for d in part.__dict__.get("_drills", ())]  # matched holes spec §3
    placing = {id(c): step for step in steps if (c := _placed_child(part, step)) is not None}
    datum_step = {id(step[1]): step for step in steps if step[0] == "datum"}
    cut_step = {id(step[1]): step for step in steps if step[0] == "cut"}
    meeting_step = {id(step[1]): step for step in steps if step[0] == "meeting"}
    cuts_of: dict[int, list[Step]] = {}
    for step in steps:
        if step[0] == "cut":
            cuts_of.setdefault(id(step[1].target), []).append(step)
    drills = [step for step in steps if step[0] == "drill"]
    drill_step = {id(step[1].holes): step for step in drills}

    def holder(p: Part) -> Part:  # the direct child `p` is, or lies below
        while p is not None and p.owner is not part:
            p = p.owner
        return p

    def drilled_by(port: Port) -> list[Step]:
        # a hole-pattern port on holes a drill() of this assembly's made: after that drill (matched holes spec §3)
        holes = _drill_holes(port)
        return [drill_step[id(holes)]] if id(holes) in drill_step else []

    def reads(step: Step, target: Part) -> bool:
        # a placement or joint that anchors on `target` (a port or face of it, or below it): it runs before a drill
        # of `target`, so a hole never moves what stands on it (matched holes spec §3); one anchored on matched
        # holes of `target` reads the drilled body, so it runs after its drill instead
        kind, what = step
        ref = what._placement.ref if kind == "place" else what.anchor if kind == "joint" else None
        if isinstance(ref, Port) and getattr(_drill_holes(ref), "_matched", None) is not None:
            return False
        if isinstance(ref, Port):
            owner = port_origin(ref).owner
            return owner is target or _below(target, owner)
        node = getattr(ref, "node", None)
        owner = getattr(node, "_owner", None)
        return owner is not None and (owner is target or _below(target, owner))

    def after_port(port: Port) -> list[Step]:
        child = moved_child(part, port)
        first = [placing[id(child)]] if child is not None and id(child) in placing else []
        if isinstance(port.ref, Facing):  # an outer face is found on the body as cut: after every cut on it, and
            first += cuts_of.get(id(port.ref.part), [])  # before its drills (matched holes §3), which come last
        return first + drilled_by(port)

    def after_frame(ref) -> list[Step]:
        if ref is None:
            return []
        if isinstance(ref, Port):
            return after_port(ref)
        if isinstance(ref, (Datum, DatumRef)):
            datum = ref.datum if isinstance(ref, DatumRef) else ref
            return [datum_step[id(datum)]] if id(datum) in datum_step else []
        if isinstance(ref, Ref) and isinstance(ref.node, Cut):
            return [cut_step[id(ref.node)]] if id(ref.node) in cut_step else []
        if isinstance(ref, MeetingFrame):  # a meeting's edge frame: after the meeting
            return [meeting_step[id(ref.meeting)]] if id(ref.meeting) in meeting_step else []
        if getattr(ref, "_aicad_clip_frame", False):  # W2: a clip's seat on its host: after the host is placed,
            return [placing[id(p)] for p in (ref.clip.host, _at_child(part, ref.clip.at))  # and its `at`'s part
                    if p is not None and id(p) in placing]
        return []

    def earlier_cuts(step: Step) -> list[Step]:
        # The cuts recorded on the same target before this one: cuts on one
        # target apply in recording order, so a placement on a later cut's
        # face (which pulls that cut ahead) never reads a body missing an
        # earlier cut (final review A1). A pocket, a tool placed on its floor
        # and a cut by that tool stay acyclic: the second cut comes after the
        # first both ways.
        same = cuts_of[id(step[1].target)]
        return same[:next(i for i, s in enumerate(same) if s is step)]

    def before(step: Step) -> list[Step]:
        kind, what = step
        if kind == "place":
            return after_frame(what._placement.ref)
        if kind == "datum":
            return [s for base in what._bases() for s in after_frame(base)]
        if kind == "meeting":  # after both parts are placed; it reads their own bodies, never a cut's
            return [placing[id(p)] for p in (what.a, what.b) if id(p) in placing]
        if kind == "cut":
            parts = [what.target, *what.parts]
            return ([placing[id(p)] for p in parts if id(p) in placing]
                    + [meeting_step[id(m)] for r in what.regions for m in r.meetings if id(m) in meeting_step]
                    + [s for tool in what.parts for s in cuts_of.get(id(tool), [])]
                    + earlier_cuts(step))
        if kind == "drill":  # after the placements of target and mates and what stands on the target (spec §3)
            target = what.target
            mates = [_drill_mate(m) for m in what.under]
            first = [placing[id(c)] for c in {id(c): c for c in map(holder, [target, *mates])}.values()
                     if id(c) in placing]
            first += [s for s in steps if s[0] in ("place", "joint") and _placed_child(part, s) is not holder(target)
                      and reads(s, target)]
            first += [drill_step[id(f)] for m in what.under if id(f := _drill_holes(m)) in drill_step]
            first += [s for mate in mates for s in cuts_of.get(id(holder(mate)), [])]
            # after every cut on the target, recorded before or after it: a drill goes into the part as the assembly
            # cuts it, so a face read off the cut body before the drills never misses a later pocket (review 2)
            return (first + cuts_of.get(id(target), [])
                    + [s for s in drills if s[1].target is target and s[1].order < what.order and s is not step])
        return after_frame(what.anchor)

    order: list[Step] = []
    done: set[int] = set()

    def visit(step: Step, chain: list[Step]) -> None:
        if id(step) in done:
            return
        if any(s is step for s in chain):
            loop = chain[next(i for i, s in enumerate(chain) if s is step):]
            if all(s[0] == "cut" for s in loop):
                text = " -> ".join(_step_name(part, s) for s in loop) + _order_hint(loop)
                raise ModelError(f"cut cycle: {text}", path=part.path, code="cut-cycle", source=_step_source(step))
            loop = loop + [step]
            what = "joint" if all(s[0] == "joint" for s in loop) else "placement"
            text = " -> ".join(_step_name(part, s) for s in loop) + _order_hint(loop)
            raise ModelError(f"{what} cycle: {text}", path=part.path, code="joint-cycle", source=_step_source(step))
        for dep in before(step):
            visit(dep, chain + [step])
        done.add(id(step))
        order.append(step)

    def _order_hint(loop: list[Step]) -> str:
        # two cuts on one target in the loop: the recording order is what closed it (round 2 of the final review)
        for target, same in cuts_of.items():
            mine = [s for s in same if any(s is t for t in loop)]
            if len(mine) >= 2:
                later, earlier = mine[-1][1], mine[0][1]
                return (f"; cuts on one target apply in recording order: record {later.path} before "
                        f"{earlier.path}")
        return ""

    for step in steps:
        visit(step, [])
    return order


def _below(ancestor: Part, part: Part) -> bool:
    p = part.owner
    while p is not None:
        if p is ancestor:
            return True
        p = p.owner
    return False


def _drill_holes(mate) -> object:
    """The `Holes` a drill's mate is (or one instance of), or a hole-pattern port stands on (forwarded or not), else
    the mate itself (a frame or datum port)."""
    from aicad.core.graph import FeatureInstance

    if isinstance(mate, Port):
        origin = port_origin(mate)
        return origin.ref if origin.kind == "pattern" and isinstance(origin.ref, Holes) else mate
    return mate.feature if isinstance(mate, FeatureInstance) else mate


def _drill_mate(mate) -> Part:
    """The part a drill's mate holes are on."""
    holes = _drill_holes(mate)
    return port_origin(holes).owner if isinstance(holes, Port) else holes.owner


def _placed_child(part: Part, step: Step) -> Part | None:
    """The child `step` moves, or None (an assembly datum or a cut)."""
    kind, what = step
    if kind == "place":
        return what
    if kind == "joint":
        return moved_child(part, what.moving)
    return None


def _step_name(part: Part, step: Step) -> str:
    """How a cycle message names `step`: the child it places, a datum's
    path, or a cut as `box.side cut by box.front`."""
    if step[0] == "cut":
        cut = step[1]
        return f"{cut.target.path} cut by {', '.join(t.path for t in cut.tools)}"
    if step[0] in ("meeting", "drill"):
        return str(step[1]) if step[0] == "drill" else step[1].path
    child = _placed_child(part, step)
    return child.path if child is not None else step[1].path


def _step_source(step: Step) -> str | None:
    kind, what = step
    return what._placement.source if kind == "place" else what._source


# The §4.3 placement records are pure (`aicad.tree`, which the recorded tree shares).
_placement_record = placement_record
_joint_record = joint_record


def _frame_in(built: Built, ref, owner) -> Frame:
    """The frame of `ref`, as `built` (a part being placed) stands now, in
    its own coordinates: its origin, one of its datums (already
    evaluated), one of its own faces, or a port (its face on the child,
    placed, that it belongs to). `owner` (a feature, a child, or the path
    of the child a joint places) names the step for errors."""
    if isinstance(ref, Port):
        return _port_frame(built, ref).frame
    if isinstance(ref, Ref):
        return built.frame_of(ref)
    if isinstance(ref, MeetingFrame):
        return edge_frame(built, ref)
    if getattr(ref, "_aicad_clip_frame", False):  # W2: a clip on its host's face (`kernel.clips.clip_frame`)
        from aicad.kernel.clips import clip_frame

        return clip_frame(built, ref)
    (dref,) = frame_refs(ref, "on", None)
    if isinstance(dref.datum, Origin):
        return WORLD
    frame = built.datums.get((dref.datum, dref.index))
    if frame is None:  # the dependency order rules this out
        raise ModelError(f"{owner} uses {dref}, which has no frame yet", path=str(owner), code="timeline-order")
    return frame


@dataclass(frozen=True)
class PortFrame:
    """A port's placed frame (`port_frame`) and, for a hole-pattern port,
    its hole centres as (u, v) points in that frame (None for any other
    port). The frame's axes and its point/axis methods read through
    (`pf.origin`, `pf.point()`), so a `PortFrame` stands in for its `Frame`."""

    frame: Frame
    points: list[tuple[float, float]] | None = None

    origin = property(lambda self: self.frame.origin)
    u = property(lambda self: self.frame.u)
    v = property(lambda self: self.frame.v)
    n = property(lambda self: self.frame.n)

    def point(self, du: float = 0.0, dv: float = 0.0, dn: float = 0.0):
        return self.frame.point(du, dv, dn)

    def ax2(self, du: float = 0.0, dv: float = 0.0, dn: float = 0.0):
        return self.frame.ax2(du, dv, dn)

    def ax3(self):
        return self.frame.ax3()

    def flipped(self) -> Frame:
        return self.frame.flipped()

    def turned(self, deg: float) -> Frame:
        return self.frame.turned(deg)


def placed_direction(node: Built, v) -> tuple:
    """A direction in `node`'s own axes (a slide's) in world axes, `node`'s placement applied (G2b): where gravity
    (the built root's -z) and placed ports are read."""
    if node.placement is None:
        return tuple(v)
    from OCP.gp import gp_Dir

    d = gp_Dir(*v).Transformed(node.placement)
    return d.X(), d.Y(), d.Z()


def port_frame(built: Built, port: Port) -> PortFrame:
    """The placed frame of `port` in `built`'s tree (spec §3.6): a face
    port's flat face frame (nominal, else centroid; a curved face is
    `not-planar`), a datum or frame port's datum frame (an origin's is its
    part's placement), a hole-pattern port's frame at the centroid of its
    hole centres, with the centres as points (`_pattern_frame`). A
    reference error (the port's face was consumed, split, ...) or a curved
    face is reported on the port itself: its path (`enc.case.rim: ...`) and
    the line that declared it."""
    try:
        if isinstance(port.ref, Facing):  # an outer face by its normal (step-by-step spec §2 A)
            from aicad.kernel.facing import facing_frame

            return PortFrame(facing_frame(built, port.ref))
        if port.kind == "pattern":
            return _pattern_frame(built, port)
        if not isinstance(port.ref, Ref):
            return PortFrame(built.frame_of(port.ref))
        ref = built.selected(port.ref)
        return PortFrame(_flat_frame(built.body_of(ref), built.faces(ref), ref, port, port._source))
    except ReferenceDiagnostic as err:
        raise err.for_consumer(port, port._source).with_traceback(err.__traceback__) from None


_PLANE_TOL = 1e-6  # mm: the drilled faces of one hole-pattern port share one plane within this


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _sub(a, b) -> tuple[float, float, float]:
    return tuple(x - y for x, y in zip(a, b))


def _level_text(frame: Frame, n) -> str:
    """Where a drilled face lies along the pattern's normal `n`, in the
    part's own axes: `z=8mm` along an axis, else `8mm along n`."""
    for i, axis in enumerate("xyz"):
        if abs(abs(n[i]) - 1) <= 1e-9:
            return f"{axis}={round(frame.origin[i], 6) + 0.0:g}mm"
    return f"{round(_dot(frame.origin, n), 6) + 0.0:g}mm along n"


def _pattern_frame(built: Built, port: Port) -> PortFrame:
    """A hole-pattern port's frame (spec §3.6), computed on its part's body
    as modelled and then placed as the part is: at the centroid of the
    hole centres on the drilled plane, with the first drilled face's n and
    the u and v of the pattern's layout frame (`_layout_frame`: the
    `.on()` target the drilled instances were laid out on, never an
    instance's own turned face), the hole centres as (u, v) points. With `port.face` the frame
    moves to that face's plane (the centroid projected onto it) and takes
    its u, v and n. `bad-port` when the drilled faces do not share one
    plane, or `face=` is not one planar face parallel to them that the
    holes pass through."""
    holes: Holes = port.ref
    owner = built.owner_of(holes.wall)
    local = owner.local_body
    path, source = str(port), port._source

    def bad(message: str) -> ModelError:
        return ModelError(message, path=path, code="bad-port", source=source)

    if local is None:
        raise ModelError(f"{owner.part.path} has no body", path=path, code="needs-body", source=source)
    frames = _drilled(owner, holes)
    first = frames[0][1]
    n = first.n
    levels: dict[float, tuple] = {}
    for ref, frame in frames:
        if _dot(frame.n, n) < 1 - 1e-9 or abs(_dot(_sub(frame.origin, first.origin), n)) > _PLANE_TOL:
            where = ", ".join(f"{r} at {_level_text(f, n)}" if _dot(f.n, n) >= 1 - 1e-9 else f"{r} facing {_shown(f.n)}"
                              for r, f in [frames[0], (ref, frame)])
            raise bad(f"the holes of {holes.path} are not on one plane ({where})")
    centres = [frame.point(u, v) for _, frame in frames for u, v in hole_offsets(holes, frame)]
    centre = tuple(sum(c[i] for c in centres) / len(centres) for i in range(3))
    layout = _layout_frame(owner, frames[0][0], first) if holes.pattern else first
    frame = Frame(centre, layout.u, layout.v, n)
    if port.face is not None:
        frame = _pattern_face(owner, port, holes, centres, n, bad)
    points = [(_dot(_sub(c, frame.origin), frame.u), _dot(_sub(c, frame.origin), frame.v)) for c in centres]
    if owner.placement is not None:
        frame = frame.transformed(owner.placement)
    return PortFrame(frame, points)


def drilled_frames(owner: Built, holes: Holes) -> list[Frame]:
    """The frame each instance of `holes` was drilled on (`holes.faces`, in order: a pattern's instance i is the
    i-th), in its part's own frame, as the cut found it (`Built.drilled`, recorded by `_apply`): each hole's centre
    is `frame.point(u, v)`, its axis -n. Never the face as the finished body has it: a derived face (a pocket's
    side) has no nominal frame and anchors at its centroid, which the holes themselves move (M6a frames fix). The
    hole checks, `screw_fits` and the hole-pattern ports read it. A `Holes` its part never cut (a hand-built
    `Built`) is `not-measurable`."""
    keys = [(holes, i) for i in range(len(holes.faces))] if holes.pattern else [(holes, None)]
    missing = [key for key in keys if key not in owner.drilled]
    if missing:
        raise ModelError(f"{holes.path} was not drilled in {owner.part.path}'s build", path=holes.path,
                         code="not-measurable", source=holes._source)
    return [owner.drilled[key] for key in keys]


def _drilled(owner: Built, holes: Holes) -> list[tuple[Ref, Frame]]:
    """`(ref, frame)` of each face `holes` is drilled through: the ref as `owner` selects it, the frame as the cut
    drilled it (`drilled_frames`); a datum's ref is None (D1: it has no face)."""
    frames = drilled_frames(owner, holes)
    if not holes.faces and holes.__dict__.get("_matched") is not None:  # a drill() on a face no one tag names alone
        return [(None, frame) for frame in frames]
    return list(zip((None if isinstance(face, (Datum, DatumRef)) else owner.selected(face) for face in holes.faces),
                    frames))


def _layout_frame(owner: Built, ref: Ref | None, frame: Frame) -> Frame:
    """The axes a hole-pattern port takes from its first drilled face `ref`
    (its flat frame `frame`), as modelled: the frame of the ref the face's
    pattern was laid out on (M2 decision, 2026-09-29; spec §3.6), never an
    instance's own turned face. `ref` a placed end (`end`, or `start`
    facing the other way) of a pattern instance with a nominal frame: that
    frame turned back by the instance's turn (the `.on()` turn plus its
    pose's), which is the `.on()` target's frame (a target pattern's is
    instance i's target, itself followed back when it is an instance's
    placed end). Anything else keeps its own frame. The result faces as
    `frame` does; only u and v change."""
    local = owner.local_body
    if ref is None or local is None or ref.tag not in local.frames:  # a datum's frame (ref None) is its own
        return frame
    return _unturned(owner, ref, frame, depth=0)


def _unturned(owner: Built, ref: Ref, frame: Frame, depth: int) -> Frame:
    node = ref.node
    placement = getattr(node, "placement", None)
    role = ref.tag.role  # an alias (`top`) as its canonical role
    if (ref.index is None or role not in ("end", "start") or not isinstance(placement, Placement)
            or placement.count is None or ref.index >= placement.count or depth > 16):
        return frame
    flip = role == "start"  # a start is its placement frame flipped()
    _, own = placement.instances()[ref.index]
    base = (frame.flipped() if flip else frame).turned(-own.turn)
    if placement.targets is not None and isinstance(own.ref, Ref):
        try:
            target = owner.selected(own.ref)
        except (AicadError, ReferenceDiagnostic):
            target = None
        if target is not None and target.tag.role in ("end", "start"):
            # the target's frame is `base` (an end) or `base` flipped (a start)
            start = target.tag.role == "start"
            back = _unturned(owner, target, base.flipped() if start else base, depth + 1)
            base = back.flipped() if start else back
    return base.flipped() if flip else base


def _pattern_face(owner: Built, port: Port, holes: Holes, centres: list, n, bad) -> Frame:
    """The frame of a hole-pattern port's `face=` (as modelled): that
    face's nominal u, v and n at the centres' centroid projected onto it.
    The face must be one planar face, parallel to the drilled plane, with
    every hole passing through it (`bad-port`)."""
    local = owner.local_body
    what = f"face= {port.face}"
    try:
        ref = owner.selected(port.face)
        faces = resolve(local.table, ref.tag)
    except ReferenceDiagnostic as err:
        raise bad(f"{what} is not one face of {owner.part.path}: {err.message}") from None
    if len(faces) != 1:
        raise bad(f"{what} must be one planar face, got {len(faces)} faces")
    face = faces.one().face
    if not is_planar(face):
        raise bad(f"{what} is curved; it must be a planar face parallel to the drilled plane")
    frame = _flat_frame(local, faces, ref, port, port._source)
    if abs(abs(_dot(frame.n, n)) - 1) > 1e-9:
        raise bad(f"{what} is not parallel to the drilled plane of {holes.path} (its normal is {_shown(frame.n)}, "
                  f"the holes' {_shown(n)})")
    projected = [_sub(c, tuple(_dot(_sub(c, frame.origin), frame.n) * x for x in frame.n)) for c in centres]
    try:
        walls = list(resolve(local.table, holes.wall.tag))
    except ReferenceDiagnostic:
        walls = []
    try:
        from aicad.kernel.holes import cut_radius

        radius = cut_radius(holes, owner.part, active_profile())  # as cut: a printed spec hole is wider
        missed = [i for i, p in enumerate(projected) if not pierced_at(face, walls, p, radius)]
    except Exception as err:  # an OCCT failure is a kernel error, not a verdict on the face
        raise KernelOpError(port, f"could not tell whether the holes of {holes.path} pass through {port.face}: "
                                  f"{type(err).__name__}: {err}", code="feature-failed",
                            source=port._source) from err
    if missed:
        raise bad(f"the holes of {holes.path} do not pass through {port.face} (hole {missed[0]} of "
                  f"{len(projected)} does not)")
    centre = tuple(sum(p[i] for p in projected) / len(projected) for i in range(3))
    return Frame(centre, frame.u, frame.v, frame.n)


def _any_turn(built: "Built", part: Part, j: Joint, names: tuple, anchor: "PortFrame",
              moving: "PortFrame") -> str:
    """The `ambiguous-joint` of two single holes, naming the fix (R1 batch 9, router after-probe b: "join at any turn;
    say which" named none): `turn=`; a T-nut jointed to a clearance hole lands on the screw's head side, so it also
    names `flip=True` and the offset that sets its top on the far face (the thickness at the hole of the part that
    holds the holes, as modelled, through any sub-assembly that exports them), at the turn that lays its length along
    the slot (`_nut_turn`)."""
    flip = ", flip=True" if j.flip else ""
    text = (f"{names[0]} and {names[1]} join at any turn (one hole each: the part may spin about it); say which with "
            f"turn=, as joint(self.{names[0]}, self.{names[1]}, turn=0*deg{flip})")
    holes, child = j.anchor.ref, moved_child(part, j.anchor)
    if (not has(j.moving.owner, "slot-nut") or child is None or not isinstance(holes, Holes)
            or holes.spec is None or holes.spec.purpose != "clearance"):
        return text
    from aicad.kernel.hole_checks import hole_axes, through_depth_of

    try:
        # review of batch 9 F1: the Built that holds the holes (a sub-assembly's bracket), not the child that moves
        owner = built.children[child.name].owner_of(holes.wall)
        t = through_depth_of(owner, holes, active_profile())
        axis = hole_axes(owner, holes)[0] if t is not None else None
    except AicadError:
        return text
    if t is None:
        return text
    t = round(t, 3) + 0.0
    nut = built.children[moved_child(part, j.moving).name]
    far = tuple(p + (t + 1.0) * d for p, d in zip(axis.point, axis.direction))  # 1mm into the nut, past the face
    turn, why = _nut_turn(built, part, owner, nut, owner.to_world(far), anchor.frame, moving.frame)
    return (f"{text}; a T-nut under a clearance hole sits past its far face: joint(self.{names[0]}, self.{names[1]}, "
            f"offset=(0*mm, 0*mm, -{t:g}*mm), turn={turn}*deg, flip=True) sets its top there ({t:g}mm: "
            f"{owner.part.path} at the hole, as modelled), {why}")


def _nut_turn(built: "Built", part: Part, owner: "Built", nut: "Built", point, anchor: Frame,
              moving: Frame) -> tuple[int, str]:
    """`(turn, why)`: the turn (0 or 90deg) of a T-nut's hole-to-hole joint that lays its length (its y) along the
    slot (review of batch 9 F1: 0deg alone put it across the slot of a bracket turned 90deg). The slot's direction is
    the axis of the extrusion `point` (just past the hole's far face, in `built`'s frame) is in, among the parts
    already where they go; else, a guess, a `Bracket`'s width (where a bracket jointed face to slot at turn=0 has
    the slot); else 0deg, said to be one."""
    from OCP.gp import gp_Vec


    def along(node: "Built", v) -> tuple:
        w = gp_Vec(*v) if node.placement is None else gp_Vec(*v).Transformed(node.placement)
        return w.X(), w.Y(), w.Z()

    def nodes(node: "Built"):
        yield node
        for c in node.children.values():
            yield from nodes(c)

    # a child a later step still places is not where it goes yet (the nut itself among them)
    placed = [what if kind == "place" else moved_child(part, what.moving)
              for kind, what in _placement_order(part) if kind in ("place", "joint")]
    later = {c.name for c in placed if c is not None} - set(built.placed_by)
    profile = None
    for name, c in built.children.items():
        if name in later:
            continue
        for node in nodes(c):
            if has(node.part, "slotted"):
                x, y, z = node.to_local(point)
                s = node.part.spec
                if abs(x) <= s.w.value / 2 and abs(y) <= s.h.value / 2 and 0 <= z <= node.part.length.value:
                    profile = node
                    break
        if profile is not None:
            break
    if profile is not None:
        slot = along(profile, (0, 0, 1))
    elif has(owner.part, "bracket"):
        slot = along(owner, (0, 1, 0))
    else:
        return 0, ("at the turn that lays its length along the slot (a guess: no profile is under the hole; if "
                   "no_interference finds the nut in the profile, turn=90*deg)")
    nut_y = along(nut, (0, 1, 0))

    def fit(turn: int) -> float:
        w = gp_Vec(*nut_y).Transformed(joint_transform(anchor, moving, (0.0, 0.0, 0.0), float(turn), True))
        return abs(_dot((w.X(), w.Y(), w.Z()), slot))

    turn = max((0, 90), key=fit)
    if profile is not None:
        return turn, f"its length along {profile.part.path}'s slot"
    return turn, (f"its length along {owner.part.path}'s width (a guess: no profile is under the hole; if "
                  f"no_interference finds the nut in the profile, turn={90 - turn}*deg)")


def _pattern_turn(part: Part, j: Joint, anchor: PortFrame, moving: PortFrame,
                  built: "Built | None" = None) -> float:
    """The turn a pattern joint applies (spec §3.6): `turn=` when the moving
    holes land on the anchor holes at it, else `port-mismatch`; without
    `turn=` the one candidate turn, or `ambiguous-joint` when several fit.
    No fitting turn at all is `port-mismatch`, naming both patterns, or,
    when they fit only facing the other way, saying they are mirror
    images (use the other face, or the other `flip`)."""
    a, m = anchor.points, facing_points(moving.points, j.flip)
    names = relative_name(part, j.anchor), relative_name(part, j.moving)
    given = getattr(j, "_turn_given", True)

    where = {"path": part.path, "source": j._source}
    if any_turn(a, m):
        if not given:
            text = (_any_turn(built, part, j, names, anchor, moving) if built is not None else
                    f"{names[0]} and {names[1]} join at any turn; say which with turn=")
            raise ModelError(text, code="ambiguous-joint", **where)
        return j.turn
    if given and turn_fits(a, m, j.turn):  # a given turn is checked directly, first
        return j.turn
    turns = candidate_turns(a, m)
    if not turns and candidate_turns(a, facing_points(moving.points, not j.flip)):
        # the patterns match only facing the other way: the same spacing, mirrored
        other = "flip=False" if j.flip else "flip=True"
        raise ModelError(f"{names[0]} and {names[1]} are mirror images of each other ({spacing_text(anchor.points)}): "
                         f"port {names[1]} on the other face (face=) or joint them with {other}",
                         code="port-mismatch", **where)
    if not turns:
        raise ModelError(f"{names[0]}: {spacing_text(anchor.points)}; {names[1]}: {spacing_text(moving.points)}",
                         code="port-mismatch", **where)
    if given:
        raise ModelError(
            f"{names[0]} and {names[1]} do not join at {turn_text(j.turn)}; they join at {turns_text(turns)}",
            code="port-mismatch", **where,
        )
    if len(turns) > 1:
        raise ModelError(f"{names[0]} and {names[1]} join at {turns_text(turns)}; say which", code="ambiguous-joint",
                         **where)
    return turns[0]


_port_frame = port_frame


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
    """`part`'s own features, run in timeline order: its local body, the
    frames of its datums, each computed when the timeline reaches it, and
    the boxes of each feature's tools (`ops.tool_boxes`)."""
    body = None
    datums: dict[tuple[Datum, int | None], Frame] = {}
    roles: dict = {}
    notes: list = []
    tools: dict = {}
    drilled: dict = {}
    points: dict = {}
    hook = on_feature.get()
    token = tool_boxes.set(tools)
    points_token = resolved_points.set(points)
    try:
        for feature in part.features:
            if isinstance(part, Assembly):
                continue  # only datums, evaluated with the placements (`evaluate`), as one may use a child's port
            if feature.__dict__.get("_matched") is not None:
                continue  # a drill() of its assembly's, cut there after the placements (matched holes spec §3)
            if hook is not None:
                hook(feature)
            try:
                if isinstance(feature, Datum):
                    frames = datum_frames(feature, lambda ref: _local_frame(body, datums, ref, feature, roles))
                    datums.update(zip(((feature, i) for i in datum_keys(feature)), frames))
                else:
                    with span(f"feature.{type(feature).__name__}"):
                        body = _apply(feature, body, datums, roles, notes, drilled)
                    with span("feature.bookkeeping"):
                        if body is not None:
                            body = drop_tilted_frames(body, _is_draft_tag)  # a later cut can leave one stale
                        record_roles(roles, body, feature)
            except ReferenceDiagnostic as err:
                raise err.for_consumer(feature).with_traceback(err.__traceback__) from None
    finally:
        tool_boxes.reset(token)
        resolved_points.reset(points_token)
    ported = {id(port.ref.node) for port in part.ports.values()
              if port.via is None and port.kind == "face" and getattr(port.ref, "node", None) is not None}
    return LocalBody(body, datums, roles, tuple(notes), _shared_tool_solids(body, tools, ported), drilled,
                     {f: tuple((p, *uv) for p, uv in d.items()) for f, d in points.items()})


def _shared_tool_solids(body: TaggedShape | None, tools: dict, ported: set = frozenset()) -> dict:
    """`tools` with a tool's solid (`ToolBox.solid`) kept only where
    `bbox()` can clip to it: for a `(feature, index)` some face of the
    final `body` carries together with a tag of another feature or instance
    that has tools (what `measure_expr._contribution` calls shared). The
    others keep just their box, so neither memory nor the cache holds a
    solid nothing will clip to (harden 3). A feature whose face carries a
    face port (`ported`: the features' ids) keeps its solids too: the
    `port-obstructed` lint grids the port's face on the tool's own outline
    (a round pocket's floor is its circle, not its box; M2d Task 5 fix
    round 1)."""
    if not any(box.solid is not None for boxes in tools.values() for box in boxes):
        return tools
    solid = {feature for feature, _ in tools}
    shared: set = {key for key in tools if id(key[0]) in ported}
    for tags in ([] if body is None else body.table.faces.values()):
        keys = {(t.feature, t.index) for t in tags if t.feature in solid}
        if len(keys) > 1:
            shared |= keys
    return {key: boxes if key in shared else tuple(ToolBox(box) for box in boxes) for key, boxes in tools.items()}


# M6c Task 3b: within one build, the parts of one cache key share their local body's shapes (one `TShape`,
# each placed by its own location); False gives each its own copy, as before (what the tests compare with). Every
# mesher works on a copy, every boolean that only reads a body runs non-destructive (`kernel.nondestructive`,
# OCCT-082), and an assembly Cut, whose `ops._cut` runs destructive, cuts copies of its target and tools
# (`boolean._owned`), so nothing a later step does changes a shared shape.
SHARE_INSTANCES = True


def shared_bodies(memo: dict | None) -> dict | None:
    """The build's shared local bodies (`serialize.share_local`), kept in
    its `memo` under `("shared", key)` slots, or None when not sharing."""
    return memo if SHARE_INSTANCES else None


def _cached_body(part: Part, cache, stats: dict | None, memo: dict) -> tuple[LocalBody, str | None]:
    """`part`'s local body and datum frames from `cache` if its key hits,
    else evaluated and stored. Records `part.path` in `stats["hits"]` or `stats["misses"]`
    (a miss before its body is evaluated, so a failing part is listed).

    The key uses the profile `part` was recorded under; a part recorded
    under another profile than the active one is evaluated, never cached.
    A miss returns its frames pruned as a hit's are, so both look alike.
    A part whose inputs changed in place after it was recorded, or whose
    external state or class data is not plain data (`cache.unkeyable`), is
    not cached either; it is listed in `stats["uncacheable"]` as `(part,
    reason)`, the reason None for an in-place change. Returns the local
    body and the key it was looked up under (None: not cached), which a cut
    of the part extends (`kernel.boolean.apply_cut`).

    The first part of a key in a build (a hit or a miss) is kept in `memo`
    (`shared_bodies`); each later one is a hit that resolves its tags
    against its own graph and shares that body's shapes, with no BRep read
    (M6c Task 3b)."""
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
            with span("cache.key"):
                key = cache.key(part, recorded, memo)
    shared = shared_bodies(memo) if key is not None else None
    with span("cache.load"):
        local = shared_local(shared, ("shared", key), graph_paths(part)[1]) if shared is not None else None
        hit = local is not None
        if not hit:
            hit, local = cache.load(part, key) if key is not None else (False, None)
    # Listed before its own body runs, so a part whose body fails is a miss.
    if stats is not None:
        stats["hits" if hit else "misses"].append(part.path)
    if not hit:
        local = _own_body(part)
        if local.body is not None:
            local = LocalBody(prune_frames(local.body), local.datums, local.roles, local.notes, local.tools,
                              local.drilled, local.points)
        if key is not None:
            with span("cache.store"):
                cache.store(part, key, local)
    if shared is not None and ("shared", key) not in shared:
        share_local(shared, ("shared", key), local, graph_paths(part)[0])
    return local, key


def evaluate(part: Part, cache=None, *, stats: dict | None = None, _memo: dict | None = None) -> Built:
    """Evaluate `part` and its descendants. With a `cache` (an
    `aicad.cache.BuildCache`), each part whose key hits takes its local body
    from the cache instead of running its features; `stats` (a dict of
    `"hits"`/`"misses"` lists) then receives each part's path. Placements
    and joints are always re-applied.

    A part pattern's instances (`posts[0]` ...) are ordinary children, each
    placed by its own single-frame placement (its pose or target, set when
    the pattern was assigned). They share one class and one set of params,
    so their cache keys are equal (key material holds no path): with a
    cache the first instance is a miss and the rest are hits in the same
    build, so the body is built once and placed N times. Without a cache
    each instance's body is evaluated."""
    part.record()
    hook = on_part.get()
    if hook is not None:
        hook(part)
    key = None
    if cache is None:
        local = _own_body(part)
    else:
        _memo = {} if _memo is None else _memo
        local, key = _cached_body(part, cache, stats, _memo)
    built = Built(part, local.body, datums=dict(local.datums), roles=dict(local.roles), notes=tuple(local.notes),
                  tools=dict(local.tools), key=key, drilled=dict(local.drilled),
                  points=dict(local.points))
    for name, child in part.children.items():
        built.children[name] = evaluate(child) if cache is None else evaluate(child, cache, stats=stats, _memo=_memo)
    for kind, what in _placement_order(part):
        if kind == "meeting":
            _meeting_step(built, what)
        elif kind == "cut":
            with span("feature.Cut(assembly)"):
                _cut_step(built, what, cache, stats, shared_bodies(_memo))
        elif kind == "drill":  # matched holes spec §3
            from aicad.kernel.drill import drill_step

            with span("feature.Holes(drill)"):
                drill_step(built, what, cache, stats)
        elif kind == "place":
            placement = what._placement
            target = WORLD if placement.ref is None else _frame_in(built, placement.ref, what)
            offset = placement.offset
            if placement.point is not None:  # L1: xyz in the assembly's axes
                face = str(placement.ref) if placement.ref is not None else str(part.origin)
                u, v = uv_of(placement.point, target, face, what.path)
                offset = (offset[0] + u, offset[1] + v)
            target = target.placed(offset, placement.lift, placement.turn, placement.axes)
            built.children[what.name] = built.children[what.name].moved(placement_transform(target))
            record = _placement_record(placement)
            if placement.point is not None:
                record = {**record, "point": str(placement.point), "offset": [_q(offset[0]), _q(offset[1])]}
            built.placed_by[what.name] = record
        elif kind == "datum":
            if hook_feature := on_feature.get():
                hook_feature(what)
            frames = datum_frames(what, lambda ref: _frame_in(built, ref, what))
            built.datums.update(zip(((what, i) for i in datum_keys(what)), frames))
        else:
            moving_child = moved_child(part, what.moving)
            moving_built = built.children[moving_child.name]
            turn = what.turn
            if what.moving.kind == "pattern":  # the anchor is a pattern port too (`joint()` checks)
                anchor_port = port_frame(built, what.anchor)
                moving = port_frame(moving_built, what.moving)
                turn = _pattern_turn(part, what, anchor_port, moving, built)
                anchor = anchor_port.frame
            else:
                anchor = _frame_in(built, what.anchor, moving_child.path)  # an error names the child it places
                moving = port_frame(moving_built, what.moving)
            offset = what.offset
            point = getattr(what, "_point", None)
            if point is not None:  # attach(at=): a point in the axes of the part the anchor belongs to
                host = moved_child(part, what.anchor) if isinstance(what.anchor, Port) else None
                local = anchor
                if host is not None and built.children[host.name].placement is not None:
                    local = anchor.transformed(built.children[host.name].placement.Inverted())
                u, v = uv_of(point, local, str(what.anchor), moving_child.path)
                offset = (offset[0] + u, offset[1] + v, offset[2])
            trsf = joint_transform(anchor, moving.frame, offset, turn, what.flip)
            built.children[moving_child.name] = moving_built.moved(trsf)
            built.placed_by[moving_child.name] = _joint_record(what, turn)
            if point is not None:
                built.placed_by[moving_child.name] = {**built.placed_by[moving_child.name], "point": str(point),
                                                      "offset": [_q(c) for c in offset]}
    _belt_steps(part, built)
    return built


def _belt_steps(part: Part, built: Built) -> None:
    """G2b: give each child `mech.Belt` its band, once every other child is placed (`kernel.belts.band_step`); a
    belt in a Part that is not an Assembly is `bad-belt`. W1: a `Cable` its body (`kernel.cables.cable_step`); its
    sheaths after every cable (`kernel.sheaths.wiring_steps`)."""
    belts = [c for c in part.children.values() if getattr(type(c), "solved_by_owner", False)]
    if not belts:
        return
    from aicad.kernel.belts import band_step
    from aicad.kernel.cables import is_cable
    from aicad.kernel.sheaths import wiring_steps
    from aicad.kits.mech.belt import BeltError
    from aicad.parts.cables import CableError
    from aicad.parts.sheaths import is_sheath

    cables, sheaths = [], []
    for belt in belts:
        if is_sheath(belt):  # sheaths spec §1: drawn after every cable it holds
            sheaths.append(belt)
            continue
        if not isinstance(part, Assembly):
            error = CableError if is_cable(belt) else BeltError
            raise error(f"{belt.path} belongs in an Assembly's build(), beside the parts it "
                        f"{'runs between' if is_cable(belt) else 'wraps'}", source=belt.source)
        if is_cable(belt):
            cables.append(belt)
        else:
            band_step(built, belt)
    if cables:
        wiring_steps(built, cables, sheaths)


def _cut_step(built: Built, cut: Cut, cache, stats: dict | None, shared: dict | None = None) -> None:
    """Apply `cut` (`kernel.boolean.apply_cut`), reported to `on_feature`
    first, so a crash inside OpenCascade names it."""
    hook = on_feature.get()
    if hook is not None:
        hook(cut)
    apply_cut(built, cut, cache, stats, shared)


def _meeting_step(built: Built, meeting: Meeting) -> None:
    """Evaluate `meeting` and run its rule (`kernel.boolean.evaluate_meeting`),
    reported to `on_feature` first."""
    hook = on_feature.get()
    if hook is not None:
        hook(meeting)
    evaluate_meeting(built, meeting)
