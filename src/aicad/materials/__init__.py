"""Materials (open core spec §4.5): one registry answers what a material is. Its parts:

- `Property(name, unit, meaning, owner)`: a property a material may have a value of. The core owns density, modulus
  (E), shear modulus (G), Poisson's ratio, yield and ultimate strength, elongation, expansion, conductivity, specific
  heat, resistivity and the max service temperature (`aicad.materials.core`); a kit owns the rest it reads
  (`Kit.properties`: the fdm kit's across-layer shares, the rf kit's permittivity, the thermal kit's emissivity, the
  wood kit's movement). A property may say how `project.toml`'s `[materials.<name>]` reads it (`parse`, `example`)
  and name its owner's own table of it (`default`, a `"module:function"` of a material's name -> `(value, its source
  words)` or None, for materials the registry does not hold: `aicad.analysis.kits.material_property`; without one,
  the registry's value is the default). A value of a property may be given by a kit other than its owner: the growth
  kit gives the built-in materials their expansion, the thermal kit their conductivity.
- `Value(number, unit, source, band)`: a value, in its property's unit, with its source (a `aicad.core.sources.Source`;
  None where the declaration's comment says where it comes from, as the densities') and an optional band (low, high);
  a band alone, with no number, records a range no single figure stands for (a printed material's bond tests).
- `Material(name, family, extends=None, values={property: Value}, process_values={(process, property): Value})`: a
  material, its family (`"metal"`, `"plastic"`, `"wood"`, `"pseudo"` for a bought part's effective density, ...), the
  material it takes any value it lacks from (`extends`: the catalogue's extrusions take EN AW-6063's stiffness), its
  values, and its values as one process makes it (`process_values`: a printed PLA's coupons, the fdm kit's).
- `Values(material, values, process_values)`: values given to another owner's material (`Kit.material_values`: the fdm
  kit's printing data for the core's plastics).
- `Model(name, properties)`: a named set of properties a check requires (`elastic`, `strength`, `thermal`,
  `expansion`; a kit adds its own, `Kit.models`: the fdm kit's `printed`).

Ownership (as every other kit section, `aicad.material_kits` the handler): a property, a material and a model have one
owner, and so has each value, per (material, process, property); registering a kit that takes one the core or another
kit has is refused naming both (`bad-kit`). The core's own declarations are `aicad.materials.core` (properties, models,
the materials every process shares: the structural metals, the common plastics, ...) and `aicad.materials.pseudo` (the
`aicad.parts` catalogue's effective densities, family `pseudo`, the catalogue's until open core O5 splits it).

Lookups: `material(name)`, `value(name, property, process=None)` (the value for that process first, then the
material's own, then the same along its `extends` chain), `model(name, model_name, process=None)` (each property's
value, refusing a missing one by name with the `project.toml` lines that would add it), `density(name)`, `names()`,
`processes_of(name, property)`, `given(property)`, `owner(...)`, `properties()`, `models()`.

A project's own `[materials.<name>]` (`aicad.profile`) and the anonymous material (`[material] density`, PLA's) are read
by `aicad.process`, not held here.

Pure Python: never imports OCP, `aicad.kernel` or a kit (a kit's declarations reach it through the kit registry)."""
from dataclasses import dataclass, field
from importlib import import_module

from aicad.core.sources import Source
from aicad.errors import AicadError

CORE = "core"  # the owner of the core's declarations
CORE_MODULES = ("aicad.materials.core", "aicad.materials.pseudo")  # each holds PROPERTIES, MODELS, MATERIALS, VALUES


class MaterialError(AicadError):
    """A material that is not registered, or lacks a property a model needs (`unknown-material`)."""

    code = "unknown-material"


@dataclass(frozen=True)
class Property:
    """A material property: `name` (its key, as `[materials.<name>]` takes it), `unit`, what it `means`, its `owner`
    (`"core"` or the kit's name), and, where `project.toml` takes it today, `parse` (the raw TOML value -> a float,
    raising ValueError with what it takes), `default` (`"module:function"`: a material's name -> `(value, its source
    words)` or None, its owner's own table) and `example` (a value as TOML, `aicad help project`'s)."""

    name: str
    unit: str
    meaning: str
    owner: str
    parse: object = None
    default: str | None = None
    example: str = "1.0"


@dataclass(frozen=True)
class Value:
    """A sourced value: `number` (in `unit`, its property's), `source` (None: the declaration's comment says where it
    comes from), `band` (low, high) or None; `number` None for a band alone."""

    number: float | None
    unit: str
    source: Source | None = None
    band: tuple | None = None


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
    """A named set of properties a check requires of a material (`model(name, model_name)`)."""

    name: str
    properties: tuple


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
        self.kinds: dict = {}  # (material, property) -> `processes_of`'s answer, found once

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


_STATE = {"core": None, "all": None, "generation": 0}


def core_declarations() -> tuple:
    """The core's declarations, one `(PROPERTIES, MODELS, MATERIALS, VALUES)` per module of `CORE_MODULES`."""
    out = []
    for name in CORE_MODULES:
        module = import_module(name)
        out.append((module.PROPERTIES, module.MODELS, module.MATERIALS, module.VALUES))
    return tuple(out)


def _core() -> _Index:
    """The core's own declarations, merged once: what is answered without loading the kits."""
    if _STATE["core"] is None:
        index = _Index()
        for properties, models, materials, values in core_declarations():
            index.add(CORE, properties, models, materials, values)
        _STATE["core"] = index
    return _STATE["core"]


def _all() -> _Index:
    """The core's declarations and every registered kit's, in the kits' load order (the built-in kits loaded first;
    while they load, those registered so far)."""
    if _STATE["all"] is None:
        from aicad.kit import kits

        every = kits()  # loads the built-in kits first (each registration clears this again: `changed`)
        index = _Index()
        for properties, models, materials, values in core_declarations():
            index.add(CORE, properties, models, materials, values)
        for kit in every:
            index.add(kit.name, kit.properties, kit.models, kit.materials, kit.material_values)
        _STATE["all"] = index
    return _STATE["all"]


def changed() -> None:
    """The kit registry changed (`aicad.material_kits`): the merged registry is merged again on its next read."""
    _STATE["all"] = None
    _STATE["generation"] += 1


def generation() -> int:
    """A number that changes whenever the registry may have (a reader's cache of objects built from it)."""
    return _STATE["generation"]


# --- lookups -------------------------------------------------------------------------------------------------------


def material(name: object) -> Material | None:
    """The material `name` declares, else None (the core's answered without loading the kits)."""
    if not isinstance(name, str):
        return None
    found = _core().materials.get(name)
    return found if found is not None else _all().materials.get(name)


def names() -> tuple:
    """Every registered material's name, in the registry's order (the core's first, then each kit's)."""
    return tuple(_all().materials)


def known(name: object) -> bool:
    """Whether `name` is a registered material."""
    return material(name) is not None


def _chain(name: str, index: _Index) -> list:
    """`name` and the materials it extends, in order (a cycle stops where it repeats)."""
    out = []
    while isinstance(name, str) and name not in out:
        out.append(name)
        found = index.materials.get(name)
        name = found.extends if found is not None else None
    return out


def _lookup(index: _Index, name: str, prop: str, process) -> Value | None:
    for each in _chain(name, index):
        if process is not None and (each, process, prop) in index.values:
            return index.values[(each, process, prop)]
        if (each, None, prop) in index.values:
            return index.values[(each, None, prop)]
    return None


def value(name: object, prop: str, process: str | None = None) -> Value | None:
    """`name`'s value of `prop`: the one for `process` (when given) first, then the material's own, then the same along
    its `extends` chain; None where it has none. A core material's own core value is answered without loading the
    kits (no kit may give another)."""
    if not isinstance(name, str):
        return None
    core = _core()
    if process is None and name in core.materials and (name, None, prop) in core.values:
        return core.values[(name, None, prop)]
    return _lookup(_all(), name, prop, process)


def density(name: object) -> float | None:
    """`name`'s built-in density (g/cm³), else None (a project's own `[materials.<name>]` is `aicad.process`'s)."""
    found = value(name, "density")
    return None if found is None else found.number


def processes_of(name: object, prop: str) -> tuple:
    """The process kinds `name` (or a material it extends) has a value of `prop` for, in declaration order."""
    if not isinstance(name, str):
        return ()
    index = _all()
    if (name, prop) not in index.kinds:
        chain = _chain(name, index)
        index.kinds[(name, prop)] = tuple(dict.fromkeys(k for (m, k, p) in index.values
                                                        if k is not None and p == prop and m in chain))
    return index.kinds[(name, prop)]


def given(prop: str) -> tuple:
    """`(material, process or None)` of every value of `prop` given (not inherited), in declaration order."""
    return tuple((m, k) for (m, k, p) in _all().values if p == prop)


def owner(name: str, prop: str | None = None, process: str | None = None) -> str | None:
    """Who declares the material `name` (`prop` None) or gives its value of `prop` (for `process`): `"core"` or a kit's
    name; None where no one does."""
    index = _all()
    return index.owners.get(("material", name) if prop is None else (name, process, prop))


def properties() -> dict:
    """name -> `Property`, the core's and every kit's."""
    return dict(_all().properties)


def models() -> dict:
    """name -> `Model`, the core's and every kit's."""
    return dict(_all().models)


def missing(name: str, model_name: str, process: str | None = None) -> tuple:
    """The properties of the model `model_name` that `name` has no value of (for `process`)."""
    found = models().get(model_name)
    if found is None:
        raise MaterialError(f"no material model {model_name!r} (models: {', '.join(models())})")
    return tuple(p for p in found.properties if value(name, p, process) is None)


def model(name: str, model_name: str, process: str | None = None) -> dict:
    """property -> `Value`: `name`'s values of the model `model_name`'s properties (for `process`), each read as
    `value` reads it. Refused (`unknown-material`) where `name` is not registered or lacks one, naming the missing
    properties and the `project.toml` lines that would add them."""
    if not known(name):
        raise MaterialError(f"unknown material {name!r} (materials: {', '.join(sorted(names()))})")
    lacking = missing(name, model_name, process)
    if lacking:
        every = properties()
        lines = "; ".join(f"{p} = {every[p].example if p in every else '...'}" for p in lacking)
        under = f" under {process}" if process is not None else ""
        raise MaterialError(f"{name} has no {', '.join(lacking)}{under}, which the {model_name} model needs: give "
                            f"them in project.toml as [materials.{name}] {lines}")
    return {p: value(name, p, process) for p in models()[model_name].properties}


__all__ = ["CORE", "DENSITY_UNIT", "Material", "MaterialError", "Model", "Property", "Value", "Values", "contributions",
           "core_declarations", "dense", "density", "generation", "given", "known", "material", "missing", "model",
           "models", "names", "owner", "processes_of", "properties", "said", "value"]
