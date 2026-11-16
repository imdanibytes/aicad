"""Analysis kits (analysis layer spec §2.8): one registration point per kit, so a new analysis plugs in as one
self-contained package and the core iterates the registry, never naming a kit.

An `AnalysisKit` declares everything the core asks of a kit:

- `facets`: its `Facet`s (name, per, unit, shape: scalar or vec3, tol, mapping, fallback), merged into `FACETS`;
- `fallbacks` and `plugins`: its fallback writers (each its facet's `fallback`) and the plugins a user asks for, as
  classes (`aicad help analyses` lists them; `default_fallbacks` makes each facet's fallback writer);
- `views`: the backbone views its plugins read, each a kernel reader by name (`KitView`), and whether the facet store
  keys it by its value or by the subtree it is read from;
- `solvers`: the declarations that solve facets on their checking assembly's subtree (`Solver`): what they write,
  the kernel function that solves them, how `aicad analyse` tables and serialises them; `model`: the kernel function
  that solves the facets every model has (no declaration needed) for `aicad analyse`;
- `readers`: the checks that read its facets (`facets.Reader`: `aicad help analyses`; a check reading a facet some
  solver writes says so with `Declaration.facet_reads`, and the check cache leaves it unkept in a run that solves it);
- `codes`: its diagnostic codes (`Code`): allowable, and raised only by an analysis (exempt from `unused-allow` in a
  build, which cannot raise them);
- `materials`: the material properties it reads (`MaterialProperty`), given per material in `project.toml`'s
  `[materials.<name>]` beside `density`, with the kit's own table as the default (`material_property`);
- `topic`: its help page (`aicad help <topic>`, the MCP resource `aicad://reference/<topic>`);
- `tables`: how `aicad analyse` prints each of its facets (`Table`), and `asking`: how one asks for its analyses
  (a paragraph of `aicad help analyses`);
- `words`: the terms the core must never name (tests/architecture/test_analysis_kits.py), beside its name, module
  and codes.

Kernel functions are named as `"module:function"` strings, read on first use, so this registry and a kit's own
declaration stay pure. The built-in kits are `builtin_kits.BUILTIN`, imported on first read of the registry
(`load_builtin`); any other kit registers itself on import (`register`), or for a block (`registered`).

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from importlib import import_module

from aicad.analysis import builtin_kits, facets as _facets
from aicad.analysis.facets import AnalysisError, Facet, Reader

KITS: dict = {}  # name -> AnalysisKit, the built-in ones first, in `builtin_kits.BUILTIN` order
_STATE = {"loaded": False, "solvers": {}}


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
    """A declaration that solves facets on its checking assembly's subtree: `declaration` (its class), `solve`
    (`"module:function"` of `(node, declaration, profile) -> {facet: FacetValue}`), `writes` (the facets it gives),
    `plugins` (the plugin names `aicad analyse` lists in its schedule), `tables` (the facets `aicad analyse` prints
    per scope, of entity `kind` when given), `json_key` (its list in `aicad analyse --json`) and `absent` (said for a
    facet in `tables` asked for when no such declaration ran)."""

    declaration: type
    solve: str
    writes: tuple
    plugins: tuple = ()
    tables: tuple = ()
    kind: str | None = None
    json_key: str = ""
    absent: str = ""


@dataclass(frozen=True)
class Table:
    """How `aicad analyse` prints a facet: `hide_zero` (rows at 0 left out unless --all), `total` (its head gives
    the sum), `default` (printed when no --facet is given), `cell` (value, band or None -> its text; None: the
    default, a number with its band, a vec3 per axis)."""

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


@dataclass(frozen=True)
class AnalysisKit:
    """One analysis kit (the module docstring lists what each field declares). `module` is its package (the
    architecture test's, and where its code lives); `stored`: whether its fallback writers' solves are kept by the
    facet store (False for a fallback whose solve is the read its key would make)."""

    name: str
    module: str
    summary: str = ""
    facets: tuple = ()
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
    words: tuple = ()
    plugin_names: tuple = field(init=False, default=())

    def __post_init__(self):
        for name, items, kind in (("facets", self.facets, Facet), ("views", self.views, KitView),
                                  ("solvers", self.solvers, Solver), ("readers", self.readers, Reader),
                                  ("codes", self.codes, Code), ("materials", self.materials, MaterialProperty),
                                  ("tables", self.tables, Table)):
            if not isinstance(items, tuple) or not all(isinstance(i, kind) for i in items):
                raise AnalysisError(f"analysis kit {self.name!r}: {name} is a tuple of {kind.__name__}")
        object.__setattr__(self, "plugin_names", tuple(p.name for p in (*self.fallbacks, *self.plugins)))


# --- registering ---------------------------------------------------------------------------------------------------


def _clash(kit: AnalysisKit) -> str | None:
    """Why `kit` cannot join the registry (a facet, view, code, plugin, material or topic another kit has), or None."""
    for other in KITS.values():
        if other.name == kit.name:
            continue
        for what, mine, theirs in (
                ("facet", {f.name for f in kit.facets}, {f.name for f in other.facets}),
                ("view", {v.name for v in kit.views}, {v.name for v in other.views}),
                ("code", {c.code for c in kit.codes}, {c.code for c in other.codes}),
                ("plugin", set(kit.plugin_names), set(other.plugin_names)),
                ("material property", {m.name for m in kit.materials}, {m.name for m in other.materials}),
                ("topic", {kit.topic.name} if kit.topic else set(), {other.topic.name} if other.topic else set())):
            both = sorted(mine & theirs)
            if both:
                return f"its {what} {both[0]!r} is the {other.name} kit's ({other.module})"
    return None


def register(kit: AnalysisKit) -> AnalysisKit:
    """Add `kit` to the registry (again: replaced, as a module reloaded), its facets to `FACETS`; `bad-analysis`
    where it takes a name another kit has. Returns it, so a kit module writes `KIT = register(AnalysisKit(...))`."""
    if not isinstance(kit, AnalysisKit):
        raise AnalysisError(f"register() takes an AnalysisKit, got {type(kit).__name__}")
    why = _clash(kit)
    if why is not None:
        raise AnalysisError(f"analysis kit {kit.name!r} ({kit.module}): {why}; a name has one kit")
    old = KITS.get(kit.name)
    if old is not None:
        _drop_facets(old)
    for f in kit.facets:
        dict.__setitem__(_facets.FACETS, f.name, f)
    KITS[kit.name] = kit
    _order()
    _STATE["solvers"] = {}
    return kit


def _drop_facets(kit: AnalysisKit) -> None:
    for f in kit.facets:
        if dict.get(_facets.FACETS, f.name) is f:
            dict.__delitem__(_facets.FACETS, f.name)


def unregister(name: str) -> None:
    """Take the kit `name` out of the registry, with its facets."""
    kit = KITS.pop(name, None)
    if kit is not None:
        _drop_facets(kit)
    _STATE["solvers"] = {}


@contextmanager
def registered(kit: AnalysisKit):
    """`kit` registered for the block (a test's own kit), then taken out again."""
    load_builtin()
    register(kit)
    try:
        yield kit
    finally:
        unregister(kit.name)


def _rank(kit: AnalysisKit) -> int:
    try:
        return builtin_kits.BUILTIN.index(kit.module)
    except ValueError:
        return len(builtin_kits.BUILTIN)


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
    """Import every built-in kit once (each registers itself on import)."""
    if _STATE["loaded"]:
        return
    _STATE["loaded"] = True
    for module in builtin_kits.BUILTIN:
        import_module(module)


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


def solvers() -> tuple:
    """Every kit's `Solver`s, in kit order, each with its kit: `(kit, solver)`."""
    return tuple((k, s) for k in kits() for s in k.solvers)


def solver_for(decl) -> Solver | None:
    """The `Solver` of `decl`'s class (a declaration that solves facets on its subtree), else None."""
    kind = type(decl)
    found = _STATE["solvers"]
    if kind not in found:
        found[kind] = next((s for _, s in solvers() if isinstance(decl, s.declaration)), None)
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


def words() -> dict:
    """kit name -> the terms the core never names: its module, its codes, its plugins' names and its own `words` (a
    kit's name is one of its `words` where the core does not use it otherwise)."""
    return {k.name: tuple(dict.fromkeys((k.module, *(c.code for c in k.codes), *k.plugin_names, *k.words)))
            for k in kits()}
