"""Kits (open core spec §4.2): one declaration per kit, `Kit`, and the one registry of them, so a kit plugs in as one
self-contained package and the core iterates the registry, never naming a kit.

A kit's module ends with its declaration, registered on import:

    KIT = register(Kit(name="cnc", module=__name__, summary="...", requires=("mech",)))

- `name`, `module` (its package: where its code lives, which the core never imports) and `summary`;
- `requires`: the kits it builds on (the kits whose packages it imports: tests/architecture/test_kit_requires.py);
- `parts`: the module the catalog reads its part classes from (`aicad.library.builtin`), when not `module` itself;
- the analysis section, flat: `facets`, `shapes`, `entities`, `fallbacks`, `plugins`, `stored`, `views`, `model`,
  `solvers`, `readers`, `codes`, `tables` and `asking`, each checked and merged by its handler, `aicad.analysis.kits`
  (its module docstring says what each declares).

- the process section: `processes`, its manufacturing processes (`aicad.process.Process`, one kit per kind, with
  their hooks and lint infos), merged into the process registry; `packs`, the kernel modules that write its own folders
  of the fab pack (each `pack_of(result)`: the cnc kit's `controller/`); `warnings`, the codes its checks warn with,
  which `allow()` takes (a weld's acute dihedral); `stops`, the codes its refusals and failed checks stop a build
  with, which `allow()` refuses (a gear refused at its line); `scopable`, those of its `warnings` whose findings flag
  what they are about (a check's `warn_flags()`: a belt rule's belt), so `allow(code, on=)` narrows them; each by
  its handler, `aicad.kit.process_section`.

- the settings section: `settings`, its `project.toml` sections (`aicad.settings.Settings` classes, one kit per
  section), merged into the settings registry, by its handler, `aicad.kit.settings_section`.

- the materials section: `properties`, the material properties it owns (`aicad.materials.Property`); `models`, the
  property sets its checks require (`aicad.materials.Model`); `materials`, the materials it adds
  (`aicad.materials.Material`); `material_values`, values it gives another owner's material (`aicad.materials.Values`:
  the fdm kit's printing data); each owned per name (a value per material, process and property), by its handler,
  `aicad.kit.material_section`.

- the traits section: `traits`, the part traits it adds (`aicad.traits.Trait`, one kit per name, each with the
  capabilities the core's checks read it by), merged into the trait registry, by its handler, `aicad.kit.trait_section`.

- the catalogue section: `rows`, its catalogue rows (`"module:attr"` names of lists of rows, read on first use after
  the core's), `rank`, where they rank in a search (`"parts"`, a machine's parts, before the core's; `"wiring"`, what
  wires a machine, after the core's cables, clips and sockets), and `kinds`, the kinds of row it adds
  (`aicad.library.lookup_kinds.Kind`: a query, how to declare your own), by its handler, `aicad.kit.catalog_section`.

- the relations section: `relation_kinds`, the relation kinds it adds (`aicad.core.relations.RelationKind`, one kit
  per name: what each leaves free, the overlap it explains, whether it joins), merged into the kinds registry that
  `relate()` and a joint's `kind=` read, and `relation_finders`, its finders of relations on a built tree (each a
  `"module:function"` name or a callable, `finder(built) -> [Relation]`, run by `aicad.kernel.related` after the
  core's), and `flows`, the kinds of connection it adds (`aicad.core.connect.Flow`), by its handler,
  `aicad.kit.relation_section`;

- the output section: `drawing_marks` and `step_marks`, what it adds to a part's drawing and to a STEP file from the
  records its parts keep, and `step_lines`, those records written again from a STEP file, by its handler, `aicad.kit.output_section`.

Each handler has
`invalid(kit)` (what is wrong with it alone), `owned(kit)` (what it takes a name of, by kind), `core_clash(kit)` (a
name the core has), `refs(kit, every)` (its names of other kits' things, among the core's and those of `every`, the
kits registered with it) and `merged(kits)` (its registries made whole from the core's and the kits', in load order);
`error`, the error class it refuses with. A change of the registry is checked first and then merged whole
(`_commit`): it takes, or every registry stays as it was. What code keeps of a registry it keeps by `per_registry`.

Discovery: the built-in kits are found, not listed: `CORE` (the core's own facets, the `declared` kit) first, then one
file per kit, `aicad/builtin_kits/<name>.kit`, holding its module's name on one line; then every installed
package's `aicad.kits` entry point (`<name> = "<module>"`); a project's kits are listed in `project.toml`'s
`[project] kits`. `load_builtin` imports them on first read of the registry (or the first `register` of any other kit, so they always
come first). Order: by requirement, then by file name (the core's first, entry points after the files), then in
registration order. A requirement missing is refused by name ("kit 'cnc' needs 'mech', which is not registered"), and
a cycle with its path; a kit registered after the built-in ones gets its requirement loaded by name first (a built-in
file's or an entry point's). A name (a kit's, or one a section owns) has one kit: `register` refuses a clash, naming
both.

Kernel functions are named as `"module:function"` strings (`function`), read on first use, so this registry and a
kit's declaration stay pure: never imports OCP, `aicad.kernel` or a kit."""
import sys
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import wraps
from importlib import import_module
from pathlib import Path

from aicad.errors import AicadError
from aicad.run_context import profile_reads

CORE = "aicad.analysis.fallbacks"  # the core's own kit, `declared`: temperature and modulus, the first loaded
FOLDER = Path(__file__).parents[1] / "builtin_kits"
SUFFIX = ".kit"
GROUP = "aicad.kits"  # the entry-point group an installed kit package names its module in
# each section's handler module
SECTIONS = ("aicad.analysis.kits", "aicad.kit.process_section", "aicad.kit.settings_section", "aicad.kit.material_section",
            "aicad.kit.trait_section", "aicad.kit.catalog_section", "aicad.kit.relation_section", "aicad.kit.output_section")

KITS: dict = {}  # name -> Kit, in load order (by requirement, then by file name, then registered)
_STATE = {"loaded": False, "loading": False, "pending": [], "found": None, "entries": None, "dists": {},
          "generation": 0}  # generation: bumped at each change of the registry (`generation()`)


class KitError(AicadError):
    """A kit refused: a malformed declaration, a name another kit has, a requirement missing or a cycle, a built-in
    file or entry point whose module fails to import or registers no kit of its name, one entry-point name given by
    two packages, a kit unregistered from under another that requires it (`bad-kit`)."""

    code = "bad-kit"


@dataclass(frozen=True)
class Kit:
    """One kit (the module docstring lists what each field declares). `plugin_names`: its fallbacks' and plugins'
    names, made from them."""

    name: str
    module: str
    summary: str = ""
    requires: tuple = ()
    parts: str | None = None
    # the analysis section (`aicad.analysis.kits`)
    facets: tuple = ()
    shapes: tuple = ()
    entities: dict = field(default_factory=dict, hash=False)
    fallbacks: tuple = ()
    plugins: tuple = ()
    stored: bool = True
    views: tuple = ()
    model: str | None = None
    solvers: tuple = ()
    readers: tuple = ()
    codes: tuple = ()
    tables: tuple = ()
    asking: str = ""
    # the process section (`aicad.kit.process_section`)
    processes: tuple = ()
    packs: tuple = ()
    warnings: tuple = ()
    stops: tuple = ()
    scopable: tuple = ()
    # the settings section (`aicad.kit.settings_section`)
    settings: tuple = ()
    # the materials section (`aicad.kit.material_section`)
    properties: tuple = ()
    models: tuple = ()
    materials: tuple = ()
    material_values: tuple = ()
    # the traits section (`aicad.kit.trait_section`)
    traits: tuple = ()
    # the catalogue section (`aicad.kit.catalog_section`)
    rows: tuple = ()
    rank: str = "parts"
    kinds: tuple = ()
    # the relations section (`aicad.kit.relation_section`)
    relation_kinds: tuple = ()
    relation_finders: tuple = ()
    flows: tuple = ()
    # the output section (`aicad.kit.output_section`)
    drawing_marks: tuple = ()
    step_marks: tuple = ()
    step_lines: tuple = ()
    plugin_names: tuple = field(init=False, default=())

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or not isinstance(self.module, str) or not self.module:
            raise KitError(f"kit {self.name!r}: name and module are non-empty strings")
        if not isinstance(self.requires, tuple) or not all(isinstance(r, str) and r for r in self.requires):
            raise KitError(f"kit {self.name!r}: requires is a tuple of kit names, got {self.requires!r}")
        if self.name in self.requires:
            raise KitError(f"kit {self.name!r} requires itself")
        if self.parts is not None and (not isinstance(self.parts, str) or not self.parts):
            raise KitError(f"kit {self.name!r}: parts is a module's name or None, got {self.parts!r}")
        for section in _sections():
            bad = section.invalid(self)
            if bad is not None:
                raise section.error(f"kit {self.name!r}: {bad}")
        object.__setattr__(self, "plugin_names", tuple(p.name for p in (*self.fallbacks, *self.plugins)))


def _sections() -> tuple:
    return tuple(import_module(s) for s in SECTIONS)


# --- discovery -----------------------------------------------------------------------------------------------------


def builtin_files() -> dict:
    """kit name -> its module, one per `builtin_kits/<name>.kit` file, in the files' name order (read once)."""
    if _STATE["found"] is None:
        found = {}
        for path in sorted(FOLDER.glob(f"*{SUFFIX}")):
            module = path.read_text(encoding="utf-8").strip()
            if module:
                found[path.name.removesuffix(SUFFIX)] = module
        _STATE["found"] = found
    return _STATE["found"]


def builtin_modules() -> tuple:
    """`CORE`, then every module a built-in file names, in the files' name order."""
    return (CORE, *dict.fromkeys(builtin_files().values()))


def entry_kits() -> dict:
    """kit name -> its module, each installed package's `aicad.kits` entry point (`<name> = "<module>"`, or
    `"<module>:<attr>"`, its module read), by name; read when the built-in kits load. Two packages giving one name
    two modules are refused, naming both (a name has one kit)."""
    if _STATE["entries"] is None:
        import importlib.metadata

        found, dists = {}, {}
        for ep in sorted(importlib.metadata.entry_points(group=GROUP), key=lambda e: e.name):
            module, dist = ep.value.partition(":")[0].strip(), _dist(ep)
            if ep.name in found and found[ep.name] != module:
                raise KitError(f"the {GROUP} entry point {ep.name!r} is given twice: {module} ({dist}) and "
                               f"{found[ep.name]} ({dists[ep.name]}); a name has one kit, so uninstall one")
            found.setdefault(ep.name, module)
            dists.setdefault(ep.name, dist)
        _STATE["dists"] = dists
        _STATE["entries"] = found
    return _STATE["entries"]


def _dist(ep) -> str:
    """The distribution an entry point comes from, said ("an unknown package" where it has none)."""
    return f"the package {ep.dist.name}" if ep.dist is not None and ep.dist.name else "an unknown package"


def _find(name: str) -> str | None:
    """The module that registers the kit `name`: a built-in file's, else an entry point's, else None."""
    return builtin_files().get(name) or entry_kits().get(name)


def _rank(kit: Kit) -> int:
    order = builtin_modules()
    if kit.module in order:
        return order.index(kit.module)
    entries = list(entry_kits().values()) if _STATE["entries"] is not None else []
    return len(order) + (entries.index(kit.module) if kit.module in entries else len(entries))


# --- registering ---------------------------------------------------------------------------------------------------


def _owned(kit: Kit) -> dict:
    """What `kit` takes a name of, by kind, across every section (a code is one name whichever section claims it: an
    analysis kit's `Code`, a process's lint)."""
    out: dict = {}
    for section in _sections():
        for what, names in section.owned(kit).items():
            out.setdefault(what, set()).update(names)
    return out


def _clash(kit: Kit) -> tuple | None:
    """`(section, why)` where `kit` takes a name another kit or the core has, else None."""
    for section in _sections():
        mine = section.owned(kit)
        for other in KITS.values():
            if other.name == kit.name:
                continue
            theirs = _owned(other)
            for what in mine:
                both = sorted(mine[what] & theirs.get(what, set()))
                if both:
                    return section, f"its {what} {both[0]!r} is the {other.name} kit's ({other.module})"
        why = section.core_clash(kit)
        if why is not None:
            return section, why
    return None


def _refs(kit: Kit, every: dict) -> None:
    for section in _sections():
        why = section.refs(kit, every)
        if why is not None:
            raise section.error(f"kit {kit.name!r} ({kit.module}): {why}")


def cycle(graph: dict) -> list | None:
    """A cycle of `graph` (name -> the names it requires), as its path (`["a", "b", "a"]`), else None."""
    state: dict = {}

    def visit(name, path):
        state[name] = 1
        for req in graph.get(name, ()):
            if state.get(req) == 1:
                return [*path[path.index(req):], req]
            if req in graph and req not in state:
                found = visit(req, [*path, req])
                if found:
                    return found
        state[name] = 2
        return None

    for name in sorted(graph):
        if name not in state:
            found = visit(name, [name])
            if found:
                return found
    return None


def _requirements(kit: Kit) -> None:
    """Load what `kit` requires (a built-in file's or an entry point's kit, by name), and refuse a requirement that is
    still missing, or a cycle."""
    pending = _STATE["pending"]
    pending.append(kit.name)
    try:
        for req in kit.requires:
            if req in KITS:
                continue
            if req in pending:
                path = [*pending[pending.index(req):], req]
                raise KitError(f"kit {kit.name!r}: its requirements make a cycle ({' -> '.join(path)})")
            module = _find(req)
            if module is not None:
                where = (f"aicad/builtin_kits/{req}{SUFFIX}" if req in builtin_files() else _entry_where(req))
                _imported(req, module, where)
            if req not in KITS:
                raise KitError(f"kit {kit.name!r} needs {req!r}, which is not registered (no built-in kit, entry "
                               f"point or registered kit has that name)")
    finally:
        pending.pop()
    graph = {k.name: k.requires for k in KITS.values()}
    graph[kit.name] = kit.requires
    found = cycle(graph)
    if found is not None and kit.name in found:
        raise KitError(f"kit {kit.name!r}: its requirements make a cycle ({' -> '.join(found)})")


def register(kit: Kit) -> Kit:
    """Add `kit` to the registry (again, from the same module: replaced, as a module reloaded), its sections merged by
    their handlers; the built-in kits are loaded first. Refused where it takes a name another kit or the core has,
    names a thing no kit gives, or misses a requirement (loaded by name first) or closes a cycle. Returns it, so a
    kit module writes `KIT = register(Kit(...))`."""
    if not isinstance(kit, Kit):
        raise KitError(f"register() takes a Kit, got {type(kit).__name__}")
    early = not _STATE["loaded"] and (_STATE["loading"] or kit.module in builtin_modules())
    if not early:
        load_builtin()  # early registration: the built-in kits first (a no-op while they load)
    old = KITS.get(kit.name)
    if old is not None and old.module != kit.module:
        raise KitError(f"kit {kit.name!r} ({kit.module}): the name is the {old.module} kit's; a name has one kit")
    clash = _clash(kit)
    if clash is not None:
        section, why = clash
        raise section.error(f"kit {kit.name!r} ({kit.module}): {why}; a name has one kit")
    if not early:
        _requirements(kit)
    _commit({**KITS, kit.name: kit})
    return kit


def unregister(*names: str) -> None:
    """Take the kits `names` out of the registry together, with what their sections added (a name not registered is
    passed over). Refused, changing nothing, where a kit that stays requires one of them: it would be left
    registered without its requirement, which `register` never allows."""
    gone = set(names)
    for other in KITS.values():
        needs = sorted(gone & set(other.requires)) if other.name not in gone else []
        if needs:
            raise KitError(f"kit {needs[0]!r} cannot be unregistered: the kit {other.name!r} ({other.module}) "
                           f"requires it (unregister them together)")
    _commit({name: kit for name, kit in KITS.items() if name not in gone})


@contextmanager
def registered(kit: Kit):
    """`kit` registered for the block (a test's own kit), then taken out again; where its name was registered already
    (from the same module: a reload), that kit is registered again after."""
    load_builtin()
    old = KITS.get(kit.name)
    register(kit)
    try:
        yield kit
    finally:
        if old is not None:
            register(old)
        else:
            unregister(kit.name)


def restore(every: dict) -> None:
    """Make `every` (an earlier copy of `KITS`) the registry again, where it is no longer: what a load nested in
    another one registered goes with its modules (`aicad.project`)."""
    if len(every) != len(KITS) or any(KITS.get(name) is not kit for name, kit in every.items()):
        _commit(every)


def _ordered(every: dict) -> list:
    """The kits of `every` in load order whatever order they were imported in: each after what it requires, else by
    rank (the core's, the built-in files', the entry points'), else in registration order."""
    waiting = sorted(every.values(), key=_rank)  # stable: registration order among equals
    done, ranked = set(), []
    while waiting:
        i = next((i for i, k in enumerate(waiting) if all(r in done or r not in every for r in k.requires)), 0)
        kit = waiting.pop(i)
        ranked.append(kit)
        done.add(kit.name)
    return ranked


def _commit(every: dict) -> None:
    """Make `every` (name -> kit) the registry: refused, changing nothing, where a kit new to it, or any kit once one
    was replaced or taken out, names a thing the core and `every` do not give (not asked before the built-in kits have
    all loaded: `load_builtin` asks it of every one then). A section that fails to merge leaves the registry, and
    every section's, as they were."""
    before = list(KITS.values())
    if _STATE["loaded"]:
        kept = all(every.get(k.name) is k for k in before)
        for kit in every.values():
            if not kept or KITS.get(kit.name) is not kit:
                _refs(kit, every)
    try:
        _merge(_ordered(every))
    except BaseException:
        _merge(before)
        raise


def _merge(ranked: list) -> None:
    KITS.clear()
    KITS.update((k.name, k) for k in ranked)
    _STATE["generation"] += 1
    for section in _sections():
        section.merged(ranked)


def _imported(name: str, module: str, where: str) -> None:
    """Import `module`, which `where` (a built-in file, an entry point) says registers the kit `name`. A module that
    fails to import is refused naming `where`, with its error, and what it registered before failing is taken out
    again (the next read imports it afresh, failing the same way); so is one that registers no kit of that name, or
    one from another module."""
    before = set(KITS)
    try:
        import_module(module)
    except Exception as err:  # builtin-ok: whatever an installed kit's module raises is its package's to fix
        # a kit registered by a module whose import then failed (Python drops the module, so the next import runs it
        # again and registers it again): taken out, so no kit stays without its module
        stray = [k for k, kit in KITS.items() if k not in before and kit.module not in sys.modules]
        if stray:
            unregister(*stray)
        if isinstance(err, AicadError):
            raise
        raise KitError(f"{where} names the kit {name!r} ({module}), but its module fails to import: "
                       f"{type(err).__name__}: {err}") from err
    if name not in KITS:
        raise KitError(f"{where} names the kit {name!r} ({module}), but its module registers no kit of that name")
    if KITS[name].module != module:
        raise KitError(f"{where} names the kit {name!r} ({module}), but its module registers the kit of "
                       f"{KITS[name].module}; a kit's module is the one that names it")


def _entry_where(name: str) -> str:
    """An entry point, said: its name and the package it comes from."""
    dist = _STATE["dists"].get(name)
    return f"the {GROUP} entry point {name!r}" + (f" of {dist}" if dist else "")


def load_builtin() -> None:
    """Import every built-in kit once (each registers itself on import), then every entry point's, then check each
    kit's requirements (a cycle refused) and what it names of the others. Marked loaded only when every one has; one
    that fails leaves it unloaded (the next read tries again) and raises. A call while they load does nothing."""
    if _STATE["loaded"] or _STATE["loading"]:
        return
    _STATE["loading"] = True
    # a kit's import is no part's recording: a first load inside one (a hole spec reading `[fdm]` loads the kits) would
    # note the fields the kits' top levels read (the mech kit's worm defaults read `gear_backlash`) as that part's,
    # so its key would differ from the same part's recorded once the kits are in, and a second build would miss
    reads = profile_reads.set(None)
    try:
        import_module(CORE)
        for name, module in builtin_files().items():
            _imported(name, module, f"aicad/builtin_kits/{name}{SUFFIX}")
        for name, module in entry_kits().items():  # one taking a built-in kit's name is refused by `register`
            _imported(name, module, _entry_where(name))
        for kit in list(KITS.values()):
            missing = [r for r in kit.requires if r not in KITS]
            if missing:
                raise KitError(f"kit {kit.name!r} needs {missing[0]!r}, which is not registered")
        found = cycle({k.name: k.requires for k in KITS.values()})
        if found is not None:
            raise KitError(f"kit {found[0]!r}: its requirements make a cycle ({' -> '.join(found)})")
        for kit in KITS.values():
            _refs(kit, KITS)
        _commit(dict(KITS))  # merged once more, whole: what was kept of a registry half loaded is let go
        _STATE["loaded"] = True
    finally:
        _STATE["loading"] = False
        profile_reads.reset(reads)


def loading() -> bool:
    """Whether the built-in kits are being loaded now (the registry not yet whole: a kit's module importing)."""
    return _STATE["loading"]


def generation() -> int:
    """The registry's generation: a number that changes whenever a kit is registered or taken out."""
    return _STATE["generation"]


def per_registry(fn: Callable) -> Callable:
    """`fn`, its value for each arguments kept while the registry stands (`generation`), the built-in kits loaded
    first: how anything read off the kits is kept, so a kit registered, reloaded or taken out is never missed."""
    held: dict = {}  # the generation -> arguments -> value

    @wraps(fn)
    def read(*args):
        load_builtin()
        now = generation()
        memo = held.get(now)
        if memo is None:
            held.clear()
            memo = held[now] = {}
        if args not in memo:
            memo[args] = fn(*args)
        return memo[args]

    return read


def kits() -> tuple:
    """Every registered kit, in load order."""
    load_builtin()
    return tuple(KITS.values())


def modules() -> dict:
    """kit name -> its module (a package's submodules are the kit's too): what the core never imports."""
    return {k.name: k.module for k in kits()}


def function(name: str) -> Callable:
    """A `"module:function"` name's function, imported on first use."""
    module, attr = name.split(":")
    return getattr(import_module(module), attr)
