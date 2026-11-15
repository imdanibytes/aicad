"""`thermal.network` as a plugin (analysis layer spec §4 row P3): a steady-state lumped model of one assembly's leaf
parts in still room air. Pure: it reads the backbone's nodes and links for its scope and the `heat` facet, and writes
`temperature` for each node, with a band.

- **Nodes.** Each leaf part with a body is one isothermal node (a part whose Biot number h·(V/A)/k is over 0.1 is not
  isothermal: the reply names it), plus the ambient node, held at `ambient` °C.
- **Links.** A contact patch between two parts (the connection graph's planar contacts) conducts h_c·A, h_c by the
  joint's materials (`thermal_data.contact_conductance`); each node sheds (h + h_r)·A_exposed to ambient, its exposed
  area its surface less its contacts, h the convection coefficient and h_r = 4εσT_amb³ (radiation linearised at the
  ambient, K: an under-estimate of what radiation sheds at a large rise, so the temperatures err high).
- **The solve.** G·T = q + g_amb·T_amb, G the conductance matrix (a Laplacian plus each node's g_amb on its diagonal):
  a symmetric M-matrix, so a source raises no node below the ambient and raising any source lowers no temperature.
- **The band.** The three assumed parameters (convection h, every emissivity, every contact conductance) each at its
  low and high end: the 8 corners solved, each node's temperature's least and most of them. Nominal is every one at
  its nominal.

Temperatures in °C, differences in K, areas in m², conductances in W/K, heat in W.

Pure Python: never imports OCP or `aicad.kernel`."""
import itertools
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from aicad.analysis.entity_keys import CableKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input

SIGMA = 5.670374419e-8  # W/(m²·K⁴), Stefan-Boltzmann (CODATA 2018, exact by the SI's definition)
KELVIN = 273.15
BIOT = 0.1  # the lumped model's usual limit (a part under it is isothermal within about 5%)


@dataclass(frozen=True)
class ThermalNode:
    """One leaf part: its `area` (m², its whole surface), `exposed` (m², less its contacts), `emissivity`
    `(nominal, low, high)`, `conductivity` (W/(m·K), None: not known), `length` (m, its volume over its area: the
    Biot number's length), `cable` (it is a cable: temperature[cable] too)."""

    area: float
    exposed: float
    emissivity: tuple
    conductivity: float | None
    length: float
    cable: bool = False


@dataclass(frozen=True)
class ThermalLink:
    """A contact between two nodes: `area` (m²) and its `conductance` per area `(nominal, low, high)`, W/(m²·K)."""

    area: float
    conductance: tuple


def solve_network(nodes: dict, links: dict, heat: dict, ambient: float, h: float, scale_e: str = "nominal",
                  scale_c: str = "nominal") -> dict:
    """Each node's temperature, °C: `nodes` key -> `ThermalNode`, `links` (key a, key b) -> `ThermalLink`, `heat` key -> W, `h` the
    convection coefficient, `scale_e`/`scale_c` which end of every emissivity and contact conductance ("nominal",
    "low", "high")."""
    pick = {"nominal": 0, "low": 1, "high": 2}
    keys = sorted(nodes)
    index = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    g = np.zeros((n, n))
    rhs = np.zeros(n)
    t_amb = ambient + KELVIN
    g_amb = np.zeros(n)
    for k, node in nodes.items():
        e = node.emissivity[pick[scale_e]]
        g_amb[index[k]] = (h + 4.0 * e * SIGMA * t_amb ** 3) * node.exposed
    for (a, b), link in links.items():
        c = link.conductance[pick[scale_c]] * link.area
        i, j = index[a], index[b]
        g[i, i] += c
        g[j, j] += c
        g[i, j] -= c
        g[j, i] -= c
    g[np.diag_indices(n)] += g_amb
    for k, i in index.items():
        rhs[i] = heat.get(k, 0.0)
    # a node with no way to shed heat (no exposed area, no contact) is held at ambient if it gives none
    lone = [i for i in range(n) if g[i, i] <= 0.0]
    for i in lone:
        if rhs[i] > 0:
            raise AnalysisError(f"{keys[i]} gives {rhs[i]:g}W and has no exposed surface or contact to shed it",
                                path=keys[i].path, code="missing-input")
        g[i, i] = 1.0
    rise = np.linalg.solve(g, rhs)
    return {k: float(ambient + rise[index[k]]) for k in keys}


def flows(nodes: dict, temps: dict, ambient: float, h: float, scale_e: str = "nominal") -> float:
    """The heat to ambient, W, at `temps`: every node's g_amb·(T − T_amb)."""
    pick = {"nominal": 0, "low": 1, "high": 2}[scale_e]
    t_amb = ambient + KELVIN
    return sum((h + 4.0 * nd.emissivity[pick] * SIGMA * t_amb ** 3) * nd.exposed * (temps[k] - ambient)
               for k, nd in nodes.items())


@dataclass(frozen=True)
class ThermalNetwork:
    """The plugin `thermal.network` for one scope (`scope`: the checking assembly's path): `ambient` (°C) and the
    convection coefficient `h` `(nominal, low, high)` W/(m²·K), with `h_source` its words. It reads `heat` and the
    backbone's `thermal_nodes:<scope>` and `thermal_links:<scope>`; writes `temperature` for each node (a cable's as
    temperature[cable] too), each value's band in `bands`."""

    scope: str
    ambient: float
    h: tuple
    h_source: str = ""
    source: str | None = None
    name: ClassVar[str] = "thermal.network"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("heat",)
    writes: ClassVar[tuple] = ("temperature",)

    def solve(self, view) -> dict:
        nodes = {k: v for k, (v, _) in view.attribute(f"thermal_nodes:{self.scope}").items()}
        links = {k: v for k, (v, _) in view.attribute(f"thermal_links:{self.scope}").items()}
        heat = view.read("heat")
        missing = [k for k in sorted(nodes) if k not in heat.values]
        if missing:
            shown = "; ".join(heat.missing.get(k, f"{k}: no heat known") for k in missing[:6])
            more = f" (and {len(missing) - 6} more: aicad analyse --facet heat lists them)" if len(missing) > 6 else ""
            raise AnalysisError(f"thermal.network on {self.scope}: {len(missing)} part(s) with no heat known: "
                                f"{shown}{more}", source=self.source, code="missing-input")
        q = {k: heat.values[k] for k in nodes}
        nominal = solve_network(nodes, links, q, self.ambient, self.h[0])
        corners = [solve_network(nodes, links, q, self.ambient, self.h[i], e, c)
                   for i, e, c in itertools.product((1, 2), ("low", "high"), ("low", "high"))]
        values, origins, bands = {}, {}, {}
        for k, t in nominal.items():
            lo = min(min(c[k] for c in corners), t)
            hi = max(max(c[k] for c in corners), t)
            keys = (k, CableKey(k.path)) if nodes[k].cable else (k,)
            for key in keys:
                values[key], origins[key], bands[key] = t, self.name, (lo, hi)
        biot = []
        for k, nd in sorted(nodes.items()):
            if nd.conductivity is None or nd.area <= 0:
                continue
            h_all = self.h[0] + 4.0 * nd.emissivity[0] * SIGMA * (self.ambient + KELVIN) ** 3
            bi = h_all * nd.length / nd.conductivity
            if bi > BIOT:
                name = k.path[len(self.scope) + 1:] if k.path.startswith(self.scope + ".") else k.path
                biot.append(f"{name} (Bi {bi:.2g})")
        assumed = [Input("ambient", f"{self.ambient:g}°C", "declared", "thermal.network(ambient=)"),
                   Input("convection h", f"{self.h[0]:g} W/m²K ({self.h[1]:g} to {self.h[2]:g})", "typical",
                         self.h_source or "thermal.network(convection=)"),
                   Input("radiation", "linearised at the ambient: 4εσT³ per m²", "derived",
                         "each part's emissivity band (aicad.analysis.thermal_data)"),
                   Input("contact conductance", "h_c by the joint's materials, each over its band", "typical",
                         "aicad.analysis.thermal_data (metal 1894 to 11000, polymer 100 to 1000 W/m²K)")]
        if biot:
            assumed.append(Input("not isothermal", ", ".join(biot), "derived",
                                 f"Biot number h·(V/A)/k over {BIOT:g}: such a part's hot side runs above its node"))
        return {"temperature": FacetValue(values, self.name, origins, tuple(assumed), "", {}, bands)}


__all__ = ["BIOT", "ThermalLink", "ThermalNode", "SIGMA", "ThermalNetwork", "flows", "solve_network"]
