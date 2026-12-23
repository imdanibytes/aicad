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
import time
from dataclasses import dataclass, field, replace

from OCP.gp import gp_Pnt, gp_Trsf

from aicad.core.boolean import Cut, Meeting, MeetingFrame
from aicad.core.datums import Datum, DatumRef, FrameRef, Origin, frame_refs
from aicad.core.features import (
    Extrude, Holes,
)
from aicad.core.graph import FeatureInstance, ModelError, Ref, SelectorRef
from aicad.core.placement import Placement, instances
from aicad.core.part import Assembly, Joint, Part, Port, moved_child, port_origin
from aicad.core.part_class import Facing, relative_name
from aicad.core.relations import below, end_part
from aicad.kernel.datums import datum_frames, datum_keys
from aicad.kernel.faces import is_planar, pierced_at
from aicad.kernel.frames import (
    WORLD, Frame, any_turn, candidate_turns, facing_points, joint_transform, placement_transform,
    spacing_text, turn_fits, turn_text, turns_text,
)
from aicad.core.multibody import home_of
from aicad.kernel.points import hole_offsets, resolved_points, uv_of
from aicad.kernel.rests import rest_step
from aicad.kernel.ops import compound, moved
from aicad.kernel.op_guards import kernel_faults_of
from aicad.run_context import tool_boxes
from aicad.kernel.boolean import apply_cut, edge_frame, evaluate_meeting
from aicad.kernel.serialize import graph_paths, prune_frames, share_local, shared_local
from aicad.kernel.tagged import KernelOpError, LocalBody, SavedStep, TaggedShape, ToolBox, drop_tilted_frames
from aicad.errors import AicadError
from aicad.kit import outside
from aicad.profile import active_profile, gives, recording_reads
from aicad.refs.faceset import (
    FaceSet, ReferenceDiagnostic, resolve,
)
from aicad.timing import span
from aicad.tree import _q, joint_record, placement_record
from aicad.traits import capable, has
from aicad.core.vec import dot as _dot
from aicad.core.vec import sub as _sub
from .feature_apply import (
    _apply, _choose, _flat_frame, _is_draft_tag, _local_frame, _shown, _unplaced, _why_no_face, concrete_ref,
    cut_direction, record_roles,
)
from aicad.run_context import on_part, on_feature, part_pending, part_timed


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
    # the part's effective cache key: its own part key, or the key of the last cut applied to it
    key: str | None = None
    # the part's own body and key, as its build() made them, before any cut of its assembly: what a
    # meeting reads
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
    # W1: each `rests()` relation this assembly solved, its contacts in this part's own frame
    # (`kernel.rests.Contacts`, by the relation; `Related.contacts` reads them placed)
    rested: dict = field(default_factory=dict)
    # where its assembly put it, in the assembly's own frame (None: where it was modelled): what `placement` was before
    # the assembly was placed in turn, so the same to the last bit wherever that stands (`aicad.check_cache`)
    within: gp_Trsf | None = None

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

    def relations(self) -> list:
        """Every relation of this tree, declared and found, resolved to placed geometry, made once
        (`aicad.kernel.related.relations`; `between` and `of_kind` filter them)."""
        from aicad.kernel.related import relations

        return relations(self)

    def moved(self, trsf) -> "Built":
        """This subtree moved by `trsf` in its assembly's frame; every `local_body` stays as modelled."""
        return replace(self._carried(trsf), within=trsf if self.within is None else trsf.Multiplied(self.within))

    def _carried(self, trsf) -> "Built":
        """This subtree as its assembly carries it along: moved by `trsf`, in the same place `within` it."""
        return Built(
            self.part,
            moved(self.body, trsf) if self.body is not None else None,
            {name: child._carried(trsf) for name, child in self.children.items()},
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
            self.rested,  # W1: kept in this part's own frame, read through `placement`
            self.within,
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


# --- scoped selectors (spec §3.4, §5.2) ----------------------------------------------------------------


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


# One step of placing a part's children (`_placement_order`): `("place",
# child)` for a child placed by `.at()`/`.on()`, `("datum", datum)` for an
# assembly's datum, `("joint", joint)` for a joint (or a deprecated mate),
# `("cut", cut)` for an assembly's cut, `("meeting", meeting)`
# for an assembly's meeting.
Step = tuple[str, object]


def _at_child(part: Part, at) -> Part | None:
    """The direct child of `part` whose placement moves a clip's `at`: a frame port's part, or a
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
    declaration order. A cut runs after the placements of its
    target and its tools, after every cut applied to its tools and after
    the cuts recorded on its target before it (cuts on one target apply in
    recording order); a placement, joint or datum that uses a cut's faces
    runs after that cut.
    A meeting runs after the placements of its two parts and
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
        steps += [("rest", r) for r in part.__dict__.get("_rests", ())]  # W1: after the .at() it starts from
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
            return owner is target or below(target, owner)
        node = getattr(ref, "node", None)
        owner = getattr(node, "_owner", None)
        return owner is not None and (owner is target or below(target, owner))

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
        # earlier cut. A pocket, a tool placed on its floor
        # and a cut by that tool stay acyclic: the second cut comes after the
        # first both ways.
        same = cuts_of[id(step[1].target)]
        return same[:next(i for i, s in enumerate(same) if s is step)]

    def before(step: Step) -> list[Step]:
        kind, what = step
        if kind == "place":
            return after_frame(what._placement.ref)
        if kind == "rest":  # after its own start, and after every part holding a support is placed (or rested), cut
            start = [s for s in steps if s[0] == "place" and s[1] is what.part]  # and drilled (a matched hole into it)
            held = {id(c): c for g in what.groups for c in [holder(end_part(e)) for e in g] if c is not None}
            return start + [placing[i] for i in held if i in placing] + [
                s for c in held.values() for s in cuts_of.get(id(c), [])] + [
                s for s in drills if id(holder(s[1].target)) in held]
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
            # cuts it, so a face read off the cut body before the drills never misses a later pocket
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
            if any(s[0] == "rest" for s in loop):  # W1: parts resting on each other in a ring
                raise ModelError(f"rests() cycle: {text}: a part rests on parts placed before it, never on itself "
                                 f"through others", path=part.path, code="bad-relation", source=_step_source(step))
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


def _drill_holes(mate) -> object:
    """The `Holes` a drill's mate is (or one instance of), or a hole-pattern port stands on (forwarded or not), else
    the mate itself (a frame or datum port)."""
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
    if kind == "rest":
        return what.part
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
        from aicad.cables.kernel.clip_bodies import clip_frame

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
        from aicad.hole.kernel.holes import cut_radius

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
    """The `ambiguous-joint` of two single holes, naming the fix ("join at any turn;
    say which" named none): `turn=`; a T-nut jointed to a clearance hole lands on the screw's head side, so it also
    names `flip=True` and the offset that sets its top on the far face (the thickness at the hole of the part that
    holds the holes, as modelled, through any sub-assembly that exports them), at the turn that lays its length along
    the slot (`_nut_turn`)."""
    flip = ", flip=True" if j.flip else ""
    text = (f"{names[0]} and {names[1]} join at any turn (one hole each: the part may spin about it); say which with "
            f"turn=, as joint(self.{names[0]}, self.{names[1]}, turn=0*deg{flip})")
    holes, child = j.anchor.ref, moved_child(part, j.anchor)
    if (not capable(j.moving.owner, "slot-clamp") or child is None or not isinstance(holes, Holes)
            or holes.spec is None or holes.spec.purpose != "clearance"):
        return text
    from aicad.hole.kernel.hole_checks import hole_axes, through_depth_of

    try:
        # the Built that holds the holes (a sub-assembly's bracket), not the child that moves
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
    slot (0deg alone put it across the slot of a bracket turned 90deg). The slot's direction is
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
            if capable(node.part, "t-slot"):
                x, y, z = node.to_local(point)
                s = node.part.spec
                if abs(x) <= s.w.value / 2 and abs(y) <= s.h.value / 2 and 0 <= z <= node.part.length.value:
                    profile = node
                    break
        if profile is not None:
            break
    if profile is not None:
        slot = along(profile, (0, 0, 1))
    elif capable(owner.part, "slot-bracket"):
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


def _own_body(part: Part, timeline=None, until=None) -> LocalBody | SavedStep:
    """`part`'s own features, run in timeline order: its local body, the
    frames of its datums, each computed when the timeline reaches it, and
    the boxes of each feature's tools (`ops.tool_boxes`). With a `timeline`
    (`kernel.steps.Timeline`), from the last step it has saved; `until` a
    feature, the `SavedStep` once that one was done (`kernel.steps.body_after`)."""
    body = None  # the part's body
    apart: dict = {}  # the bodies beside it, by the feature each started with (`aicad.core.multibody`)
    homes: dict = {}  # which of them each feature went into (None: the part's)
    datums: dict[tuple[Datum, int | None], Frame] = {}
    roles: dict = {}
    notes: list = []
    tools: dict = {}
    drilled: dict = {}
    points: dict = {}
    start = timeline.resume() if timeline is not None else None
    if start is not None:
        was = start.local
        body, notes = was.body, list(was.notes)
        for mine, saved in ((datums, was.datums), (roles, was.roles), (tools, was.tools), (drilled, was.drilled),
                            (apart, start.apart), (homes, start.homes)):
            mine.update(saved)
        points.update({f: {p: uv for p, *uv in rows} for f, rows in was.points.items()})

    def step() -> SavedStep:
        return SavedStep(LocalBody(body, datums, roles, tuple(notes), tools, drilled,
                                   {f: tuple((p, *uv) for p, uv in d.items()) for f, d in points.items()}), apart, homes)

    hook = on_feature.get()
    token = tool_boxes.set(tools)
    points_token = resolved_points.set(points)
    try:
        for n, feature in enumerate(part.features, start=1):
            if timeline is not None and n <= timeline.resumed:
                if feature is until:
                    break
                continue
            if isinstance(part, Assembly):
                continue  # only datums, evaluated with the placements (`evaluate`), as one may use a child's port
            if feature.__dict__.get("_matched") is not None:
                continue  # a drill() of its assembly's, cut there after the placements (matched holes spec §3)
            if hook is not None:
                hook(feature)
            try:
                if isinstance(feature, Datum):
                    held = lambda ref: apart.get(homes.get(ref.node if isinstance(ref, Ref) else None), body)  # noqa: E731
                    frames = datum_frames(feature, lambda ref: _local_frame(held(ref), datums, ref, feature, roles))
                    datums.update(zip(((feature, i) for i in datum_keys(feature)), frames))
                else:
                    home = home_of(feature, homes)
                    mine = body if home is None else apart.get(home)
                    with span(f"feature.{type(feature).__name__}"), kernel_faults_of(feature):
                        mine = _apply(feature, mine, datums, roles, notes, drilled, apart)
                    with span("feature.bookkeeping"):
                        if mine is not None:
                            mine = drop_tilted_frames(mine, _is_draft_tag)  # a later cut can leave one stale
                        record_roles(roles, mine, feature)
                    homes[feature] = home
                    if home is None:
                        body = mine
                    else:
                        apart[home] = mine
                    for tool in feature.taken():  # bodies it used up: their faces are its body's now
                        apart.pop(gone := homes.get(tool, tool), None)
                        homes.update({f: home for f, h in homes.items() if h is gone})
            except ReferenceDiagnostic as err:
                raise err.for_consumer(feature).with_traceback(err.__traceback__) from None
            if timeline is not None:
                timeline.done(n, step)
            if feature is until:
                break
        if until is not None:
            return step()
        if apart:
            left = next(iter(apart))
            raise ModelError(f"the body it starts is left apart: Combine({left}) it into the part, or take it out",
                             path=left.path, code="body-left-apart", source=left._source)
    finally:
        tool_boxes.reset(token)
        resolved_points.reset(points_token)
        if timeline is not None and until is None:
            timeline.finished()
    ported = {id(port.ref.node) for port in part.ports.values()
              if port.via is None and port.kind == "face" and getattr(port.ref, "node", None) is not None}
    return LocalBody(body, datums, roles, tuple(notes), _shared_tool_solids(body, tools, ported), drilled,
                     {f: tuple((p, *uv) for p, uv in d.items()) for f, d in points.items()})


def _timeline(part: Part, cache, profile, memo: dict):
    """`part`'s saved steps in `cache` (`kernel.steps`); None for a part whose timeline has nothing to save."""
    from aicad.kernel.steps import Timeline  # steps imports aicad.cache, which imports this package

    if len(part.features) < 2 or isinstance(part, Assembly):
        return None
    return Timeline.of(part, cache, profile, memo)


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
# mesher works on a copy and every boolean leaves its arguments as they were (`kernel.nondestructive`, OCCT-082),
# so nothing a later step does changes a shared shape.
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
                stats.setdefault("uncacheable", []).append(
                    (part, f"{reason}; pass values to a part as params (or plain data)"))
        else:
            with span("cache.key"):
                key = cache.key(part, recorded, memo)
                keyed_with = outside()
    shared = shared_bodies(memo) if key is not None else None
    with span("cache.load"):
        local = shared_local(shared, ("shared", key), graph_paths(part)[1]) if shared is not None else None
        hit = local is not None
        if not hit:
            hit, local = cache.load(part, key) if key is not None else (False, None)
    pending = part_pending.get()
    # Listed before its own body runs, so a part whose body fails is a miss. A body built ahead for this build
    # (`kernel.part_pool`) is one of its misses, as a serial build would list it.
    ahead = pending is not None and key is not None and pending.claim(key)
    if stats is not None:
        stats["hits" if hit and not ahead else "misses"].append(part.path)
    if not hit and pending is not None and pending.waits(key):  # a part worker builds it (`kernel.part_pool`)
        with span("cache.wait"):
            if pending.wait(key):
                hit, local = cache.load(part, key)  # still a miss of this build's: it was built for it
    timeline = _timeline(part, cache, recorded, memo) if key is not None and not hit else None
    if timeline is not None and timeline.again(key):  # still a miss: its source changed, not what it tells the kernel
        hit, local = cache.load(part, key)
    if not hit:
        started = time.process_time()
        with recording_reads() as reads:
            local = _own_body(part, timeline)
        from aicad.cache import profile_reads  # when called: aicad.cache imports this package

        unkeyed = [] if key is None else [n for n in reads - profile_reads(part, recorded) if gives(recorded, n)]
        if unkeyed:  # stored, it would outlive them
            key = shared = None
            if stats is not None:
                stats.setdefault("uncacheable", []).append((part, f"its features read {', '.join(sorted(unkeyed))}, "
                                                                  f"which its key does not hold"))
        timed = part_timed.get()
        if timed is not None:
            timed[part.path] = time.process_time() - started
        if local.body is not None:
            local = LocalBody(prune_frames(local.body), local.datums, local.roles, local.notes, local.tools,
                              local.drilled, local.points)
        if key is not None and outside() == keyed_with:  # a kit loaded since is not in its key
            with span("cache.store"):
                cache.store(part, key, local)
                if timeline is not None:
                    timeline.kept(key)
    if shared is not None and ("shared", key) not in shared:
        share_local(shared, ("shared", key), local, graph_paths(part)[0])
    return local, key


def evaluate(part: Part, cache=None, *, stats: dict | None = None, _memo: dict | None = None,
             child_built=None) -> Built:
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
    each instance's body is evaluated.

    `child_built(child)` evaluates each child in place of this function (`kernel.occurrences`: a sub-assembly
    already evaluated once stands in unevaluated until something reads inside it)."""
    part.record()
    hook = on_part.get()
    if hook is not None:
        hook(part)
    key = None
    if cache is None or child_built is not None and isinstance(part, Assembly):  # no body to cache: its key is asked
        local = _own_body(part)  # for its whole tree's paths, which would record every copy below it
    else:
        _memo = {} if _memo is None else _memo
        local, key = _cached_body(part, cache, stats, _memo)
    built = Built(part, local.body, datums=dict(local.datums), roles=dict(local.roles), notes=tuple(local.notes),
                  tools=dict(local.tools), key=key, drilled=dict(local.drilled),
                  points=dict(local.points))
    for name, child in part.children.items():
        built.children[name] = (child_built(child) if child_built is not None else evaluate(child) if cache is None
                                else evaluate(child, cache, stats=stats, _memo=_memo))
    for kind, what in _placement_order(part):
        if kind == "meeting":
            with kernel_faults_of(what):
                _meeting_step(built, what)
        elif kind == "cut":
            with span("feature.Cut(assembly)"), kernel_faults_of(what):
                _cut_step(built, what, cache, stats, shared_bodies(_memo))
        elif kind == "drill":  # matched holes spec §3
            from aicad.kernel.drill import drill_step

            with span("feature.Holes(drill)"), kernel_faults_of(what):
                drill_step(built, what, cache, stats)
        elif kind == "rest":  # W1: a pose from contact (`kernel.rests`)
            with span("feature.rests"), kernel_faults_of(what):
                rest_step(built, what)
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
    from aicad.cables.kernel.sheath_bodies import wiring_steps
    from aicad.kits.mech.belt import BeltError
    from aicad.cables.cable import CableError

    cables, sheaths = [], []
    for belt in belts:
        if has(belt, "sheath"):  # sheaths spec §1: drawn after every cable it holds
            sheaths.append(belt)
            continue
        if not isinstance(part, Assembly):
            error = CableError if has(belt, "cable") else BeltError
            raise error(f"{belt.path} belongs in an Assembly's build(), beside the parts it "
                        f"{'runs between' if has(belt, "cable") else 'wraps'}", source=belt.source)
        if has(belt, "cable"):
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
