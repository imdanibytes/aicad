"""The relations section of a kit (relations spec §4.3): what a `aicad.kit.Kit` declares of relation kinds, checked and
merged here, the section's handler (`aicad.kit.SECTIONS`):

- `relation_kinds=(RelationKind(...), ...)`: its `aicad.core.relations.RelationKind`s, the kinds `relate()` and a
  joint's `kind=` take beyond the core's seven, merged into `aicad.core.relations.KINDS` after the core's, in the
  kits' load order (each kit's in its declared order).
- `frame_springs=("module:Class", ...)`: its finders of the springs its parts are in a load path's frame
  (`aicad.structure.frame_springs.FrameSprings`);
- `part_checks=("module:function", ...)`: the checks its features bring to the part that has them, each
  `function(part) -> [Declaration]`, measured with the part's own `checks()` (a split print's seams, their screws);
- `joins=("module:function", ...)`: the pairs of parts its calls in an assembly joined, each `function(assembly) ->
  [aicad.kits.Join]`: how a build order's step says it, and which come off as one;
- `relation_finders=("module:function", ...)`: its finders of relations on a built tree, each a `"module:function"`
  name (imported on first use, `aicad.kit.function`) or a callable, `finder(built) -> [Relation]` (`found=True`),
  run by `aicad.kernel.related.relations` after the core's, in the kits' load order.
- `flows=(Flow(...), ...)`: its `aicad.core.connect.Flow`s, the kinds of connection its flow ports have, merged into
  `aicad.core.connect.FLOWS`.

A kind has one owner: a name two kits declare is refused naming both (`aicad.kit.register`, `bad-kit`), and so is one
of the core's (`aicad.core.relations.CORE`). What it leaves free is one of `aicad.core.relations.FREE`.

Pure Python: never imports OCP or `aicad.kernel`."""
import re

from aicad.core import connect
from aicad.core.relations import CORE, FREE, KINDS, RelationKind
from aicad.kit import KitError

error = KitError

_NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
_FUNCTION = re.compile(r"[A-Za-z_][\w.]*:[A-Za-z_]\w*")


def _problem(k) -> str | None:
    """What is wrong with one relation kind, else None."""
    if not isinstance(k, RelationKind):
        return f"relation_kinds holds aicad.core.relations.RelationKind entries, got {type(k).__name__}"
    if not isinstance(k.name, str) or not _NAME.fullmatch(k.name):
        return f"relation kind {k.name!r}: its name is lower case, words joined by '-' (like \"snap-fit\")"
    if k.free not in FREE:
        return f"relation kind {k.name!r}: free is one of {', '.join(FREE)}, got {k.free!r}"
    if not all(isinstance(x, bool) for x in (k.explains_overlap, k.joined, k.takes_fit)):
        return f"relation kind {k.name!r}: explains_overlap, joined and takes_fit are True or False"
    if not isinstance(k.help, str) or not k.help:
        return f"relation kind {k.name!r}: help is one line on what it means"
    if not (isinstance(k.verbs, tuple) and len(k.verbs) == 2 and all(isinstance(v, str) and v for v in k.verbs)):
        return (f"relation kind {k.name!r}: verbs is how a build order's step says it goes on, for the part that goes "
                f"in and for the one it goes on over (\"pressed into\", \"pressed onto\")")
    return None


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s relations section on its own, else None: each a well-formed `RelationKind`; a name
    declared twice."""
    if not isinstance(kit.relation_kinds, tuple):
        return "relation_kinds is a tuple of aicad.core.relations.RelationKind entries"
    for k in kit.relation_kinds:
        problem = _problem(k)
        if problem is not None:
            return problem
    names = [k.name for k in kit.relation_kinds]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        return f"its relation kind {twice[0]!r} is declared twice"
    if not isinstance(kit.relation_finders, tuple):
        return "relation_finders is a tuple of finders, each a \"module:function\" name or a callable"
    for f in kit.relation_finders:
        if not (callable(f) or (isinstance(f, str) and _FUNCTION.fullmatch(f))):
            return (f"relation finder {f!r}: a \"module:function\" name (\"aicad.kits.mech.kernel.related:find\") or a "
                    f"callable, finder(built) -> [Relation]")
    if not (isinstance(kit.frame_springs, tuple)
            and all(isinstance(f, str) and _FUNCTION.fullmatch(f) for f in kit.frame_springs)):
        return ("frame_springs is a tuple of \"module:Class\" names, each an aicad.structure.frame_springs.FrameSprings, "
                f"got {kit.frame_springs!r}")
    for field, gives in (("part_checks", "function(part) -> [Declaration]"), ("joins", "function(assembly) -> [Join]")):
        value = getattr(kit, field)
        if not (isinstance(value, tuple) and all(isinstance(f, str) and _FUNCTION.fullmatch(f) for f in value)):
            return f"{field} is a tuple of \"module:function\" names, each {gives}, got {value!r}"
    for f in kit.flows:
        if not isinstance(f, connect.Flow) or not _NAME.fullmatch(f.name) or not f.through or not all(
                isinstance(x, tuple) and all(isinstance(n, str) and n for n in x)
                for x in (f.across, f.through, f.carried, f.same)):
            return (f"flows holds aicad.core.connect.Flow(name, across=, through=, ...) entries, each a lower-case name "
                    f"and tuples of facet names with one through value or more, got {f!r}")
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its relation kinds and its kinds of connection."""
    return {"relation kind": {k.name for k in kit.relation_kinds}, "connection": {f.name for f in kit.flows}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a relation kind the core has, else None."""
    taken = sorted({k.name for k in kit.relation_kinds} & set(CORE))
    return f"its relation kind {taken[0]!r} is the core's (aicad.core.relations.CORE)" if taken else None


def wants(kit) -> tuple:
    """The facets of other kits its kinds of connection name."""
    return tuple(("facet", n) for f in kit.flows for n in (*f.across, *f.through, *f.carried))


def refs(kit, every: dict) -> str | None:
    """Why a kind of connection names a facet no kit among `every` gives, else None."""
    known = {f.name for other in every.values() for f in other.facets}
    for f in kit.flows:
        lost = sorted({*f.across, *f.through, *f.carried} - known)
        if lost:
            return f"its connection {f.name!r} has {lost[0]!r}, no kit's facet"
    return None


def merged(every) -> None:
    """The registry as the core's kinds, then each kit's (`every`, in load order) as it declares them."""
    KINDS.clear()
    KINDS.update(CORE)
    KINDS.update((k.name, k) for kit in every for k in kit.relation_kinds)
    connect.FLOWS.clear()
    connect.FLOWS.update(connect.CORE)
    connect.FLOWS.update((f.name, f) for kit in every for f in kit.flows)
