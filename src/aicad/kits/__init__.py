"""Kits (spec §6): functions that record a craft's joints as
core nodes, nothing else. `aicad.kits.wood` is the first.

A kit call returns a `KitJoint`. Assigned in an `Assembly`'s `build()`
(`self.fl = wood.finger_joint(self.front, self.left)`), it registers each
node it made as `self.<name>_<role>` (`fl_meeting`, `fl_front`,
`fl_left`), exactly as if they had been written out with `meeting` and
`Cut`, and records the call once in the assembly's tree (`"kit_calls"`),
with its reason. So a kit adds no node kind of its own: the per-part cache,
encapsulation and every check see only meetings, cuts and placed parts
(`wood.butt_hinge` places its hinges, ordinary `Part`s, on a meeting's
`edge_frame` and cuts their mortises with them).

A node may be given as a function of no arguments that makes it (a `Cut`
by parts the same call made): it is called when the call is assigned,
after the nodes before it are registered, so the parts it cuts with are
the assembly's children by then.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.graph import ModelError, Node
from aicad.core.part import Assembly, Part, PartPattern, _recording
from aicad.core.relations import below
from aicad.core.units import value_text

__all__ = ["KitJoint", "permanent_pairs"]


@dataclass(eq=False)
class KitJoint:
    """What a kit call returns: `call` (`"wood.finger_joint"`), `reason`
    (why this joint, or None), `nodes` (role -> the node it made, in
    order: `{"meeting": ..., "front": ..., "left": ...}`, or a function
    that makes it on assignment), `source` (the
    call's line) and `args` (the call's arguments, plain values). Assign it
    to `self.<name>` in an Assembly; `kit` is then its `KitCall`."""

    _aicad_kit_joint = True  # `aicad.core.part` registers its nodes on assignment

    call: str
    reason: str | None
    nodes: dict[str, object]
    source: str | None
    args: dict = field(default_factory=dict)
    kit: object = None
    rides: tuple = ()  # (rider role, host role) pairs of `nodes`: `Assembly.ride`s made on assignment (a tie's legs)
    # W1: (end, end, kind) each, an end a role of `nodes` or a part: `relate()`d on assignment (a drawbore's peg in its
    # tenon, `aicad.kits.wood`), the kind's what the parts are to each other by design
    relations: tuple = ()

    def load_path(self) -> tuple:
        """The parts it stands for on a load path (`holds_ok(self.base)`), in order; () for a joint, which is none."""
        return ()

    def __post_init__(self):
        for node in self.nodes.values():
            if isinstance(node, Node):  # a deferred node (a function) is made on assignment
                object.__setattr__(node, "_kit_pending", self.call)


def check_call(call: str, a: object, b: object, reason: object, source: str | None, *,
               nested: bool = False) -> Assembly:
    """The assembly a kit call is made in, refusing a call outside an
    Assembly's build(), parts that are not parts, or a reason that is not a
    string (`bad-feature-args`). `nested`: a part of a sub-assembly exported
    up to a direct child (`self.wall.sole`) is taken too (`part_of`)."""
    assembly = _recording.get()
    if not isinstance(assembly, Assembly):
        raise ModelError(f"{call} joins parts, so it belongs in an Assembly's build()",
                         path=assembly.path if assembly is not None else None, code="bad-feature-args",
                         source=source)
    for which, part in (("a", a), ("b", b)):
        if nested:
            part_of(assembly, part, call, which, source)
            continue
        if isinstance(part, PartPattern) or not isinstance(part, Part):
            got = part.path if isinstance(part, PartPattern) else value_text(part)
            raise ModelError(f"{call}() {which} must be a direct child part like self.front, got {got}",
                             path=assembly.path, code="bad-feature-args", source=source)
    if reason is not None and not isinstance(reason, str):
        raise ModelError(f"{call}() reason= is a sentence saying why this joint, got {value_text(reason)}",
                         path=assembly.path, code="bad-feature-args", source=source)
    return assembly


def part_of(assembly: Assembly, part: object, call: str, which: str, source: str | None) -> Part:
    """The part a kit call joins (A1's exports): a direct child of `assembly` (`self.front`), or a part of a
    sub-assembly exported up to one (`self.wall.sole`, after the wall's `self.port("sole", self.sole)`): a wall panel
    framed as its own assembly and nailed to the floor. Refused (`bad-feature-args`): anything else, or an export
    missing on the way (naming the `port()` calls to add)."""
    from aicad.core.part import export_gap, export_target
    from aicad.core.part_class import export_hint

    target = export_target(part)
    if isinstance(target, PartPattern) or not isinstance(target, Part):
        got = target.path if isinstance(target, PartPattern) else value_text(part)
        raise ModelError(f"{call}() {which} must be a child part like self.front, or one a sub-assembly exports "
                         f"(self.wall.sole), got {got}", path=assembly.path, code="bad-feature-args", source=source)
    if target.owner is assembly:
        return target
    if not below(assembly, target):
        raise ModelError(f"{call}() {which}: {target.path} is not a part of {assembly.path}",
                         path=assembly.path, code="bad-feature-args", source=source)
    missing = export_gap(assembly, target)
    if missing:
        raise ModelError(f"{call}() {which}: {target.path} is inside a sub-assembly that does not export it: "
                         f"{export_hint(missing)}", path=assembly.path, code="bad-feature-args", source=source)
    return target


def path_in(assembly: Assembly, part: Part) -> str:
    """`part`'s path below `assembly` (`"sole"`, `"wall.sole"`): how a kit call records what it joins."""
    root = assembly.path + "."
    return part.path[len(root):] if part.path.startswith(root) else part.name


def part_at(assembly: Assembly, path: str) -> Part:
    """The part at `path` below `assembly` (`path_in`'s), read through each level's own children."""
    out = assembly
    for name in path.split("."):
        out = getattr(out, name)
    return out


def _frame_of(placement) -> tuple:
    """`(origin, u, v, n)` a placement (`.at(x, y, z, turn=, axis=)`: on its owner's origin, no pattern) puts a part's
    own axes in, in its owner's axes (mm, unit vectors), as `kernel.frames.Frame.placed` does; `None` for no
    placement (its owner's origin). Refused (`bad-feature-args`): a placement on a face, a datum or a point."""
    if placement is None:
        return (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    if placement.ref is not None or placement.point is not None or placement.count is not None:
        raise ModelError(f"a kit joint across a sub-assembly reads where it is placed: place it with .at(x, y, z, "
                         f"turn=, axis=) on its owner's origin (placed at {placement.source})",
                         code="bad-feature-args", source=placement.source)
    import math

    o = (placement.offset[0], placement.offset[1], placement.lift)
    u, v, n = placement.axes if placement.axes is not None else ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    a = math.radians(placement.turn)
    c, s = math.cos(a), math.sin(a)
    u, v = tuple(c * x + s * y for x, y in zip(u, v)), tuple(-s * x + c * y for x, y in zip(u, v))
    return o, u, v, n


def frame_in(assembly: Assembly, part: Part) -> tuple:
    """`(origin, u, v, n)`: the axes of `part`'s owner in `assembly`'s (each level's `.at()` placement composed: the
    identity for a direct child), so a point or direction in the owner's axes (a framing member's line) reads in the
    calling assembly's."""
    o, u, v, n = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    level = part.owner
    while level is not None and level is not assembly:
        lo, lu, lv, ln = _frame_of(level.__dict__.get("_placement"))
        # this level's axes in its owner's: carry the frame so far (in this level's axes) into its owner's
        o = tuple(lo[k] + o[0] * lu[k] + o[1] * lv[k] + o[2] * ln[k] for k in range(3))
        u, v, n = (tuple(d[0] * lu[k] + d[1] * lv[k] + d[2] * ln[k] for k in range(3)) for d in (u, v, n))
        level = level.owner
    return o, u, v, n


def carry(frame: tuple, p: tuple, direction: bool = False) -> tuple:
    """Point (or `direction`) `p` in a frame's own axes (`frame_in`'s) read in the axes it is given in."""
    o, u, v, n = frame
    base = (0.0, 0.0, 0.0) if direction else o
    return tuple(base[k] + p[0] * u[k] + p[1] * v[k] + p[2] * n[k] for k in range(3))


def role_of(part: Part) -> str:
    """How a kit names the cut it makes on `part`: its attribute name, a
    pattern instance's `posts[2]` as `posts_2`."""
    return (part.name or "part").replace("[", "_").replace("]", "")


def permanent_pairs(assembly: Assembly) -> list:
    """`(a, b)` child names of each pair `assembly`'s kit calls joined for good: a glued wood joint
    (`aicad.kits.wood.joints_of`), a weld (`aicad.kits.weld.joints_of`, the branch and each part it is welded onto) or
    plies wound on a part (`aicad.kits.composite.joints.joints_of`). A build order may take such parts off together
    (`aicad.kernel.build_order.glue_ups`)."""
    from aicad.kits import weld, wood
    from aicad.kits.composite.joints import joints_of as wound

    pairs = [(a.name, b.name) for _, _, a, b, _ in wood.joints_of(assembly)]
    for _, _, branch, onto, _ in weld.joints_of(assembly):
        pairs += [(branch.name, o.name) for o in onto]
    pairs += [(plies.name, onto.name) for plies, onto in wound(assembly)]
    return pairs


def joined_pairs(assembly: Assembly) -> list:
    """`(a, b, verb)` of each pair `assembly`'s kit calls join, `a` and `b` their paths below it (`path_in`'s:
    `"l_wall.sole"`): "nailed" (a framing nail), "tied" (a framing anchor), "glued" (a glued wood joint), "welded"
    (a weld, its branch to each part it is welded onto); a framing anchor's own part (`<call>_anchor`) "nailed" to the
    two members it ties. A build order says how each step goes on with them."""
    from aicad.kits import framing, weld, wood

    out = []
    for name, kind, a, b, _ in framing.joints_of(assembly):
        if kind in ("nail", "tie"):
            out.append((path_in(assembly, a), path_in(assembly, b), "nailed" if kind == "nail" else "tied"))
        if kind == "tie":  # the anchor itself, nailed to both
            out += [(f"{name}_anchor", path_in(assembly, m), "nailed") for m in (a, b)]
    for _, _, a, b, _ in wood.joints_of(assembly):
        out.append((path_in(assembly, a), path_in(assembly, b), "glued"))
    for _, _, branch, onto, _ in weld.joints_of(assembly):
        out += [(path_in(assembly, branch), path_in(assembly, o), "welded") for o in onto]
    return out

