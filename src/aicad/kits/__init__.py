"""Kits (spec §6, M2d Task 2): functions that record a craft's joints as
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

    def __post_init__(self):
        for node in self.nodes.values():
            if isinstance(node, Node):  # a deferred node (a function) is made on assignment
                object.__setattr__(node, "_kit_pending", self.call)


def check_call(call: str, a: object, b: object, reason: object, source: str | None) -> Assembly:
    """The assembly a kit call is made in, refusing a call outside an
    Assembly's build(), parts that are not parts, or a reason that is not a
    string (`bad-feature-args`)."""
    assembly = _recording.get()
    if not isinstance(assembly, Assembly):
        raise ModelError(f"{call} joins parts, so it belongs in an Assembly's build()",
                         path=assembly.path if assembly is not None else None, code="bad-feature-args",
                         source=source)
    for which, part in (("a", a), ("b", b)):
        if isinstance(part, PartPattern) or not isinstance(part, Part):
            got = part.path if isinstance(part, PartPattern) else value_text(part)
            raise ModelError(f"{call}() {which} must be a direct child part like self.front, got {got}",
                             path=assembly.path, code="bad-feature-args", source=source)
    if reason is not None and not isinstance(reason, str):
        raise ModelError(f"{call}() reason= is a sentence saying why this joint, got {value_text(reason)}",
                         path=assembly.path, code="bad-feature-args", source=source)
    return assembly


def role_of(part: Part) -> str:
    """How a kit names the cut it makes on `part`: its attribute name, a
    pattern instance's `posts[2]` as `posts_2`."""
    return (part.name or "part").replace("[", "_").replace("]", "")


def permanent_pairs(assembly: Assembly) -> list:
    """`(a, b)` child names of each pair `assembly`'s kit calls joined for good: a glued wood joint
    (`aicad.kits.wood.joints_of`), a weld (`aicad.kits.weld.joints_of`, the branch and each part it is welded onto) or
    plies wound on a part (`aicad.kits.composite.joints_of`). A build order may take such parts off together
    (`aicad.kernel.build_order.glue_ups`)."""
    from aicad.kits import weld, wood
    from aicad.kits.composite.joints import joints_of as wound

    pairs = [(a.name, b.name) for _, _, a, b, _ in wood.joints_of(assembly)]
    for _, _, branch, onto, _ in weld.joints_of(assembly):
        pairs += [(branch.name, o.name) for o in onto]
    pairs += [(plies.name, onto.name) for plies, onto in wound(assembly)]
    return pairs
