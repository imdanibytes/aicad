"""Materials (open core spec §4.5): one registry answers what a material is. Its parts:

- `Property(name, unit, meaning, owner)`: a property a material may have a value of. The core owns density, modulus
  (E), shear modulus (G), Poisson's ratio, yield and ultimate strength, elongation, expansion, conductivity, specific
  heat, resistivity and the max service temperature (`aicad.materials.core`); a kit owns the rest it reads
  (`Kit.properties`: the fdm kit's across-layer shares, the rf kit's permittivity, the thermal kit's emissivity, the
  wood kit's movement). A property may say how `project.toml`'s `[materials.<name>]` reads it (`parse`, `example`)
  and name its owner's own table of it (`default`, a `"module:function"` of a material's name -> `(value, its source
  words)` or None, for materials the registry does not hold: `aicad.analysis.kits.material_property`; without one,
  the registry's value is the default). A property whose readers cite each value's source (`sourced`: the stresses
  and factors `aicad.strength.data` builds, the expansion and conductivity the analysis kits word) takes no value
  without one: a kit's is refused at registration (`aicad.kit.material_section`). A value of a property may be given by a
  kit other than its owner: the growth kit gives the built-in materials their expansion, the thermal kit their
  conductivity.
- `Value(number, unit, source, band)`: a value, in its property's unit, with its source (a `aicad.core.sources.Source`;
  None where the declaration's comment says where it comes from, as the densities') and an optional band (low, high);
  a band alone, with no number, records a range no single figure stands for (a printed material's bond tests). A band
  says where it comes from (`band_source`) where that is not the number's source.
- `Material(name, family, extends=None, values={property: Value}, process_values={(process, property): Value})`: a
  material, its family (`"metal"`, `"plastic"`, `"wood"`, `"pseudo"` for a bought part's effective density, ...), the
  material it takes any value it lacks from (`extends`: the catalogue's extrusions take EN AW-6063's stiffness), its
  values, and its values as one process makes it (`process_values`: a printed PLA's coupons, the fdm kit's).
- `Values(material, values, process_values)`: values given to another owner's material (`Kit.material_values`: the fdm
  kit's printing data for the core's plastics).
- `Model(name, properties, optional=(), build=None)`: a named set of properties a check requires (`elastic`,
  `strength`, `thermal`, `expansion`; a kit adds its own, `Kit.models`: the fdm kit's `printed`), and those it reads
  where given (`optional`). A model with a `build` (`"module:function"`, called as `(name, values)` with `model`'s
  answer) is per process: a material with values completing it under a process is built into the object its checks
  read by it (`aicad.strength.data.material`: the fdm kit's builds a `Printed` from a print's coupons), so the core
  names no kit's model or property.

Ownership (as every other kit section, `aicad.kit.material_section` the handler): a property, a material and a model have one
owner, and so has each value, per (material, process, property); registering a kit that takes one the core or another
kit has is refused naming both (`bad-kit`). The core's own declarations are `aicad.materials.core` (properties, models,
the materials every process shares: the structural metals, the common plastics, ...) and `aicad.materials.pseudo` (the
core's effective densities, family `pseudo`: a kit's bought parts' are its own, `Kit(materials=...)`).

Lookups: `material(name)`, `value(name, property, process=None)` (the value for that process first, then the
material's own, then the same along its `extends` chain, `chain(name)`), `model(name, model_name, process=None)` (each
property's value and each optional one it has, refusing a missing one by name with the `project.toml` lines that would
add it), `density(name)`, `names()`, `processes_of(name, property)`, `given(property)`, `owner(...)`, `properties()`,
`models()`; `generation()` for a reader's cache of objects built from them, `core_index()` the core's own merged.

A project's own materials (`[materials.<name>]`, `aicad.profile`: any declared property and `extends=`) join the
registry for its builds: each lookup takes `project=`, a tuple of the project's `Material`s (`aicad.process.
project_materials(profile)`), laid over the registry (a built-in of that name keeps its family and every value the
project does not give; the project's own values are owned by `"project"`). The anonymous material (`[material]
density`, PLA's) is `aicad.process`'s.

Pure Python: never imports OCP, `aicad.kernel` or a kit (a kit's declarations reach it through the kit registry)."""
from dataclasses import dataclass, field
from importlib import import_module

from aicad.core.sources import Source
from aicad.errors import AicadError
from aicad.kit import every_kit, kits, want, want_where

CORE = "core"  # the owner of the core's declarations
PROJECT = "project"  # the owner of a project's own values (`[materials.<name>]`), and a new one's family
CORE_MODULES = ("aicad.materials.core", "aicad.materials.pseudo")  # each holds PROPERTIES, MODELS, MATERIALS, VALUES


class MaterialError(AicadError):
    """A material that is not registered, or lacks a property a model needs (`unknown-material`)."""

    code = "unknown-material"


@dataclass(frozen=True)
class Property:
    """A material property: `name` (its key, as `[materials.<name>]` takes it), `unit`, what it `means`, its `owner`
    (`"core"` or the kit's name), and, where `project.toml` takes it today, `parse` (the raw TOML value -> a float,
    raising ValueError with what it takes), `ranged` (whether it also takes `[low, likely, high]`: its readers make use
    of the band), `default` (`"module:function"`: a material's name -> `(value, its source
    words)` or None, its owner's own table) and `example` (a value as TOML, `aicad help project`'s, and the line a
    model's refusal suggests); `sourced`, whether its readers cite each value's source (a value without one is
    refused at registration); `check`, what is wrong with a project's number for it in words, else None."""

    name: str
    unit: str
    meaning: str
    owner: str
    parse: object = None
    default: str | None = None
    example: str = "1.0"
    sourced: bool = False
    check: object = None
    ranged: bool = False


@dataclass(frozen=True)
class Value:
    """A sourced value: `number` (in `unit`, its property's), `source` (None: the declaration's comment says where it
    comes from), `band` (low, high) or None, from `band_source` where that is another; `number` None for a band alone."""

    number: float | None
    unit: str
    source: Source | None = None
    band: tuple | None = None
    band_source: Source | None = None


@dataclass(frozen=True)
class Material:
    """A material: `name`, `family`, `extends` (a material it takes any value it lacks from), `values` (property ->
    `Value`) and `process_values` ((process kind, property) -> `Value`: as that process makes it)."""

    name: str
    family: str
    extends: str | None = None
    values: dict = field(default_factory=dict, hash=False)
    process_values: dict = field(default_factory=dict, hash=False)


@dataclass(frozen=True)
class Values:
    """Values given to `material`, a material another owner declares: `values` and `process_values` as `Material`'s."""

    material: str
    values: dict = field(default_factory=dict, hash=False)
    process_values: dict = field(default_factory=dict, hash=False)


@dataclass(frozen=True)
class Model:
    """A named set of properties a check requires of a material (`model(name, model_name)`), `optional` those it reads
    where given, and `build` (`"module:function"`, or None) what builds a material's object from its values under a
    process (the module docstring's per-process models)."""

    name: str
    properties: tuple
    optional: tuple = ()
    build: str | None = None


DENSITY_UNIT = "g/cm³"


def dense(name: str, family: str, density: float, extends: str | None = None) -> Material:
    """A material declared by its density (g/cm³) alone: most of the registry's, whose comments say where each comes
    from."""
    return Material(name, family, extends=extends, values={"density": Value(density, DENSITY_UNIT)})


def contributions(item) -> list:
    """`[((material, process or None, property), Value)]`: what a `Material` or `Values` declares, in its order (a
    material's own values first, then its per-process ones)."""
    name = item.name if isinstance(item, Material) else item.material
    out = [((name, None, prop), v) for prop, v in item.values.items()]
    out += [((name, kind, prop), v) for (kind, prop), v in item.process_values.items()]
    return out


def said(key: tuple) -> str:
    """A value's key as a refusal names it: `pla's modulus` or `pla's modulus under fdm`."""
    name, kind, prop = key
    return f"{name}'s {prop}" + (f" under {kind}" if kind is not None else "")


# --- the registry ------------------------------------------------------------------------------------------------


class _Index:
    """The merged declarations: properties, models and materials by name (in order), values by
    (material, process, property) (in declaration order), each with its owner."""

    def __init__(self):
        self.properties: dict = {}
        self.models: dict = {}
        self.materials: dict = {}
        self.values: dict = {}  # (material, process | None, property) -> Value
        self.owners: dict = {}  # a property's, model's or material's name, or a value's key -> its owner

    def add(self, owner: str, properties=(), models=(), materials=(), values=()) -> None:
        for p in properties:
            self.properties[p.name] = p
            self.owners[("property", p.name)] = owner
        for m in models:
            self.models[m.name] = m
            self.owners[("model", m.name)] = owner
        for m in materials:
            self.materials[m.name] = m
            self.owners[("material", m.name)] = owner
        for item in (*materials, *values):
            for key, v in contributions(item):
                self.values[key] = v
                self.owners[key] = owner

    def copy(self) -> "_Index":
        out = _Index()
        for name in ("properties", "models", "materials", "values", "owners"):
            setattr(out, name, dict(getattr(self, name)))
        return out


LAYERS = 64  # the project layers kept merged (`_index`, and `processes_of`'s answers), at most: a build reads one
_STATE = {"core": None, "all": None, "layers": {}, "kinds": {}, "generation": 0}


def core_declarations() -> tuple:
    """The core's declarations, one `(PROPERTIES, MODELS, MATERIALS, VALUES)` per module of `CORE_MODULES`."""
    out = []
    for name in CORE_MODULES:
        module = import_module(name)
        out.append((module.PROPERTIES, module.MODELS, module.MATERIALS, module.VALUES))
    return tuple(out)


def core_index() -> _Index:
    """The core's own declarations, merged once: what is answered without loading the kits, and what a kit's section
    is checked against (`aicad.kit.material_section`)."""
    if _STATE["core"] is None:
        index = _Index()
        for properties, models, materials, values in core_declarations():
            index.add(CORE, properties, models, materials, values)
        _STATE["core"] = index
    return _STATE["core"]


def _all() -> _Index:
    """The core's declarations and every loaded kit's, in the kits' load order. A read by name loads the kit that has it
    first (`_along`)."""
    if _STATE["all"] is None:
        every = kits()
        index = core_index().copy()
        for kit in every:
            index.add(kit.name, kit.properties, kit.models, kit.materials, kit.material_values)
        _STATE["all"] = index
    return _STATE["all"]


def _index(project: tuple = ()) -> _Index:
    """The registry with `project`'s materials laid over it (the module docstring's project materials)."""
    if not project:
        return _all()
    layers = _STATE["layers"]
    if project not in layers:
        index = _all().copy()
        for m in project:
            own = index.materials.get(m.name)
            if own is None:
                index.materials[m.name] = m
                index.owners[("material", m.name)] = PROJECT
            else:  # a built-in's: its family, and its values but the project's
                index.materials[m.name] = Material(m.name, own.family, m.extends if m.extends is not None else
                                                   own.extends, {**own.values, **m.values},
                                                   {**own.process_values, **m.process_values})
            for key, v in contributions(m):
                index.values[key] = v
                index.owners[key] = PROJECT
        if len(layers) >= LAYERS:
            layers.clear()
        layers[project] = index
    return layers[project]


def changed() -> None:
    """The kit registry changed (`aicad.kit.material_section`): the merged registry is merged again on its next read."""
    _STATE.update(all=None, layers={}, kinds={})
    _STATE["generation"] += 1


def generation() -> int:
    """A number that changes whenever the registry may have (a reader's cache of objects built from it). Read after
    the kits are loaded, so the first reader's cache is not one that loading them makes stale."""
    _all()
    return _STATE["generation"]


# --- lookups -------------------------------------------------------------------------------------------------------


def material(name: object, project: tuple = ()) -> Material | None:
    """The material `name` declares (laid over by `project`'s), else None (the core's answered without loading a
    kit)."""
    if not isinstance(name, str):
        return None
    found = None if project else core_index().materials.get(name)
    if found is None:
        want("material", name)
        found = _index(project).materials.get(name)
    return found


def names(project: tuple = ()) -> tuple:
    """Every installed kit's material's name, in the registry's order (the core's first, then each kit's, then
    `project`'s own)."""
    every_kit()
    return tuple(_index(project).materials)


def known(name: object, project: tuple = ()) -> bool:
    """Whether `name` is a registered material (or one of `project`'s)."""
    return material(name, project) is not None


def chain(name: object, project: tuple = ()) -> tuple:
    """`name` and the materials it extends, in order (a cycle stops where it repeats): where `value` looks. The kit of
    each is loaded."""
    out = []
    while isinstance(name, str) and name not in out:
        out.append(name)
        found = material(name, project)
        name = found.extends if found is not None else None
    return tuple(out)


def family(name: object, project: tuple = ()) -> str | None:
    """The family `name` is of ("metal", "plastic", ...), a project's own new material that of the nearest registered
    one it extends; None where nothing says."""
    found = (material(each, project) for each in chain(name, project))
    return next((m.family for m in found if m is not None and m.family != PROJECT), None)


def _key(name: str, prop: str, process, project: tuple) -> tuple | None:
    """The key `value` reads `name`'s `prop` from: at each material along the chain, a project's own value first (it
    stands for the material whatever the process: `[materials.pla] modulus` over the fdm kit's coupons), then the one
    for `process`, then the material's own. The kits that give any of them are loaded."""
    along = chain(name, project)
    for each in along:
        for kind in (process, None):
            want("material value", said((each, kind, prop)))
    index = _index(project)
    for each in along:
        own = (each, None, prop)
        if own in index.values and index.owners.get(own) == PROJECT:
            return own
        if process is not None and (each, process, prop) in index.values:
            return each, process, prop
        if own in index.values:
            return own
    return None


def where(name: object, prop: str, process: str | None = None, project: tuple = ()) -> tuple | None:
    """`(material, process or None, property)`: the key `value(name, prop, process, project)` is read from (its owner
    is `owner(*key)`), else None."""
    return _key(name, prop, process, project) if isinstance(name, str) else None


def value(name: object, prop: str, process: str | None = None, project: tuple = ()) -> Value | None:
    """`name`'s value of `prop`: the one for `process` (when given) first, then the material's own, then the same along
    its `extends` chain, each laid over by `project`'s (a project's own value first at each: `_key`); None where it has
    none. A core material's own core value is
    answered without loading the kits (no kit may give another)."""
    if not isinstance(name, str):
        return None
    core = core_index()
    if not project and process is None and name in core.materials and (name, None, prop) in core.values:
        return core.values[(name, None, prop)]
    key = _key(name, prop, process, project)
    return None if key is None else _index(project).values[key]


def project_source(name: str, prop: str) -> Source:
    """The source of a project's own value: its `project.toml` line."""
    return Source("project.toml", f"[materials.{name}] {prop}", "typical", note="the project's own value")


def density(name: object, project: tuple = ()) -> float | None:
    """`name`'s density (g/cm³), else None (`project`'s laid over the built-in)."""
    found = value(name, "density", project=project)
    return None if found is None else found.number


def processes_of(name: object, prop: str, project: tuple = ()) -> tuple:
    """The process kinds `name` (or a material it extends) has a value of `prop` for, in declaration order."""
    if not isinstance(name, str):
        return ()
    every = _STATE["kinds"]
    if project not in every and len(every) >= LAYERS:
        every.clear()
    kinds, key = every.setdefault(project, {}), (name, prop)
    if key not in kinds:
        along = chain(name, project)
        for each in along:
            want_where("material value", lambda said: said.startswith(f"{each}'s {prop} under "))
        index, kinds = _index(project), every.setdefault(project, {})  # a kit loaded cleared what was kept
        kinds[key] = tuple(dict.fromkeys(k for (m, k, p) in index.values if k is not None and p == prop and m in along))
    return kinds[key]


def given(prop: str, project: tuple = ()) -> tuple:
    """`(material, process or None)` of every value of `prop` given (not inherited), in declaration order."""
    want_where("material value", lambda said: said.partition(" under ")[0].endswith(f"'s {prop}"))
    return tuple((m, k) for (m, k, p) in _index(project).values if p == prop)


def owner(name: str, prop: str | None = None, process: str | None = None, project: tuple = ()) -> str | None:
    """Who declares the material `name` (`prop` None) or gives its value of `prop` (for `process`; `where`'s key read
    as `owner(material, prop, process)`): `"core"`, a kit's name or `"project"`; None where no one does."""
    return _index(project).owners.get(("material", name) if prop is None else (name, process, prop))


def prop(name: str) -> Property | None:
    """The property `name`, the core's or the kit's that has it, else None."""
    want("material property", name)
    return _all().properties.get(name)


def properties() -> dict:
    """name -> `Property`, the core's and every installed kit's."""
    want_where("material property", lambda name: True)
    return dict(_all().properties)


def models() -> dict:
    """name -> `Model`, the core's and every installed kit's."""
    want_where("material model", lambda name: True)
    return dict(_all().models)


def _model_of(model_name: str) -> Model:
    want("material model", model_name)
    found = _all().models.get(model_name)
    if found is None:
        raise MaterialError(f"no material model {model_name!r} (models: {', '.join(models())})")
    return found


def missing(name: str, model_name: str, process: str | None = None, project: tuple = ()) -> tuple:
    """The properties of the model `model_name` that `name` has no value of (for `process`)."""
    return tuple(p for p in _model_of(model_name).properties if value(name, p, process, project) is None)


def model(name: str, model_name: str, process: str | None = None, project: tuple = ()) -> dict:
    """property -> `Value`: `name`'s values of the model `model_name`'s properties (for `process`, laid over by
    `project`'s), each read as `value` reads it, and of its optional ones it has. Refused (`unknown-material`) where
    `name` is not registered or lacks one, naming the missing properties and the `project.toml` lines that would add
    them."""
    if not known(name, project):
        raise MaterialError(f"unknown material {name!r} (materials: {', '.join(sorted(names(project)))})")
    found = _model_of(model_name)
    lacking = missing(name, model_name, process, project)
    if lacking:
        every = {p: prop(p) for p in lacking}
        lines = "; ".join(f"{p} = {every[p].example}" for p in lacking)
        under = f" under {process}" if process is not None else ""
        raise MaterialError(f"{name} has no {', '.join(lacking)}{under}, which the {model_name} model needs: give "
                            f"them in project.toml as [materials.{name}] {lines} (each in its unit: "
                            f"{', '.join(f'{p} {every[p].unit}' for p in lacking)})")
    out = {p: value(name, p, process, project) for p in found.properties}
    out.update({p: v for p in found.optional if (v := value(name, p, process, project)) is not None})
    return out


__all__ = ["CORE", "DENSITY_UNIT", "PROJECT", "Material", "MaterialError", "Model", "Property", "Value", "Values",
           "chain", "contributions", "core_declarations", "core_index", "dense", "density", "generation", "given",
           "known", "material", "missing", "model", "models", "names", "owner", "processes_of", "project_source",
           "prop", "properties", "said", "value", "where"]
