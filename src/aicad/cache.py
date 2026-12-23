"""The build cache (spec §5.3).

Each part's **local body** (its own features, before any mate moved it) is
cached under the part's key. Children come from their own entries, and
mates are re-applied on every build, which is cheap. Entries are
`aicad.kernel.serialize` bytes (JSON plus BRep; never pickles).

`part_key(part, profile)` is a sha256 over `key_material()`:

- `class`: the part class's qualname;
- `root`: the load root (`__aicad_root__` of the module, as `build_file` /
  `load_part_class` loaded it; else `find_root()` of the module file);
- `module`: the module file (relative to the root when under it);
- `sources`: `[path, sha256]` of the module file and of every project
  file it imports, transitively. Import statements are found by an AST
  scan (anywhere in the file, function bodies too) and each imported name
  is resolved to its real file through `sys.modules`, else by looking for
  the file; a file counts when it lies under the root or next to the
  importing file (a script-style `import dims`), never in the standard
  library or installed packages. The digest is of the bytes the module
  executed (`__aicad_sha256__`), which must still match the file on disk;
- `class_state`: `[Class.name, value]` of the public data attributes of
  the part's own classes (not aicad's), e.g. a `W = 5 * mm` another module
  may have reassigned, as plain data (`plain_key`);
- `params`: the resolved params, `[name, value]` sorted by name, as plain
  data (`plain_key`: a quantity by its full-precision float, a catalog
  item by its fields; a param holding anything else makes the part
  uncacheable, like external state below);
- `external`: `[name, value]` of the part's external state, the public
  non-param attributes set on it from outside its own `build()`, as plain
  data (`plain_key`: by value and type, never a `repr()` that may hold a
  memory address). A class or external attribute that is not plain data
  (a part, a function, a namespace, any other object) makes the part
  uncacheable, with an info `uncacheable-part` naming it;
- `data`: `[path, sha256]` of project data files read with
  `aicad.read_project_file()`, by the part while it recorded or by one of
  its source modules at import time;
- `profile`: a canonical dump of the profile fields the part read while
  it recorded (`Part.record()` collects them with
  `aicad.profile.recording_reads()`: e.g. `fits` for a part calling
  `clearance()`) and those its features' evaluation will read
  (`Feature.read_profile`: a `Grow`'s process rules), under the profile it
  was recorded under; and, as `part.<attr>`, what the part inherits that
  they read (`aicad.process._declared`: `part.process`, `part.material`, a
  kit's `part.mould`): its own value or its nearest ancestor's, so a spec
  hole, which resolves for its part's process, misses when an ancestor's
  changes (M6a). The evaluation is held to it: a body whose features read
  anything more is not stored (`kernel.evaluate._cached_body`);
- `import_profile`: `[name, canonical value]` of the profile fields its
  source modules' top levels read while they were imported (`build_file`
  imports under the project's profile: a module-level
  `Planetary.options()` reads `fdm.nozzle` and `gear_backlash`), at the values
  they saw, not the build's: a module imported under one profile and built
  under another is keyed at what it computed with. A field only
  the lints read (`fdm.min_wall`, `fdm.max_round_top`, `fdm.layer_height`,
  `fdm.build_volume`) is not keyed, so changing it misses nothing; `fdm.max_overhang`
  and `fdm.print_direction` are also read by a spec hole (`note_profile_reads`, `HoleSpec.read_profile`),
  so a part with a `Holes(HoleSpec)` keys them and no other part does; a child's reads are in its own key;
- `versions`: aicad's version and a digest of the source bytes of the aicad
  package files that can change a result (the engine, the checks and the
  catalog: every file but `UNKEYED`'s, the skills, guides, help text and
  front ends), build123d's and OCP's versions, and the entry format;
- `kits`: `[path, sha256]` of the source of every loaded kit that is not
  aicad's (`kit_sources`; the check cache and the facet store key on it too):
  each file of its package (`__pycache__` and names starting with `.`
  left out), or its one module file, so editing or upgrading a kit misses
  every key. An installed kit's is its whole top-level package; a project's
  (`[project] kits`) adds every project file its imported modules import,
  transitively (as `sources`). A kit whose source changed on disk since it
  was loaded, or a project's that imports dynamically, makes the part
  uncacheable, as a part's own source does;
- `children`: `[name, key]` of each child part, sorted by name.

A part has no key (`None`, never cached, nor is any ancestor of it) when
its class has no source file (defined by `exec`, or at a REPL), when its
module was replaced by a later load, when a source file changed on disk
since it was executed, when a source module may import dynamically (it
imports `importlib`, `runpy`, `pkgutil`, `pydoc` or `zipimport`, each of
which can load a module named by a string, or uses `exec`, `eval`,
`__import__` or `import_module`, aliased or not), when its inputs changed in
place after it was recorded (`Part.inputs_changed()`), or when an import that looks like a project module
(its first name is a file or directory under the root or next to the
importer) cannot be resolved.

A build whose every part is keyed also stores its verdicts, its lint
diagnostics and check results (`aicad.verdicts`), under
`BuildCache.verdict_key`: the root's key with the whole profile, so a
build that hits throughout is not linted and checked again; a read's
(`render`, `measure`: no check run) are its lints alone, kept apart. The project
files its checks read (`read_project_file`, after the keys were made) are
listed in the entry and read again before it replays.

Beside each cnc part's body, a build that lints (with or without its
checks) stores its CNC lints' findings (`kernel.cnc_lints`, X1 §5), the
feature and the B-rep ones, under `cnc_lints.findings_key`: the node's
effective key (its part key, or its last cut's), its path, and a canonical
dump of the profile fields and inherited values those lints read
(`cnc_lints.LINT_FIELDS`: `cnc.shop`, `cnc.cutter`, `part.material`, ...;
lint-only fields, so no part key holds them). The
entry is JSON: each diagnostic's fields but its path, source and flags,
which a replay rebuilds from the 1-based indices of its faces in the body's
face map, the order this entry format stores tags in. A warm render at a
new pose then lints no cnc body again (the router's `cnc-hole-depth` alone
was about 3.6s of a 10s render).

`BuildCache(dir)` holds entries in memory and, with a `dir`, on disk as
`<dir>/<key>.aicb`, written atomically. The memory store is an LRU bounded
by the total bytes of its entries (`max_memory_bytes`, default 256 MB), so
a long-lived process (the build worker) never grows without limit; an
evicted entry is read back from disk when it is needed again. `BuildCache.for_root(root)` uses
`<root>/.aicad/cache`. A corrupt or unreadable entry is deleted and is a
miss, and so is one another process deleted; the cache never raises.

The disk store has a size cap (M6c spec §8, `aicad.store_gc`): `max_size`, the
project's `[cache] max_size` (`for_root` and `aicad.actions.use_cache_of` read
it), else `$AICAD_CACHE_MAX`'s, else 2 GB. A hit touches the entry's mtime
(at most once a minute per entry), and `after_build()`, which `aicad.build()`
calls, collects the least recently used entries down to 80% of the cap once
the store's estimated size passes it, never the entry stored last. Every
kind of entry shares the one directory and suffix (bodies, cut bodies, check
entries, verdicts, the CNC lints' findings), so one collection covers them
all; and the facet store beside it (`<root>/.aicad/facets/*.npz`, the analysis layer's solved analyses, P4)
counts against the same cap, so a collection (`after_build`, `collect`, and the facet store's own `after_run`)
covers both directories, least recently used first across them (`gc_scope`); `aicad cache [--gc|--clear]`
reports, collects or empties them."""
import ast
import dataclasses
import enum
import hashlib
import importlib.util
import json
import math
import os
import sys
import tempfile
import time
from collections import OrderedDict
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
from importlib import metadata
from pathlib import Path, PurePath

from aicad import check_index, store_gc
from aicad.core.graph import Node
from aicad.core.part import Part
from aicad.core.part_class import class_state
from aicad.core.stack import Stack
from aicad.core.units import Quantity
from aicad.errors import _PACKAGE, AicadError
from aicad.kit import kits, since
from aicad.kernel.serialize import FORMAT, dump_tagged, graph_paths, load_local
from aicad.kernel.tagged import LocalBody
from aicad.process import _declared, check_part
from aicad.profile import Profile, held_names, not_checked, read_value, recording_reads
from aicad.project import _file_data, _import_reads, _protected, _under, find_root
from aicad.verdicts import FORMAT as _VERDICT_FORMAT
from aicad.run_context import INHERITED

SUFFIX = ".aicb"
FACETS = "facets"  # the facet store's directory beside the cache's (`aicad.analysis.store`, P4)
SHARED = (SUFFIX, ".npz")  # the suffixes one collection counts: the cache's entries and the facet store's
MAX_MEMORY_BYTES = 256 * 1024 * 1024


class _Uncacheable(AicadError):
    """Internal: this part cannot be keyed safely; it is built, not cached."""

    code = "cache-mismatch"


# --- versions ------------------------------------------------------------------------------------


def _version(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "unknown"


# The aicad package's files whose bytes are not keyed (a name ending in "/" is a directory): none of their code runs
# while a cached value is computed (a part's recording and body, a cut, the lints, checks and card rules, the keys and
# the entry format), and none changes state that code reads, so editing one changes no cached result and every key
# stays warm. The skills a reply points to are matched after the cache, on every build
# (`_build._with_pointers`); the help pages and the MCP prompts are text; the command line, the MCP server, the reply
# text, `aicad compare`'s options and sheet and the developer trace only pick a build's inputs, each of which the
# key holds, or shape its reply. A skill's `example/` is a project a build runs, so it stays keyed (`_Scan` keys no
# file inside the package). Anything not named here is keyed: a new module is, until it is shown to change no result
# (`tests/test_cache_unkeyed.py` runs builds and fails on any of these running inside one).
UNKEYED = ("skills/", "_dirs.py",
           "help/pages.py", "help/layouts.py", "reference.py", "prompts.py",
           "hole/help.py", "thread/help.py", "kits/mech/help.py", "parts/help.py", "structure/help.py",
           "help/fab.py", "help/rendering.py", "drawing/help.py",
           "cli/__init__.py", "mcp_server.py", "replies.py", "compare.py", "trace.py", "store_gc.py")


def _keyed(rel: str) -> bool:
    """Whether the package file at `rel` (POSIX, relative to the package)
    is in the source digest: not in `UNKEYED`, unless it is in a skill's
    `example/`."""
    parts = rel.split("/")
    if len(parts) > 2 and parts[0] == "skills" and parts[2] == "example":
        return True
    return not any(rel.startswith(name) if name.endswith("/") else rel == name for name in UNKEYED)


def _package_sources(base: str | os.PathLike = _PACKAGE) -> list[tuple[str, bytes]]:
    """`(relative path, bytes)` of every keyed file of the aicad package
    (`_keyed`). Not `__pycache__`, and nothing under a name starting with
    `.`: a skill example built in place writes its `.aicad/cache` inside the
    package, and keyed, each entry it wrote would change every key in every
    project."""
    base = Path(base)
    files = [p for p in base.rglob("*") if p.is_file()
             and not any(part == "__pycache__" or part.startswith(".") for part in p.relative_to(base).parts)
             and _keyed(p.relative_to(base).as_posix())]
    return sorted((p.relative_to(base).as_posix(), p.read_bytes()) for p in files)


@lru_cache(maxsize=1)
def _versions() -> dict[str, object]:
    """Computed once per process."""
    import OCP

    digest = hashlib.sha256()
    for rel, data in _package_sources():
        digest.update(rel.encode() + b"\0" + hashlib.sha256(data).digest())
    return {
        "aicad": _version("aicad"),
        "aicad_source": digest.hexdigest(),
        "build123d": _version("build123d"),
        "OCP": getattr(OCP, "__version__", "unknown"),
        # the kernel's section solve (`kernel.warping`) reads J by it, so a cached holds or tip_ok result
        # re-runs when it changes (its own store keys its solves by the same version)
        "sectionproperties": _version("sectionproperties"),
        "format": FORMAT,
    }


# --- source files --------------------------------------------------------------------------------


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _display(file: Path, root: Path) -> str:
    return file.relative_to(root).as_posix() if _within(file, root) else file.as_posix()


# Modules whose import alone makes a module's dependencies unknowable (each
# can load a module named by a string: `importlib.import_module`,
# `runpy.run_module`, `pkgutil.resolve_name`, `pydoc.locate`,
# `zipimport.zipimporter(...).exec_module`), and names that load code no
# static `import` names. Matched on any use, not only a direct call, so an
# alias (`from importlib import import_module as im`, `load = __import__`)
# cannot slip past.
_DYNAMIC_MODULES = frozenset({"importlib", "pkgutil", "pydoc", "runpy", "zipimport"})
_DYNAMIC_NAMES = frozenset({"__import__", "exec", "eval", "import_module"})


def _is_dynamic_import(node: ast.AST) -> str | None:
    """What makes `node` a dynamic import, or None: an import of one of
    `_DYNAMIC_MODULES` (or a submodule, or a name from one), or any use of
    `__import__`, `exec`, `eval` or `import_module`, whether as a name
    (`exec(...)`, `load = __import__`) or an attribute (`builtins.exec`,
    `il.import_module`)."""
    if isinstance(node, ast.Import):
        found = [a.name for a in node.names if a.name.split(".")[0] in _DYNAMIC_MODULES]
        return f"import {found[0]}" if found else None
    if isinstance(node, ast.ImportFrom):
        if node.level == 0 and node.module and node.module.split(".")[0] in _DYNAMIC_MODULES:
            return f"from {node.module} import ..."
        return None
    if isinstance(node, ast.Name) and node.id in _DYNAMIC_NAMES:
        return node.id
    if isinstance(node, ast.Attribute) and node.attr in _DYNAMIC_NAMES:
        return f".{node.attr}"
    return None


class _Scan:
    """The project files one module pulls in, for one key computation."""

    def __init__(self, root: Path):
        self.root = root
        self.protected = _protected()

    def project_file(self, file: str | os.PathLike | None, importer_dir: Path) -> Path | None:
        """`file` resolved, if it is a project Python file: under the root or
        next to the importer, and not in the standard library, an installed
        package or aicad."""
        if not file or not str(file).endswith(".py"):
            return None
        path = Path(file).resolve()
        if _under(str(path), self.protected):
            return None
        return path if _within(path, self.root) or path.parent == importer_dir else None

    def lookup(self, name: str | None, parts: list[str], dirs: list[Path], required: bool,
               importer_dir: Path) -> list[tuple[Path, object]]:
        """The project file `name` imports: its module in `sys.modules`, else
        the file `parts` names in one of `dirs`. An unresolvable `required`
        name that looks like a project module (its first part is a file or
        directory in `dirs`) makes the part uncacheable."""
        module = sys.modules.get(name) if name else None
        if module is not None:
            path = self.project_file(getattr(module, "__file__", None), importer_dir)
            return [(path, module)] if path is not None else []
        for directory in dirs:
            *packages, last = parts
            base = directory.joinpath(*packages)
            for candidate in (base / f"{last}.py", base / last / "__init__.py"):
                if candidate.is_file():
                    path = self.project_file(candidate, importer_dir)
                    return [(path, None)] if path is not None else []
        first = parts[0]
        if required and any((d / first).is_dir() or (d / f"{first}.py").is_file() for d in dirs):
            raise _Uncacheable(f"cannot resolve the project import {name or '.'.join(parts)}")
        return []

    def imports(self, file: Path, text: bytes, module) -> list[tuple[Path, object]]:
        try:
            tree = ast.parse(text, filename=str(file))
        except (SyntaxError, ValueError):
            return []  # it cannot have been imported either; its bytes are still hashed
        here = file.parent
        top = [self.root, here]
        found: list[tuple[Path, object]] = []
        for node in ast.walk(tree):
            dynamic = _is_dynamic_import(node)
            if dynamic is not None:
                raise _Uncacheable(f"{file} imports dynamically ({dynamic}); its dependencies cannot be known")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    names = alias.name.split(".")
                    for i in range(1, len(names) + 1):
                        found += self.lookup(".".join(names[:i]), names[:i], top, i == len(names), here)
            elif isinstance(node, ast.ImportFrom):
                wanted = node.module.split(".") if node.module else []
                aliases = [a.name for a in node.names if a.name != "*"]
                dirs, above = top, []  # where the first name is looked for, and the package it is in (None: unknown)
                if node.level:
                    dirs = [here if node.level == 1 else here.parents[node.level - 2]]
                    try:
                        above = [importlib.util.resolve_name("." * node.level, getattr(module, "__package__", None))]
                    except ImportError:  # no module, or in no package that deep
                        above = None

                def named(parts: list[str]) -> str | None:
                    return None if above is None else ".".join(above + parts)

                for i in range(1, len(wanted) + 1):  # importing a.b.c runs a and a.b first (a folder alone has no code)
                    found += self.lookup(named(wanted[:i]), wanted[:i], dirs, i == len(wanted), here)
                for alias in aliases:
                    found += self.lookup(named(wanted + [alias]), wanted + [alias], dirs, False, here)
        return found

    def sources(self, module) -> tuple[list[list[str]], dict[str, str], list[list[object]]]:
        """`[path, sha256]` of `module`'s file and every project file it
        imports, transitively, the data files those read at import, and the
        profile fields their top levels read at import with the values they
        saw (`[name, canonical value]`, sorted, each pair once)."""
        digests: dict[Path, str] = {}
        data: dict[str, str] = {}
        reads: set[tuple[str, str]] = set()
        todo: list[tuple[Path, object]] = [(Path(module.__file__).resolve(), module)]
        while todo:
            file, mod = todo.pop()
            if file in digests:
                continue
            try:
                text = file.read_bytes()
            except OSError as err:
                raise _Uncacheable(f"cannot read {file}") from err
            digest = hashlib.sha256(text).hexdigest()
            executed = getattr(mod, "__aicad_sha256__", None) if mod is not None else None
            if executed is not None and executed != digest:
                raise _Uncacheable(f"{file} changed on disk since it was executed")
            digests[file] = digest
            data.update(_file_data.get(os.path.realpath(file), {}))
            seen = _import_reads.get(os.path.realpath(file), {})
            reads |= {(name, json.dumps(_canonical(value))) for name, value in seen.items()}
            todo += [(f, m) for f, m in self.imports(file, text, mod) if f not in digests]
        imported = [[name, json.loads(value)] for name, value in sorted(reads)]
        return sorted([_display(f, self.root), d] for f, d in digests.items()), data, imported


# --- the key -------------------------------------------------------------------------------------


def _canonical(value) -> object:
    if isinstance(value, dict):
        return sorted([repr(k), _canonical(v)] for k, v in value.items())
    return repr(value)


def check_dump(profile: Profile, materials: bool = True) -> list[list[object]]:
    """`_profile_dump` of every field a check or lint may read: all but those only the fab pack and the drawings read
    (`aicad.profile.not_checked()`: `[drawing]`, `[cnc] tolerance`), so a new drawing projection replays every check;
    with `materials` False, the analysis kits' material properties (`material_props`) left out too (the check cache's
    base: a keyed check that reads one keys on it itself, `Declaration.material_reads`)."""
    read = set(held_names(profile)) - not_checked()
    return _profile_dump(profile, read=read if materials else read - {"material_props"})


def _profile_dump(profile: Profile, read=None, part=None) -> list[list[object]]:
    """`[name, canonical value]` of the profile fields in `read` (a kit section's as `section.key`; None: all the
    project gives, `aicad.profile.held_names`, a default being its kit's source, keyed itself), sorted
    by name. With `part`,
    also what it inherits of `read`'s `part.<attr>` names (`aicad.run_context.INHERITED`): its own value, else its nearest
    ancestor's, None where none declares it (`Unkeyable` when it is not plain data). A field and what is laid over it
    are two entries (`process`, the project's, and `part.process`), so a part misses when either changes."""
    out = [[name, _canonical(read_value(profile, name))]
           for name in (held_names(profile) if read is None else read) if not name.startswith(INHERITED)]
    if part is not None:
        for name in read or ():
            if name.startswith(INHERITED):
                attr = name.removeprefix(INHERITED)
                out.append([name, plain_key(_declared(part, attr)[0], f"the {attr} it inherits")])
    return sorted(out, key=lambda row: row[0])


def profile_reads(part: Part, profile: Profile) -> frozenset[str]:
    """What `part`'s body may read of `profile` and of what it inherits (`aicad.profile.recording_reads`): what its
    recording read, and what each of its features' evaluation will (`Feature.read_profile`)."""
    with recording_reads() as reads:
        for feature in part.features:
            feature.read_profile(profile)
    return part.__dict__["_profile_reads"] | reads


def inherited(part: Part, profile: Profile) -> list[list[object]]:
    """`_profile_dump` of all `part` may inherit: what `aicad.process.check_part` reads (its process's own hook among
    it: a wood part's `grain`) and its features' evaluation does."""
    with recording_reads() as reads:
        try:
            check_part(part, profile)
        except AicadError:  # a refused value: the build says so; what was read is keyed
            pass
    reads |= profile_reads(part, profile)
    return _profile_dump(profile, {name for name in reads if name.startswith(INHERITED)}, part)


def _defining_module(cls: type):
    """The module `cls` was defined in, if it is still the live one."""
    module = vars(cls).get("_defining_module")
    if module is None or sys.modules.get(cls.__module__) is not module:
        return None
    file = getattr(module, "__file__", None)
    return module if file and os.path.isfile(file) else None


class Unkeyable(_Uncacheable):
    """A value the key cannot hold: not plain data (see `plain_key`)."""


_PLAIN_KINDS = "None, bools, numbers, strings, bytes, paths, ranges, quantities, enums, stacks, catalog items, " \
               "frozen dataclasses of these, and tuples, lists, dicts and sets of them"


def scalar_key(value) -> list | None:
    """The key material of a value that holds no other, by value and exact type; None for any other value (and for
    None, its own key). A float or complex by its repr, which is exact."""
    kind = type(value)
    if kind is bool:
        return ["bool", value]
    if kind is int:
        return ["int", str(value)]
    if kind is float:
        return ["float", repr(value)]
    if kind is str:
        return ["str", value]
    if kind is bytes:
        return ["bytes", value.hex()]
    if kind is Quantity:
        return ["quantity", repr(float(value.value)), value.dim]
    if kind is complex:
        return ["complex", repr(value)]
    if kind in (Decimal, Fraction):
        return [kind.__name__.lower(), str(value)]
    if kind is range:
        return ["range", value.start, value.stop, value.step]
    if isinstance(value, PurePath) and kind.__module__.startswith("pathlib"):
        return ["path", kind.__name__, str(value)]
    return None


def plain_key(value, what: str) -> object:
    """`value` as JSON-ready key material if it is plain data (`_plain_key`
    has the rules); `Unkeyable`, naming `what`, if it is not, or if it is
    nested too deeply to encode."""
    try:
        return _plain_key(value, what)
    except RecursionError:
        raise Unkeyable(f"{what} is too deeply nested to key") from None


def _plain_key(value, what: str, _stack: tuple = ()) -> object:
    """`value` as JSON-ready key material, by value and type, if it is plain
    data: None, a bool, int, float, complex, str or bytes, a `Decimal`,
    `Fraction`, `range` or pathlib path (by its string), a `Quantity`, an
    enum member, a `Stack` (by value), a frozen dataclass (catalog items are) of plain data, or a
    tuple, list, dict, set or frozenset of plain data (exact types; sets and
    dict items in a canonical order). Anything else (a part or feature, a
    function, a module, a namespace, any other object) raises `Unkeyable`
    naming `what`: its `repr()` may hold a memory address, which a
    long-lived process reuses, so keying it could hit a stale entry. Never
    keyed by `repr()` except for a float or complex, whose repr is exact."""

    kind = type(value)
    if value is None:
        return None
    scalar = scalar_key(value)
    if scalar is not None:
        return scalar
    if isinstance(value, enum.Enum):
        return ["enum", f"{kind.__module__}.{kind.__qualname__}", value.name]
    if id(value) in _stack:
        raise Unkeyable(f"{what} refers to itself")
    stack = (*_stack, id(value))
    if kind in (tuple, list):
        return [kind.__name__, [_plain_key(v, what, stack) for v in value]]
    if kind in (set, frozenset):
        items = [_plain_key(v, what, stack) for v in value]
        return [kind.__name__, sorted(items, key=lambda item: json.dumps(item, sort_keys=True))]
    if kind is dict:
        items = [[_plain_key(k, what, stack), _plain_key(v, what, stack)] for k, v in value.items()]
        return ["dict", sorted(items, key=lambda item: json.dumps(item[0], sort_keys=True))]
    if kind is Stack:  # L1: a value of named lengths, keyed by value like a frozen dataclass
        return ["stack", value.axis, _plain_key(value.start, what, stack),
                [[name, _plain_key(value.thickness(name), what, stack)] for name in value.names]]
    if (dataclasses.is_dataclass(value) and not isinstance(value, type)
            and kind.__dataclass_params__.frozen):
        return ["dataclass", f"{kind.__module__}.{kind.__qualname__}",
                [[f.name, _plain_key(getattr(value, f.name), what, stack)] for f in dataclasses.fields(value)]]
    if isinstance(value, Part):
        name = f"a part ({kind.__qualname__})"
    elif isinstance(value, Node):
        name = f"a feature ({kind.__qualname__})"
    else:
        name = f"a {kind.__qualname__}"
    raise Unkeyable(f"{what} holds {name}, not plain data ({_PLAIN_KINDS})")


def unkeyable_reason(part: Part, memo: dict | None = None) -> str | None:
    """Why `part`'s own params, external state or class data cannot be keyed
    (the first attribute that is not plain data, `plain_key`), or None."""
    try:
        _state(part, memo)
    except Unkeyable as err:
        return err.message
    return None


def _state(part: Part, memo: dict | None = None) -> tuple[list, list, list]:
    """`(class_state, params, external)` of `part` as plain key material;
    raises `Unkeyable` naming the first attribute that is not plain data (or
    one nested too deeply to encode). Computed once per part per build when
    given the build's `memo`."""
    slot = ("state", id(part))
    if memo is not None and slot in memo:
        state = memo[slot][1]
        if isinstance(state, Unkeyable):
            raise state
        return state
    try:
        try:
            classes = [[name, plain_key(value, f"the class attribute {name!r}")]
                       for name, value in class_state(type(part), render=lambda v: v)]
            params = sorted([name, plain_key(value, f"its param {name!r}")] for name, value in part.params().items())
            external = part.__dict__.get("_external", {})
            ext = sorted([name, plain_key(value, f"its external attribute {name!r}")]
                         for name, value in external.items())
        except RecursionError:  # e.g. while sorting deep items; plain_key catches its own
            raise Unkeyable("a param, external or class attribute is too deeply nested to key") from None
        state = (classes, params, ext)
    except Unkeyable as err:
        state = err
    if memo is not None:
        memo[slot] = (part, state)  # the part is kept so its id is not reused during the build
    if isinstance(state, Unkeyable):
        raise state
    return state


def key_material(part: Part, profile: Profile, memo: dict | None = None) -> dict | None:
    """Everything `part_key()` hashes, JSON-ready (see the module
    docstring), or None if `part` or a descendant cannot be keyed."""
    memo = {} if memo is None else memo
    cls = type(part)
    module = _defining_module(cls)
    if module is None:
        return None
    part.record()
    if part.inputs_changed():
        return None
    file = Path(module.__file__).resolve()
    root_text = getattr(module, "__aicad_root__", None)
    root = Path(root_text).resolve() if root_text else find_root(file)
    scanned = _sources(root, file, module, memo)
    if scanned is None:
        return None
    sources, data, import_reads = scanned
    kits = kit_sources(memo)
    if kits is None:
        return None
    data = {**data, **dict(part.__dict__.get("_data_deps", ()))}
    try:
        classes, params, external = _state(part, memo)
        read = _profile_dump(profile, profile_reads(part, profile), part)
    except Unkeyable:
        return None
    children = []
    for name, child in sorted(part.children.items()):
        key = part_key(child, profile, memo)
        if key is None:
            return None
        children.append([name, key])
    return {
        "class": cls.__qualname__,
        "root": str(root),
        "module": _display(file, root),
        "sources": sources,
        "class_state": classes,
        "params": params,
        "external": external,
        "data": sorted([path, digest] for path, digest in data.items()),
        # only what its recording read and its evaluation will
        "profile": read,
        # and those its source modules' top levels read at import, at the values they saw
        "import_profile": import_reads,
        "versions": _versions(),
        "kits": kits,
        "children": children,
    }


def kit_sources(memo: dict | None = None) -> list[list[str]] | None:
    """`[path, sha256]` of the source of every loaded kit outside aicad (the module docstring's `kits`), sorted;
    None when one cannot be keyed (its source changed on disk since it was loaded, or a project's imports
    dynamically). Once per build (`memo`)."""
    memo = {} if memo is None else memo
    slot = ("kits",)
    if slot not in memo:
        try:
            memo[slot] = _kit_sources()
        except _Uncacheable:
            memo[slot] = None
    return memo[slot]


def _kit_sources() -> list[list[str]]:
    now = _read_kits()
    for kit in kits():  # as first read since it loaded: what the running code was made from
        mine = {path: digest for path, digest in now.items() if path[0] == kit.module}
        if _KIT_READ.get(kit.module, (None,))[0] != since(kit.name):
            _KIT_READ[kit.module] = (since(kit.name), mine)
        loaded = _KIT_READ[kit.module][1]
        if any(loaded.get(path, digest) != digest for path, digest in mine.items()):
            raise _Uncacheable("a kit's source changed on disk since it was loaded")
    return sorted([path, digest] for path, digest in {(path, digest) for (_, path), digest in now.items()})


_KIT_READ: dict = {}  # a kit's module -> (when it was registered, its sources' digests as first read)


def _read_kits() -> dict[tuple, str]:
    """(its kit's module, path) -> sha256 of every kit's source outside aicad, as it is on disk now."""
    protected = _protected()
    digests: dict[tuple, str] = {}
    for kit in kits():
        module = sys.modules.get(kit.module)
        file = vars(module).get("__file__") if module is not None else None
        if not file or _under(file, (_PACKAGE,)):  # aicad's own: in `_versions`
            continue
        installed = _under(file, protected)
        if installed:  # an installed kit: its whole top-level package, whatever it imports of itself
            module = sys.modules.get(kit.module.partition(".")[0], module)
            file = vars(module).get("__file__") or file
        file = Path(file).resolve()
        package = vars(module).get("__path__")
        base = file.parents[vars(module)["__name__"].count(".") + bool(package)]  # the folder it is imported from
        if package:
            top = file.parent
            files = [p for p in top.rglob("*") if p.is_file()
                     and not any(part == "__pycache__" or part.startswith(".") for part in p.relative_to(top).parts)]
        else:
            files = [file]
        for path in files:
            try:
                digests[kit.module, _display(path, base)] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError as err:
                raise _Uncacheable(f"cannot read {path}") from err
        if installed:
            continue
        scan = _Scan(base)
        prefix = kit.module + "."
        for name, mod in list(sys.modules.items()):
            if mod is not None and (name == kit.module or name.startswith(prefix)) and vars(mod).get("__file__"):
                listed, _, _ = scan.sources(mod)
                digests.update(((kit.module, path), digest) for path, digest in listed)
    return digests


def _sources(root: Path, file: Path, module, memo: dict):
    """`_Scan(root).sources(module)`, or None when it is uncacheable, once
    per module in a build (`memo`): every part of a module shares its scan,
    which reads, hashes and parses the module and each project file it
    imports (the slat bed's 60 parts paid 0.9s for it, scan by scan)."""
    slot = ("sources", str(root), str(file), id(module))
    if slot not in memo:
        try:
            memo[slot] = (module, _Scan(root).sources(module))  # the module kept so its id is not reused
        except _Uncacheable:
            memo[slot] = (module, None)
    return memo[slot][1]


def part_key(part: Part, profile: Profile, memo: dict | None = None) -> str | None:
    """`part`'s cache key under `profile`: a sha256 hex digest of
    `key_material()`, or None if it cannot be cached. `memo` (a dict kept
    for one build) saves recomputing the keys of shared subtrees."""
    memo = {} if memo is None else memo
    if id(part) in memo:
        return memo[id(part)][1]
    material = key_material(part, profile, memo)
    key = None
    if material is not None:
        key = hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    memo[id(part)] = (part, key)  # the part is kept so its id is not reused during the build
    return key


def cut_key(target_key: str | None, tool_keys: list[str | None], relative: list[list[list[float]]],
            clearance: float, name: str = "") -> str | None:
    """The cache key of a cut's result (spec §5.3): a sha256 over
    `["cut", FORMAT, name, target_key, tool_keys, relative, clearance]`.
    `target_key` and each of `tool_keys` is that part's effective key: its
    own part key, or the key of the last cut applied to it (which holds the
    cuts before it), so a cut applied to a tool changes the key of every cut
    it makes; the evaluator prefixes each tool key with the tool's name,
    which its faces' `cut_by` tags carry. `relative` is each tool's placement
    relative to the target's, a 4 x 4 matrix rounded to 1e-9, so moving the
    whole assembly hits; `name` is the cut's own name in the assembly, which
    the entry's tags name. Any key None is None: not cached."""
    if target_key is None or any(k is None for k in tool_keys):
        return None
    rounded = [[[round(float(c), 9) + 0.0 for c in row] for row in matrix] for matrix in relative]
    material = ["cut", FORMAT, name, target_key, list(tool_keys), rounded, round(float(clearance), 9) + 0.0]
    return hashlib.sha256(json.dumps(material, separators=(",", ":")).encode()).hexdigest()


def cut_paths(cut) -> tuple:
    """`(path_of, node_of)` of a cut entry: the target's own graph
    (`graph_paths`), plus each cut of the assembly as `@<name>`."""
    path_of, node_of = graph_paths(cut.target)
    from aicad.core.boolean import Cut

    cuts = {f"@{c.name}": c for c in cut.owner.__dict__.get("_features", ()) if isinstance(c, Cut)}
    paths = {id(c): path for path, c in cuts.items()}

    def cut_path_of(node) -> str:
        return paths[id(node)] if id(node) in paths else path_of(node)

    def cut_node_of(path: str):
        return cuts[path] if isinstance(path, str) and path in cuts else node_of(path)

    return cut_path_of, cut_node_of


# --- the cache -----------------------------------------------------------------------------------


class BuildCache:
    """Cached local bodies by part key: in memory, and on disk under `dir`
    when one is given (`None`: memory only). The memory store keeps the
    most recently used entries up to `max_memory_bytes` in total; an entry
    larger than that is only kept on disk."""

    def __init__(self, dir: str | os.PathLike | None = None, *, max_memory_bytes: int = MAX_MEMORY_BYTES,
                 max_size: int | None = None):
        self.dir = Path(dir) if dir is not None else None
        self.max_memory_bytes = max_memory_bytes
        self.max_size = max_size  # the project's cap in bytes; None: $AICAD_CACHE_MAX's, else 2 GB (`cap`)
        self._memory: OrderedDict[str, bytes] = OrderedDict()
        self._memory_bytes = 0
        self._touched: dict[Path, float] = {}  # when this process last knew each disk entry's mtime fresh
        self._stores = store_gc.Tracker()

    @property
    def cap(self) -> int:
        """The disk store's size cap in bytes (`aicad.store_gc.cap_or_default`)."""
        return store_gc.cap_or_default(self.max_size)

    @property
    def memory_bytes(self) -> int:
        """The total size of the entries held in memory."""
        return self._memory_bytes

    @property
    def memory_entries(self) -> int:
        """The number of entries held in memory. (Not `__len__`: an empty
        cache must stay truthy.)"""
        return len(self._memory)

    def _remember(self, key: str, data: bytes) -> None:
        self._forget(key)
        if len(data) > self.max_memory_bytes:
            return
        self._memory[key] = data
        self._memory_bytes += len(data)
        while self._memory_bytes > self.max_memory_bytes:
            _, old = self._memory.popitem(last=False)
            self._memory_bytes -= len(old)

    def _forget(self, key: str) -> None:
        old = self._memory.pop(key, None)
        if old is not None:
            self._memory_bytes -= len(old)

    @classmethod
    def for_root(cls, root: str | os.PathLike) -> "BuildCache":
        """A cache on disk at `<root>/.aicad/cache`, capped at the project's `[cache] max_size`."""
        from aicad.profile import cache_max_size

        return cls(Path(root) / ".aicad" / "cache", max_size=cache_max_size(root))

    def key(self, part: Part, profile: Profile, memo: dict | None = None) -> str | None:
        return part_key(part, profile, memo)

    def verdict_key(self, root_key: str, profile: Profile, debug: bool, allows: list = ()) -> str:
        """The key of a build's verdicts (`aicad.verdicts`): the root part's
        key, which covers every part, cut and source in its tree, with the
        whole profile (the lints read fields no part key holds: `fdm.min_wall`,
        `fdm.max_overhang`, `fdm.build_volume`, ...) less the fields only drawings
        read (`profile.not_checked()`), the versions, `debug` (an
        error's `detail`) and where the aicad package is (a diagnostic's
        source may point into it: two checkouts of the same files sharing a
        project's cache must not replay each other's), and the tree's allows
        (`_build._allow_material`)."""
        material = ["verdicts", _VERDICT_FORMAT, root_key, check_dump(profile), _versions(), bool(debug),
                    str(_PACKAGE), list(allows)]
        return hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def unkeyable(self, part: Part, memo: dict | None = None) -> str | None:
        """Why `part` cannot be keyed, if its own state is not plain data."""
        return unkeyable_reason(part, memo)

    def _file(self, key: str) -> Path:
        return self.dir / f"{key}{SUFFIX}"

    def has(self, key: str) -> bool:
        """An entry is held under `key`, in memory or on disk (not read: it may still prove unreadable)."""
        return key in self._memory or (self.dir is not None and self._file(key).is_file())

    def get(self, key: str) -> bytes | None:
        """The entry's bytes, from memory or else from disk; None if absent
        or unreadable (an unreadable file is deleted)."""
        data = self._memory.get(key)
        if data is not None:
            self._memory.move_to_end(key)
            if self.dir is not None:
                self._touch(self._file(key))
            return data
        if self.dir is None:
            return None
        path = self._file(key)
        try:
            with open(path, "rb") as fh:
                data = fh.read()
                self._touch(path, fh.fileno())
        except FileNotFoundError:  # never stored, or another process collected it
            return None
        except OSError:
            self.discard(key)
            return None
        self._remember(key, data)
        return data

    def _touch(self, path: Path, fd: int | None = None) -> None:
        """Mark a disk entry used, for the collector's LRU: at most one fstat and utime a minute per entry, and
        no syscall at all for an entry this process saw fresh in the last minute."""
        now = time.time()
        if now - self._touched.get(path, -math.inf) <= store_gc.TOUCH_AFTER:
            return
        store_gc.touch(path, now=now, fd=fd)
        self._touched[path] = now

    def put(self, key: str, data: bytes) -> None:
        """Keep `data` in memory and, with a `dir`, write it atomically (a
        temp file, then `os.replace`). A failed write is ignored."""
        self._remember(key, data)
        if self.dir is None:
            return
        temp = None
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(dir=self.dir, prefix=f".{key}.", suffix=".tmp")
            with os.fdopen(fd, "wb") as out:
                out.write(data)
            path = self._file(key)
            os.replace(temp, path)
            temp = None
            self._touched[path] = time.time()
            self._stores.stored(path, len(data))
        except OSError:
            pass
        finally:
            if temp is not None:
                try:
                    os.unlink(temp)
                except OSError:
                    pass

    def facets_dir(self) -> Path | None:
        """The facet store's directory beside this cache's (`<root>/.aicad/facets`), or None without a disk store."""
        return None if self.dir is None else self.dir.parent / FACETS

    def gc_scope(self) -> tuple | None:
        """`(sentinel, dirs, suffixes)` of the one cap the cache and its facet store share (`aicad.store_gc`), or
        None without a disk store."""
        if self.dir is None:
            return None
        return store_gc.sentinel_of(self.dir), [self.dir, self.facets_dir()], SHARED

    def after_build(self) -> "store_gc.Collected | None":
        """Once a build is done: when it stored anything, collect the disk store (and the facet store beside it,
        under the same cap) if its estimated size is over the cap (`aicad.store_gc.Tracker`), never the entry stored
        last. The collection, or None."""
        if self.dir is None:
            self._stores = store_gc.Tracker()
            return None
        sentinel, dirs, suffixes = self.gc_scope()
        return self._stores.after_stores(sentinel, dirs, suffixes, self.cap)

    def collect(self, cap: int | None = None) -> "store_gc.Collected | None":
        """Collect the disk store and the facet store beside it now: down to 80% of `cap` (default: `self.cap`,
        which they share) when over it, never the entry stored last; stale `*.tmp` files in either go too. None
        without a disk store."""
        if self.dir is None:
            return None
        cap = self.cap if cap is None else cap
        keep = [self._stores.last] if self._stores.last else []
        _, dirs, suffixes = self.gc_scope()
        done = store_gc.collect(dirs, suffixes, cap, keep)
        if self.dir.is_dir():
            store_gc.write_sentinel(store_gc.sentinel_of(self.dir),
                                    {"bytes": done.bytes, "entries": done.entries, "scanned": time.time()})
        return done

    def clear(self) -> "store_gc.Collected | None":
        """Empty the disk store, with what is kept of its entries (the collector's sentinel, the last-result index:
        `aicad.check_index`), and the memory store. None without a disk store."""
        self._memory.clear()
        self._memory_bytes = 0
        self._touched.clear()
        self._stores = store_gc.Tracker()
        if self.dir is None:
            return None
        done = store_gc.clear([self.dir], SUFFIX)
        for kept_beside in (store_gc.sentinel_of(self.dir), check_index.index_path(self)):
            store_gc._unlink(kept_beside)
        return done

    def discard(self, key: str) -> None:
        """Forget the entry, in memory and on disk."""
        self._forget(key)
        if self.dir is not None:
            try:
                self._file(key).unlink()
            except OSError:
                pass

    def load(self, part: Part, key: str) -> tuple[bool, LocalBody | None]:
        """`(hit, local body and datums)` for `part` (recorded) under `key`. A corrupt
        entry, or one whose tags the fresh graph lacks, is discarded: a miss."""
        data = self.get(key)
        if data is None:
            return False, None
        try:
            return True, load_local(data, graph_paths(part)[1])
        except Exception:
            self.discard(key)
            return False, None

    def load_cut(self, cut, key: str) -> tuple[bool, LocalBody | None]:
        """`(hit, the target's cut body)` of `cut` under `key` (`cut_key`). A
        corrupt entry, or one whose tags the fresh graph lacks, is
        discarded: a miss."""
        data = self.get(key)
        if data is None:
            return False, None
        try:
            return True, load_local(data, cut_paths(cut)[1])
        except Exception:
            self.discard(key)
            return False, None

    def store_cut(self, cut, key: str, local: LocalBody) -> None:
        """Cache `cut`'s result: the target's cut body in its own frame, and
        the removed region; one that cannot be serialized is skipped."""
        try:
            data = dump_tagged(local.body, cut_paths(cut)[0], tools=local.tools)
        except Exception:
            return
        self.put(key, data)

    def store(self, part: Part, key: str, local: LocalBody) -> None:
        """Cache `part`'s local body, datum frames, selector roles, notes, tool boxes, drilled frames and resolved
        xyz points; one that cannot be serialized is skipped."""
        try:
            data = dump_tagged(local.body, graph_paths(part)[0], local.datums, local.roles, local.notes,
                               local.tools, local.drilled, local.points)
        except Exception:
            return
        self.put(key, data)
