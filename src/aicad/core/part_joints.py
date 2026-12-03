"""Joints, attaches, drills, mates and relations between parts (`aicad.joint`, `attach`, `drill`, `mate`,
`relate`) and the allow flags they are covered by. Split out of `aicad.core.part`, which still serves these names
(its module `__getattr__`).

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
from dataclasses import dataclass

from aicad.core.datums import Datum, DatumPattern, DatumRef, Origin
from aicad.core.directions import direction
from aicad.core.features import Holes
from aicad.core.graph import (
    MEASURE_NAMES, PART_ATTRIBUTES, PLACEMENT_NAMES, EncapsulationError, Feature, FeatureInstance, ModelError, Ref,
    reserved_name_error,
)
from aicad.core.part import (
    Assembly, DuplicateNameError, Joint, Part, PartPattern, Port, _recording, _what, export_target, moved_child,
    port_origin,
)
from aicad.core.part_class import _KIND_NOUN, PATTERN_OFFSET, Facing, FlagSets, _origin_port, relative_name
from aicad.core.hole_base import HoleSpecBase
from aicad.core.placement import axis_frame
from aicad.core.relations import Relation, below, check_relation, end_part
from aicad.core.units import Quantity, deg, mm, require, to_mm, value_text
from aicad.core.xyz import PartPoint
from aicad.errors import caller_source
from aicad.refs.tags import Tag


def _allow_owner(on: object) -> "Part | None":
    """The part `on` (an `allow(on=)` target) belongs to, or None when it
    is not a feature, instance, face ref or port."""
    if isinstance(on, Port):
        return on.owner
    if isinstance(on, FeatureInstance):
        return on.feature.owner
    if isinstance(on, Ref):
        return on.node.owner
    if isinstance(on, Feature):
        return on.owner
    return None


def allow_covers(on: object, flag: object) -> bool:
    """Whether `flag` (one of a diagnostic's `flags`) is `on` (an
    `allow(on=)` target) or inside it: an instance or a face tag of the
    feature `on`, a face tag of the instance `on`, a face tag the face ref
    `on` names, or the port a forwarding port `on` re-exposes; or, for a
    child part `on`, anything of it or its descendants and
    the faces a cut made in them (L1); for `FlagSets`, every flag of
    either of its sets."""
    if isinstance(flag, FlagSets):
        return any(group and all(allow_covers(on, f) for f in group) for group in (flag.own, flag.cuts))
    if flag is on or (isinstance(flag, FeatureInstance) and flag == on):
        return True
    if isinstance(on, Part):  # a direct child, from its assembly: everything of it and its descendants
        cut_into = getattr(getattr(flag, "feature", None), "target", None) if isinstance(flag, Tag) else None
        owner = (cut_into if isinstance(cut_into, Part)  # L1: a cut's face is its target's
                 else flag.owner if isinstance(flag, Port) else flag.feature.owner
                 if isinstance(flag, (FeatureInstance, Tag)) else flag if isinstance(flag, Part)
                 else flag.owner if isinstance(flag, Feature) else None)  # R2: a screw_fits' into= holes
        while owner is not None and owner is not on:
            owner = owner._owner
        return owner is on
    if isinstance(on, Port):
        via = on.via
        while via is not None:
            if via is flag:
                return True
            via = via.via
        return False
    if isinstance(on, FeatureInstance):
        return isinstance(flag, Tag) and flag.feature is on.feature and flag.index == on.index
    if isinstance(on, Ref):
        return isinstance(flag, Tag) and on.tag.matches(flag)
    if isinstance(on, Feature):
        return (isinstance(flag, FeatureInstance) and flag.feature is on) or (
            isinstance(flag, Tag) and flag.feature is on)
    return False


def _bolt(hardware: object) -> object:
    """The bolt a port's hardware takes: an insert's (`M3_HEATSET.bolt` is
    `M3`), anything else itself. Two ports mate when these agree."""
    return hardware.bolt if getattr(hardware, "kind", None) == "insert" else hardware


def _same_hardware(a: object, b: object) -> bool:
    """Whether two ports' hardware take the same bolt (`_bolt` of each): two bolts match by thread, their `d` and
    `pitch` (a pitch of None matches any), so a flat head mates the insert its socket-head twin takes (M6a);
    anything else by equality."""
    a, b = _bolt(a), _bolt(b)
    if getattr(a, "kind", None) == "bolt" and getattr(b, "kind", None) == "bolt":
        return a.d == b.d and (a.pitch is None or b.pitch is None or a.pitch == b.pitch)
    return a == b


def _hardware_text(hardware: object) -> str:
    bolt = _bolt(hardware)
    return str(hardware) if bolt is hardware else f"{hardware}, for {bolt}"


def _joins_text(part: "Part", anchor: Port, moving: Port) -> str:
    """What each of two mismatched ports joins, for a `port-mismatch` (probe FINDINGS quick fix 4): a spec's own
    `joins` (`(what, call)`: a T-nut's slot and a bracket's face each join an extrusion's slot, `call` the joint with
    `{port}` for the port's name from `part`), else a port of the same hardware (a bolt's: a port for that bolt), or
    one with none."""
    said = []
    for port in (anchor, moving):
        name = relative_name(part, port)
        joins = getattr(type(port.hardware), "joins", None)
        if isinstance(joins, tuple):
            said.append((joins[0], joins[1].format(port=name)))
            continue
        bolt = _bolt(port.hardware)
        said.append((f"a port for {bolt}" if getattr(bolt, "kind", None) == "bolt" else
                     f"a port with {port.hardware} hardware", None))
    (what_a, call_a), (what_b, call_b) = said
    a, b = relative_name(part, anchor), relative_name(part, moving)
    if call_a and call_b:
        if what_a == what_b:
            return f"each joins {what_a}, not the other: {call_a}, {call_b}"
        return f"{a} joins {what_a}: {call_a}; {b} {what_b}: {call_b}"
    with_a, with_b = (f" ({call})" if call else "" for call in (call_a, call_b))
    return f"{a} joins {what_a}{with_a} and {b} {what_b}{with_b}, or either a port with no hardware"


def _param_note(part: "Part", value: object) -> str:
    """Why a Quantity is not a frame, for a joint's or `.on()`'s message:
    `self.tray.floor` returns tray's parameter `floor` (a port cannot share
    its name), so name it. The value is traced by identity to a parameter of
    one of `part`'s direct children or of `part` itself; when it cannot be
    traced, the note only names its dimension (a length, an angle). A shared default makes several
    parameters match: they are all listed. Empty for anything
    that is not a Quantity."""
    if not isinstance(value, Quantity):
        return ""
    owners = [(f"{key}.", child) for key, child in part.__dict__.get("_children", {}).items()]
    found = []  # (path, owner's name): default values are shared objects, so collect every match
    for prefix, owner in [*owners, ("", part)]:
        for name in getattr(owner, "_param_specs", {}):
            if owner.__dict__.get(name) is value:
                found.append((f"{prefix}{name}", prefix.removesuffix(".") or type(part).__name__))
    tail = "not a face or port; ports and parameters share one namespace"
    if len(found) == 1:
        path, whose = found[0]
        return f": {path} is a parameter of {whose}, {tail}"
    if found:
        return f": {' or '.join(p for p, _ in found)} are parameters, {tail}"
    return f" (a{'n' if value.dim[0] in 'aeiou' else ''} {value.dim}, not a face or port)"


def _joint_end(part: "Part", value: object, end: str, how: str, source: str | None) -> object:
    """`value` as a joint's `anchor` or `moving`: a port as itself; a datum
    of `part` (anchor only) as itself; a direct child's origin as the port
    that child declared on it. Anything else is `bad-joint`, and a child's
    face, datum or origin that is not a port is `encapsulation`."""
    if isinstance(value, Port):
        if value.kind in ("part", "motion"):
            raise ModelError(f"{how} takes a face, datum, frame or hole-pattern port; {value} is "
                             f"{_KIND_NOUN[value.kind]}, an export for checks with no frame of its own: joint by a "
                             f"port on the part", path=part.path, code="bad-joint", source=source)
        return value
    if isinstance(value, (Datum, DatumRef)):
        datum = value.datum if isinstance(value, DatumRef) else value
        owner = datum._owner
        if isinstance(value, DatumPattern):
            raise ModelError(
                f"{how} needs one frame; {value.path} is a pattern of {value.count} datums: use {value.name}[i]",
                path=part.path, code="bad-joint", source=source,
            )
        if owner is None:
            raise ModelError(f"{how} uses {value}: assign that datum to self.<name> first", path=part.path,
                             code="unassigned-feature", source=source)
        if owner is part:
            if end == "moving":
                raise EncapsulationError(
                    f"{how} needs moving to be a port of one of {part.path}'s children, got {value}",
                    path=part.path, source=source,
                )
            return value
        if isinstance(datum, Origin) and owner._owner is part:
            port = _origin_port(owner)
            if port is not None:
                return port
            raise EncapsulationError(
                f"{how} uses {value}, the origin of the child part {owner.path}; a parent uses a child's origin "
                f"only through a port: declare self.port(\"origin\", self.origin) in {type(owner).__name__}",
                path=part.path, source=source,
            )
        ports = ", ".join(owner.ports) or "none"
        raise EncapsulationError(
            f"{how} uses {value}, which is internal to {owner.path}; use one of its ports ({ports})",
            path=part.path, source=source,
        )
    if isinstance(value, Ref):
        owner = value.node._owner
        if owner is not None and owner is not part:
            ports = ", ".join(owner.ports) or "none"
            raise EncapsulationError(
                f"{how} takes ports or datums, got {value}, which is internal to {owner.path}; use one of its "
                f"ports ({ports})",
                path=part.path, source=source,
            )
        raise ModelError(
            f"{how} takes ports or datums, got the face {value}; declare a port on it (self.port(name, {value}))",
            path=part.path, code="bad-joint", source=source,
        )
    owner = getattr(value, "_owner", None) if isinstance(value, Feature) else None
    if owner is not None and owner._owner is part:
        port = owner._ports.get(value._name)
        if port is not None and port.ref is value:  # a feature exported under its own name: its port
            return port
    raise ModelError(f"{how} takes ports or datums, got {_what(value)}{_param_note(part, value)}", path=part.path,
                     code="bad-joint", source=source)


def _joint(anchor: object, moving: object, offset, turn, flip, how: str, source: str | None, point=None,
           kind: str | None = None, fit: object = None) -> None:
    """Record a joint made by `how` (`"joint()"`, `"attach()"` or `"mate()"`) at `source`; `point` (attach's `at=`)
    the anchor's point in its part's own axes; `kind` and `fit` the relation it is too (W1), else None."""
    verb = how.removesuffix("()")
    part = _recording.get()
    if part is None:
        raise ModelError(f"{how} can only be called inside build()", code="bad-joint", source=source)
    if kind is not None or fit is not None:
        if kind is None:
            raise ModelError(f"{how} fit= is a relation's: give its kind= too (kind=\"press\", fit=\"H7/p6\")",
                             path=part.path, code="bad-relation", source=source)
        check_relation(kind, fit, None, False, how=how, path=part.path, source=source)
    anchor = _joint_end(part, anchor, "anchor", how, source)
    moving = _joint_end(part, moving, "moving", how, source)

    def target(port: Port) -> "Part | None":
        owner = moved_child(part, port)
        if owner is not None and owner._owner is not part:
            raise EncapsulationError(
                f"{how} needs ports of {part.path} or its children, got {port}", path=part.path, source=source
            )
        return owner

    anchor_child = target(anchor) if isinstance(anchor, Port) else None
    moving_child = target(moving)
    if moving_child is None:
        raise EncapsulationError(
            f"{how} needs moving to be a port of one of {part.path}'s children, got {moving}",
            path=part.path,
            source=source,
        )
    if anchor_child is moving_child:
        raise ModelError(
            f"cannot {verb} {moving_child.path} to itself", path=part.path, code="bad-joint", source=source
        )
    placed = moving_child.__dict__.get("_placed_by")
    if placed is not None:
        raise ModelError(
            f"{moving_child.path} is already placed (by {placed[0]} at {placed[1]})", path=moving_child.path,
            code="bad-joint", source=source,
        )
    earlier = next((j for j in part._joints if moved_child(part, j.moving) is moving_child), None)
    if earlier is not None:
        raise ModelError(
            f"{moving_child.path} is already placed by another {earlier._how.removesuffix('()')} "
            f"({earlier._how} at {earlier._source}); a part is placed once: for one part on two supports (a "
            f"shelf on two brackets) joint it to one, place the other support on it (joint(<the shelf's port>, "
            f"<the second bracket's port>, offset=...)), and check the second contact with gap(..., at_most=...)",
            path=part.path, code="bad-joint", source=source,
        )
    anchor_hw = anchor.hardware if isinstance(anchor, Port) else None
    if anchor_hw is not None and moving.hardware is not None and not _same_hardware(anchor_hw, moving.hardware):
        raise ModelError(
            f"{anchor} ({_hardware_text(anchor_hw)}) {'mated' if verb == 'mate' else 'joined'} to {moving} "
            f"({_hardware_text(moving.hardware)}): {_joins_text(part, anchor, moving)}",
            path=part.path,
            code="port-mismatch",
            source=source,
        )
    if isinstance(anchor, Port):
        # (M1): a part may refuse what joins one of its ports (a spindle's nut takes only a cutter in a
        # collet its nut holds): `_joint_rule(port name, other port, source)` on the declaring part's class.
        ends = (port_origin(anchor), port_origin(moving))
        for mine, other in (ends, ends[::-1]):
            rule = getattr(type(mine.owner), "_joint_rule", None)
            if rule is not None:
                rule(mine.owner, mine.name, other, source)
    if not isinstance(offset, (tuple, list)) or len(offset) != 3:
        raise ModelError(
            f"{how} offset must be (u, v, n), three lengths like (0*mm, 0*mm, 2*mm), got {value_text(offset)}",
            path=part.path, code="bad-joint", source=source,
        )
    if not isinstance(flip, bool):
        raise ModelError(f"{how} flip must be True or False, got {value_text(flip)}", path=part.path, code="bad-joint",
                         source=source)
    offset = tuple(to_mm(c, f"{verb} offset {axis}", source) for c, axis in zip(offset, "uvn"))
    anchor_kind = anchor.kind if isinstance(anchor, Port) else "datum"
    if (anchor_kind == "pattern") != (moving.kind == "pattern"):
        # A pattern port joins only a pattern port (spec §3.6).
        raise ModelError(
            f"{relative_name(part, anchor)} is {_KIND_NOUN[anchor_kind]}; {relative_name(part, moving)} is "
            f"{_KIND_NOUN[moving.kind]}",
            path=part.path, code="port-mismatch", source=source,
        )
    if moving.kind == "pattern" and (offset[0] != 0 or offset[1] != 0):
        raise ModelError(PATTERN_OFFSET, path=part.path, code="bad-joint", source=source)
    if point is not None and moving.kind == "pattern":
        raise ModelError(f"{how} of two hole patterns puts the holes on the holes, so it takes no at=; drop it",
                         path=part.path, code="bad-joint", source=source)
    got = Joint(anchor, moving, offset, 0.0 if turn is None else require(turn, "angle", f"{verb} turn", source).value,
                flip, kind=kind, fit=fit)
    object.__setattr__(got, "_source", source)
    object.__setattr__(got, "_how", how)
    if kind is not None:
        _check_pair(part, got.relation, how, source)
    # A pattern joint without `turn=` takes its one candidate turn, or is
    # `ambiguous-joint` (spec §3.6): evaluation needs to know it was not given.
    object.__setattr__(got, "_turn_given", turn is not None)
    object.__setattr__(got, "_point", point)
    part._joints.append(got)


def joint(anchor: object, moving: object, offset: tuple = (0 * mm, 0 * mm, 0 * mm), turn: Quantity | None = None,
          flip: bool = False, *, kind: str | None = None, fit: object = None) -> None:
    """Inside an assembly's `build()` (or a deprecated `Part` with
    children): place the child that owns port `moving` so its frame lands
    on `anchor`'s frame (spec §3.6). By default the frames face each other:
    `moving`'s origin lands on `anchor`'s point `offset` = (u, v, n), in
    the anchor frame, with n -> -n, v kept and u -> -u; `turn` then turns
    it about the anchor's n (counterclockwise seen from n); `flip=True`
    makes the frames coincide instead. `anchor` is a port or datum of the
    part itself, or a port of a direct child; `moving` is a direct child's
    port, possibly forwarded (a child's origin works once the child
    declares `self.port("origin", self.origin)`). Each child is placed at
    most once (`bad-joint`). If both ports declare hardware, it must take
    the same bolt, or it is a `port-mismatch`.

    Two hole-pattern ports (and only two: a pattern jointed to anything
    else is `port-mismatch`) join where the moving holes land on the
    anchor's, within 1e-3 mm, at `offset` = (0, 0, gap) only (an in-plane
    offset is `bad-joint`). Without `turn=`, a pattern that fits at one
    turn takes it, and one that fits at several is `ambiguous-joint`
    (`turn` omitted means 0deg for any other joint).

    `kind=` makes the joint a relation too (W1, `aicad help relate`): what the two parts are to each other
    (`"press"`, `"thread"`, `"turns"`, ...), with its `fit=` where the kind takes one; refused as `relate()` refuses
    (`bad-relation`)."""
    _joint(anchor, moving, offset, turn, flip, "joint()", caller_source(), kind=kind, fit=fit)


def attach(moving: object, *, to: object, at: object = None, gap: Quantity = 0 * mm, turn: Quantity | None = None,
           flush: bool = False, kind: str | None = None, fit: object = None) -> None:
    """One step of an assembly's `build()` (step-by-step spec §2 B): put the child that owns `moving` against `to`,
    face to face as `joint()`'s frames (`flush=True`: the two faces coincide instead, the part on the inside, a
    peg flush with the board it is in), its port's origin at `at`, a point in the axes of the part `to` belongs to
    (`xyz(x=-120*mm)`, the coordinate along the face's normal left out; a datum of this assembly: in its own axes),
    else at `to`'s own origin; `gap` off it along its normal; turned `turn` about its normal (counterclockwise as
    you look at `to`'s face: seen from below, for an underside).

        attach(self.rail.foot, to=self.base.top, at=xyz(x=-120*mm, y=0*mm))   # the rail on the base's top
        attach(self.rail.holes, to=self.base.left_holes)                     # through the left holes
        attach(self.rail.facing("-z"), to=self.base.facing("+z"), at=xyz(x=-120*mm, y=0*mm))  # no ports declared

    `to=` a child's `facing()` with no `at=` of its own takes the face under this `at`. It is a joint, recorded and
    checked as one; two hole-pattern ports take no `at=` (the holes line up). `kind=` and `fit=` make it a relation
    too, as `joint()`'s (`attach(self.cover.foot, to=self.base.top, kind="rests")`)."""
    source = caller_source()
    if at is not None and not isinstance(at, PartPoint):
        raise ModelError(f"attach() at= is a point in the axes of the part it attaches to, xyz(x=..., y=...), got "
                         f"{value_text(at)}", code="bad-joint", source=source)
    if not isinstance(flush, bool):
        raise ModelError(f"attach() flush= is True or False, got {value_text(flush)}", code="bad-joint", source=source)
    if at is not None and isinstance(to, Port) and isinstance(to.ref, Facing) and to.ref.at is None:
        facing = dataclasses.replace(to.ref, at=at)  # `to=self.base.facing("+z")`: its outermost face under `at`
        to = Port(to.owner, str(facing), facing, kind="face")
    _joint(to, moving, (0 * mm, 0 * mm, gap), turn, flush, "attach()", source, point=at, kind=kind, fit=fit)


def _relation_end(assembly: "Part", end: object, how: str, source: str | None) -> tuple:
    """`(end, its part)` for one end of a relation: a part (a pattern instance among them) or a part port's export;
    a feature of a part, one instance of a pattern feature, a face ref, or a port (followed down to the part it is
    declared on). Refused (`bad-relation`) otherwise, and where the part is not below `assembly`."""
    end = export_target(end)
    if isinstance(end, Port) and end.kind == "motion":
        raise ModelError(f"{how} takes a part, a feature, a face or a port of one; {end} exports a motion",
                         path=assembly.path, code="bad-relation", source=source)
    if isinstance(end, PartPattern):
        raise ModelError(f"{how} takes one part; {end.path} is a part pattern: relate each instance ({end.name}[i])",
                         path=assembly.path, code="bad-relation", source=source)
    if not isinstance(end, (Part, Port, FeatureInstance, Ref, Feature)):
        raise ModelError(f"{how} relates parts, features (self.block.taps), one hole of a pattern "
                         f"(self.block.taps[2]), faces or ports, got {_what(end)}{_param_note(assembly, end)}",
                         path=assembly.path, code="bad-relation", source=source)
    part = end_part(end)
    if part is None or not below(assembly, part):
        what = f"is on {part.path}, which is" if part is not None else "is"
        raise ModelError(f"{how} relates parts below {assembly.path} (at any depth); {end} "
                         f"{what} not one", path=assembly.path, code="bad-relation", source=source)
    return end, part


def _same_end(x: object, y: object) -> bool:
    """Whether two relation ends name the same thing: one object, one instance of one feature, one face of one node."""
    if isinstance(x, Ref) and isinstance(y, Ref):
        return (x.node, x.role, x.key, x.index) == (y.node, y.role, y.key, y.index)
    return x is y or (type(x) is type(y) and not isinstance(x, (Part, Feature)) and x == y)


def _check_pair(assembly: "Part", new: Relation, how: str, source: str | None) -> None:
    """Refuse (`bad-relation`) a relation whose parts `assembly` already related by another kind, or the same ends
    by the same kind (a duplicate). One part pair may hold several relations of one kind at different ends (a shaft
    turning in two bores)."""
    ends = (new.a, new.b)
    mine = (end_part(new.a), end_part(new.b))
    for old in [*_joint_relations(assembly), *assembly._relations]:
        parts = (end_part(old.a), end_part(old.b))
        if {id(p) for p in parts} != {id(p) for p in mine}:
            continue
        if old.kind != new.kind:
            raise ModelError(f"{how} relates {mine[0].path} and {mine[1].path} as {new.kind}; they are already "
                             f"related as {old.kind} ({old._how} at {old._source}): a pair has one kind",
                             path=assembly.path, code="bad-relation", source=source)
        if any(_same_end(old.a, x) and _same_end(old.b, y) for x, y in (ends, ends[::-1])):
            raise ModelError(f"{how} relates {new.a} and {new.b} as {new.kind} again "
                             f"({old._how} at {old._source}): relate a pair once", path=assembly.path,
                             code="bad-relation", source=source)


def _joint_relations(assembly: "Part") -> list:
    return [j.relation for j in assembly._joints if j.kind is not None]


def relate(a: object, b: object, kind: str, *, fit: object = None, along: object = None, play: object = None,
           keep: bool = False) -> None:
    """One step of an assembly's `build()` (W1, relations spec §3): record what `a` and `b` are to each other, for
    every check that reads it, where they are placed by `.at()` or by their own sub-assemblies:

        relate(self.stud.thread, self.block.taps[2], "thread")       # a stud end in one tapped hole of four
        relate(self.pin, self.lever.bore, "press", fit="H7/p6")       # a dowel pressed into its bore
        relate(self.head.cover, self.head.body.top, "rests")          # at any depth below this assembly
        relate(self.collet, self.stem, "rests", along="-y")           # it settled along -y: it lifts off along +y

    `a` and `b` are its ends: a part (a pattern instance, a part exported up to here), a feature of one
    (`self.block.taps`, a `Thread`), one instance of a pattern feature (`self.block.taps[2]`), a face ref, or a port;
    each on a part at any depth below this assembly (`aicad.core.relations.below`), the two on different parts.
    `kind` a registered kind (`aicad.core.relations.KINDS`: "rests", "turns", "slides", "press", "thread", "seal",
    "bonded", and any a kit adds); `fit` an ISO 286 class pair ("H7/p6"), a clearance or interference (a length), or a
    reader's name ("bearing"), on a kind that takes one (not "rests", "seal", "bonded"); `along` the way `a` settled
    onto `b` (`"-z"`, or an `(x, y, z)`, in this assembly's axes), on a kind that lifts off ("rests"): a build order
    takes `a` off against it first, and `b` along it. `play=` and `keep=` are
    reserved for the working-contact checks and refused until they read them. A joint can carry a relation itself:
    `joint(..., kind="press", fit="H7/p6")`. The relations an assembly recorded are its `Part.relations`.

    Refused (`bad-relation`): outside an assembly's build(); an unknown kind (naming the registered ones); an end that
    is no part, feature, face or port, or not below the assembly; both ends on one part; a fit on a kind that takes
    none; `along=` on a kind that does not lift off, or not a direction; `play=`, `keep=`; a pair already related as
    another kind, or the same ends related twice."""
    source = caller_source()
    assembly = _recording.get()
    if not isinstance(assembly, Assembly):
        raise ModelError("relate() is a step of an Assembly's build(), relating two of its parts: relate(self.pin, "
                         "self.lever.bore, \"press\")", path=None if assembly is None else assembly.path,
                         code="bad-relation", source=source)
    check_relation(kind, fit, play, keep, how="relate()", path=assembly.path, source=source, along=along)
    if along is not None:
        try:
            along = direction(along, "relate() along=", source)
        except ModelError as err:
            raise ModelError(err.message, path=assembly.path, code="bad-relation", source=source) from None
    a, part_a = _relation_end(assembly, a, "relate()", source)
    b, part_b = _relation_end(assembly, b, "relate()", source)
    if part_a is part_b:
        raise ModelError(f"relate() relates two parts; both ends are on {part_a.path}", path=assembly.path,
                         code="bad-relation", source=source)
    got = Relation(kind, a, b, fit=fit, along=along)
    object.__setattr__(got, "_source", source)
    _check_pair(assembly, got, "relate()", source)
    assembly._relations.append(got)


@dataclass(eq=False)
class Rest:
    """One `rests()` step (W1, relations spec §5.6): `part`, a direct child placed by `.at()` at its start, moved
    along the unit `along` (the assembly's axes) up to `travel` mm until it touches its supports, `groups` (one group
    of ends for a plain rest, two for a rocker: each a tuple of face refs, features or parts); with `tilt` (a unit
    axis through its origin, in its own axes) it also turns about that axis until it touches both groups.
    `relations` the `rests` relation of each support part, in order. Solved by `kernel.rests.rest_step` when the assembly is evaluated; `_source` its line."""

    part: Part
    groups: tuple
    along: tuple
    tilt: tuple | None
    travel: float
    relations: tuple
    _source: str | None = None

    @property
    def path(self) -> str:
        return f"{self.part.path} (rests())"

    def __str__(self) -> str:
        return self.path


def _rest_axis(value: object, what: str, assembly: "Part", source: str | None) -> tuple:
    """A unit direction from an axis name (`"+x"` ... `"-z"`) or a direction `(x, y, z)`, else `bad-relation`."""
    try:
        return axis_frame(value, source)[2]
    except ModelError:
        raise ModelError(f"rests() {what}= is an axis, '+x' ... '-z', or a direction (x, y, z), got "
                         f"{value_text(value)}", path=assembly.path, code="bad-relation", source=source) from None


def rests(part: object, on: object, along: object = "-z", *, tilt: object = None,
          travel: Quantity = 50 * mm) -> None:
    """One step of an assembly's `build()` (W1, relations spec §5.6, #81): a pose from contact. `part`, a direct
    child placed with `.at()` at a start clear of its supports, moves along `along` (an axis name, `"+x"` ...
    `"-z"`, or a direction (x, y, z), in this assembly's axes) until it touches the faces `on`, and is placed there:

        self.cover = Cover().at(0*mm, 0*mm, 30*mm)
        rests(self.cover, on=[self.base.top])                                   # dropped onto the base's top
        self.beam = Beam().at(0*mm, 0*mm, 40*mm)
        rests(self.beam, on=[[self.left.top], [self.right.top]], tilt="+y")     # a rocker on two posts

    `on` is a list of supports: face refs (`self.base.top`, `self.block.face("+z")`), features (all their faces) or
    parts (all their faces), each of a part at any depth below this assembly, not of `part`. With `tilt=` (an axis
    through `part`'s origin, in its own axes: a name or a direction) it is a rocker on two groups of supports,
    `on=[[group 1], [group 2]]`: it moves and turns about `tilt` until it touches both. `travel` is how far it may
    move before it must touch (`rests-no-contact` past it).

    It records a `rests` relation (`aicad help relate`) between `part` and each support's part, its `along` the
    direction it settled along (the build order lifts it off against it). Solved when the assembly is evaluated,
    after its supports are placed (a part resting on a part that rests is solved after it; a cycle is
    `bad-relation`): the least travel on the parts' meshes, then refined on the exact geometry to 1e-4mm, a rocker's
    turn by the secant method on the two groups' travels. Contact only at a support face's edge (within 0.05mm) is
    the warning `rests-on-edge`. Checks read the contact points: `rest_points(part)`, or `built.relations` (each
    `rests` relation's `contacts`).

    Refused (`bad-relation`): outside an assembly's build(); a part that is not a direct child placed by `.at()` (a
    joint, `.on()`, a pattern instance), or rested twice; a support not below this assembly, or on `part`; a rocker
    without two groups; `travel` not a positive length."""
    source = caller_source()
    assembly = _recording.get()
    if not isinstance(assembly, Assembly):
        raise ModelError("rests() is a step of an Assembly's build(), resting one of its parts on others: "
                         "rests(self.cover, on=[self.base.top])", path=None if assembly is None else assembly.path,
                         code="bad-relation", source=source)

    def bad(message: str) -> ModelError:
        return ModelError(f"rests() {message}", path=assembly.path, code="bad-relation", source=source)

    if isinstance(part, PartPattern) or not isinstance(part, Part):
        raise bad(f"rests one part, a direct child placed with .at(): got {_what(part)}")
    if part.__dict__.get("_pattern") is not None:
        raise bad(f"{part.path} is an instance of a part pattern, placed by the pattern; rest a part placed with its "
                  f"own .at()")
    if part._owner is not assembly:
        raise bad(f"rests a direct child of {assembly.path}; {part.path} is not one")
    placed = part.__dict__.get("_placed_by")
    if placed is None or placed[0] != ".at()":
        how = "nothing" if placed is None else f"{placed[0]} at {placed[1]}"
        raise bad(f"{part.path} starts where .at() puts it, clear of its supports; it is placed by {how}")
    if any(moved_child(assembly, j.moving) is part for j in assembly._joints):
        raise bad(f"{part.path} is placed by a joint; a part rests or is jointed, not both")
    earlier = next((r for r in assembly._rests if r.part is part), None)
    if earlier is not None:
        raise bad(f"rests {part.path} again (rests() at {earlier._source}): a part rests once")
    if not isinstance(on, (list, tuple)) or not on:
        raise bad(f"on= is a list of supports (face refs, features or parts), got {value_text(on)}")
    nested = [isinstance(g, (list, tuple)) for g in on]
    if tilt is not None:
        if len(on) != 2 or not all(nested) or not all(on):
            raise bad("tilt= makes a rocker on two groups of supports: on=[[group 1], [group 2]]")
        groups = [list(g) for g in on]
    else:
        if any(nested):
            raise bad("on= groups ([[...], [...]]) are a rocker's: give tilt=, the axis it turns about, or one flat "
                      "list of supports")
        groups = [list(on)]
    along = _rest_axis(along, "along", assembly, source)
    tilt = None if tilt is None else _rest_axis(tilt, "tilt", assembly, source)
    travel = to_mm(travel, "rests travel", source)
    if not travel > 0:
        raise bad(f"travel= is how far it may move, a positive length, got {value_text(travel * mm)}")
    out_groups, relations = [], {}
    for group in groups:
        ends = []
        for end in group:
            end = end.ref if isinstance(end, Port) and isinstance(end.ref, Ref) and end.kind == "face" else end
            end, support = _relation_end(assembly, end, "rests()", source)
            if support is part or below(part, support):
                raise bad(f"rests {part.path} on {end}, which is on {part.path} itself")
            ends.append(end)
            if id(support) not in relations:
                got = Relation("rests", part, support, along=along)
                object.__setattr__(got, "_source", source)
                object.__setattr__(got, "_how", "rests()")
                _check_pair(assembly, got, "rests()", source)
                relations[id(support)] = got
        out_groups.append(tuple(ends))
    rest = Rest(part, tuple(out_groups), along, tilt, travel, tuple(relations.values()), source)
    assembly._relations.extend(relations.values())
    assembly._rests.append(rest)


@dataclass(eq=False)
class Drill:
    """One `drill()` step (matched holes spec §2, §3): `holes`, the matched `Holes` recorded on `target` as
    `target.<name>`, cut where `under`'s hole axes meet it (each a `Holes`, a `Holes` instance or a hole-pattern,
    frame or datum port, in order), from the face the mate stands on (`side="near"`) or the far one. `order` is
    how many features `assembly` had recorded before it: cuts and drills on one target apply in recording order.
    Evaluated by `kernel.drill.drill_step`, after the placements of target and mates (`_placement_order`)."""

    assembly: "Part"
    target: "Part"
    holes: Feature
    under: tuple
    side: str
    order: int
    _source: str | None = None

    @property
    def path(self) -> str:
        return self.holes.path

    def mates_text(self) -> str:
        """The mates as a message names them, relative to the assembly: `tray.screws, drv_x.mount`."""
        return ", ".join(relative_name(self.assembly, getattr(m, "path", m)) for m in self.under)

    def __str__(self) -> str:
        return f"{self.holes.path} drilled under {self.mates_text()}"


DRILL_SIDES = ("near", "far")


def drill(target: object, name: str, spec: object, depth: Quantity | None = None, *, under: object,
          side: str = "near") -> Feature:
    """One step of an assembly's `build()` (matched holes spec §2): drill `target` under `under`'s holes, the holes
    recorded on it as `target.<name>`, a `Holes` of `spec` at each of the mate's hole axes, written after the mate is
    placed:

        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
        drill(self.base, "foot_taps", *tap(M6, 10 * mm), under=[f.screw for f in self.feet], side="far")

    `target` a child part (or one exported up to one); `spec` a `HoleSpec` (a diameter is refused: the point is the
    metadata), `depth` as `Holes`' (None: the spec's); `under` a child's `Holes` (`self.tray.screws`, read as
    `facing()` reads its faces), a hole-pattern port (`self.drv_x.mount`), a frame port (one hole on its axis) or a
    list of them (holes in list order). `side="near"` drills from the target's face the mate stands on, `"far"` from
    the opposite face along the same axis (a counterbore from under). The face and the holes' (u, v) are found at
    evaluation, after the placements of target and mates (`kernel.drill`); the target's own build and cache entry
    are unchanged. Refused (`bad-drill`): outside an assembly's build(), a pattern or its instance, a Tool, an
    assembly, a mate that is no hole of a placed part, a plain diameter; a name the target uses is `duplicate-name`.
    Returns the `Holes`."""
    source = caller_source()
    assembly = _recording.get()

    def bad(message: str) -> ModelError:
        return ModelError(f"drill(): {message}", path=None if assembly is None else assembly.path, code="bad-drill",
                          source=source)

    if not isinstance(assembly, Assembly):
        raise bad("drill() is a step of an Assembly's build(), after the mate is placed: drill(self.base, "
                  "\"tray_taps\", hole.tapped(M4), under=self.tray.screws); in a part's own build(), use Holes")
    part = export_target(target)
    if isinstance(part, PartPattern) or (isinstance(part, Part) and part.__dict__.get("_pattern") is not None):
        what = "a part pattern" if isinstance(part, PartPattern) else "an instance of a part pattern"
        raise bad(f"{part.path} is {what}: its instances share one body, so a hole drilled in one would be in every "
                  f"one; make the parts a list (self.posts = [Post().at(...) for ...]) and drill each, or drill the "
                  f"holes in the part's own build()")
    if not isinstance(part, Part) or not below(assembly, part):
        raise bad(f"the target is a part of {assembly.path} (a direct child, or one exported up to one: "
                  f"self.ystage.bed), got {value_text(target)}")
    if part.kind == "tool":
        raise bad(f"{part.path} is a Tool: it only cuts, it has no holes to drill")
    if part.kind == "assembly":
        raise bad(f"{part.path} is an Assembly, which has no body to drill; drill one of its parts "
                  f"(exported: self.port(\"plate\", self.plate), then self.{part.name}.plate)")
    if isinstance(spec, tuple) and len(spec) == 2 and depth is None:  # `tap(M5, 10*mm)`'s pair, unpacked or not
        spec, depth = spec
    if not isinstance(spec, HoleSpecBase):
        raise bad(f"the holes are a hole spec, hole.tapped(M4) or hole.clearance(M5, seat=\"counterbore\"), got "
                  f"{value_text(spec)}: a plain diameter says nothing of what the hole is for, which every reader of "
                  f"a matched hole needs (its screw, its engagement, its callout)")
    if side not in DRILL_SIDES:
        raise bad(f"side= is \"near\" (from the face the mate stands on) or \"far\" (from the opposite face), got "
                  f"{value_text(side)}")
    part.record()
    if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
        raise bad(f"the name is the holes' name on {part.path}, a public Python identifier, got {value_text(name)}")
    if name in MEASURE_NAMES or name in PART_ATTRIBUTES or name in PLACEMENT_NAMES or name == "kind":
        raise reserved_name_error(part.path, name, source)
    if name in part.__dict__ or name in part._ports or name in part._children or name in part._param_specs:
        raise DuplicateNameError(f"'{name}' is already defined in {part.path}: name the drilled holes another way",
                                 path=part.path, source=source)
    mates = _drill_mates(assembly, part, under, bad)
    holes = Holes(spec, depth)
    object.__setattr__(holes, "_source", source)
    object.__setattr__(holes, "_name", name)
    object.__setattr__(holes, "_owner", part)
    step = Drill(assembly, part, holes, tuple(mates), side, len(assembly._features), source)
    object.__setattr__(holes, "_matched", step)
    object.__setattr__(holes, "_frozen", True)
    part._features.append(holes)
    object.__setattr__(part, name, holes)
    assembly._drills.append(step)
    return holes


def _drill_mates(assembly: "Part", target: "Part", under: object, bad) -> list:
    """`under` as a list of hole sources, each refused unless it is a hole of a part below `assembly` other than
    `target`: a `Holes` (or one instance of a pattern of them), or a hole-pattern, frame or datum port."""
    items = list(under) if isinstance(under, (list, tuple)) else [under]
    if not items:
        raise bad("under= is empty; give the mate's holes: self.tray.screws, a hole-pattern port, a frame port")
    out = []
    for item in items:
        holes = item.feature if isinstance(item, FeatureInstance) else item
        if isinstance(holes, Holes):
            owner = holes._owner
        elif isinstance(item, Port) and item.kind in ("pattern", "frame", "datum"):
            owner = port_origin(item).owner
        else:
            kind = f"a {item.kind} port" if isinstance(item, Port) else value_text(item)
            raise bad(f"under= takes the mate's holes (a child's Holes: self.tray.screws), a hole-pattern port "
                      f"(self.drv_x.mount), a frame port (one hole on its axis) or a list of them, got {kind}")
        if owner is None or not below(assembly, owner):
            raise bad(f"under= {getattr(item, 'path', item)} is not on a part of {assembly.path}")
        if owner is target or below(target, owner):
            raise bad(f"under= {getattr(item, 'path', item)} is {target.path}'s own: a drill matches another "
                      f"part's holes")
        if any(m is item for m in out):
            raise bad(f"under= names {getattr(item, 'path', item)} twice")
        out.append(item)
    return out


def mate(anchor: Port, moving: Port) -> None:
    """Deprecated (spec §3.7): `joint(anchor, moving)`, which means the same.
    Each call site reports one `deprecated` warning; removed in M3."""
    _joint(anchor, moving, (0 * mm, 0 * mm, 0 * mm), 0 * deg, False, "mate()", caller_source())
