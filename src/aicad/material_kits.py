"""The materials section of a kit (open core spec §4.5): what a `aicad.kit.Kit` declares of materials, checked and
merged here, the section's handler (`aicad.kit.SECTIONS`):

- `properties=(Property(...), ...)`: the material properties it owns (`aicad.materials.Property`, its `owner` the
  kit's name): the ones only its checks read (the fdm kit's across-layer shares, the rf kit's permittivity);
- `models=(Model(...), ...)`: the property sets its checks require (the fdm kit's `printed`);
- `materials=(Material(...), ...)`: the materials it adds (the wood kit's species, the framing kit's timber and
  boards, the mould kit's elastomer compounds, the composite kit's plies and fibres, the sewn kit's canvas);
- `material_values=(Values(...), ...)`: values it gives another owner's material (the fdm kit's printing data, per
  (material, `fdm`), for the core's plastics).

Each is merged into `aicad.materials`' registry, read through its lookups, in the kits' load order (each kit's in its
declared order). A property, a model and a material have one owner, and so has each value, per (material, process,
property): one another kit has, or the core (`aicad.materials.core`), is refused naming both (`aicad.kit.register`,
`bad-kit`). A value's material, property and process, a material's `extends` and a model's properties are each one the
registry has, and a value is in its property's unit and, where its property's readers cite each value's source
(`Property.sourced`: E, yield, a print's coupons), has one.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad import materials as registry
from aicad.kit import KitError
from aicad.materials import Material, Model, Property, Value, Values, contributions, said
from aicad.process import CORE as core_processes

error = KitError


def _tuple_of(items, kind) -> bool:
    return isinstance(items, tuple) and all(isinstance(i, kind) for i in items)


def _values_problem(item) -> str | None:
    """What is wrong with a `Material`'s or `Values`' values on their own, else None."""
    name = item.name if isinstance(item, Material) else item.material
    if not isinstance(name, str) or not name:
        return "a material's name is a non-empty string"
    if not isinstance(item.values, dict) or not all(isinstance(k, str) and k for k in item.values):
        return f"{name}'s values are a dict of property name -> Value"
    if not isinstance(item.process_values, dict) or not all(
            isinstance(k, tuple) and len(k) == 2 and all(isinstance(x, str) and x for x in k)
            for k in item.process_values):
        return f"{name}'s process_values are a dict of (process kind, property name) -> Value"
    for key, v in contributions(item):
        if not isinstance(v, Value) or not isinstance(v.unit, str):
            return f"{said(key)} is an aicad.materials.Value"
        if v.number is None and v.band is None:
            return f"{said(key)} has neither a number nor a band"
    return None


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s materials section on its own, else None."""
    for name, items, kind in (("properties", kit.properties, Property), ("models", kit.models, Model),
                              ("materials", kit.materials, Material), ("material_values", kit.material_values, Values)):
        if not _tuple_of(items, kind):
            return f"{name} is a tuple of aicad.materials.{kind.__name__}"
    for p in kit.properties:
        if p.owner != kit.name:
            return f"its property {p.name!r} says its owner is {p.owner!r}, not {kit.name!r}"
    for m in kit.materials:
        if not isinstance(m.family, str) or not m.family:
            return f"its material {m.name!r} has no family (a word: \"metal\", \"wood\", ...)"
    for item in (*kit.materials, *kit.material_values):
        problem = _values_problem(item)
        if problem is not None:
            return problem
    for what, names in (("property", [p.name for p in kit.properties]), ("model", [m.name for m in kit.models]),
                        ("material", [m.name for m in kit.materials]),
                        ("material value", [said(k) for i in (*kit.materials, *kit.material_values)
                                            for k, _ in contributions(i)])):
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice:
            return f"its {what} {twice[0]!r} is declared twice"
    return None


def _value_names(items) -> set:
    return {said(k) for i in items for k, _ in contributions(i)}


def owned(kit) -> dict:
    """What `kit` takes a name of: its properties, models, materials and values (per material, process, property)."""
    return {"material property": {p.name for p in kit.properties}, "material model": {m.name for m in kit.models},
            "material": {m.name for m in kit.materials},
            "material value": _value_names((*kit.materials, *kit.material_values))}


def core_clash(kit) -> str | None:
    """Why `kit` takes a name the core has (`aicad.materials.core`), else None."""
    core, mine = registry.core_index(), owned(kit)
    theirs = {"material property": set(core.properties), "material model": set(core.models),
              "material": set(core.materials), "material value": {said(key) for key in core.values}}
    for what in mine:
        taken = sorted(mine[what] & theirs[what])
        if taken:
            return f"its {what} {taken[0]!r} is the core's (aicad.materials.core)"
    return None


def refs(kit, every: dict) -> str | None:
    """Why `kit`'s names of other things do not resolve among `every` (kit name -> kit, the registry with it) and the
    core's, or None: each value's material, property (and its unit) and process, and its source where its property's
    readers cite one (`Property.sourced`); each material's `extends`; each model's properties."""
    core = registry.core_index()
    props = dict(core.properties)
    props.update({p.name: p for k in every.values() for p in k.properties})
    known = {*core.materials, *(m.name for k in every.values() for m in k.materials)}
    kinds = {*core_processes, *(p.kind for k in every.values() for p in k.processes)}
    for m in kit.materials:
        if m.extends is not None and m.extends not in known:
            return f"its material {m.name!r} extends {m.extends!r}, which no kit or the core declares"
    for v in kit.material_values:
        if v.material not in known:
            return f"it gives values to the material {v.material!r}, which no kit or the core declares"
    for item in (*kit.materials, *kit.material_values):
        for key, v in contributions(item):
            name, kind, prop = key
            if prop not in props:
                return f"{said(key)}: no kit or the core declares the property {prop!r}"
            if v.unit != props[prop].unit:
                return f"{said(key)} is in {v.unit!r}, not its property's unit, {props[prop].unit!r}"
            if kind is not None and kind not in kinds:
                return f"{said(key)}: {kind!r} is no registered process"
            if props[prop].sourced and v.source is None:
                return (f"{said(key)} has no source: the {props[prop].owner} property {prop!r} is read with its "
                        f"source (give the value an aicad.core.sources.Source)")
    for m in kit.models:
        bad = sorted(set(m.properties) - set(props))
        if bad:
            return f"its model {m.name!r} needs the property {bad[0]!r}, which no kit or the core declares"
    return None


def added(kit) -> None:
    return None


def dropped(kit) -> None:
    return None


def ordered(every) -> None:
    return None


def changed() -> None:
    """The registry changed: `aicad.materials` merges it again on its next read."""
    registry.changed()


def loaded() -> None:
    registry.changed()
