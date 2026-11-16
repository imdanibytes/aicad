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
- **The band.** Each node's least and most temperature over the assumed parameters: convection h and every
  emissivity at their low and high ends (every temperature is monotone in them), and each joint family's contact
  conductance (metal, polymer, unknown: one value per family, its joints together) at `STEPS` points from its low to
  its high (not monotone: a better joint cools the hot side and warms the cold one, so the ends alone miss the most).
  What it does not cover: one joint's conductance strays from the others' of its family (`BAND_COVERS`).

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
    """A contact between two nodes: `area` (m²), its `conductance` per area `(nominal, low, high)`, W/(m²·K), and its
    `family` ("metal", "polymer", "unknown": `thermal_data.joint_family`): the band moves each family's joints
    together."""

    area: float
    conductance: tuple
    family: str = "metal"


PICK = {"nominal": 0, "low": 1, "high": 2}


def _per_area(link: ThermalLink, scale_c) -> float:
    """A joint's contact conductance per area, W/(m²·K), as `scale_c` takes it: one end for every joint ("low"), or
    per family a end's name or a value ({"metal": "low", "polymer": 420.0}; a family not named at its nominal)."""
    if isinstance(scale_c, str):
        return link.conductance[PICK[scale_c]]
    said = scale_c.get(link.family, "nominal")
    return link.conductance[PICK[said]] if isinstance(said, str) else float(said)


def _islands(n: int, pairs: list, g_amb: np.ndarray) -> list:
    """The groups of nodes (each a sorted list of indices) joined by contacts (`pairs`, index pairs) with no exposed
    surface among them: no way to the ambient, so the network does not determine their temperatures."""
    parent = list(range(n))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in pairs:
        parent[root(i)] = root(j)
    groups: dict = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(i)
    return [sorted(group) for group in groups.values() if not any(g_amb[i] > 0 for i in group)]


def solve_network(nodes: dict, links: dict, heat: dict, ambient: float, h: float, scale_e: str = "nominal",
                  scale_c="nominal") -> dict:
    """Each node's temperature, °C: `nodes` key -> `ThermalNode`, `links` (key a, key b) -> `ThermalLink`, `heat` key
    -> W, `h` the convection coefficient, `scale_e` which end of every emissivity ("nominal", "low", "high") and
    `scale_c` of every contact conductance (the same, or a dict family -> end, `_end`).

    A group of nodes with no exposed surface and no contact out to one that has (an island: `_islands`) is held at
    the ambient when it gives no heat; one that gives heat is `missing-input`: nothing says where its heat goes."""
    keys = sorted(nodes)
    index = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    g = np.zeros((n, n))
    rhs = np.zeros(n)
    t_amb = ambient + KELVIN
    g_amb = np.zeros(n)
    for k, node in nodes.items():
        e = node.emissivity[PICK[scale_e]]
        g_amb[index[k]] = (h + 4.0 * e * SIGMA * t_amb ** 3) * node.exposed
    pairs = []
    for (a, b), link in links.items():
        c = _per_area(link, scale_c) * link.area
        if c <= 0:
            continue
        i, j = index[a], index[b]
        pairs.append((i, j))
        g[i, i] += c
        g[j, j] += c
        g[i, j] -= c
        g[j, i] -= c
    g[np.diag_indices(n)] += g_amb
    for k, i in index.items():
        rhs[i] = heat.get(k, 0.0)
    for group in _islands(n, pairs, g_amb):
        given = sum(rhs[i] for i in group)
        if given > 0:
            more = f" (+{len(group) - 4} more)" if len(group) > 4 else ""
            names = ", ".join(keys[i].path for i in group[:4]) + more
            raise AnalysisError(f"{names} give {given:g}W and have no exposed surface, nor a contact out to a part "
                                f"that has: nothing says where the heat goes (a part in contact with them missing, "
                                f"or a body that encloses them)", path=keys[group[0]].path, code="missing-input")
        for i in group:  # no heat and no way out: held at the ambient
            g[i, :] = 0.0
            g[i, i] = 1.0
    rise = np.linalg.solve(g, rhs)
    return {k: float(ambient + rise[index[k]]) for k in keys}


STEPS = 5  # each family's contact conductance at this many points from its low to its high, evenly in its logarithm


def family_points(links: dict) -> dict:
    """family -> the conductances per area its joints take in the band (`STEPS` points, low to high, the nominal among
    them): one family's joints move together; within a family the temperatures need not be monotone, so its ends
    alone are not enough."""
    out = {}
    for link in links.values():
        if link.family in out:
            continue
        nominal, low, high = link.conductance
        ratio = (high / low) ** (1.0 / (STEPS - 1)) if low > 0 else 1.0
        out[link.family] = sorted({*(low * ratio ** k for k in range(STEPS - 1)), high, nominal})
    return out


def corners(links: dict) -> list:
    """The band's points: `(h end, emissivity end, family -> conductance)`: h and every emissivity at their low and
    high (each temperature is monotone in them: a larger conductance to the ambient lowers every one), and every
    combination of each family's `family_points`."""
    points = family_points(links)
    families = sorted(points)
    combos = [dict(zip(families, combo)) for combo in itertools.product(*(points[f] for f in families))]
    return [(i, e, c) for i in (1, 2) for e in ("low", "high") for c in combos]


def flows(nodes: dict, temps: dict, ambient: float, h: float, scale_e: str = "nominal") -> float:
    """The heat to ambient, W, at `temps`: every node's g_amb·(T − T_amb)."""
    pick = PICK[scale_e]
    t_amb = ambient + KELVIN
    return sum((h + 4.0 * nd.emissivity[pick] * SIGMA * t_amb ** 3) * nd.exposed * (temps[k] - ambient)
               for k, nd in nodes.items())


BAND_COVERS = ("h and every emissivity anywhere in their bands, and each joint family's (metal, polymer, unknown) "
               "contact conductance anywhere in its band, its joints together; a joint whose own conductance strays "
               "from its family's is not covered")


def families(links: dict) -> dict:
    """family -> its joints' contact conductance band per area `(low, high)`, W/(m²·K)."""
    return {link.family: (link.conductance[1], link.conductance[2])
            for link in sorted(links.values(), key=lambda lk: lk.family)}


def node_heat(nodes: dict, heat) -> tuple:
    """`(q, missing)`: each node's heat, W, from the `heat` facet: a leaf's own; a node that is a group of parts (a
    unit of `kernel.units`: a rigid sub-assembly) the sum of the parts below it, unknown where any of them is.
    `missing` node -> why."""
    known = [*heat.values, *heat.missing]
    q, missing = {}, {}
    for k in nodes:
        if k in heat.values:
            q[k] = heat.values[k]
            continue
        if k in heat.missing:
            missing[k] = heat.missing[k]
            continue
        below = [b for b in known if b.kind == "part" and b.path.startswith(k.path + ".")]
        gone = [b for b in below if b in heat.missing]
        if gone:
            missing[k] = "; ".join(heat.missing[b] for b in gone)
        elif below:
            q[k] = sum(heat.values[b] for b in below)
        else:
            missing[k] = f"{k}: no heat known"
    return q, missing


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

    @property
    def views(self) -> tuple:
        """The backbone attributes it reads (P4: the facet store keys it on their digests)."""
        return (f"thermal_nodes:{self.scope}", f"thermal_links:{self.scope}")

    def solve(self, view) -> dict:
        nodes = {k: v for k, (v, _) in view.attribute(f"thermal_nodes:{self.scope}").items()}
        links = {k: v for k, (v, _) in view.attribute(f"thermal_links:{self.scope}").items()}
        heat = view.read("heat")
        q, missing = node_heat(nodes, heat)
        if missing:
            shown = "; ".join(missing[k] for k in sorted(missing)[:6])
            more = f" (and {len(missing) - 6} more: aicad analyse --facet heat lists them)" if len(missing) > 6 else ""
            raise AnalysisError(f"thermal.network on {self.scope}: {len(missing)} part(s) with no heat known: "
                                f"{shown}{more}", source=self.source, code="missing-input")
        nominal = solve_network(nodes, links, q, self.ambient, self.h[0])
        corners_solved = [solve_network(nodes, links, q, self.ambient, self.h[i], e, c) for i, e, c in corners(links)]
        values, origins, bands = {}, {}, {}
        for k, t in nominal.items():
            lo = min(min(c[k] for c in corners_solved), t)
            hi = max(max(c[k] for c in corners_solved), t)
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
                   Input("contact conductance", "h_c by the joint's materials: " + ", ".join(
                       f"{f} joints {lo:g} to {hi:g} W/m²K" for f, (lo, hi) in families(links).items()) if links
                       else "no contacts", "typical", "aicad.analysis.thermal_data"),
                   Input("band", BAND_COVERS, "derived", "thermal.network's corners (aicad help thermal)")]
        if biot:
            assumed.append(Input("not isothermal", ", ".join(biot), "derived",
                                 f"Biot number h·(V/A)/k over {BIOT:g}: such a part's hot side runs above its node"))
        return {"temperature": FacetValue(values, self.name, origins, tuple(assumed), "", {}, bands)}


__all__ = ["BAND_COVERS", "BIOT", "STEPS", "ThermalLink", "ThermalNode", "SIGMA", "ThermalNetwork", "corners",
           "family_points", "families", "flows", "node_heat", "solve_network"]
