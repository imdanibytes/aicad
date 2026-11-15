"""The backbone read from a recorded part tree (analysis layer spec §2.1), once per check run (`memo("backbone")`, by
the root's id, as `circuits_for`), fresh outside one; and the facet readers the existing checks call, each through
the scheduler, so a requested analysis replaces the fallback without the check changing (spec §2.6):

- `part_temperature(part, profile)`: `temperature[part]`, `(°C, origin)`; by default the part's `service_temp_of`.
- `cable_temperature(cable, ambient)`: `temperature[cable]`, °C; by default `cables_ok(ambient=)`.
- `part_modulus(part, profile)`: `modulus[part]`, `(MPa, origin)` or None; by default `structure.data`'s.

Entities: every part of the tree by its path (`PartKey`), and each cable also as a `CableKey`."""
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.fallbacks import DeclaredModulus, DeclaredTemperature
from aicad.check_run import memo
from aicad.errors import AicadError
from aicad.process import mechanical_of, service_temp_of
from aicad.profile import active_profile
from aicad.traits import has


def _root(part):
    while part.__dict__.get("_owner") is not None:
        part = part.__dict__["_owner"]
    return part


def _nodes(root) -> list:
    out, todo = [], [root]
    while todo:
        p = todo.pop()
        out.append(p)
        todo.extend(p.__dict__.get("_children", {}).values())
    return out


def _attribute(nodes, read) -> tuple:
    """`(values, errors)`: `read(part)` -> `(value, origin)` or None per node, its refusal kept by key."""
    values, errors = {}, {}
    for p in nodes:
        key = PartKey(p.path)
        try:
            got = read(p)
        except AicadError as err:
            errors[key] = err
            continue
        if got is not None:
            values[key] = got
    return values, errors


def _backbone(root, profile) -> Backbone:
    nodes = _nodes(root)

    def temps():
        def one(p):
            got = service_temp_of(p, profile)
            return got.value, got.origin
        return _attribute(nodes, one)

    def moduli():
        def one(p):
            name, data = mechanical_of(p, profile)
            return None if data is None else (float(data.e.value), f"{name}: aicad.structure.data")
        return _attribute(nodes, one)

    entities = {"part": [PartKey(p.path) for p in nodes], "cable": [CableKey(p.path) for p in nodes if has(p, "cable")]}
    return Backbone(entities, {"service_temp": temps, "modulus": moduli})


def backbone_for(part, profile) -> Backbone:
    """The backbone of `part`'s tree: kept for the run, fresh outside one."""
    root = _root(part)
    store = memo("backbone")
    if store is None:
        return _backbone(root, profile)
    found = store.get(id(root))
    if found is None or found[0] is not root:
        found = store[id(root)] = (root, _backbone(root, profile))
    return found[1]


def _value(backbone, facet: str, key, fallbacks: dict, attribute: str | None) -> tuple:
    fv = backbone.solve((facet,), fallbacks=fallbacks)[facet]
    if key in fv.values:
        return fv.values[key], fv.origins.get(key, fv.writer)
    err = backbone.attribute_error(attribute, key) if attribute is not None and backbone.has(key) else None
    if err is not None:
        raise err
    raise AnalysisError(f"{facet}[{key}]: {fv.writer} wrote no value for it", path=key.path, code="missing-input")


def part_temperature(part, profile) -> tuple:
    """`temperature[part]`: `(°C, origin)`, origin "project" for aicad's 25°C default (`process.service_temp_of`'s
    words), a part file's line where `service_temp` is declared, or the analysis that solved it."""
    return _value(backbone_for(part, profile), "temperature", PartKey(part.path),
                  {"temperature": DeclaredTemperature()}, "service_temp")


def cable_temperature(cable, ambient: float) -> float:
    """`temperature[cable]`, °C: `ambient` (`cables_ok(ambient=)`) unless an analysis solved it."""
    backbone = backbone_for(cable, active_profile())
    return _value(backbone, "temperature", CableKey(cable.path), {"temperature": DeclaredTemperature(ambient)},
                  None)[0]


def part_modulus(part, profile) -> tuple | None:
    """`modulus[part]`: `(MPa, origin)`, or None where aicad has no stiffness data for its material."""
    backbone = backbone_for(part, profile)
    fv = backbone.solve(("modulus",), fallbacks={"modulus": DeclaredModulus()})["modulus"]
    key = PartKey(part.path)
    if key in fv.values:
        return fv.values[key], fv.origins.get(key, fv.writer)
    err = backbone.attribute_error("modulus", key)
    if err is not None:
        raise err
    return None
