"""Relations (W1, relations spec §3): what two parts, or features of them, are to each other, recorded once and read by
every check that needs it, so none guesses again from geometry.

- `Relation`: one record, its `kind`, its two ends (`a`, `b`: a part, a feature of one, one instance of a pattern
  feature, a face ref or a port), an optional `fit`, `along` (a `rests` relation's settling direction), the reserved
  `play` and `keep` (W7), and `found` (found by the build, not declared).
- `RelationKind` and the registry `KINDS`: the core's seven (`CORE`), then each kit's (`Kit(relation_kinds=...)`, the
  section's handler `aicad.kit.relation_section`, through `register_kind`), in load order.
- The any-depth resolver: `below(assembly, part)` and `holder_child(assembly, part)`, the walk up a part's owners that
  every reader of "a part of this assembly, at any depth" shares.
- `end_part(end)`: the part a relation's end belongs to, whatever the end is.
- `check_relation`: the refusals a kind, a fit and the reserved fields share between `relate()` and the `kind=` of
  `joint()` and `attach()` (`aicad.core.part_joints`). A kit's kind is registered when the kit is imported: the core
  imports no kit (tests/architecture), so it does not load them first; a kind of a kit not imported yet is unknown.

Pure Python: never imports OCP or `aicad.kernel`; imports the part module (which imports this one) only inside
`end_part`, at call time."""
from dataclasses import dataclass

from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.units import value_text
from aicad.errors import caller_source

FREE = ("none", "turn", "slide", "lift", "screw")  # what a kind leaves the pair free to do


@dataclass(frozen=True)
class RelationKind:
    """One kind of relation: its `name`; what it leaves the pair free to do (`free`, one of `FREE`: nothing, turning
    about the shared axis, sliding along it, lifting off against `along`, screwing along the axis); whether it explains
    an overlap of the pair (`explains_overlap`: a thread's radial band, a press fit's interference, a seal's squeeze);
    whether the pair is joined (`joined`: the build order takes them apart as one join); whether it takes a `fit`
    (`takes_fit`); one line of help; and, for a joined kind, how a build order's step says it goes on (`verbs`: the
    words for the part that goes in, then for the part that goes on over it: "pressed into", "pressed onto")."""

    name: str
    free: str
    explains_overlap: bool
    joined: bool
    takes_fit: bool
    help: str
    verbs: tuple = ("joined to", "joined to")


CORE = {k.name: k for k in (
    RelationKind("rests", "lift", False, False, False,
                 "one part rests on another: it touches and lifts off against `along`; not joined"),
    RelationKind("turns", "turn", False, False, True,
                 "one turns in or on the other about their shared axis, on a running clearance (a journal in its "
                 "bore, a wheel on its axle)"),
    RelationKind("slides", "slide", False, False, True,
                 "one slides along the other's axis (a rod in its bush, a piston in its bore)"),
    RelationKind("press", "none", True, True, True,
                 "pressed together: the rounds' interference band is by design; joined, pressed on and off",
                 ("pressed into", "pressed onto")),
    RelationKind("thread", "screw", True, True, True,
                 "screwed together: the thread's radial band over its engagement is by design; joined, screwed in",
                 ("screwed into", "screwed onto")),
    RelationKind("seal", "none", True, False, False,
                 "a seal between the two: its squeeze is by design, read by its gland"),
    RelationKind("bonded", "none", False, True, False,
                 "glued or bonded: no overlap, a glue line; joined, glued", ("glued to", "glued to")),
)}

KINDS: dict = dict(CORE)  # name -> RelationKind: the core's, then each registered kit's, in load order


def register_kind(kind: RelationKind) -> None:
    """Add a kit's `kind` to `KINDS` (`aicad.kit.relation_section`, the kits' section handler, checks it first)."""
    KINDS[kind.name] = kind


def unregister_kind(kind: RelationKind) -> None:
    """Take a kit's `kind` out of `KINDS` again (the same object only: a later owner's is kept)."""
    if KINDS.get(kind.name) is kind:
        del KINDS[kind.name]


def reorder_kinds(kinds) -> None:
    """`KINDS` as the core's, then `kinds` (each kit's, in load order) that are registered now."""
    kept = {k.name: k for k in kinds if KINDS.get(k.name) is k}
    KINDS.clear()
    KINDS.update(CORE)
    KINDS.update(kept)


@dataclass(frozen=True, eq=False)
class Relation:
    """What two parts (or features of them) are to each other (relations spec §3): `kind` a registered kind's name
    (`KINDS`); `a` and `b` its ends, each a part, a feature of one (`Holes`, a `Thread`), one instance of a pattern
    feature (`self.block.taps[2]`), a face ref or a port; `fit` an ISO 286 class pair (`"H7/p6"`), a clearance or
    interference (a length), or a reader's name (`"bearing"`), None where none is stated; `along` a `rests`
    relation's settling direction, in the recording assembly's axes; `play` and `keep` reserved for the working-contact
    checks (W7); `found` True for one the build found, not declared. `_how` the spelling that made it (`"relate()"`,
    a joint's) and `_source` its line."""

    kind: str
    a: object
    b: object
    fit: object = None
    along: tuple | None = None
    play: object = None
    keep: bool = False
    found: bool = False

    def __post_init__(self):
        object.__setattr__(self, "_source", caller_source())
        object.__setattr__(self, "_how", "relate()")

    def __str__(self) -> str:
        fit = f", fit={value_text(self.fit)}" if self.fit is not None else ""
        return f"{self.a} {self.kind} {self.b}{fit}"


def _up(node: object) -> object:
    """The part (or assembly) holding `node`, a part or a part pattern: its owner, None at the root."""
    return vars(node).get("_owner")


def below(assembly: object, part: object) -> bool:
    """Whether `part` lies below `assembly` at any depth: a child, a pattern instance (a child of the assembly holding
    its pattern), or a child's descendant. A part is not below itself."""
    node = _up(part)
    while node is not None:
        if node is assembly:
            return True
        node = _up(node)
    return False


def holder_child(assembly: object, part: object) -> object:
    """The direct child of `assembly` holding `part` (`part` itself when it is one), else None: the part an
    assembly's own build() names for something at any depth below it."""
    node = part
    while node is not None:
        owner = _up(node)
        if owner is assembly:
            return node
        node = owner
    return None


def end_part(end: object) -> object:
    """The part a relation's end belongs to (None for none): a part itself; a port's owner, followed down to the
    port declared on its own part (a part port's export: the part it exports); a feature's owner, a feature
    instance's feature's; a face ref's node (a part's own face), else its feature's owner; a datum frame's datum's."""
    from aicad.core.part import Part, Port, export_target, port_origin

    if isinstance(end, Port):
        target = export_target(end)
        if target is not end:
            return target if isinstance(target, Part) else None
        return port_origin(end).owner
    if isinstance(end, Part):
        return end
    if isinstance(end, FeatureInstance):
        end = end.feature
    elif isinstance(end, Ref):
        end = end.node
    else:
        end = vars(end).get("datum", end)  # a DatumRef's datum
    if isinstance(end, Part):
        return end
    return vars(end).get("_owner") if isinstance(end, Feature) else None


def _bad(message: str, path, source) -> ModelError:
    return ModelError(message, path=path, code="bad-relation", source=source)


def check_relation(kind: str, fit: object, play: object, keep: object, *, how: str, path, source,
                   along: object = None) -> "RelationKind":
    """The refusals (`bad-relation`) a relation's kind and fields share, by `how` (`"relate()"`, `"joint()"`, ...):
    an unknown kind, naming the registered ones; a `fit` on a kind that takes none; `along=` on a kind that does not
    lift off (`free` "lift": `rests`); `play=` or `keep=`, which no check reads yet. Returns the kind."""
    found = KINDS.get(kind) if isinstance(kind, str) else None
    if found is None:
        raise _bad(f"{how} kind={value_text(kind)} is no relation kind; the kinds: {', '.join(KINDS)}", path, source)
    if fit is not None and not found.takes_fit:
        takes = ", ".join(k.name for k in KINDS.values() if k.takes_fit)
        raise _bad(f"{how} kind=\"{kind}\" takes no fit (a fit is between rounds: {takes}); drop fit=", path, source)
    if along is not None and found.free != "lift":
        lifts = ", ".join(k.name for k in KINDS.values() if k.free == "lift")
        raise _bad(f"{how} kind=\"{kind}\" takes no along= (the way a part settled, which it lifts off against: "
                   f"{lifts}); drop along=", path, source)
    if play is not None or keep is not False:
        field = "play=" if play is not None else "keep="
        raise _bad(f"{how} {field} is not read yet: the working-contact checks will read it; drop it", path, source)
    return found
