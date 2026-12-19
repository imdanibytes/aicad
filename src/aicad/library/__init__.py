"""The parts catalog: one catalog over every source of parts, searched and used the same way (`aicad help catalog`).

    from aicad import library
    library.search("nema 17")          # entries, best first: rows, part classes, the project's own parts
    library.get("Nema")                # the class (a part class) or the row (a catalogue row)
    library.get("project:parts/knob.py:Knob")   # by id, when a name is ambiguous
    aicad catalog nema 17              # the same search on the command line (its rows as ever, then the parts)
    aicad catalog --sources            # the sources and their counts

The sources (`Source`), in order:
- `rows` (builtin): aicad's catalogue rows (`aicad.library.catalogue_search.all_items`).
- `parts` (builtin): the part classes and kit rows that `aicad`, `aicad.parts` and every kit export
  (`aicad.library.builtin`): a new kit is in the catalog by its `__all__` alone.
- `project` (local): the project's own part classes, read from source, never run (`aicad.library.scan`).
- `remote` (remote): the packages of the package indexes `catalog.toml` lists, as last fetched
  (`aicad.library.installs`, `aicad.library.remote`); `get(id, version=)` loads one pinned by `catalog.lock`.

A kit or an add-on adds a source with `register(Source(...))`; the core names none. Each entry is an `Entry`: `id`
(unique), `name`, `kind`, `origin` ("builtin", "local", "remote"),
`source`, `summary`, `use` (the line that imports it), `params` (a part class's, with defaults) and `version`.

Pure Python: never imports OCP or `aicad.kernel`; a local part is imported only by `get`."""
import difflib
from importlib import import_module
from pathlib import Path

from aicad.library.catalogue_search import lookup
from aicad.core.part import Part
from aicad.library import builtin, installs, remote, scan
from aicad.library.entry import ORIGINS, CatalogEntry, CatalogSource, LibraryError, score
from aicad.run_context import project_root as running

# the names the catalog's users write: `library.Entry`, `library.Source`
Entry = CatalogEntry
Source = CatalogSource

__all__ = ["ORIGINS", "Entry", "LibraryError", "Source", "entries", "find", "get", "installs", "project_root", "register",
           "remote", "search", "sources",
           "unregister"]

_SOURCES: dict[str, Source] = {}


def register(source: Source) -> Source:
    """Add `source` (a kit's or an add-on's) after the built-in ones. Refused (`bad-catalog`): a name another source
    has, an origin none of `ORIGINS`."""
    _builtin()
    if not isinstance(source, CatalogSource):
        raise LibraryError(f"register() takes a library.Source, got {type(source).__name__}")
    if source.name in _SOURCES:
        raise LibraryError(f"a catalog source named {source.name!r} is registered already")
    if source.origin not in ORIGINS:
        raise LibraryError(f"source {source.name!r}: origin {source.origin!r} is none of {', '.join(ORIGINS)}")
    _SOURCES[source.name] = source
    return source


def unregister(name: str) -> None:
    """Take a registered source out (a test's, an add-on's); the built-in ones stay."""
    if name in ("rows", "parts", "project", "remote"):
        raise LibraryError(f"the {name} source is built in")
    _SOURCES.pop(name, None)


def project_root(root=None) -> Path | None:
    """The project a catalog call reads: `root`'s (the nearest above it holding project.toml), else the project being
    built, else the working directory's; None for none."""
    if root is not None:
        return scan.project_root(root)
    here = running.get()
    return Path(here) if here is not None else scan.project_root(None)


def _project_entries(root) -> list[Entry]:
    root = project_root(root)
    if root is None:
        return []
    known = frozenset(e.ref.rsplit(":", 1)[-1] for e in builtin.parts() if e.kind in ("part", "assembly"))
    hardware = frozenset(t.__name__ for t in {type(i) for _, i in builtin._rows()}
                         if "kind" in vars(t)) | frozenset(s[1].__name__ for e, c in builtin._parts()
                                                          if isinstance(c, type) and issubclass(c, Part)
                                                          for s in c._param_specs.values() if s[0] == "hardware")
    return scan.entries(root, known, hardware)


def _builtin() -> None:
    if not _SOURCES:
        _SOURCES["rows"] = Source("rows", "builtin", builtin.rows, "aicad's catalogue rows (bolts, motors, cables...)",
                                  builtin.get)
        _SOURCES["parts"] = Source("parts", "builtin", builtin.parts, "the part classes and rows aicad and its kits "
                                   "export", builtin.get)
        _SOURCES["project"] = Source("project", "local", _project_entries, "the project's own part classes",
                                     _get_local)
        _SOURCES["remote"] = Source("remote", "remote", lambda root: installs.entries(project_root(root)),
                                    "the packages of the remote indexes catalog.toml lists (as last fetched)")


def sources() -> tuple:
    """Every source, the built-in ones first."""
    _builtin()
    return tuple(_SOURCES.values())


def entries(root=None, origin: str | None = None, source: str | None = None) -> list[Entry]:
    """Every entry, source by source (the project's read from `root`, default the working directory's project),
    only `origin`'s or `source`'s when given. Ids are unique: a source giving one twice is refused."""
    out, seen = [], {}
    for s in sources():
        if (origin is not None and s.origin != origin) or (source is not None and s.name != source):
            continue
        for e in s.entries(root):
            if not isinstance(e, Entry):
                raise LibraryError(f"catalog source {s.name!r} gave {type(e).__name__}, not an Entry")
            if e.id in seen:
                if seen[e.id] == s.name:
                    continue  # one source naming one thing twice (an alias exported twice)
                raise LibraryError(f"catalog id {e.id!r} is given by both {seen[e.id]} and {s.name}")
            seen[e.id] = s.name
            out.append(e)
    return out


def search(query: str, root=None, origin: str | None = None, limit: int | None = None) -> list[Entry]:
    """The entries `query` finds, best first: a catalogue row as `aicad catalog`'s lookup finds it (its rules: `m3`
    is the socket head), then every entry holding each of the query's words (name, kind, source, summary, words,
    param names), ranked by `entry.score`."""
    words = [w.lstrip("#") for w in str(query).strip().lower().split()]
    if not words:
        return []
    rows = []
    if origin in (None, "builtin"):
        by_item = {id(item): e for e, item in builtin._rows()}
        rows = [by_item[id(i)] for i in lookup(query) if id(i) in by_item]
    taken = {e.id for e in rows}
    ranked = []
    for i, e in enumerate(entries(root, origin=origin)):
        if e.id in taken or builtin.is_row(e):
            continue  # a catalogue row is lookup's to find (its rules), not the word match's
        s = score(e, words)
        if s:
            ranked.append((-s, i, e))
    ranked.sort(key=lambda t: (t[0], t[1]))
    named = [e for s, _, e in ranked if s <= -100]  # a whole-name match ranks before the rows' lookup
    out = named + rows + [e for s, _, e in ranked if s > -100]
    return out[:limit] if limit is not None else out


def find(name: str, root=None) -> Entry:
    """The one entry `name` names: its id, else its name (case-insensitively, a kit part's bare class name too).
    Refused (`bad-catalog`): no entry, naming the close ones; more than one, naming their ids."""
    every = entries(root)
    for e in every:
        if e.id == name:
            return e
    low = name.lower()
    hits = [e for e in every if e.name.lower() == low]
    if not hits:
        hits = [e for e in every if e.name.lower().rsplit(".", 1)[-1] == low]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        full = {}  # a name or a kit part's bare class name -> the names it stands for (`mech.Nema` for `Nema`)
        for e in every:
            for n in {e.name, e.name.rsplit(".", 1)[-1]}:
                full.setdefault(n, []).append(e.name)
        close = list(dict.fromkeys(f for n in difflib.get_close_matches(name, list(full), n=5, cutoff=0.6)
                                   for f in full[n]))[:5]
        raise LibraryError(f"no catalog entry is named {name!r}" + (f"; close: {', '.join(close)}" if close else
                                                                     "; aicad catalog QUERY searches"))
    raise LibraryError(f"{len(hits)} catalog entries are named {name!r}; give one's id: "
                       + ", ".join(e.id for e in hits))


def get(name: str | Entry, root=None, version: str | None = None):
    """The row or the part class `name` (an entry, its id or its name) stands for. A local part class is imported:
    inside a build of its project by its module path (`parts.knob`), else loaded as `aicad build` loads a file. A
    remote one is the `version` pinned (None: the one version the lock holds), checked against `catalog.lock`:
    refused (`catalog-pin`) when that version is not installed as locked."""
    entry = name if isinstance(name, Entry) else find(name, root)
    if entry.origin == "remote":
        here = project_root(root)
        if here is None:
            raise LibraryError(f"{entry.id}: a remote part is installed in a project (no project.toml here)")
        return installs.load(here, entry, version)
    if version is not None:
        raise LibraryError(f"{entry.id} is {entry.origin}: only a remote part takes version= (it is pinned by its "
                           "package's release)")
    for s in sources():
        if s.origin != entry.origin or s.get is None:
            continue
        value = s.get(entry, root)
        if value is not None:
            return value
    if ":" in entry.ref and entry.origin == "builtin":
        module, attr = entry.ref.split(":")
        return getattr(import_module(module), attr)
    raise LibraryError(f"catalog entry {entry.id!r}: its source cannot load it")


def _get_local(entry: Entry, root=None):
    if entry.source != "project":
        return None
    root = project_root(root)
    file, cls = entry.ref.rsplit(":", 1)
    here = running.get()
    if here is not None and root is not None and Path(here).resolve() == root.resolve():
        module = ".".join(Path(file).with_suffix("").parts)
        return getattr(import_module(module), cls)  # inside a build of this project: its modules are importable
    from aicad.project import load_part_class

    return load_part_class(f"{file}:{cls}", root)
