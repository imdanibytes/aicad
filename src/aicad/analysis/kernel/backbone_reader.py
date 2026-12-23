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
- `material_at(part, profile)`: the part's material's data at its temperature, its E and strength those facets':
  what a check that rates a part's strength reads.
- `service_temps(sub)`, `moduli(sub)`, `strengths(sub)`, `heats(sub)`: the `declared` kit's views on a subtree
  (`Kit.views`), so any kit's solve reads the core's fallbacks without declaring them.

A fallback that reads another facet (`modulus` and `strength` read `temperature`) reads what this run solves of it
where an analysis covers the part (`_writers`, `SolvedOver`), so a solved temperature reaches every check through it.

Its entities and views are an analysis's own (`subtree.backbone_of`): a kit's kinds and views that read evaluated
bodies are read from the run's evaluated tree, on first use."""
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, EntityKey, PartKey, PortKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.fallbacks import DeclaredModulus, DeclaredTemperature
from aicad.analysis.kernel.compose import note_doubt
from aicad.analysis.kernel.subtree import Subtree, backbone_of
from aicad.analysis.kits import default_fallbacks
from aicad.analysis.plugin import FacetValue, SolvedOver, declared_views, read_name
from aicad.check_run import covering, memo
from aicad.checks import Input
from aicad.core.graph import root_of
from aicad.core.part import Port
from aicad.core.sources import Factor, Source
from aicad.errors import AicadError
from aicad.process import mechanical_of, service_temp_of
from aicad.profile import active_profile
from aicad.run_context import facet_inputs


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


def _figure(profile, read):
    """A part's material's figure `read(data)`, with where it is from; None where aicad has no data for it."""
    def one(p):
        name, data = mechanical_of(p, profile)
        return None if data is None else (read(data), f"{name}: aicad.structure.data")
    return one


def service_temps(sub) -> tuple:
    """The `declared` kit's view `service_temp` on a subtree (`aicad.analysis.kernel.subtree.Subtree`): each part's
    `(°C, origin)`, so any kit's solve reads the core's fallback temperature without declaring it."""
    return _attribute(sub.parts, _service_temp(sub.profile))


def moduli(sub) -> tuple:
    """The `declared` kit's view `modulus` on a subtree: each part's room `(MPa, origin)` where aicad has its data."""
    return _attribute(sub.parts, _figure(sub.profile, lambda data: float(data.e.value)))


def strengths(sub) -> tuple:
    """The view `strength`: each part's room `(MPa, origin)`, a metal's yield or a print's in-plane tensile one."""
    return _attribute(sub.parts, _figure(sub.profile, lambda data: float(data.tensile.value)))


def heats(sub) -> tuple:
    """The view `heat`: each part's `(aicad.structure.data.Heat, origin)`, the curves its room figures fall by."""
    return _attribute(sub.parts, _figure(sub.profile, lambda data: data.heat))


def _kept(part, profile) -> tuple:
    """`(backbone, nodes by path)` of `part`'s tree for `profile`: kept for the run by root and profile, and read
    afresh when `part` is not the node the kept one holds at its path (recorded since, or re-recorded); fresh outside
    a run."""
    root = root_of(part)
    store = memo("backbone")
    found = None if store is None else store.get((id(root), id(profile)))
    if found is not None and found[0] is root and found[1] is profile and found[2].get(part.path) is part:
        return found[3], found[2]
    nodes = _nodes(root)
    made = (root, profile, {p.path: p for p in nodes}, backbone_of(Subtree(root, profile, nodes)))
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


def _writers(facet: str, fallback, backbone, path: str) -> tuple:
    """`(plugins, fallbacks)` to solve `facet` with where no analysis of the run gives the entity at `path` one: the
    facet's `fallback`, and for each facet it, or an analysis that stands ready for any design, reads, that one's own
    fallback and what an analysis this run solves gives over it (`SolvedOver`)."""
    plugins, fallbacks = {}, {} if fallback is None else {facet: fallback}
    todo, seen = [facet], {facet}
    while todo:
        name = todo.pop()
        if name != facet:
            fallbacks |= default_fallbacks((name,))
            found = covering(path, name)
            if found is not None:
                plugins[name] = SolvedOver(name, id(found[2]), found[2])
        for writer in (fallbacks.get(name), *(p for p in backbone.standing() if name in p.writes)):
            for r in () if writer is None else writer.reads:
                if read_name(r) not in seen:
                    seen.add(read_name(r))
                    todo.append(read_name(r))
    return tuple(plugins.values()), fallbacks


def _value(backbone, facet: str, key, fallback) -> FacetValue:
    """`facet` solved on `backbone` with `fallback` under it (None: it has none), holding a value for `key`; a refusal of
    the entity's own value raised again, else `missing-input`."""
    laid, fallbacks = _writers(facet, fallback, backbone, key.path)
    if fallback is None and facet not in backbone.given() and not any(facet in p.writes for p in backbone.standing()):
        raise AnalysisError(f"{facet}[{key}]: nothing solves it here and it has no fallback", path=key.path,
                            code="missing-input")
    fv = backbone.solve((facet,), plugins=laid, fallbacks=fallbacks)[facet]
    if key in fv.values:
        for writer in laid:  # what it was read from, where an analysis solved that
            if key in (got := writer.solved()[writer.facet]).values:
                note_assumed(got.assumed)
        if fallback is None or fv.writer != fallback.name:  # a fallback's value is the reader's own argument, in its words
            note_assumed(fv.assumed)
        return fv
    for view in dict.fromkeys(v for w in fallbacks.values() for v in declared_views(w) or ()):
        err = backbone.attribute_error(view, key) if backbone.has(key) else None
        if err is not None:
            raise _fresh(err)
    raise AnalysisError(fv.missing.get(key) or f"{facet}[{key}]: {fv.writer} wrote no value for it", path=key.path,
                        code="missing-input")


def part_temperature(part, profile) -> tuple:
    """`temperature[part]`: `(°C, origin)`, origin "project" for aicad's 25°C default (`process.service_temp_of`'s
    words), a part file's line where `service_temp` is declared, or the analysis that solved it."""
    return facet(part, "temperature", DeclaredTemperature(), profile)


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
            if key in temps.doubts:
                note_doubt(key, temps.doubts[key])
            note_assumed((Input("temperature", f"{used:.1f}°C", "derived", f"the cable's rating temperature: {said}"),
                          *temps.assumed))
            return used, said
    return facet(cable, "temperature", DeclaredTemperature(ambient), profile, kind="cable")[0], None


def reading(key: EntityKey, name: str, part, profile, fallback=None) -> FacetValue:
    """The facet `name` holding a value for `key`, an entity of `part`'s tree, as this run knows it (spec §2.6, §2.8): what
    an analysis requested in this run gives whose scope holds the entity (`covering`; its assumptions go to the check's
    record), else what the analyses that stand ready for any design and `fallback` (a fallback writer; None: the facet's
    own) give on the model's backbone, in the case being measured. `missing-input` where none has a value."""
    found = covering(key.path, name)
    if found is not None:
        solved = found[2]()[name]
        if key in solved.values:
            note_assumed(solved.assumed)
            return solved
    if fallback is None:
        fallback = default_fallbacks((name,)).get(name)
    return _value(backbone_for(part, profile), name, key, fallback)


def facet(entity, name: str, fallback=None, profile=None, kind: str | None = None) -> tuple:
    """`(value, origin)` of the facet `name` of `entity` (a part, a port, or with `kind` a kit's kind at a part's path) as a
    check reads it (`reading`). A check that reads it says so (`Declaration.facet_reads`): the check cache leaves it
    unkept in a run that solves it, and it is measured again in every sim."""
    profile = profile if profile is not None else active_profile()
    if isinstance(entity, Port):
        part, key = entity.owner, PortKey(str(entity))
    else:
        part, key = entity, PartKey(entity.path) if kind is None else EntityKey(kind, entity.path)
    got = reading(key, name, part, profile, fallback)
    if key in got.doubts:
        note_doubt(key, got.doubts[key])
    return got.values[key], got.origins.get(key, got.writer)


def part_modulus(part, profile) -> tuple | None:
    """`modulus[part]`: `(MPa, origin)`, or None where aicad has no stiffness data for its material (`facet`)."""
    try:
        return facet(part, "modulus", DeclaredModulus(), profile)
    except AnalysisError as err:
        if err.code == "missing-input":
            return None
        raise


def material_at(part, profile) -> tuple:
    """`(name, data)`: `part`'s material's data (`process.mechanical_of`) at the part's temperature: its E the
    `modulus` facet's and its `k_temp` the share of its room strength the `strength` facet keeps; `(name, None)` where
    aicad has none."""
    name, data = mechanical_of(part, profile)
    if data is None:
        return name, None
    strength, origin = facet(part, "strength", profile=profile)
    source = data.heat.source if covering(part.path, "strength") is None else Source(origin, "strength", "typical")
    return name, data.warmed(Factor(strength / data.tensile.value, source), facet(part, "modulus", profile=profile)[0])
