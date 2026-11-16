"""The thermal kit's kernel side: the network's geometry and the thermal declarations' measurements (analysis layer
spec §4 row P3, §2.8).

- `scope_attributes(backbone, node, profile)`: the backbone's `thermal_nodes:<path>` (each leaf unit of `node` with
  a body: its surface, its exposed surface, its emissivity band, conductivity and V/A) and `thermal_links:<path>` (each
  pair of units in planar contact: the connection graph's patches, `kernel.connections`, their area and the joint's
  contact conductance band).
- `measure_network`, `measure_temps`: `thermal.network`'s line (the report) and `thermal.temps_ok`'s verdict.
- `network_plugin(node, decl, profile, backbone)`: a network's plugin (the kit's `Solver.plugin`: the core solves it,
  `aicad analyse`, the solve before the checks spread); `network_of` its facets. It imports no other kit: the
  heat it reads is the `heat` facet, by name (the electrics kit's fallback writes it).

Areas from OCCT in mm² (m² for the plugin), lengths in mm (m)."""
from dataclasses import replace

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.stored import identity
from aicad.analysis.kernel.compose import solve, solved
from aicad.analysis.kernel.subtree import analysis_backbone
from aicad.analysis.kits import material_property
from aicad.checks import FAIL, PASS, Input
from aicad.core.sources import Source
from aicad.errors import AicadError
from aicad.kernel.connections import graph
from aicad.kernel.measure.base import _result
from aicad.kernel.units import units, view
from aicad.kits.thermal import NetworkAnalysis
from aicad.kits.thermal.thermal_data import ThermalFigure, contact_conductance, joint_family, thermal_material
from aicad.kits.thermal.thermal_network import BAND_COVERS, ThermalLink, ThermalNetwork, ThermalNode
from aicad.process import material_of
from aicad.traits import has


def _area_volume(shape) -> tuple:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    area = props.Mass()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return float(area), float(abs(props.Mass()))


def _material(part, profile):
    try:
        name = material_of(part, profile).value
    except AicadError:  # a material the project does not define reads as unknown
        name = None
    made = thermal_material(name)
    given = material_property("conductivity", name, profile)
    if given is not None and given[2]:  # the project's [materials.<name>] conductivity
        made = replace(made, conductivity=ThermalFigure(given[0], given[0], given[0],
                                                        Source(given[1], "declared in the project", "typical")))
    declared = type(part).emissivity if hasattr(type(part), "emissivity") else None
    if isinstance(declared, (int, float)) and not isinstance(declared, bool) and 0 < declared <= 1:
        fig = ThermalFigure(float(declared), float(declared), float(declared),
                            Source(f"{type(part).__name__}.emissivity", "declared on the part's class", "typical"))
        made = replace(made, emissivity=fig)
    return made


def scope_attributes(backbone, node, profile) -> str:
    """Add `node`'s thermal nodes and links to `backbone` (once); its scope's name (`node`'s path)."""
    scope = node.part.path

    def make():
        flat = view(node)
        g = graph(flat)
        kids = units(node)
        mats, raw = {}, {}
        for name, b in kids.items():
            if b.part.kind == "tool" or not b.solids():
                continue
            area, volume = _area_volume(b.shape)
            if area <= 0:
                continue
            raw[name] = (b, area, volume)
            mats[name] = _material(b.part, profile)
        contact: dict = {name: 0.0 for name in raw}
        links = {}
        names = sorted(n for n in g.kids if n in raw)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if g.boxes[a].IsOut(g.boxes[b]):
                    continue
                found = g.link(a, b).contacts
                if not found:
                    continue
                area = sum(c.area for c in found)
                contact[a] += area
                contact[b] += area
                hc = contact_conductance(mats[a], mats[b])
                ka, kb = PartKey(raw[a][0].part.path), PartKey(raw[b][0].part.path)
                links[(ka, kb)] = (ThermalLink(area * 1e-6, (hc.nominal, hc.low, hc.high), joint_family(hc)),
                                   f"{area:.0f}mm² ({hc.source.title})")
        nodes = {}
        for name, (b, area, volume) in raw.items():
            m = mats[name]
            e = m.emissivity
            exposed = max(area - contact[name], 0.0)
            nodes[PartKey(b.part.path)] = (ThermalNode(
                area * 1e-6, exposed * 1e-6, (e.nominal, e.low, e.high),
                None if m.conductivity is None else m.conductivity.nominal, volume / area * 1e-3,
                has(b.part, "cable")), f"{m.name}: {exposed:.0f} of {area:.0f}mm² exposed")
        return nodes, links

    kept: dict = {}

    def both():
        if not kept:
            kept["v"] = make()
        return kept["v"]

    # P4: keyed by the scope's identity (its bodies, placements, materials and the profile), never read to key
    backbone.provide(f"thermal_nodes:{scope}", lambda: (both()[0], {}), lambda: identity(node))
    backbone.provide(f"thermal_links:{scope}", lambda: (both()[1], {}), lambda: identity(node))
    return scope


def _plugin(node, decl) -> ThermalNetwork:
    f = decl.convection.figure
    return ThermalNetwork(node.part.path, decl.ambient, (f.nominal, f.low, f.high), decl.convection.text,
                          source=decl.source)


def network_plugin(node, decl, profile, backbone) -> ThermalNetwork:
    """`decl`'s (a `thermal.network`) plugin on `node`'s subtree, its scope's views added to `backbone` (the kit's
    `Solver.plugin`: the core solves it, `aicad.analysis.kernel.compose`)."""
    scope_attributes(backbone, node, profile)
    return _plugin(node, decl)


def network_of(node, decl, profile, declared=()) -> dict:
    """`decl` (a `thermal.network`) solved on `node`'s subtree: facet -> `FacetValue` (temperature and heat)."""
    return solve(node, decl, profile, declared)


def _rel(node, key) -> str:
    base = node.part.path + "."
    return key.path[len(base):] if key.path.startswith(base) else key.path


def measure_network(node, decl, call):
    found = solved(node, decl, call)
    temps, heat = found["temperature"], found["heat"]
    parts = {k: t for k, t in temps.values.items() if k.kind == "part"}
    total = sum(heat.values.get(k, 0.0) for k in parts)
    hot = sorted(parts, key=lambda k: -parts[k])[:3]
    shown = ", ".join(f"{_rel(node, k)} {parts[k]:.1f}°C ({temps.bands[k][0]:.1f} to {temps.bands[k][1]:.1f})"
                      for k in hot)
    biot = next((i for i in temps.assumed if i.name == "not isothermal"), None)
    caveat = f"; not isothermal (Biot over 0.1): {biot.value}" if biot is not None else ""
    coupled = next((i for i in temps.assumed if i.name == "coupled"), None)
    caveat += f"; coupled: {coupled.value}" if coupled is not None else ""
    msg = (f"{len(parts)} parts as nodes at {decl.ambient:g}°C ambient, {total:.3g}W in all; hottest: {shown}; the "
           f"bands cover {BAND_COVERS}{caveat}")
    twice = analysis_backbone(node, call.profile).attribute("stated_twice")
    if twice:
        said = "; ".join(f"{_rel(node, k)} by {', '.join(lines)}" for k, (lines, _) in sorted(twice.items()))
        return _result(node, decl, PASS, f"{msg}; heat stated twice, the lines added up: {said}: keep one "
                       f"thermal.source per part, or allow('heat-stated-twice', reason=...)",
                       warns="heat-stated-twice", inputs=tuple(temps.assumed))
    return _result(node, decl, PASS, msg, inputs=tuple(temps.assumed))


def _network(node, decl, call):
    """The `thermal.network` of the same checks() that `decl` (a `thermal.temps_ok`) reads: the one named by its
    `network=`, else the only one; refused when there is none or several and no name says which."""
    nets = [d for d in call.declared if isinstance(d, NetworkAnalysis)]
    owner = type(node.part).__name__
    if decl.network is not None:
        named = [d for d in nets if d.label == decl.network]
        if not named:
            said = ", ".join(d.label for d in nets) or "none"
            raise AnalysisError(f"{decl.label} reads the thermal.network named {decl.network!r}; {owner}.checks() "
                                f"declares {said}", path=decl.part.path, source=decl.source, code="missing-input")
        return named[0]
    if not nets:
        raise AnalysisError(f"{decl.label} reads temperature[{decl.part.path}]; nothing solves it here: add yield "
                            f"thermal.network(ambient=...) in {owner}.checks()",
                            path=decl.part.path, source=decl.source, code="missing-input")
    if len(nets) > 1:
        raise AnalysisError(f"{decl.label}: {owner}.checks() declares {len(nets)} thermal networks "
                            f"({', '.join(d.label for d in nets)}); say which it reads: thermal.temps_ok(..., "
                            f"network=\"{nets[0].label}\") (each named with name=)",
                            path=decl.part.path, source=decl.source, code="bad-check-args")
    return nets[0]


def measure_temps(node, decl, call):
    """Every node of `decl.part` (itself, or each part below it) against `below`: too hot when any node's band is all
    at or over it (named: the one whose band's bottom is highest); under it when every node's band is all under it
    (named: the highest top); else a pass that warns `temperature-band` (named: the straddling node with the highest
    top), which `allow('temperature-band', reason=...)` takes."""
    target = decl.part
    temps = solved(node, _network(node, decl, call), call)["temperature"]
    keys = [k for k in temps.values if k.kind == "part" and (k.path == target.path
                                                             or k.path.startswith(target.path + "."))]
    if not keys:
        raise AnalysisError(f"{decl.label}: {target.path} is no node of the network on {node.part.path} (a part with "
                            f"a body below it)", path=target.path, source=decl.source, code="missing-input")
    inputs = (Input("limit", f"{decl.below:g}°C", "declared", "thermal.temps_ok(below=)"), *temps.assumed)

    def where(k) -> str:
        lo, hi = temps.bands[k]
        return f"{_rel(node, k)} {temps.values[k]:.1f}°C ({lo:.1f} to {hi:.1f})"

    over = [k for k in keys if temps.bands[k][0] >= decl.below]
    if over:
        worst = max(over, key=lambda k: temps.bands[k][0])
        others = f" (and {len(over) - 1} more of its parts)" if len(over) > 1 else ""
        return _result(node, decl, FAIL, f"over {decl.below:g}°C across its band: {where(worst)}{others}: shed more "
                       f"heat (a larger or anodised surface, a better joint to the frame) or give off less",
                       temps.values[worst], decl.below, code="too-hot", inputs=inputs)
    straddle = [k for k in keys if temps.bands[k][1] >= decl.below]
    if not straddle:
        worst = max(keys, key=lambda k: temps.bands[k][1])
        return _result(node, decl, PASS, f"under {decl.below:g}°C across its band: {where(worst)}",
                       temps.values[worst], decl.below, inputs=inputs)
    worst = max(straddle, key=lambda k: temps.bands[k][1])
    others = f" (and {len(straddle) - 1} more of its parts)" if len(straddle) > 1 else ""
    return _result(node, decl, PASS, f"its band straddles {decl.below:g}°C: {where(worst)}{others}: the assumed "
                   f"figures decide it; narrow them (thermal.convection(h, low, high) measured, emissivity = on the "
                   f"part's class) or allow('temperature-band', reason=...)", temps.values[worst], decl.below,
                   warns="temperature-band", inputs=inputs)
