"""The backbone read from a recorded part tree (analysis layer spec §2.1), once per check run (`memo("backbone")`, by
the root and the profile, as `circuits_for`; read again when a part asked for is not the node it holds at that
path), fresh outside one; and the facet readers the existing checks call, each through
the scheduler, so a requested analysis replaces the fallback without the check changing (spec §2.6):

- `part_temperature(part, profile)`: `temperature[part]`, `(°C, origin)`; by default the part's `service_temp_of`.
- `cable_temperature(cable, ambient)`: `temperature[cable]`, °C; by default `cables_ok(ambient=)`, else what an
  analysis this run solves gives (`cable_reading`).
- `part_modulus(part, profile)`: `modulus[part]`, `(MPa, origin)` or None; by default `structure.data`'s.
- `facet(entity, name, fallback)`: any facet of a part or a port, `(value, origin)`: what an analysis this run
  solves gives (`covering`), else the fallback's (the generic reader: a new kit's facet reaches the existing checks
  through it; `stiffness_ok`'s and `holds_ok`'s modulus is read so, `kernel.members.member_modulus`).
- `service_temps(sub)`, `moduli(sub)`: the `declared` kit's views on a subtree (`AnalysisKit.views`), so any kit's
  solve reads the core's fallbacks without declaring them.

Entities: every part of the tree by its path (`PartKey`), and each cable also as a `CableKey`."""
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, EntityKey, PartKey, PortKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.fallbacks import DeclaredModulus, DeclaredTemperature
from aicad.analysis.kits import default_fallbacks
from aicad.analysis.plugin import declared_views
from aicad.check_run import covering, memo
from aicad.checks import Input
from aicad.core.part import Port
from aicad.errors import AicadError
from aicad.process import mechanical_of, service_temp_of
from aicad.profile import active_profile
from aicad.run_context import facet_inputs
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


def _service_temp(profile):
    def one(p):
        got = service_temp_of(p, profile)
        return got.value, got.origin
    return one


def _modulus(profile):
    def one(p):
        name, data = mechanical_of(p, profile)
        return None if data is None else (float(data.e.value), f"{name}: aicad.structure.data")
    return one


def service_temps(sub) -> tuple:
    """The `declared` kit's view `service_temp` on a subtree (`aicad.analysis.kernel.subtree.Subtree`): each part's
    `(°C, origin)`, so any kit's solve reads the core's fallback temperature without declaring it."""
    return _attribute([b.part for b in sub.nodes], _service_temp(sub.profile))


def moduli(sub) -> tuple:
    """The `declared` kit's view `modulus` on a subtree: each part's `(MPa, origin)` where aicad has its data."""
    return _attribute([b.part for b in sub.nodes], _modulus(sub.profile))


def _backbone(nodes, profile) -> Backbone:
    entities = {"part": [PartKey(p.path) for p in nodes], "cable": [CableKey(p.path) for p in nodes if has(p, "cable")]}
    return Backbone(entities, {"service_temp": lambda: _attribute(nodes, _service_temp(profile)),
                               "modulus": lambda: _attribute(nodes, _modulus(profile))})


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


def note_assumed(inputs) -> None:
    """Add `inputs` (a solved facet's assumptions, `checks.Input`s) to the record of the check measuring now (P4,
    spec §2.5's provenance: `kernel.measure.run._run_declared` appends them to its `CheckResult.inputs`)."""
    read = facet_inputs.get()
    if read is not None:
        read.extend(inputs)


def _value(backbone, facet: str, key, fallbacks: dict, attribute: str | None) -> tuple:
    fv = backbone.solve((facet,), fallbacks=fallbacks)[facet]
    if key in fv.values:
        if fv.writer != fallbacks[facet].name:  # a fallback's value is the reader's own argument, in its own words
            note_assumed(fv.assumed)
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
    return cable_reading(cable, ambient, profile)[0]


def cable_reading(cable, ambient: float, profile=None) -> tuple:
    """`(°C, said)`: the temperature `cables_ok` rates `cable` at, and words saying where it came from, or None for
    the fallback (`ambient`, `cables_ok(ambient=)`). An analysis requested in this run that solves `temperature`
    (`CheckRun.solves`, a kit's `Solver`) whose scope holds the cable gives its solved temperature (spec §2.6, P4): the higher of its band's high end and
    `ambient` is read, so a solved run never rates a cable in cooler air than a plain build with that `ambient` (the solved
    temperature already holds the cable's own I²R, so reading it as the rating's ambient is conservative); `said`
    names the one that decided, and the analysis's assumptions go to the check's record. One that refuses refuses the
    reader too (never a half-solved value)."""
    profile = profile if profile is not None else active_profile()
    found = covering(cable.path, "temperature")
    if found is not None:
        node, decl, solve = found
        temps = solve()["temperature"]
        key = CableKey(cable.path)
        if key in temps.values:
            t = float(temps.values[key])
            lo, hi = temps.bands.get(key, (t, t))
            net = f"{decl.function or decl.label} on {node.part.path}"
            solved = f"{t:.1f}°C ({lo:.1f} to {hi:.1f})"
            if hi > ambient:
                said = f"its band's high end as {net} solved it ({solved}), over cables_ok(ambient={ambient:g})"
                used = hi
            else:
                said = f"cables_ok(ambient={ambient:g}), over the {solved} {net} solved for it"
                used = float(ambient)
            note_assumed((Input("temperature", f"{used:.1f}°C", "derived", f"the cable's rating temperature: {said}"),
                          *temps.assumed))
            return used, said
    backbone = backbone_for(cable, profile)
    return _value(backbone, "temperature", CableKey(cable.path), {"temperature": DeclaredTemperature(ambient)},
                  None)[0], None


def _entity(entity, kind: str | None) -> tuple:
    """`(part, key)`: a part's `PartKey` (its `EntityKey` of `kind` where given: a kit's kind at the part's path, as
    an assembly's first mode), a port's `PortKey` (its owner's tree)."""
    if isinstance(entity, Port):
        return entity.owner, PortKey(str(entity))
    return entity, PartKey(entity.path) if kind is None else EntityKey(kind, entity.path)


def facet(entity, name: str, fallback=None, profile=None, kind: str | None = None) -> tuple:
    """The facet `name` of `entity` (a part or a port) as a check reads it (spec §2.6, §2.8): `(value, origin)`. An
    analysis requested in this run that solves `name` and whose scope holds the entity gives its value (its
    assumptions go to the check's record; `covering`); else `fallback` (a fallback writer; None: the facet's own,
    `kits.default_fallbacks`) on the model's backbone. `missing-input` where neither has a value; a refusal of the
    entity's own value raised again. A check that reads it says so (`Declaration.facet_reads`), so the check cache
    leaves it unkept in a run that solves it."""
    profile = profile if profile is not None else active_profile()
    part, key = _entity(entity, kind)
    found = covering(key.path, name)
    if found is not None:
        solved = found[2]()[name]
        if key in solved.values:
            note_assumed(solved.assumed)
            return solved.values[key], solved.origins.get(key, solved.writer)
    if fallback is None:
        fallback = default_fallbacks((name,)).get(name)
    if fallback is None:
        raise AnalysisError(f"{name}[{key}]: nothing solves it here and it has no fallback", path=key.path,
                            code="missing-input")
    views = declared_views(fallback) or ()
    return _value(backbone_for(part, profile), name, key, {name: fallback}, views[0] if views else None)


def part_modulus(part, profile) -> tuple | None:
    """`modulus[part]`: `(MPa, origin)`, or None where aicad has no stiffness data for its material (`facet`)."""
    try:
        return facet(part, "modulus", DeclaredModulus(), profile)
    except AnalysisError as err:
        if err.code == "missing-input":
            return None
        raise
