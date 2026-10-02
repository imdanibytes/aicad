"""Kits (spec §6, M2d Task 2): functions that record a craft's joints as
core nodes, nothing else. `aicad.kits.wood` is the first.

A kit call returns a `KitJoint`. Assigned in an `Assembly`'s `build()`
(`self.fl = wood.finger_joint(self.front, self.left)`), it registers each
node it made as `self.<name>_<role>` (`fl_meeting`, `fl_front`,
`fl_left`), exactly as if they had been written out with `meeting` and
`Cut`, and records the call once in the assembly's tree (`"kit_calls"`),
with its reason. So a kit adds no geometry of its own: the per-part cache,
encapsulation and every check see only meetings and cuts.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.graph import ModelError, Node
from aicad.core.part import Assembly, Part, PartPattern, _recording
from aicad.core.units import value_text

__all__ = ["KitJoint"]


@dataclass(eq=False)
class KitJoint:
    """What a kit call returns: `call` (`"wood.finger_joint"`), `reason`
    (why this joint, or None), `nodes` (role -> the node it made, in
    order: `{"meeting": ..., "front": ..., "left": ...}`), `source` (the
    call's line) and `args` (the call's arguments, plain values). Assign it
    to `self.<name>` in an Assembly; `kit` is then its `KitCall`."""

    _aicad_kit_joint = True  # `aicad.core.part` registers its nodes on assignment

    call: str
    reason: str | None
    nodes: dict[str, Node]
    source: str | None
    args: dict = field(default_factory=dict)
    kit: object = None

    def __post_init__(self):
        for node in self.nodes.values():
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
