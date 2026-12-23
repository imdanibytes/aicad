"""The analysis section of a kit (analysis layer spec §2.8, open core spec §4.2): what a `aicad.kit.Kit` declares of
its analyses, checked and merged here as the section's handler (`aicad.kit.SECTIONS`), and what the core reads of it.

A kit's analysis fields (flat on `Kit`):

- `facets`: its `Facet`s (name, per, unit, shape, tol, mapping, fallback), merged into `FACETS`; `shapes`: the
  value shapes of its own it names (`facets.Shape`; "scalar", "vec3" and `("array", dims)` are built in);
- `entities`: the entity kinds it adds, `{kind: "module:function"}`, each read on an evaluated subtree
  (`aicad.analysis.kernel.subtree.Subtree` -> its keys); the core gives `part`, `port` (every part's own ports) and
  `cable`;
- `fallbacks` and `plugins`: its fallback writers (each its facet's `fallback`) and the plugins a user asks for, as
  classes (`aicad help analyses` lists them; `default_fallbacks` makes each facet's fallback writer); `stored`:
  whether its fallback writers' solves are kept by the facet store (False for a fallback whose solve is the read its
  key would make);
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
- `tables`: how `aicad analyse` prints each of its facets (`Table`), and `asking`: how one asks for its analyses
  (a paragraph of `aicad help analyses`);
- `programs`: the outside programs that calculate for it (`aicad.analysis.program.Program`), one kit per program: another
  kit that asks the same one requires that kit.

The material properties a kit owns are its materials section's (`Kit.properties`, `aicad.kit.material_section`); those
`project.toml`'s `[materials.<name>]` takes beside `density` (a property with a `parse`) are read here
(`material_properties`, `material_property`), with the kit's own table as the default; `part_expansion` is how much a
part grows, by its class, the project or the registry.

A name, a code, a view, a table or a JSON list has one owner (`owned`): `aicad.kit.register` refuses a kit that takes
one from another kit or from the core, with `AnalysisError` (`bad-analysis`).

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from dataclasses import dataclass

from aicad.analysis import facets as _facets
from aicad import materials as registry
from aicad.analysis.facets import CORE_KINDS, AnalysisError, Facet, Reader, Shape
from aicad.analysis.plugin import read_name
from aicad.errors import AicadError
from aicad.kit import function, kits, per_registry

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
    its `screw_fits` torques). With `declaration` None it stands ready for any design: its plugin (`"module:function"` of the
    whole design's `Subtree`, None where the design has nothing for it) solves wherever something reads what it writes,
    in a run at `level` or a heavier one, and nothing in checks() asks for it. `reads`: the facets its plugins may read (None: it does not say, so any), which
    tell what a value rests on before anything is solved (`analysis.cases`). The core solves it (`aicad.analysis.kernel.compose.solve`)."""

    declaration: type | None
    plugin: str
    writes: tuple
    plugins: tuple = ()
    tables: tuple = ()
    kind: str | None = None
    json_key: str = ""
    absent: str = ""
    declared: bool = False
    level: str = "fast"
    reads: tuple | None = None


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


def _named(cls) -> bool:
    if not isinstance(cls, type):
        return False
    try:
        name, writes = cls.name, cls.writes
    except AttributeError:
        return False
    return isinstance(name, str) and bool(name) and isinstance(writes, tuple)


# --- the analysis section's handler (`aicad.kit.SECTIONS`) ------------------------------------------------------------

error = AnalysisError


def has_analysis(kit) -> bool:
    """Whether `kit` adds to what is solved (the `aicad help analyses` list of kits); one that only has checks reading
    others' facets (`readers`) does not."""
    return bool(kit.facets or kit.shapes or kit.entities or kit.fallbacks or kit.plugins or kit.views or kit.model
                or kit.solvers or kit.codes or kit.tables or kit.asking or kit.programs)


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s analysis section on its own, else None."""
    from aicad.analysis.program import Program  # reads the checks, which read the diagnostics, which read this module

    for name, items, kind in (("facets", kit.facets, Facet), ("views", kit.views, KitView),
                              ("solvers", kit.solvers, Solver), ("readers", kit.readers, Reader),
                              ("codes", kit.codes, Code), ("tables", kit.tables, Table), ("shapes", kit.shapes, Shape),
                              ("programs", kit.programs, Program)):
        if not isinstance(items, tuple) or not all(isinstance(i, kind) for i in items):
            return f"{name} is a tuple of {kind.__name__}"
    if not isinstance(kit.entities, dict) or not all(isinstance(k, str) and k and isinstance(f, str) and ":" in f
                                                     for k, f in kit.entities.items()):
        return "entities is a dict of kind -> 'module:function'"
    for name, items in (("fallbacks", kit.fallbacks), ("plugins", kit.plugins)):
        if not isinstance(items, tuple) or not all(_named(c) for c in items):
            return f"{name} is a tuple of plugin classes, each with a name and its writes"
    own = {f.name for f in kit.facets}
    for what, names in (("facet", [f.name for f in kit.facets]), ("view", [v.name for v in kit.views]),
                        ("code", [c.code for c in kit.codes]), ("table", [t.facet for t in kit.tables]),
                        ("plugin", [c.name for c in (*kit.fallbacks, *kit.plugins)]),
                        ("shape", [s.name for s in kit.shapes]), ("program", [p.name for p in kit.programs])):
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice:
            return f"its {what} {twice[0]!r} is declared twice"
    for c in kit.fallbacks:
        if not set(c.writes) <= own:
            return f"its fallback {c.name} writes {', '.join(sorted(set(c.writes) - own))}, not its own facets"
    fallbacks = {c.name for c in kit.fallbacks}
    for f in kit.facets:
        if f.fallback is not None and f.fallback not in fallbacks:
            return f"its facet {f.name!r}'s fallback {f.fallback} is none of its fallbacks"
    for s in kit.solvers:
        if not isinstance(s.declaration, (type, type(None))) or not isinstance(s.plugin, str) or ":" not in s.plugin:
            return "a solver's declaration is a class or None, its plugin 'module:function'"
        if not isinstance(s.writes, tuple) or not s.writes or not set(s.tables) <= set(s.writes):
            return f"solver {s.plugin}: writes is a tuple of facets, its tables some of them"
    for kind in kit.entities:
        if kind in CORE_KINDS:
            return f"its entity kind {kind!r} is the core's ({', '.join(CORE_KINDS)})"
    for v in kit.views:
        if v.name in RESERVED_VIEWS:
            return f"its view {v.name!r} is the core's"
    for s in kit.solvers:
        if s.json_key in RESERVED_JSON:
            return f"its JSON list {s.json_key!r} is aicad analyse's own key"
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of, by what it is: each a set."""
    return {"facet": {f.name for f in kit.facets}, "view": {v.name for v in kit.views},
            "code": {c.code for c in kit.codes}, "plugin": set(kit.plugin_names),
            "entity kind": set(kit.entities),
            "shape": {s.name for s in kit.shapes}, "table": {t.facet for t in kit.tables},
            "JSON list": {s.json_key for s in kit.solvers if s.json_key}, "program": {p.name for p in kit.programs}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a name the core has (a diagnostic code, a shape), else None."""
    if not kit.codes and not kit.shapes:
        return None
    from aicad import diagnostics  # reads the registry at import

    taken = sorted({c.code for c in kit.codes} & diagnostics.core_codes())
    if taken:
        return f"its code {taken[0]!r} is the core's"
    taken = sorted({s.name for s in kit.shapes} & set(_facets.CORE_SHAPES))
    if taken:
        return f"its shape {taken[0]!r} is the core's"
    return None


def wants(kit) -> tuple:
    """The things of other kits that `kit` names, `(what, name)` each: the facets its solvers write and its tables
    print, its facets' entity kinds and shapes."""
    return (*(("facet", f) for s in kit.solvers for f in s.writes), *(("facet", t.facet) for t in kit.tables),
            *(("entity kind", k) for f in kit.facets for k in f.per),
            *(("shape", f.shape) for f in kit.facets if isinstance(f.shape, str)))


def refs(kit, every: dict) -> str | None:
    """Why `kit`'s names of other things do not resolve among `every` (kit name -> kit, the registry with it), or
    None: each facet's kinds and shape, each solver's writes and each table's facet."""
    kinds = {*CORE_KINDS, *(k for other in every.values() for k in other.entities)}
    shapes = {*_facets.CORE_SHAPES, *(s.name for other in every.values() for s in other.shapes)}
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
            return f"solver {s.plugin} writes {bad[0]!r}, no kit's facet"
    for t in kit.tables:
        if t.facet not in known:
            return f"its table {t.facet!r} is no kit's facet"
    return None


def merged(every) -> None:
    """The registries as the core's shapes and each kit's facets and shapes (`every`, in load order)."""
    _facets.FACETS.clear()
    _facets.FACETS.update({f.name: f for k in every for f in k.facets})
    _facets.SHAPES.clear()
    _facets.SHAPES.update(_facets.CORE_SHAPES)
    _facets.SHAPES.update((s.name, s) for k in every for s in k.shapes)


# --- what the core reads -------------------------------------------------------------------------------------------


def kit_of_plugin(plugin_name: str):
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


def read_through(facets) -> tuple:
    """`(facet, part or None)` pairs (`Declaration.facet_reads`') with what each facet's fallback reads, and those
    theirs: a check that reads `strength` reads `temperature` through it."""
    out, todo = {}, list(facets)
    while todo:
        name, part = pair = todo.pop(0)
        if pair not in out:
            out[pair] = None
            fallback = default_fallbacks((name,)).get(name)
            todo.extend((read_name(r), part) for r in (() if fallback is None else fallback.reads))
    return tuple(out)


def views() -> tuple:
    """Every kit's backbone views, in kit order."""
    return tuple(v for k in kits() for v in k.views)


def entity_readers() -> dict:
    """kind -> `"module:function"`: every kit's entity kinds (`Kit.entities`), in kit order."""
    return {kind: reader for k in kits() for kind, reader in k.entities.items()}


def solvers() -> tuple:
    """Every kit's `Solver`s, in kit order, each with its kit: `(kit, solver)`."""
    return tuple((k, s) for k in kits() for s in k.solvers)


@per_registry
def _find_solver(kind: type) -> Solver | None:
    pairs = solvers()
    for cls in kind.__mro__:
        for _, s in pairs:
            if s.declaration is cls:
                return s
    # a declaration made before its kit's module was reloaded: its class by name
    names = {(c.__module__, c.__qualname__) for c in kind.__mro__}
    return next((s for _, s in pairs if s.declaration is not None and
                 (s.declaration.__module__, s.declaration.__qualname__) in names), None)


def solver_for(decl) -> Solver | None:
    """The `Solver` of `decl`'s class (a declaration that solves facets on its subtree), else None."""
    return _find_solver(type(decl))


def requested(decl, declared) -> list:
    """`decl` and what it depends on (`depends_on`, transitively), those a kit solves, each once, `decl`'s
    first: what a run that measures `decl` solves before its checks spread (`kernel.measure.run`)."""
    out, seen, todo = [], set(), [decl]
    while todo:
        d = todo.pop(0)
        if id(d) in seen:
            continue
        seen.add(id(d))
        if solver_for(d) is not None:
            out.append(d)
        todo.extend(d.depends_on(declared))
    return out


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


def material_properties() -> dict:
    """name -> `aicad.materials.Property`, every one `project.toml`'s `[materials.<name>]` takes (one with a `parse`):
    the core's (expansion, conductivity) and each kit's, in the registry's order."""
    return {name: p for name, p in registry.properties().items() if p.parse is not None}


def material_property(name: str, material: str | None, profile=None) -> tuple | None:
    """`(value, source words, given)` of the material property `name` for `material`: the project's
    `[materials.<material>] <name>` where `profile` gives one, or a material it `extends` along the project's
    materials (`aicad.process.project_materials`) whose value the project gives (`given` True), else its owner's
    default table's (a `Property.default`) for it or a material it extends, else the registry's value along the chain
    (`given` False), else None."""
    from aicad.process import project_materials

    prop = registry.prop(name)
    if prop is None or prop.parse is None:
        raise AnalysisError(f"no material property {name!r}: the kits read {', '.join(sorted(material_properties()))}")
    if material is not None and profile is not None:
        given = profile.material_props.get(material, {})
        if name in given:
            return given[name], f"project.toml [materials.{material}] {name}", True
    project = project_materials(profile) if profile is not None else ()
    key = registry.where(material, name, project=project)
    found = None if key is None else registry.value(key[0], name, key[1], project)
    if key is not None and registry.owner(key[0], name, key[1], project) == registry.PROJECT:
        return found.number, f"project.toml [materials.{key[0]}] {name}", True
    if prop.default is not None:
        for each in registry.chain(material, project) or (material,):
            own = function(prop.default)(each)
            if own is not None:
                return (*own, False)
        return None
    return None if found is None or found.number is None else (found.number, str(found.source), False)


def _own_expansion(own) -> tuple:
    """A class's `expansion`: `((nominal, low, high), None)`, from α in 1/K (a number, or `(nominal, low, high)`, low
    <= nominal <= high, each as `[materials.<name>] expansion` takes it), else `(None, why)`."""
    parse = material_properties()["expansion"].parse
    try:
        if isinstance(own, tuple) and len(own) == 3:
            got = tuple(parse(x) for x in own)
            if not got[1] <= got[0] <= got[2]:
                return None, f"(nominal, low, high) with low <= nominal <= high, got {own!r}"
            return got, None
        return (parse(own),) * 3, None
    except ValueError as err:
        return None, str(err)


def part_expansion(part, profile) -> tuple:
    """`(material name, (nominal, low, high) or None, words, kind)`: how much `part` grows, α in 1/K (a wood's across
    its grain): its class's `expansion`, else the project's `[materials.<name>] expansion` (kind "declared" for
    both), else the registry's with its band (its source's kind). None where there is no figure (kind "none") or its
    class's is refused (kind "bad"), the words then saying why."""
    from aicad.process import material_of, project_materials

    try:
        name = material_of(part, profile).value
    except AicadError:  # a material the project does not define reads as unknown
        name = None
    if hasattr(type(part), "expansion"):
        own = type(part).expansion
        figure, bad = _own_expansion(own)
        if figure is None:
            return name, None, f"{part.path}: {type(part).__name__}.expansion: {bad}", "bad"
        return name, figure, f"{type(part).__name__}.expansion = {own}/K (declared)", "declared"
    if isinstance(name, str):
        given = material_property("expansion", name, profile)
        if given is not None and given[2]:
            return name, (given[0],) * 3, given[1], "declared"
        found = registry.value(name, "expansion", project=project_materials(profile))
        if found is not None and found.number is not None:
            return name, (found.number, *(found.band or (found.number,) * 2)), str(found.source), found.source.kind
    named = name not in (None, "None", "default")
    key = f"[materials.{name}] expansion = 23e-6" if named else "a material (material = \"...\")"
    said = name if named else "(none named)"
    return name, None, (f"{part.path}: its material {said} has no thermal expansion (α) in aicad: "
                        f"give it in project.toml, {key} (1/K), or expansion = 23e-6 on {type(part).__name__}"), "none"
