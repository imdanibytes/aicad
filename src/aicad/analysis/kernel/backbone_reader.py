"""The backbone read from a recorded part tree (analysis layer spec §2.1), once per check run (`memo("backbone")`, by
the root and the profile, as `circuits_for`; read again when a part asked for is not the node it holds at that
path), fresh outside one; and the facet readers the existing checks call, each through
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


def _backbone(nodes, profile) -> Backbone:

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


def _kept(part, profile) -> tuple:
    """`(backbone, nodes by path)` of `part`'s tree for `profile`: kept for the run by root and profile, and read
    afresh when `part` is not the node the kept one holds at its path (recorded since, or re-recorded); fresh outside
    a run."""
    root = _root(part)
    store = memo("backbone")
    found = None if store is None else store.get((id(root), id(profile)))
    if found is not None and found[0] is root and found[1] is profile and found[2].get(part.path) is part:
        return found[3], found[2]
    nodes = _nodes(root)
    made = (root, profile, {p.path: p for p in nodes}, _backbone(nodes, profile))
    if store is not None:
        store[(id(root), id(profile))] = made
    return made[3], made[2]


def backbone_for(part, profile) -> Backbone:
    """The backbone of `part`'s tree for `profile`: kept for the run, fresh outside one."""
    return _kept(part, profile)[0]


def _fresh(err: AicadError) -> AicadError:
    """A kept refusal, raised again with its traceback starting at this reader."""
    return err.with_traceback(None)


def _value(backbone, facet: str, key, fallbacks: dict, attribute: str | None) -> tuple:
    fv = backbone.solve((facet,), fallbacks=fallbacks)[facet]
    if key in fv.values:
        return fv.values[key], fv.origins.get(key, fv.writer)
    err = backbone.attribute_error(attribute, key) if attribute is not None and backbone.has(key) else None
    if err is not None:
        raise _fresh(err)
    raise AnalysisError(f"{facet}[{key}]: {fv.writer} wrote no value for it", path=key.path, code="missing-input")


def part_temperature(part, profile) -> tuple:
    """`temperature[part]`: `(°C, origin)`, origin "project" for aicad's 25°C default (`process.service_temp_of`'s
    words), a part file's line where `service_temp` is declared, or the analysis that solved it."""
    return _value(backbone_for(part, profile), "temperature", PartKey(part.path),
                  {"temperature": DeclaredTemperature()}, "service_temp")


def cable_temperature(cable, ambient: float, profile=None) -> float:
    """`temperature[cable]`, °C: `ambient` (`cables_ok(ambient=)`) unless an analysis solved it. `profile`: the
    run's (`active_profile()`) unless given."""
    backbone = backbone_for(cable, profile if profile is not None else active_profile())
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
        raise _fresh(err)
    return None
