"""The relations section of a kit (relations spec §4.3): what a `aicad.kit.Kit` declares of relation kinds, checked and
merged here, the section's handler (`aicad.kit.SECTIONS`):

- `relation_kinds=(RelationKind(...), ...)`: its `aicad.core.relations.RelationKind`s, the kinds `relate()` and a
  joint's `kind=` take beyond the core's seven, merged into `aicad.core.relations.KINDS` after the core's, in the
  kits' load order (each kit's in its declared order).
- `relation_finders=("module:function", ...)`: its finders of relations on a built tree, each a `"module:function"`
  name (imported on first use, `aicad.kit.function`) or a callable, `finder(built) -> [Relation]` (`found=True`),
  run by `aicad.kernel.related.relations` after the core's, in the kits' load order.

A kind has one owner: a name two kits declare is refused naming both (`aicad.kit.register`, `bad-kit`), and so is one
of the core's (`aicad.core.relations.CORE`). What it leaves free is one of `aicad.core.relations.FREE`.

Pure Python: never imports OCP or `aicad.kernel`."""
import re

from aicad.core.relations import CORE, FREE, RelationKind, register_kind, reorder_kinds, unregister_kind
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
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its relation kinds."""
    return {"relation kind": {k.name for k in kit.relation_kinds}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a relation kind the core has, else None."""
    taken = sorted({k.name for k in kit.relation_kinds} & set(CORE))
    return f"its relation kind {taken[0]!r} is the core's (aicad.core.relations.CORE)" if taken else None


def refs(kit, every: dict) -> str | None:
    return None


def added(kit) -> None:
    """`kit`'s relation kinds into the registry (put in order by `ordered`)."""
    for k in kit.relation_kinds:
        register_kind(k)


def dropped(kit) -> None:
    """`kit`'s relation kinds out of the registry again."""
    for k in kit.relation_kinds:
        unregister_kind(k)


def ordered(every) -> None:
    """Keep the registry in order: the core's, then each kit's (`every`) as it declares them."""
    reorder_kinds([k for kit in every for k in kit.relation_kinds])


def changed() -> None:
    return None


def loaded() -> None:
    return None
