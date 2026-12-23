"""The recorded part tree as plain, JSON-ready data (plan 1d Task 2): what
the IDE shows as the outline of a build, and what `BuildResult.tree` holds.

It reads what recording registered and never records anything itself, so it
also works on the *partial* tree a failed `build()` leaves: a part whose
`build()` raised shows what it had registered before the error (see
`Part._partial`) and carries `"incomplete": true`. That is the part that
failed and each ancestor whose own `build()` was interrupted by it. A child
registered but never recorded shows no features, ports or children.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import fields

from aicad.core.boolean import Cut, Meeting, approach_of, cuts_of
from aicad.core.features import Draft, Extrude, HelicalSweep, Holes, Loft, Revolve, Split, Sweep
from aicad.core.freeform import Skin
from aicad.core.graph import Feature
from aicad.core.part import Joint, Part, Port, moved_child, source_of
from aicad.core.part_class import Follows, _example
from aicad.core.placement import Placement
from aicad.errors import AicadError, _plain
from aicad.process import material_of, process_of
from aicad.profile import Profile
from aicad.step_file import StepFile
from aicad.thread.feature import Thread


def part_state(part: Part) -> tuple[list[Feature], dict[str, Part], dict[str, Port], bool]:
    """`(features, children, ports, incomplete)` of `part` as recorded: its
    live state when recorded, what a failed record had registered (and
    `incomplete`), or nothing when it was never recorded."""
    if part.__dict__.get("_recorded"):
        return list(part._features), dict(part._children), dict(part._ports), False
    partial = part.__dict__.get("_partial")
    if partial is not None:
        features, children, ports = partial
        return list(features), dict(children), dict(ports), True
    return [], {}, {}, False


def _q(value: float, unit: str = "mm") -> dict:
    return {"value": float(value), "unit": unit}


def placement_record(placement: Placement) -> dict:
    """The §4.3 placement record of a child placed by `.at()` (or an
    instance of `.at_each()` alone) or by `.on()`: `{"by": "at", "at": [q,
    q, q], "turn": q, "source"}` (with `"axis"` when given, G2b) or
    `{"by": "on", "ref": path, "offset": [q, q], "lift": q, "turn": q,
    "source"}`."""
    if placement.ref is None:
        record = {"by": "at", "at": [_q(placement.offset[0]), _q(placement.offset[1]), _q(placement.lift)],
                  "turn": _q(placement.turn, "deg"), "source": placement.source}
        if placement.axis is not None:  # G2b: `.at(..., axis=)`, a name or a list
            record["axis"] = placement.axis if isinstance(placement.axis, str) else list(placement.axis)
        return record
    return {"by": "on", "ref": str(placement.ref), "offset": [_q(placement.offset[0]), _q(placement.offset[1])],
            "lift": _q(placement.lift), "turn": _q(placement.turn, "deg"), "source": placement.source}


def joint_record(j: Joint, turn: float | None = None) -> dict:
    """The §4.3 placement record of a child placed by a joint (a 1d mate is
    a joint with no offset, no turn, facing). `turn` is the turn applied,
    when it is not `j.turn` (a pattern joint's one candidate, known only
    once evaluated)."""
    return {"by": "joint", "anchor": str(j.anchor), "moving": str(j.moving), "offset": [_q(c) for c in j.offset],
            "turn": _q(j.turn if turn is None else turn, "deg"), "flip": j.flip, "source": j._source}


def recorded_placement(part: Part) -> dict | None:
    """How `part`'s owner placed it, as recorded (spec §4.3): None for the
    root, a joint's record, an `.at()`/`.on()` placement's (a part-pattern
    instance's own pose or frame), or `{"by": "origin"}` when nothing
    placed it. A hole-pattern joint given no `turn=` has `"turn": null`:
    only the evaluated record (`evaluated_placements`) knows the turn."""
    owner = part._owner
    if owner is None:
        return None
    joint = next((j for j in owner.__dict__.get("_joints", ()) if moved_child(owner, j.moving) is part), None)
    if joint is not None:
        record = joint_record(joint)
        if joint.moving.kind == "pattern" and not joint.__dict__.get("_turn_given", True):
            record["turn"] = None  # the build finds it (or `ambiguous-joint`); nobody chose one yet
        return record
    placement = part.__dict__.get("_placement")
    return {"by": "origin"} if placement is None else placement_record(placement)


def _port(port: Port, load_angles: dict | None = None) -> dict:
    out = {"name": port.name, "path": str(port), "face": str(port.ref)}
    if port.via is not None:
        out["via"] = str(port.via)
    if port.hardware is not None:
        out["hardware"] = str(port.hardware)
        kind = getattr(port.hardware, "kind", None)
        if isinstance(kind, str):  # a custom Bolt(...) is a bolt too (round 2 revisions)
            out["hardware_kind"] = kind
    out["source"] = port.__dict__.get("_source")
    out["kind"] = port.kind
    out["ref"] = str(port.ref)
    out["load"] = None if port.load is None else [c + 0.0 for c in port.load]  # M2d: [x, y, z] or null
    if load_angles is not None and str(port) in load_angles:
        # the load runs across its face (45deg..135deg from the inward normal): a part hung on a wall;
        # on a hardware hole pattern, a load of its part runs across its holes: the part hangs from its fixings
        out["load_across"] = 45.0 < load_angles[str(port)] < 135.0
    if port.kind == "pattern" and (port.ref.__dict__.get("_matched") is None or port.ref.at_given):
        holes = port.ref  # a drill()'s holes have their count once drilled (matched holes spec §3)
        out["count"] = len(holes.at) * max(len(holes.faces), 1)
    return out


def _feature(feature: Feature) -> dict:
    from aicad.core.datums import Datum  # datums imports part, which this module imports

    out = {
        "name": feature.name,
        "path": feature.path,
        "type": "Datum" if isinstance(feature, Datum) else type(feature).__name__,
        "source": feature._source,
        "roles": feature.role_names(),
    }
    if getattr(type(feature), "ALIASES", None):
        aliases = feature.aliases()
        out["aliases"] = {role: aliases.get(role, role) for role in type(feature).ROLES}
    if feature.pattern_count is not None:
        out["count"] = feature.pattern_count
    out.update(feature_args(feature))
    drill = feature.__dict__.get("_matched")
    if drill is not None:  # matched holes spec §3: an assembly's drill() made it, not the part's own build()
        out["drilled"] = {"by": drill.assembly.path, "under": [str(getattr(m, "path", m)) for m in drill.under],
                          "side": drill.side}
    return out


def feature_args(feature: Feature) -> dict:
    """The arguments that shape an M2b feature, as the tree records them
    (additive, spec §4.3): an `Extrude`'s `taper` and `twist` when not zero
    and `herringbone` when true; a
    `Revolve`'s `axis` (`"u"` or `"v"`), its `offset` when not zero, and
    its `angle`; a `Loft`'s `sections` (the count) and its effective `ruled`
    (a two-section loft is always built ruled, so it reads true); a `Split`'s
    plane `at` and a `Draft`'s `angle` and `neutral` (paths); a
    `HelicalSweep`'s `pitch`, `length` and `hand`, its `starts` when above 1
    and `cut` when true (G2a); a `Sweep`'s spine (`along`, described), its `sections` count when
    more than one, its `guide` and `scale`, and `cut` when true; a `Thread`'s `thread` (its label), `length`
    and `bevel` when true (G2a). Angles and
    lengths are quantities; `{}` for any other feature. An `Extrude` or
    `Revolve` whose sketch a kit drew (`Sketch.kit`: `mech.gear_sketch`,
    G1) also has its `kit` (`"mech"`), which skill matching reads. A
    `Holes` made from a `HoleSpec` has its `hole` (`str(spec)`, M6a)."""
    if isinstance(feature, Extrude):
        out = {"taper": _q(feature.taper, "deg")} if feature.taper else {}
        if feature.twist:
            out["twist"] = _q(feature.twist, "deg")
        if feature.herringbone:
            out["herringbone"] = True
        return _with_kit(out, feature.sketch)
    if isinstance(feature, Revolve):
        out = {"axis": feature.axis}
        if feature.offset:
            out["offset"] = _q(feature.offset)
        out["angle"] = _q(feature.angle, "deg")
        return _with_kit(out, feature.sketch)
    if isinstance(feature, Loft):
        return {"sections": len(feature.sections), "ruled": feature.ruled or len(feature.sections) == 2}
    if isinstance(feature, StepFile):
        return {"file": feature.file, **({"solid": list(feature.solids)} if feature.solids else {})}
    if isinstance(feature, Skin):
        return {"rings": feature.how, **({"cut": True} if feature.cut else {})}
    if isinstance(feature, Sweep):
        out = {"along": feature.along.describe()}
        if len(feature.sections) > 1:
            out["sections"] = len(feature.sections)
        if feature.guide is not None:
            out["guide"] = feature.guide.describe()
            out["scale"] = feature.scale
        if feature.cut:
            out["cut"] = True
        return out
    if isinstance(feature, HelicalSweep):
        out = {"pitch": _q(feature.pitch), "length": _q(feature.length), "hand": feature.hand}
        if feature.starts > 1:
            out["starts"] = feature.starts
        if feature.cut:
            out["cut"] = True
        return out
    if isinstance(feature, Thread):
        out = {"thread": feature.spec.label, "length": _q(feature.length)}
        if feature.beveled:
            out["bevel"] = True
        return out
    if isinstance(feature, Split):
        return {"at": str(feature.at)}
    if isinstance(feature, Draft):
        return {"angle": _q(feature.angle, "deg"), "neutral": str(feature.neutral)}
    if isinstance(feature, Holes) and feature.spec is not None:
        return {"hole": str(feature.spec)}
    return {}


def _with_kit(out: dict, sketch) -> dict:
    """`out` with the sketch's `kit` (G1), when a kit drew it."""
    kit = getattr(sketch, "kit", None)
    if kit is not None:
        out["kit"] = kit
    return out


def cut_record(cut: Cut, removed: dict | None = None) -> dict:
    """The §4.3 record of a cut: `{"name", "target", "by",
    "clearance", "kit", "source", "path", "removed"}`, the target and tools
    by their names in the assembly; `"removed"` is the volume it removed
    (mm3) when the build evaluated it (`removed`: `{cut path: mm3}`), else
    None."""
    out = {"name": cut.name, "path": cut.path, "target": cut.target.name, "by": list(cut.keys),
           "clearance": _q(cut.clearance), "kit": None if cut._kit is None else str(cut._kit),
           "source": cut._source, "removed": None}
    if removed is not None and cut.path in removed:
        out["removed"] = _q(removed[cut.path], "mm3")
    return out


def meeting_record(meeting: Meeting, evaluated: dict | None = None) -> dict:
    """The §4.3 record of a meeting: `{"name", "path", "a",
    "b", "rule", "kit", "source", "kind", "volume", "area"}`, its parts by
    their names in the assembly, `rule` whether it has one, `kit` the kit
    call that made it (its name) or None; `kind` (`"overlap"` or
    `"contact"`), `volume` (mm3) and `area` (mm2) once the build evaluated
    it (`evaluated`: `{meeting path: {"kind", "volume", "area", ...}}`),
    else None."""
    out = {"name": meeting.name, "path": meeting.path, "a": meeting.a.name, "b": meeting.b.name,
           "rule": meeting.rule is not None, "kit": None if meeting._kit is None else str(meeting._kit),
           "source": meeting._source, "kind": None, "volume": None, "area": None}
    done = (evaluated or {}).get(meeting.path)
    if done is not None:
        out["kind"] = done["kind"]
        out["volume"] = _q(done["volume"], "mm3")
        out["area"] = _q(done["area"], "mm2")
    return out


def kit_call_record(call, nodes: dict, evaluated: dict | None = None) -> dict:
    """The §4.3 record of a kit call: `{"name", "call",
    "args", "reason", "made", "source", "code"}`; `code` is each node it
    made in core spelling, valid in the assembly's `build()`
    (`self.fl_front = Cut(self.front, by=self.fl_meeting.slabs(5)[1::2])`),
    a default slab count as evaluated when the build evaluated it."""
    counts = {path: done.get("counts", {}) for path, done in (evaluated or {}).items()}
    made = [nodes[name] for name in call.made if name in nodes]
    return {"name": call.name, "call": call.call, "args": _plain(call.args), "reason": call.reason,
            "made": list(call.made), "source": call.source, "code": [_node_code(n, counts) for n in made]}


def _node_code(node, counts: dict) -> str:
    """A kit's node in core spelling: a meeting's or a cut's own `code()`;
    a part it placed (`wood.butt_hinge`'s hinges, round 2 revisions) as
    `self.h_hinge_0 = ButtHinge(length=50*mm, ...).on(self.h_meeting.edge_frame(end=-1, inset=75 * mm))`."""
    if isinstance(node, Meeting):
        return node.code()
    if isinstance(node, Part):
        params = ", ".join(f"{k}={_example(v)}" for k, v in node.params().items())
        placement = node.__dict__["_placement"]
        if placement is None:  # E1: an fdm.split piece, where its template was built
            return f"self.{node.name} = {type(node).__name__}({params})"
        if placement.ref is None:  # E1: an fdm.split piece, where its template was placed by .at()
            how, source = node.__dict__.get("_placed_by") or (".at()", placement.source)
            return f"self.{node.name} = {type(node).__name__}({params})  # placed as its template, by {how} at {source}"
        ref = placement.ref
        return f"self.{node.name} = {type(node).__name__}({params}).on({ref.code() if hasattr(ref, 'code') else ref})"
    return node.code(counts)


def follows_record(follows: Follows) -> dict:
    """The §4.3 record of a `follows()`: `{"card", "spec", "roles", "source"}`, `roles` mapping each
    bound role to the path of what it is bound to."""
    return {"card": follows.spec.card, "spec": str(follows.spec),
            "roles": {role: str(value) for role, value in follows.roles.items()}, "source": follows.source}


def _record(record) -> dict:
    """What a build() said (`aicad.core.records`): its `kind`, its values by name, what it names by path, its line."""
    return {"kind": type(record).__name__, "source": record.source,
            "values": {f.name: _plain(getattr(record, f.name)) for f in fields(record) if f.name != "source"}}


def part_tree(part: Part, profile: Profile | None = None, placements: dict | None = None,
              removed: dict | None = None, meetings: dict | None = None, load_angles: dict | None = None) -> dict:
    """`{path, class, source, params, process, material, ports, features,
    children}` for `part` and its descendants, in registration order, plus
    `"incomplete": true` on a part whose `build()` raised. `process` and
    `material` are the part's effective ones under `profile` (default
    `Profile()`): `{"value", "inherited", "from"}`, `from` being `"own"`,
    the ancestor's path or `"project"`, and a material's also has its
    `density` (None when the name is unknown). `params` maps each name to its structured
    value (`{"value": 2.0, "unit": "mm"}`, or a catalog item's name); a port
    is `{name, path, face, via?, hardware?, hardware_kind?, source}` (`via`:
    the child port a forwarded port re-exposes; `hardware_kind` the
    hardware's catalog kind, `"bolt"`, a custom `Bolt(...)`'s too); a feature `{name, path, type, source,
    roles}`. Sources are absolute `file.py:LINE`: the class statement for a
    part, the creating line for a feature or port.

    Milestone 2 adds (additive, spec §4.3): a node's `kind` and
    `placement` (`recorded_placement`, or the evaluated record in
    `placements`, by the child's path, where the build has one: a pattern
    joint's turn is known only then), and `pattern`/`index` on a
    part-pattern instance; a feature's `roles` are `role_names()` (keyed
    sides spelled out), a Box's or Cylinder's `aliases` map each of its
    names to the canonical one, a pattern feature has its `count`, and a
    datum reads `"type": "Datum"`; an M2b feature has the arguments that
    shape it (`feature_args`: `taper`, `axis`, `offset`, `angle`,
    `sections`, `ruled`, `at`, `neutral`); a port has its `kind`, its `ref` (the
    path it names, as `face` still does) and, for a hole pattern, `count`.

    M2d adds: an assembly's `cuts` (`cut_record`, each with its
    `removed` volume where `removed`, `{cut path: mm3}`, has it, else None;
    its cuts are not in `features`), a part node's `cut_by` (the paths of
    the cuts applied to it; an assembly or a tool cannot be cut, so has none), and a `Tool`'s `"kind": "tool"` with `approach` (`[x, y,
    z]`, a unit vector in its own axes, or null) and no `process` or
    `material`. Task 2 adds an assembly's `meetings` (`meeting_record`,
    with its `kind`, `volume` and `area` where `meetings`, `{meeting path:
    {...}}`, has them) and `kit_calls` (`kit_call_record`); its meetings
    are not in `features` either, and a cut's `kit` names the kit call that
    made it. Task 8 adds, in an evaluated tree (`load_angles`, `{port path:
    deg}`), a loaded face port's `load_across`: whether its load runs
    across its face (between 45deg and 135deg from the inward normal: a
    part hung on a wall), which skill matching reads; and a hardware
    hole-pattern port's of a loaded part (fix round 1): whether a load of
    its part runs across its holes (the part hung from its fixings).

    A part whose `build()` noted any has its `records` (`_record`)."""
    profile = profile if profile is not None else Profile()
    features, children, ports, incomplete = part_state(part)
    placement = recorded_placement(part)
    if placements is not None and part.path in placements:
        placement = placements[part.path]
    tool = part.kind == "tool"
    out = {
        "path": part.path,
        "class": type(part).__name__,
        "source": source_of(part),  # a kit part's constructing line (fix round 2)
        "params": {name: _plain(value) for name, value in part.params().items()},
        "process": None if tool else process_of(part, profile, strict=False).to_dict(),
        "material": None if tool else material_of(part, profile, strict=False).to_dict(),
        "ports": [_port(p, load_angles) for p in ports.values()],
        "features": [_feature(f) for f in features if not isinstance(f, (Cut, Meeting))],
        "children": [part_tree(c, profile, placements, removed, meetings, load_angles) for c in children.values()],
        "kind": part.kind,
        "placement": placement,
    }
    if part.kind == "part":
        out["cut_by"] = [c.path for c in cuts_of(part)]
    if part._records:
        out["records"] = [_record(r) for r in part._records]
    if tool:
        del out["process"], out["material"]  # a Tool carries no material (spec M2d §1)
        try:
            approach = approach_of(part)
        except AicadError:
            approach = None  # a bad approach is refused when the tool records; the partial tree still reads
        out["approach"] = None if approach is None else [float(c) + 0.0 for c in approach]
    if part.kind == "assembly":
        out["cuts"] = [cut_record(f, removed) for f in features if isinstance(f, Cut)]
        out["meetings"] = [meeting_record(f, meetings) for f in features if isinstance(f, Meeting)]
        nodes = {**{f.name: f for f in features}, **children}  # a kit may place parts too (wood.butt_hinge)
        out["kit_calls"] = [kit_call_record(c, nodes, meetings) for c in part.__dict__.get("_kit_calls", ())]
    instance = part.__dict__.get("_pattern")
    if instance is not None:
        out["pattern"], out["index"] = instance[0].path, instance[1]
    follows = part.__dict__.get("_follows") if part.__dict__.get("_recorded") else None
    if follows:  # only when the part follows a spec, so earlier replies are unchanged
        out["follows"] = [follows_record(f) for f in follows]
    if incomplete:
        out["incomplete"] = True
    return out


def evaluated_placements(built) -> dict:
    """`{child path: placement record}` of an evaluated build (a
    `kernel.evaluate.Built`, read only by its attributes): what `part_tree`
    takes as `placements`."""
    out = {}
    stack = [built]
    while stack:
        node = stack.pop()
        for name, record in node.placed_by.items():
            out[f"{node.part.path}.{name}"] = dict(record)
        stack.extend(node.children.values())
    return out
