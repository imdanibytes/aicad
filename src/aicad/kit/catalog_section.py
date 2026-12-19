"""The catalogue section of a kit (open core spec §4.7): what a `aicad.kit.Kit` sells, checked and merged here, the
section's handler (`aicad.kit.SECTIONS`):

- `rows=("module:ITEMS", ...)`: its catalogue rows (lists of the bought parts' data, each row a frozen dataclass with
  a `kind` and a `name`), read on first use by `aicad.library.catalogue_search.all_items` after the core's, in the kits' load
  order: `aicad catalog` lists and finds them, and a row says it is imported from the kit (`from aicad.kits.mech import
  NEMA17`);
- `rank="parts"` or `"wiring"`: where its rows rank in a search (`lookup` keeps the catalogue's order): a machine's
  parts (the mech kit's motors, the cnc kit's spindles and boards) right after the catalog's own items, what wires a
  machine (the devices kit's switches, supplies, drivers and mains side) after the core's cables, clips and sockets;
- `kinds=(Kind(...), ...)`: the kinds of row it adds (`aicad.library.lookup_kinds.Kind`: the query that finds one, how to
  declare one of your own), merged into `aicad.library.lookup_kinds.KINDS`.

Its part classes are read from its module, or its `parts` module (`aicad.library.builtin`). A kind has one owner: a
kind two kits declare is refused naming both (`aicad.kit.register`, `bad-kit`), and so is one of the core's
(`aicad.library.lookup_kinds.KIND_QUERIES`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.library.lookup_kinds import KIND_QUERIES, KINDS, Kind
from aicad.kit import KitError

error = KitError
RANKS = ("parts", "wiring")  # a kit's rows: a machine's parts (before the core's), or what wires it (after its cables)


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s catalogue section on its own, else None: rows as `"module:attr"` names, kinds as
    `Kind`s of a name and a query; a kind declared twice."""
    if not isinstance(kit.rows, tuple) or not all(isinstance(r, str) and r.count(":") == 1 and all(r.split(":"))
                                                   for r in kit.rows):
        return "rows is a tuple of \"module:attr\" names, each a list of catalogue rows (\"aicad.kits.mech.data:ITEMS\")"
    if kit.rank not in RANKS:
        return f"rank is where its rows rank in a search, one of {', '.join(map(repr, RANKS))}, got {kit.rank!r}"
    if not isinstance(kit.kinds, tuple) or not all(isinstance(k, Kind) for k in kit.kinds):
        return "kinds is a tuple of aicad.library.lookup_kinds.Kind entries"
    for k in kit.kinds:
        if not (isinstance(k.name, str) and k.name and isinstance(k.query, str) and k.query
                and isinstance(k.own, tuple) and all(isinstance(line, str) for line in k.own)):
            return f"kind {k.name!r}: a name, a query that finds it and own, a tuple of lines"
    names = [k.name for k in kit.kinds]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        return f"its catalogue kind {twice[0]!r} is declared twice"
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its catalogue kinds."""
    return {"catalogue kind": {k.name for k in kit.kinds}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a kind the core has, else None."""
    taken = sorted({k.name for k in kit.kinds} & set(KIND_QUERIES))
    return f"its catalogue kind {taken[0]!r} is the core's (aicad.library.lookup_kinds.KIND_QUERIES)" if taken else None


def refs(kit, every: dict) -> str | None:
    return None


def added(kit) -> None:
    for k in kit.kinds:
        KINDS[k.name] = k


def dropped(kit) -> None:
    for k in kit.kinds:
        if KINDS.get(k.name) is k:
            del KINDS[k.name]


def ordered(every) -> None:
    kept = {k.name: k for kit in every for k in kit.kinds if KINDS.get(k.name) is k}
    KINDS.clear()
    KINDS.update(kept)


def changed() -> None:
    return None


def loaded() -> None:
    return None
