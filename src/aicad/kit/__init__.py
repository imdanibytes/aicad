"""Kits (open core spec §4.2): one declaration per kit, `Kit`, and the one registry of them, so a kit plugs in as one
self-contained package and the core iterates the registry, never naming a kit.

A kit's module ends with its declaration, registered on import:

    KIT = register(Kit(name="cnc", module=__name__, summary="...", requires=("mech",)))

- `name`, `module` (its package: where its code lives, which the core never imports) and `summary`;
- `requires`: the kits it builds on (the kits whose packages it imports: tests/architecture/test_kit_requires.py);
- `parts`: the module the catalog reads its part classes from (`aicad.library.builtin`), when not `module` itself;
- the analysis section, flat: `facets`, `shapes`, `entities`, `fallbacks`, `plugins`, `stored`, `views`, `model`,
  `solvers`, `readers`, `codes`, `tables`, `asking` and `programs`, each checked and merged by its handler, `aicad.analysis.kits`
  (its module docstring says what each declares).

- the process section: `processes`, its manufacturing processes (`aicad.process.Process`, one kit per kind, with
  their hooks and lint infos), merged into the process registry; `packs`, the kernel modules that write its own folders
  of the fab pack and its lines in the pack's own (`aicad.fab.pack.KitPack`: the cnc kit's `controller/`); `exports`,
  the `aicad export --format` formats it writes that are no process's; `warnings`, the codes its checks warn with,
  which `allow()` takes (a weld's acute dihedral); `stops`, the codes its refusals and failed checks stop a build
  with, which `allow()` refuses (a gear refused at its line); `scopable`, those of its `warnings` whose findings flag
  what they are about (a check's `warn_flags()`: a belt rule's belt), so `allow(code, on=)` narrows them; `pack_warnings`, those only the fab pack raises; each by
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
  core's), `frame_springs`, its finders of the
  springs its parts are in a load path's frame (`"module:Class"` names, `aicad.structure.frame_springs.FrameSprings`),
  `part_checks`, the checks its features bring to the part that has them, `joins`, the pairs of parts its calls in an
  assembly joined (both `"module:function"` names),
  and `flows`, the kinds of connection it adds (`aicad.core.connect.Flow`), by its handler,
  `aicad.kit.relation_section`;

- the output section: `drawing_marks`, `bored_holes`, `part_fields` and `step_marks`, what it adds to a part's drawing,
  to its hole table, to a render's colours and to a STEP file from the records its parts keep, and `step_lines`, those records written again from a STEP file, and `diagrams`, its own drawings of a whole model, by its handler, `aicad.kit.output_section`.

Each handler has
`invalid(kit)` (what is wrong with it alone), `owned(kit)` (what it takes a name of, by kind), `core_clash(kit)` (a
name the core has), `wants(kit)` (`(what, name)` of the other kits' things it cannot do without, whose kits load
with it), `refs(kit, every)` (its names of other kits' things, among the core's and those of `every`, the
kits registered with it) and `merged(kits)` (its registries made whole from the core's and the kits', in load order);
`error`, the error class it refuses with. A change of the registry is checked first and then merged whole
(`_commit`): it takes, or every registry stays as it was. What code keeps of a registry it keeps by `per_registry`.

Installed and loaded. A kit is installed where aicad finds it: the built-in ones, one file each
(`aicad/builtin_kits/<name>.kit`), then every installed package's `aicad.kits` entry point (`<name> = "<module>"`). It
is loaded, its module imported and its declaration in the registry, only when something names it: a part file imports
it (or the package it is in), another kit requires it, `project.toml` lists it (`[project] kits`), or a name it owns is read (`process =
"fired"`, `[fired]`, a material, a trait, a code). So a design's cost, its cache keys and what can break it come from
the kits it uses, not from the ones on the machine.

What an installed kit owns is known without importing it by its manifest (`aicad.kit.manifest`): a built-in's `.kit`
file, an outside kit's `kit.toml` beside its module. `want(what, name)` loads the kit whose manifest has the name, and
`aicad.core.named.Names`, the class of the registries keyed by name, asks it for a name it does not hold. An outside kit without a
manifest is loaded by the first name nobody else has. A name two installed kits own is refused only where it is read
with neither loaded, naming both, or where both are loaded. An outside kit that cannot be found or imported breaks
what names it alone (`refused` says why); `every_kit()` loads every one, for what lists them (help, the catalog).

`kits()` is what is loaded: by requirement, then by file name (the core's first, entry points after the files), then in
registration order, whatever order they were named in. A requirement missing is refused by name ("kit 'cnc' needs
'mech', which is not registered"), and a cycle with its path. A name (a kit's, or one a section owns) has one kit among
those loaded: `register` refuses a clash, naming both.

Kernel functions are named as `"module:function"` strings (`function`), read on first use, so this registry and a
kit's declaration stay pure: never imports OCP, `aicad.kernel` or a kit."""
import sys
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import wraps
from importlib import import_module
from pathlib import Path

from aicad.core import named
from aicad.errors import AicadError
from aicad.run_context import profile_reads

CORE = "aicad.analysis.fallbacks"  # the core's own kit, `declared`: temperature and modulus, the first loaded
FOLDER = Path(__file__).parents[1] / "builtin_kits"
SUFFIX = ".kit"
GROUP = "aicad.kits"  # the entry-point group an installed kit package names its module in
# each section's handler module
SECTIONS = ("aicad.analysis.kits", "aicad.kit.process_section", "aicad.kit.settings_section", "aicad.kit.material_section",
            "aicad.kit.trait_section", "aicad.kit.catalog_section", "aicad.kit.relation_section", "aicad.kit.output_section")

KITS: dict = {}  # name -> Kit, the loaded ones, in load order (by requirement, then by file name, then registered)
_SINCE: dict = {}  # a loaded kit's name -> the generation it was registered at (`since`)
_KEPT: dict = {}  # an installed kit's module -> the Kit it registered: its import runs once a process
# found: kit name -> its module, once looked for; owners: (what, name) -> the installed kits whose manifests have it;
# unlisted: the installed kits with no manifest; refused: an outside kit -> why it is left out; pending: the kits whose
# requirements are loading; writing: a manifest is being written, so the one there may be old; generation: bumped at each change of the registry (`generation()`); modules: how many were imported when their kits
# were last looked for (`_load_imported`)
_STATE = {"found": None, "owners": {}, "unlisted": [], "refused": {}, "dists": {}, "pending": [], "writing": False, "generation": 0,
          "modules": 0}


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
    programs: tuple = ()
    # the process section (`aicad.kit.process_section`)
    processes: tuple = ()
    packs: tuple = ()
    exports: tuple = ()
    warnings: tuple = ()
    stops: tuple = ()
    scopable: tuple = ()
    pack_warnings: tuple = ()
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
    frame_springs: tuple = ()
    part_checks: tuple = ()
    joins: tuple = ()
    flows: tuple = ()
    # the output section (`aicad.kit.output_section`)
    drawing_marks: tuple = ()
    bored_holes: tuple = ()
    part_fields: tuple = ()
    step_marks: tuple = ()
    step_lines: tuple = ()
    diagrams: tuple = ()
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


def installed() -> dict:
    """kit name -> its module, every installed kit, none imported: the built-in files' in their name order, then the
    entry points' by name (`<name> = "<module>"`, or `"<module>:<attr>"`, its module read). An entry point taking a
    built-in kit's name, or one name two packages give two modules, is left out (`refused`)."""
    if _STATE["found"] is None:
        from aicad.kit.manifest import beside, read_file

        found, manifests, unlisted = {}, {}, []
        for path in sorted(FOLDER.glob(f"*{SUFFIX}")):
            manifests[path.name.removesuffix(SUFFIX)] = made = read_file(path)
            found[path.name.removesuffix(SUFFIX)] = made.module
        for name, (module, root) in _entries(found).items():
            found[name] = module
            try:
                made = beside(module, root)
            except KitError as err:
                _STATE["refused"][name] = str(err)
                continue
            if made is None:
                unlisted.append(name)
            else:
                manifests[name] = made
        owners: dict = {}
        for name, made in manifests.items():
            for what, names in made.names.items():
                for each in names:
                    owners.setdefault((what, each), []).append(name)
        _STATE.update(found=found, owners=owners, unlisted=unlisted)
    return _STATE["found"]


def _entries(builtin: dict) -> dict:
    """kit name -> `(module, the folder its package is installed in)` of each entry point that is no clash."""
    import importlib.metadata

    found, dists, bad = {}, {}, _STATE["refused"]
    for ep in sorted(importlib.metadata.entry_points(group=GROUP), key=lambda e: e.name):
        module, dist = ep.value.partition(":")[0].strip(), _dist(ep)
        if ep.name in builtin:
            bad[ep.name] = (f"the {GROUP} entry point {ep.name!r} of {dist} takes the name of a built-in kit "
                            f"({builtin[ep.name]}); a name has one kit")
        elif ep.name in found and found[ep.name][0] != module:
            bad[ep.name] = (f"the {GROUP} entry point {ep.name!r} is given twice: {module} ({dist}) and "
                            f"{found[ep.name][0]} ({dists[ep.name]}); a name has one kit, so uninstall one")
        else:
            found[ep.name] = (module, ep.dist.locate_file("") if ep.dist is not None else None)
            dists[ep.name] = dist
    _STATE["dists"] = dists
    return {name: got for name, got in found.items() if name not in bad}


def _dist(ep) -> str:
    """The distribution an entry point comes from, said ("an unknown package" where it has none)."""
    return f"the package {ep.dist.name}" if ep.dist is not None and ep.dist.name else "an unknown package"


def refused() -> dict:
    """name -> why, each outside kit that is installed and left out."""
    installed()
    return dict(_STATE["refused"])


def builtin(name: str) -> bool:
    """Whether the installed kit `name` comes with aicad."""
    return installed().get(name) is not None and name not in _STATE["dists"]


def _rank(kit: Kit) -> int:
    order = (CORE, *installed().values())
    return order.index(kit.module) if kit.module in order else len(order)


def ready() -> None:
    """The core's own kit (`CORE`) loaded, and each installed one whose package has been imported since the last read:
    what every read of the registry starts from."""
    if CORE not in _KEPT and not _importing(CORE):
        import_module(CORE)
    if len(sys.modules) != _STATE["modules"] and not _STATE["writing"]:
        _load_imported()


def _load_imported() -> None:
    """Load each outside kit a design imports by its package, where the kit is a module inside it (`clay.kit`, of `import
    clay`), which that import need not run: its analyses, finders and hooks are then the design's."""
    waiting = {name: installed()[name] for name in _STATE["dists"] if name in installed() and name not in KITS}
    imported = [(name, module.partition(".")[0]) for name, module in waiting.items()
                if "." in module and module.partition(".")[0] in sys.modules]
    if any(_importing(top) for _, top in imported):
        return  # asked again once it has
    _STATE["modules"] = len(sys.modules)
    try:
        for name, _ in imported:
            load(name)
    except BaseException:
        _STATE["modules"] = 0  # the next read tries again, and says so again
        raise
    _STATE["modules"] = len(sys.modules)


def want(what: str, name: object) -> bool:
    """Load the installed kit that owns `name` (one of its `what`: "process", "material", "code", ...), where none
    loaded does: whether one was loaded. Two that own it, neither loaded, are refused naming both."""
    ready()
    if not isinstance(name, str):
        return False
    installed()
    owners = _STATE["owners"].get((what, name), ())
    if any(k in KITS for k in owners):
        return False
    if len(owners) > 1:
        raise KitError(f"the {what} {name!r} is in two installed kits, {owners[0]!r} and {owners[1]!r}: name the one "
                       f"meant in project.toml ([project] kits = [{owners[0]!r}]), or import it")
    if owners:
        return load(owners[0]) is not None
    return want_unlisted()


def want_where(what: str, meant: Callable) -> bool:
    """`want` every name of `what` that `meant(name)` picks: whether a kit was loaded."""
    installed()
    names = [n for w, n in _STATE["owners"] if w == what and meant(n)]
    return any([want(what, n) for n in names]) or want_unlisted()


def want_unlisted() -> bool:
    """Load the installed kits that have no manifest: what they own is known only so."""
    installed()
    waiting = [k for k in _STATE["unlisted"] if k not in KITS and not _importing(installed()[k])]
    _STATE["unlisted"] = []  # before they load: a kit's own import asks for names too
    return any([_load_or_refuse(k) for k in waiting])


def _load_or_refuse(name: str) -> bool:
    """`load(name)`, an outside kit that fails left out (`refused`)."""
    try:
        return load(name) is not None
    except AicadError as err:
        if builtin(name):
            raise
        _STATE["refused"][name] = str(err)
        return False


def _importing(module: str) -> bool:
    """Whether `module` is being imported now (its kit not registered yet)."""
    mod = sys.modules.get(module)
    spec = None if mod is None else vars(mod).get("__spec__")
    return spec is not None and bool(vars(spec).get("_initializing"))


def load(name: str) -> Kit | None:
    """The installed (or registered) kit `name`, its module imported on first use. None while that module is
    importing: its kit registers when it has. An unknown name, a kit left out and one that fails to import are
    refused."""
    if name in KITS:
        return KITS[name]
    module = installed().get(name)
    if module is None or name in _STATE["refused"]:
        raise KitError(_STATE["refused"].get(name) or f"no kit {name!r} is installed (kits: {', '.join(installed())})")
    if _importing(module):
        return None
    if module in sys.modules and module in _KEPT and _KEPT[module].name == name:  # imported before, its kit taken out since
        return register(_KEPT[module])
    # a kit's import is no part's recording: one loaded inside it (a hole spec reading `[fdm]`) would note the fields
    # the kit's top level reads (the mech kit's worm defaults read `gear_backlash`) as that part's, so its key would
    # differ from the same part's recorded once the kit is in, and a second build would miss
    reads = profile_reads.set(None)
    try:
        _imported(name, module, f"aicad/builtin_kits/{name}{SUFFIX}" if builtin(name) else _entry_where(name))
    finally:
        profile_reads.reset(reads)
    return KITS[name]


# --- registering ---------------------------------------------------------------------------------------------------


def owned(kit: Kit) -> dict:
    """What `kit` takes a name of, by kind, across every section (a code is one name whichever section claims it: an
    analysis kit's `Code`, a process's lint)."""
    out: dict = {}
    for section in _sections():
        for what, names in section.owned(kit).items():
            if names:
                out.setdefault(what, set()).update(names)
    return out


def _clash(kit: Kit) -> tuple | None:
    """`(section, why)` where `kit` takes a name another loaded kit, a built-in one or the core has, else None."""
    taken = _taken()
    for section in _sections():
        for what, names in section.owned(kit).items():
            for name in sorted(names):
                other = taken.get((what, name))
                if other is not None and other.name != kit.name:
                    return section, f"its {what} {name!r} is the {other.name} kit's ({other.module})"
                if other is None and (own := _built_in_owner(what, name)) not in (None, kit.name):
                    return section, f"its {what} {name!r} is the {own} kit's ({installed()[own]})"
        why = section.core_clash(kit)
        if why is not None:
            return section, why
    return None


def _built_in_owner(what: str, name: str) -> str | None:
    """The built-in kit that owns a name, loaded or not: its author learns so where the kit is written, not from the
    first design that uses both."""
    return next((k for k in _STATE["owners"].get((what, name), ()) if builtin(k)), None)


def known(what: str, name: str) -> bool:
    """Whether an installed kit owns `name`, none imported: true too while one that has no manifest is not loaded."""
    installed()
    return (what, name) in _STATE["owners"] or bool(_STATE["unlisted"])


def _taken() -> dict:
    """(what, name) -> the loaded kit that has it, made once a generation."""
    now = _STATE["generation"]
    if _TAKEN.get("at") != now:
        _TAKEN.update(at=now, names={(what, name): kit for kit in KITS.values() for what, names in owned(kit).items()
                                     for name in names})
    return _TAKEN["names"]


_TAKEN: dict = {}


def _refs(kit: Kit, every: dict) -> None:
    for section in _sections():
        why = section.refs(kit, every)
        if why is not None:
            raise section.error(f"kit {kit.name!r} ({kit.module}): {why}")


def _wants(kit: Kit) -> None:
    """Load the installed kits whose things `kit` names (each section's `wants`: the facet its solver writes)."""
    for section in _sections():
        for what, name in section.wants(kit):
            want(what, name)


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
    """Load what `kit` requires, by name, and refuse a requirement that is still missing, or a cycle."""
    pending = _STATE["pending"]
    pending.append(kit.name)
    try:
        for req in kit.requires:
            if req in KITS:
                continue
            if req in pending:
                path = [*pending[pending.index(req):], req]
                raise KitError(f"kit {kit.name!r}: its requirements make a cycle ({' -> '.join(path)})")
            if req in installed():
                load(req)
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
    their handlers, the kits it requires or names loaded first. Refused where it takes a name another loaded kit or the
    core has, names a thing no kit gives, misses a requirement, closes a cycle, or owns a name its manifest leaves out.
    Returns it, so a kit module writes `KIT = register(Kit(...))`."""
    if not isinstance(kit, Kit):
        raise KitError(f"register() takes a Kit, got {type(kit).__name__}")
    if kit.module != CORE:
        ready()
    old = KITS.get(kit.name)
    if old is not None and old.module != kit.module:
        raise KitError(f"kit {kit.name!r} ({kit.module}): the name is the {old.module} kit's; a name has one kit")
    if installed().get(kit.name) == kit.module and not _STATE["writing"]:
        _listed(kit)
    clash = _clash(kit)
    if clash is not None:
        section, why = clash
        raise section.error(f"kit {kit.name!r} ({kit.module}): {why}; a name has one kit")
    _requirements(kit)
    _wants(kit)
    _commit({**KITS, kit.name: kit})
    if kit.module == CORE or kit.module in installed().values():
        _KEPT[kit.module] = kit
    return kit


def _listed(kit: Kit) -> None:
    """Refuse an installed `kit` that owns a name its manifest leaves out: nothing would load it by that name."""
    if not any(kit.name in names for names in _STATE["owners"].values()) and not builtin(kit.name):
        return  # it has none (`want_unlisted`)
    lost = sorted((what, name) for what, names in owned(kit).items() for name in names
                  if kit.name not in _STATE["owners"].get((what, name), ()))
    if lost:
        raise KitError(f"kit {kit.name!r} ({kit.module}): its manifest leaves out the {lost[0][0]} {lost[0][1]!r}: "
                       f"write it again (python -m aicad.kit manifest {kit.module})")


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
    ready()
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
    """Make `every` (an earlier copy of `KITS`) the registry again: what a load nested in another one registered goes
    with its modules (`aicad.project`). An installed kit's module stays imported, so its kit stays."""
    every = {**every, **{k.name: k for k in KITS.values() if k.module in _KEPT and k.name not in every}}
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
    was replaced or taken out, names a thing the core and `every` do not give. A section that fails to merge leaves the
    registry, and every section's, as they were."""
    before = list(KITS.values())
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
    _STATE["generation"] += 1
    stood = {name: at for name, at in _SINCE.items() if any(KITS.get(name) is k for k in ranked)}
    _SINCE.clear()
    _SINCE.update((k.name, stood.get(k.name, _STATE["generation"])) for k in ranked)
    KITS.clear()
    KITS.update((k.name, k) for k in ranked)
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


def every_kit() -> tuple:
    """Every installed kit, loaded, with the registered ones: for what lists them all (`aicad help`, the catalog, a
    refusal's known names). A built-in one that fails raises; an outside one is left out (`refused`)."""
    ready()
    for name in installed():
        if name not in KITS and name not in _STATE["refused"]:
            _load_or_refuse(name)
    return tuple(KITS.values())


named.ASK.update(want=want, every_kit=every_kit)


def loading() -> bool:
    """Whether a kit is being loaded now (the registry not yet holding what it names)."""
    return bool(_STATE["pending"]) or any(_importing(m) for m in (CORE, *installed().values()))


def since(name: str) -> int:
    """The generation the loaded kit `name` was registered at (again: a kit taken out and put back, or reloaded)."""
    return _SINCE[name]


def generation() -> int:
    """The registry's generation: a number that changes whenever a kit is registered or taken out."""
    return _STATE["generation"]


def per_registry(fn: Callable) -> Callable:
    """`fn`, its value for each arguments kept while the registry stands (`generation`), the core's kit loaded
    first: how anything read off the kits is kept, so a kit registered, reloaded or taken out is never missed."""
    held: dict = {}  # the generation -> arguments -> value

    @wraps(fn)
    def read(*args):
        ready()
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
    """Every loaded kit, in load order (`every_kit` for the installed ones too)."""
    ready()
    return tuple(KITS.values())


def loaded() -> tuple:
    """The installed kits that are loaded, by name in load order: what another process loads to read a design alike."""
    return tuple(k.name for k in kits() if k.name in installed())


def outside() -> tuple:
    """The loaded kits that are not aicad's own, by module: what a stored result is keyed by beside aicad's source
    (`aicad.cache.kit_sources`). One made while they changed was keyed without the kit that loaded: never stored."""
    return tuple(sorted(k.module for k in kits() if k.module != CORE and not builtin(k.name)))


def modules() -> dict:
    """kit name -> its module (a package's submodules are the kit's too): what the core never imports."""
    return {k.name: k.module for k in kits()}


@per_registry
def _finders() -> dict:
    return {field: tuple(function(name) for kit in kits() for name in getattr(kit, field)) for field in ("part_checks", "joins")}


def finders(field: str) -> tuple:
    """Each loaded kit's functions of its `field` ("part_checks" or "joins"), in the kits' load order."""
    return _finders()[field]


def function(name: str) -> Callable:
    """A `"module:function"` name's function, imported on first use."""
    module, attr = name.split(":")
    return getattr(import_module(module), attr)
