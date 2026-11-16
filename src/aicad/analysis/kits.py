"""Analysis kits (analysis layer spec §2.8): one registration point per kit, so a new analysis plugs in as one
self-contained package and the core iterates the registry, never naming a kit.

An `AnalysisKit` declares everything the core asks of a kit:

- `facets`: its `Facet`s (name, per, unit, shape, tol, mapping, fallback), merged into `FACETS`; `shapes`: the
  value shapes of its own it names (`facets.Shape`; "scalar", "vec3" and `("array", dims)` are built in);
- `entities`: the entity kinds it adds, `{kind: "module:function"}`, each read on an evaluated subtree
  (`aicad.analysis.kernel.subtree.Subtree` -> its keys); the core gives `part`, `port` (every part's own ports) and
  `cable`;
- `fallbacks` and `plugins`: its fallback writers (each its facet's `fallback`) and the plugins a user asks for, as
  classes (`aicad help analyses` lists them; `default_fallbacks` makes each facet's fallback writer);
- `views`: the backbone views its plugins read, each a kernel reader by name (`KitView`), and whether the facet store
  keys it by its value or by the subtree it is read from;
- `solvers`: the declarations that solve facets on their checking assembly's subtree (`Solver`): the kernel function
  that makes the declaration's plugin, what it writes, how `aicad analyse` tables and serialises it. The core composes
  a solve (`aicad.analysis.kernel.compose`): the plugin, and the plugins of the declarations in the same checks()
  whose solvers write a facet it reads, by facet name (a kit never imports another to compose); `model`: the kernel
  function that solves the facets every model has (no declaration needed) for `aicad analyse`;
- `readers`: the checks that read its facets (`facets.Reader`: `aicad help analyses`; a check reading a facet some
  solver writes says so with `Declaration.facet_reads`, and the check cache leaves it unkept in a run that solves it);
- `codes`: its diagnostic codes (`Code`): allowable, and raised only by an analysis (exempt from `unused-allow` in a
  build, which cannot raise them);
- `materials`: the material properties it reads (`MaterialProperty`), given per material in `project.toml`'s
  `[materials.<name>]` beside `density`, with the kit's own table as the default (`material_property`);
- `topic`: its help page (`aicad help <topic>`, the MCP resource `aicad://reference/<topic>`);
- `tables`: how `aicad analyse` prints each of its facets (`Table`), and `asking`: how one asks for its analyses
  (a paragraph of `aicad help analyses`).

Kernel functions are named as `"module:function"` strings, read on first use, so this registry and a kit's own
declaration stay pure. The built-in kits are found, not listed (`builtin_kits.builtin_modules`: one file per kit),
and imported on first read of the registry (`load_builtin`), or first `register` (so they always come first); any
other kit registers itself on import (`register`), for a block (`registered`), or as a project's (`project.toml`'s
`[project] kits`). A name, a code, a view, a topic, a table or a JSON list has one owner: `register` refuses a kit
that takes one from another kit or from the core.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from importlib import import_module

from aicad.analysis import builtin_kits, facets as _facets
from aicad.analysis.facets import CORE_KINDS, AnalysisError, Facet, Reader, Shape

KITS: dict = {}  # name -> AnalysisKit, the built-in ones first, in `builtin_kits.builtin_modules` order
_STATE = {"loaded": False, "loading": False, "solvers": {}}

RESERVED_VIEWS = ("leaf",)  # the core's own backbone views (`aicad.analysis.kernel.subtree`)
# `aicad analyse --json`'s own keys (`aicad.analyse.to_dict`): a solver's `json_key` is none of them
RESERVED_JSON = ("schema", "root", "seconds", "schedule", "replayed", "solved", "facets", "checks", "warnings",
                 "errors")


@dataclass(frozen=True)
class Code:
    """A diagnostic code a kit raises: `code`, what it `means`; `analysis_only` (raised only by `aicad analyse` or
    `--only <kind>`: an allow of it is never `unused-allow` in a build)."""

    code: str
    means: str
    analysis_only: bool = True


@dataclass(frozen=True)
class KitView:
    """A backbone view on an evaluated subtree: `name`, `reader` (`"module:function"`, called with the subtree's
    `aicad.analysis.kernel.subtree.Subtree`, giving `(values, errors)`), and `keyed`: "value" (the facet store keys a
    plugin reading it on its value) or "identity" (on the subtree's identity: a view that costs what a solve saves,
    never read to make a key)."""

    name: str
    reader: str
    keyed: str = "value"

    def __post_init__(self):
        if self.keyed not in ("value", "identity") or ":" not in self.reader:
            raise AnalysisError(f"view {self.name!r}: reader is 'module:function', keyed 'value' or 'identity'")


@dataclass(frozen=True)
class Solver:
    """A declaration that solves facets on its checking assembly's subtree: `declaration` (its class), `plugin`
    (`"module:function"` of `(node, declaration, profile, backbone) -> its plugin`, adding any per-scope views it
    reads to `backbone`), `writes` (the facets its plugin gives), `plugins` (the plugin names `aicad analyse` lists
    in its schedule), `tables` (the facets `aicad analyse` prints per scope, of entity `kind` when given), `json_key`
    (its list in `aicad analyse --json`) and `absent` (said for a facet in `tables` asked for when no such
    declaration ran). `declared`: its plugin maker also takes the declarations of the same checks() as a fifth
    argument (a solve that reads another check's arguments: the vibration kit's modes read a `stiffness_ok`'s loop and
    its `screw_fits` torques). The core solves it (`aicad.analysis.kernel.compose.solve`)."""

    declaration: type
    plugin: str
    writes: tuple
    plugins: tuple = ()
    tables: tuple = ()
    kind: str | None = None
    json_key: str = ""
    absent: str = ""
    declared: bool = False


@dataclass(frozen=True)
class Table:
    """How `aicad analyse` prints a facet: `hide_zero` (rows at 0 left out unless --all), `total` (its head gives
    the sum), `default` (printed when no --facet is given), `cell` (value, band or None -> its text; None: its
    shape's, `facets.Shape.cell`)."""

    facet: str
    hide_zero: bool = True
    total: bool = False
    default: bool = False
    cell: Callable | None = None


@dataclass(frozen=True)
class MaterialProperty:
    """A material property a kit reads: `name` (its key in `[materials.<name>]`), `unit`, what it `means`, `parse`
    (the raw TOML value -> a float, raising ValueError with what it takes), `default` (`"module:function"` of a
    material's name -> `(value, its source words)` or None: the kit's own table) and `example` (a value as TOML,
    `aicad help project`'s)."""

    name: str
    unit: str
    means: str
    parse: Callable
    default: str | None = None
    example: str = "1.0"


@dataclass(frozen=True)
class Topic:
    """A kit's help page: `name` (`aicad help <name>`, `aicad://reference/<name>`), `page` (`"module:function"`
    giving its text), `summary` (its line in `aicad help`) and `resource` (the MCP resource's description)."""

    name: str
    page: str
    summary: str
    resource: str = ""


def _named(cls) -> bool:
    if not isinstance(cls, type):
        return False
    try:
        name, writes = cls.name, cls.writes
    except AttributeError:
        return False
    return isinstance(name, str) and bool(name) and isinstance(writes, tuple)


@dataclass(frozen=True)
class AnalysisKit:
    """One analysis kit (the module docstring lists what each field declares). `module` is its package (where its
    code lives: the import-graph test keeps the core from importing it); `stored`: whether its fallback writers'
    solves are kept by the facet store (False for a fallback whose solve is the read its key would make)."""

    name: str
    module: str
    summary: str = ""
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
    materials: tuple = ()
    topic: Topic | None = None
    tables: tuple = ()
    asking: str = ""
    plugin_names: tuple = field(init=False, default=())

    def __post_init__(self):
        bad = self._bad()
        if bad is not None:
            raise AnalysisError(f"analysis kit {self.name!r}: {bad}")
        object.__setattr__(self, "plugin_names", tuple(p.name for p in (*self.fallbacks, *self.plugins)))

    def _bad(self) -> str | None:
        """What is wrong with the kit on its own, else None."""
        if not isinstance(self.name, str) or not self.name or not isinstance(self.module, str) or not self.module:
            return "name and module are non-empty strings"
        for name, items, kind in (("facets", self.facets, Facet), ("views", self.views, KitView),
                                  ("solvers", self.solvers, Solver), ("readers", self.readers, Reader),
                                  ("codes", self.codes, Code), ("materials", self.materials, MaterialProperty),
                                  ("tables", self.tables, Table), ("shapes", self.shapes, Shape)):
            if not isinstance(items, tuple) or not all(isinstance(i, kind) for i in items):
                return f"{name} is a tuple of {kind.__name__}"
        if not isinstance(self.entities, dict) or not all(isinstance(k, str) and k and isinstance(f, str) and ":" in f
                                                          for k, f in self.entities.items()):
            return "entities is a dict of kind -> 'module:function'"
        for name, items in (("fallbacks", self.fallbacks), ("plugins", self.plugins)):
            if not isinstance(items, tuple) or not all(_named(c) for c in items):
                return f"{name} is a tuple of plugin classes, each with a name and its writes"
        own = {f.name for f in self.facets}
        for what, names in (("facet", [f.name for f in self.facets]), ("view", [v.name for v in self.views]),
                            ("code", [c.code for c in self.codes]), ("table", [t.facet for t in self.tables]),
                            ("plugin", [c.name for c in (*self.fallbacks, *self.plugins)]),
                            ("shape", [s.name for s in self.shapes])):
            twice = sorted({n for n in names if names.count(n) > 1})
            if twice:
                return f"its {what} {twice[0]!r} is declared twice"
        for c in self.fallbacks:
            if not set(c.writes) <= own:
                return f"its fallback {c.name} writes {', '.join(sorted(set(c.writes) - own))}, not its own facets"
        fallbacks = {c.name for c in self.fallbacks}
        for f in self.facets:
            if f.fallback is not None and f.fallback not in fallbacks:
                return f"its facet {f.name!r}'s fallback {f.fallback} is none of its fallbacks"
        for s in self.solvers:
            if not isinstance(s.declaration, type) or not isinstance(s.plugin, str) or ":" not in s.plugin:
                return "a solver's declaration is a class, its plugin 'module:function'"
            if not isinstance(s.writes, tuple) or not s.writes or not set(s.tables) <= set(s.writes):
                return f"solver {s.declaration.__name__}: writes is a tuple of facets, its tables some of them"
        for kind in self.entities:
            if kind in CORE_KINDS:
                return f"its entity kind {kind!r} is the core's ({', '.join(CORE_KINDS)})"
        for v in self.views:
            if v.name in RESERVED_VIEWS:
                return f"its view {v.name!r} is the core's"
        for s in self.solvers:
            if s.json_key in RESERVED_JSON:
                return f"its JSON list {s.json_key!r} is aicad analyse's own key"
        return None


# --- registering ---------------------------------------------------------------------------------------------------


def _owned(kit: AnalysisKit) -> dict:
    """What `kit` takes a name of, by what it is: each a set."""
    return {"facet": {f.name for f in kit.facets}, "view": {v.name for v in kit.views},
            "code": {c.code for c in kit.codes}, "plugin": set(kit.plugin_names),
            "material property": {m.name for m in kit.materials},
            "topic": {kit.topic.name} if kit.topic else set(), "entity kind": set(kit.entities),
            "shape": {s.name for s in kit.shapes}, "table": {t.facet for t in kit.tables},
            "JSON list": {s.json_key for s in kit.solvers if s.json_key}}


def _core_clash(kit: AnalysisKit) -> str | None:
    """Why `kit` takes a name the core has (a diagnostic code, a help topic, a shape), else None."""
    from aicad import diagnostics, help_pages  # both read the registry at import

    taken = sorted({c.code for c in kit.codes} & diagnostics.core_codes())
    if taken:
        return f"its code {taken[0]!r} is the core's"
    if kit.topic is not None and kit.topic.name in help_pages.core_topic_names():
        return f"its topic {kit.topic.name!r} is the core's (aicad help {kit.topic.name})"
    core_shapes = {"scalar", "vec3"}
    taken = sorted({s.name for s in kit.shapes} & core_shapes)
    if taken:
        return f"its shape {taken[0]!r} is the core's"
    return None


def _clash(kit: AnalysisKit) -> str | None:
    """Why `kit` cannot join the registry (a name another kit or the core has), or None."""
    mine = _owned(kit)
    for other in KITS.values():
        if other.name == kit.name:
            continue
        theirs = _owned(other)
        for what in mine:
            both = sorted(mine[what] & theirs[what])
            if both:
                return f"its {what} {both[0]!r} is the {other.name} kit's ({other.module})"
    return _core_clash(kit)


def _refs(kit: AnalysisKit, every: dict) -> str | None:
    """Why `kit`'s names of other things do not resolve among `every` (kit name -> kit, the registry with it), or
    None: each facet's kinds and shape, each solver's writes and each table's facet."""
    kinds = {*CORE_KINDS, *(k for other in every.values() for k in other.entities)}
    shapes = {*_facets.SHAPES, *(s.name for other in every.values() for s in other.shapes)}
    known = {f.name for other in every.values() for f in other.facets}
    for f in kit.facets:
        bad = sorted(set(f.per) - kinds)
        if bad:
            return f"its facet {f.name!r} is per {bad[0]!r}, which no kit gives (kinds: {', '.join(sorted(kinds))})"
        if isinstance(f.shape, str) and f.shape not in shapes:
            return f"its facet {f.name!r} has the shape {f.shape!r}, which no kit names ({', '.join(sorted(shapes))})"
    for s in kit.solvers:
        bad = sorted(set(s.writes) - known)
        if bad:
            return f"solver {s.declaration.__name__} writes {bad[0]!r}, no kit's facet"
    for t in kit.tables:
        if t.facet not in known:
            return f"its table {t.facet!r} is no kit's facet"
    return None


def register(kit: AnalysisKit) -> AnalysisKit:
    """Add `kit` to the registry (again, from the same module: replaced, as a module reloaded), its facets to
    `FACETS` and its shapes to `SHAPES`; the built-in kits are loaded first. `bad-analysis` where it takes a name
    another kit or the core has, or names a kind, shape or facet no kit gives. Returns it, so a kit module writes
    `KIT = register(AnalysisKit(...))`."""
    if not isinstance(kit, AnalysisKit):
        raise AnalysisError(f"register() takes an AnalysisKit, got {type(kit).__name__}")
    if kit.module not in builtin_kits.builtin_modules():
        load_builtin()  # early registration: the built-in kits first (a no-op while they load)
    old = KITS.get(kit.name)
    if old is not None and old.module != kit.module:
        raise AnalysisError(f"analysis kit {kit.name!r} ({kit.module}): the name is the {old.module} kit's; a name "
                            f"has one kit")
    why = _clash(kit)
    if why is None and _STATE["loaded"]:
        why = _refs(kit, {**KITS, kit.name: kit})
    if why is not None:
        raise AnalysisError(f"analysis kit {kit.name!r} ({kit.module}): {why}; a name has one kit")
    if old is not None:
        _drop(old)
    for f in kit.facets:
        dict.__setitem__(_facets.FACETS, f.name, f)
    for s in kit.shapes:
        _facets.SHAPES[s.name] = s
    KITS[kit.name] = kit
    _order()
    _STATE["solvers"] = {}
    return kit


def _drop(kit: AnalysisKit) -> None:
    for f in kit.facets:
        if dict.get(_facets.FACETS, f.name) is f:
            dict.__delitem__(_facets.FACETS, f.name)
    for s in kit.shapes:
        if _facets.SHAPES.get(s.name) is s:
            del _facets.SHAPES[s.name]


def unregister(name: str) -> None:
    """Take the kit `name` out of the registry, with its facets and shapes."""
    kit = KITS.pop(name, None)
    if kit is not None:
        _drop(kit)
    _STATE["solvers"] = {}


@contextmanager
def registered(kit: AnalysisKit):
    """`kit` registered for the block (a test's own kit), then taken out again."""
    register(kit)
    try:
        yield kit
    finally:
        unregister(kit.name)


def _rank(kit: AnalysisKit) -> int:
    order = builtin_kits.builtin_modules()
    return order.index(kit.module) if kit.module in order else len(order)


def _order() -> None:
    """Keep `KITS` and `FACETS` in the built-in order, then in registration order, whatever order they were
    imported in (a kit imported by its user before the registry was first read)."""
    ranked = sorted(KITS.values(), key=_rank)  # stable: registration order among equals
    KITS.clear()
    KITS.update((k.name, k) for k in ranked)
    owned = [f.name for k in ranked for f in k.facets]
    items = list(dict.items(_facets.FACETS))
    rank = {name: i for i, name in enumerate(owned)}
    items.sort(key=lambda kv: rank.get(kv[0], len(owned)))
    dict.clear(_facets.FACETS)
    for name, f in items:
        dict.__setitem__(_facets.FACETS, name, f)


def load_builtin() -> None:
    """Import every built-in kit once (each registers itself on import), then check what each names of the others.
    Marked loaded only when every one has; one that fails leaves it unloaded (the next read tries again) and raises.
    A call while they load (a built-in kit registering) does nothing."""
    if _STATE["loaded"] or _STATE["loading"]:
        return
    _STATE["loading"] = True
    try:
        for module in builtin_kits.builtin_modules():
            import_module(module)
        for kit in list(KITS.values()):
            why = _refs(kit, KITS)
            if why is not None:
                raise AnalysisError(f"analysis kit {kit.name!r} ({kit.module}): {why}")
        _STATE["loaded"] = True
        _facets._LOADED[0] = True
    finally:
        _STATE["loading"] = False


def kits() -> tuple:
    """Every registered kit, the built-in ones first."""
    load_builtin()
    return tuple(KITS.values())


def function(name: str):
    """A `"module:function"` name's function, imported on first use."""
    module, attr = name.split(":")
    return getattr(import_module(module), attr)


# --- what the core reads -------------------------------------------------------------------------------------------


def kit_of_plugin(plugin_name: str) -> AnalysisKit | None:
    """The kit whose fallback or plugin `plugin_name` is, else None (a user's plugin)."""
    return next((k for k in kits() if plugin_name in k.plugin_names), None)


def fallback_classes() -> tuple:
    """Every kit's fallback writers, in kit order."""
    return tuple(c for k in kits() for c in k.fallbacks)


def default_fallbacks(names=None) -> dict:
    """facet -> its fallback writer made with its defaults, for each facet of `names` (every facet when None) whose
    `fallback` a kit declares."""
    classes = {c.name: c for c in fallback_classes()}
    out = {}
    for name, f in _facets.FACETS.items():
        if (names is None or name in names) and f.fallback in classes:
            out[name] = classes[f.fallback]()
    return out


def views() -> tuple:
    """Every kit's backbone views, in kit order."""
    return tuple(v for k in kits() for v in k.views)


def entity_readers() -> dict:
    """kind -> `"module:function"`: every kit's entity kinds (`AnalysisKit.entities`), in kit order."""
    return {kind: reader for k in kits() for kind, reader in k.entities.items()}


def solvers() -> tuple:
    """Every kit's `Solver`s, in kit order, each with its kit: `(kit, solver)`."""
    return tuple((k, s) for k in kits() for s in k.solvers)


def _find_solver(kind: type) -> Solver | None:
    pairs = solvers()
    for cls in kind.__mro__:
        for _, s in pairs:
            if s.declaration is cls:
                return s
    # a declaration made before its kit's module was reloaded: its class by name
    names = {(c.__module__, c.__qualname__) for c in kind.__mro__}
    return next((s for _, s in pairs if (s.declaration.__module__, s.declaration.__qualname__) in names), None)


def solver_for(decl) -> Solver | None:
    """The `Solver` of `decl`'s class (a declaration that solves facets on its subtree), else None."""
    kind = type(decl)
    found = _STATE["solvers"]
    if kind not in found:
        found[kind] = _find_solver(kind)
    return found[kind]


def codes() -> tuple:
    """Every kit's `Code`s, in kit order."""
    return tuple(c for k in kits() for c in k.codes)


def analysis_codes() -> frozenset:
    """The codes only an analysis raises."""
    return frozenset(c.code for c in codes() if c.analysis_only)


def readers() -> tuple:
    """Every kit's readers, in kit order."""
    return tuple(r for k in kits() for r in k.readers)


def tables() -> dict:
    """facet -> its `Table`."""
    return {t.facet: t for k in kits() for t in k.tables}


def topics() -> tuple:
    """Every kit's help topic, in kit order."""
    return tuple(k.topic for k in kits() if k.topic is not None)


def material_properties() -> dict:
    """name -> `MaterialProperty`, every kit's."""
    return {m.name: m for k in kits() for m in k.materials}


def material_property(name: str, material: str | None, profile=None) -> tuple | None:
    """`(value, source words, given)` of the material property `name` for `material`: the project's
    `[materials.<material>] <name>` where `profile` gives one (`given` True), else its kit's default table's (`given`
    False), else None."""
    prop = material_properties().get(name)
    if prop is None:
        raise AnalysisError(f"no material property {name!r}: the kits read {', '.join(sorted(material_properties()))}")
    if material is not None and profile is not None:
        given = profile.material_props.get(material, {})
        if name in given:
            return given[name], f"project.toml [materials.{material}] {name}", True
    found = None if prop.default is None else function(prop.default)(material)
    return None if found is None else (*found, False)


def modules() -> dict:
    """kit name -> its module (a package's submodules are the kit's too): what the core never imports."""
    return {k.name: k.module for k in kits()}
