"""The thermal network's geometry and the thermal declarations' measurements (analysis layer spec §4 row P3).

- `scope_attributes(backbone, node, profile)`: the backbone's `thermal_nodes:<path>` (each leaf unit of `node` with
  a body: its surface, its exposed surface, its emissivity band, conductivity and V/A) and `thermal_links:<path>` (each
  pair of units in planar contact: the connection graph's patches, `kernel.connections`, their area and the joint's
  contact conductance band).
- `measure_network`, `measure_temps`: `thermal.network`'s line (the report) and `thermal.temps_ok`'s verdict.
- `heat_of(node, profile)`, `network_of(node, decl, profile)`: the facets solved, for `aicad analyse`.

Areas from OCCT in mm² (m² for the plugin), lengths in mm (m)."""
from dataclasses import replace

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad.analysis.electrics import electrics_fallbacks
from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.thermal_data import ThermalFigure, contact_conductance, thermal_material
from aicad.analysis.thermal_network import ThermalLink, ThermalNetwork, ThermalNode
from aicad.checks import FAIL, PASS, Input
from aicad.core.sources import Source
from aicad.errors import AicadError
from aicad.kernel.connections import graph
from aicad.kernel.heat_reader import analysis_backbone
from aicad.kernel.measure.base import _result
from aicad.kernel.units import units, view
from aicad.process import material_of
from aicad.thermal import NetworkAnalysis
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
                links[(ka, kb)] = (ThermalLink(area * 1e-6, (hc.nominal, hc.low, hc.high)),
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

    backbone.provide(f"thermal_nodes:{scope}", lambda: (both()[0], {}))
    backbone.provide(f"thermal_links:{scope}", lambda: (both()[1], {}))
    return scope


def heat_of(node, profile):
    """`heat` on `node`'s subtree, its `FacetValue` (the electrics fallbacks)."""
    backbone = analysis_backbone(node, profile)
    return backbone.solve(("heat", "current", "resistance"), fallbacks=electrics_fallbacks())


def _plugin(node, decl) -> ThermalNetwork:
    f = decl.convection.figure
    return ThermalNetwork(node.part.path, decl.ambient, (f.nominal, f.low, f.high), decl.convection.text,
                          source=decl.source)


def network_of(node, decl, profile) -> dict:
    """`decl` (a `thermal.network`) solved on `node`'s subtree: facet -> `FacetValue` (temperature and heat)."""
    backbone = analysis_backbone(node, profile)
    scope_attributes(backbone, node, profile)
    return backbone.solve(("temperature", "heat"), plugins=(_plugin(node, decl),), fallbacks=electrics_fallbacks())


def _rel(node, key) -> str:
    base = node.part.path + "."
    return key.path[len(base):] if key.path.startswith(base) else key.path


def measure_network(node, decl, call):
    solved = network_of(node, decl, call.profile)
    temps, heat = solved["temperature"], solved["heat"]
    parts = {k: t for k, t in temps.values.items() if k.kind == "part"}
    total = sum(heat.values.get(k, 0.0) for k in parts)
    hot = sorted(parts, key=lambda k: -parts[k])[:3]
    shown = ", ".join(f"{_rel(node, k)} {parts[k]:.1f}°C ({temps.bands[k][0]:.1f} to {temps.bands[k][1]:.1f})"
                      for k in hot)
    biot = next((i for i in temps.assumed if i.name == "not isothermal"), None)
    caveat = f"; not isothermal (Biot over 0.1): {biot.value}" if biot is not None else ""
    msg = (f"{len(parts)} parts as nodes at {decl.ambient:g}°C ambient, {total:.3g}W in all; hottest: {shown}; the "
           f"bands are the assumed convection, emissivities and contact conductances at their ends{caveat}")
    return _result(node, decl, PASS, msg, inputs=tuple(temps.assumed))


def measure_temps(node, decl, call):
    nets = [d for d in call.declared if isinstance(d, NetworkAnalysis)]
    target = decl.part
    if not nets:
        raise AnalysisError(f"{decl.label} reads temperature[{target.path}]; nothing solves it here: add yield "
                            f"thermal.network(ambient=...) in {type(node.part).__name__}.checks()",
                            path=target.path, source=decl.source, code="missing-input")
    temps = network_of(node, nets[0], call.profile)["temperature"]
    keys = [k for k in temps.values if k.kind == "part" and (k.path == target.path
                                                             or k.path.startswith(target.path + "."))]
    if not keys:
        raise AnalysisError(f"{decl.label}: {target.path} is no node of the network on {node.part.path} (a part with "
                            f"a body below it)", path=target.path, source=decl.source, code="missing-input")
    worst = max(keys, key=lambda k: temps.bands[k][1])
    t, (lo, hi) = temps.values[worst], temps.bands[worst]
    where = f"{_rel(node, worst)} {t:.1f}°C ({lo:.1f} to {hi:.1f})"
    inputs = (Input("limit", f"{decl.below:g}°C", "declared", "thermal.temps_ok(below=)"), *temps.assumed)
    if hi < decl.below:
        return _result(node, decl, PASS, f"under {decl.below:g}°C across its band: {where}", t, decl.below,
                       inputs=inputs)
    if lo >= decl.below:
        return _result(node, decl, FAIL, f"over {decl.below:g}°C across its band: {where}: shed more heat (a "
                       f"larger or anodised surface, a better joint to the frame) or give off less", t, decl.below,
                       code="too-hot", inputs=inputs)
    return _result(node, decl, FAIL, f"its band straddles {decl.below:g}°C: {where}: the assumed figures decide it; "
                   f"narrow them (thermal.convection(h, low, high) measured, emissivity = on the part's class) or "
                   f"allow('temperature-band', reason=...)", t, decl.below, code="temperature-band", inputs=inputs)
