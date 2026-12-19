"""The traits section of a kit (open core spec §4.6): what a `aicad.kit.Kit` declares of part traits, checked and merged
here, the section's handler (`aicad.kit.SECTIONS`):

- `traits=(Trait(...), ...)`: its `aicad.traits.Trait`s, the roles its parts (and yours) declare
  (`Part.traits`), merged into `aicad.traits.TRAITS` after the core's, in the kits' load order (each kit's in its
  declared order): `has(part, name)` knows them, `aicad help traits` lists them under their kit, and each one's
  `capabilities` (names of `aicad.traits.CAPABILITIES`) are what the core's checks read it by (`capable`).

A trait has one owner: a name two kits declare is refused naming both (`aicad.kit.register`, `bad-kit`), and so is
one of the core's (`aicad.traits.CORE`). A capability the core does not read is refused, naming the ones it does.

Pure Python: never imports OCP or `aicad.kernel`."""
import re

from aicad.kit import KitError
from aicad.traits import CAPABILITIES, CORE, TRAITS, Trait, changed as _changed

error = KitError

_NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")


def _problem(t) -> str | None:
    """What is wrong with one trait, else None."""
    if not isinstance(t, Trait):
        return f"traits holds aicad.traits.Trait entries, got {type(t).__name__}"
    if not isinstance(t.name, str) or not _NAME.fullmatch(t.name):
        return f"trait {t.name!r}: its name is lower case, words joined by '-' (like \"kiln-shelf\")"
    if not all(isinstance(x, str) for x in (t.means, t.provides)) or not t.means:
        return f"trait {t.name!r}: means (what the checks do with it) and provides are strings"
    if not isinstance(t.capabilities, frozenset):
        return f"trait {t.name!r}: capabilities is a frozenset of capability names"
    unknown = sorted(c for c in t.capabilities if c not in CAPABILITIES)
    if unknown:
        return (f"trait {t.name!r}: no check of the core reads the capability {unknown[0]!r} (the core's: "
                f"{', '.join(CAPABILITIES)})")
    return None


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s traits section on its own, else None: each a `Trait` of a lower-case name, its
    capabilities the core's; a name declared twice."""
    if not isinstance(kit.traits, tuple):
        return "traits is a tuple of aicad.traits.Trait entries"
    for t in kit.traits:
        problem = _problem(t)
        if problem is not None:
            return problem
    names = [t.name for t in kit.traits]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        return f"its trait {twice[0]!r} is declared twice"
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its traits."""
    return {"trait": {t.name for t in kit.traits}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a trait the core has, else None."""
    taken = sorted({t.name for t in kit.traits} & set(CORE))
    return f"its trait {taken[0]!r} is the core's (aicad.traits.CORE)" if taken else None


def refs(kit, every: dict) -> str | None:
    return None


def added(kit) -> None:
    """`kit`'s traits into the registry (put in order by `ordered`)."""
    for t in kit.traits:
        TRAITS[t.name] = t


def dropped(kit) -> None:
    """`kit`'s traits out of the registry again."""
    for t in kit.traits:
        if TRAITS.get(t.name) is t:
            del TRAITS[t.name]


def ordered(every) -> None:
    """Keep the registry in order: the core's, then each kit's (`every`) as it declares them."""
    kept = {t.name: t for k in every for t in k.traits if TRAITS.get(t.name) is t}
    TRAITS.clear()
    TRAITS.update(CORE)
    TRAITS.update(kept)


def changed() -> None:
    _changed()


def loaded() -> None:
    return None
