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
- **Enclosures** (heat round two, `ThermalAir`): the air inside a box is one more node. The parts inside shed to it,
  not to the ambient, at the enclosure's own convection (a fan's draught: `thermal.convection(...)`); each wall sheds
  half its exposed surface to it and half outside (a thin panel's two faces, assumed); the air sheds to the ambient by
  the flow through it, ρ·c_p·V̇ (`AIR_RHO_CP`). Radiation inside is linearised at the ambient too (to the air node: the
  walls it would reach are at about its temperature, assumed).
- **Segments** (heat round two): a long cable is several nodes along its length (`ThermalNode.of`: the part a segment
  belongs to, its `share` of that part's heat), each linked to the next by its conductors' axial conductance; the
  part's temperature is its hottest segment's.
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

from aicad.analysis.entity_keys import CableKey, EntityKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input

SIGMA = 5.670374419e-8  # W/(m²·K⁴), Stefan-Boltzmann (CODATA 2018, exact by the SI's definition)
AIR_RHO_CP = 1.2 * 1005.0  # J/(m³·K): air's density (1.2 kg/m³ at 20°C, sea level) times its heat capacity (1005 J/kg·K)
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
    of: object = None  # heat round two: the part (its key) this node is a segment of; None: a part's own node
    share: float = 1.0  # a segment's share of its part's heat


@dataclass(frozen=True)
class ThermalAir:
    """An enclosure's inside air (heat round two): the node keys of the parts inside it (`members`), of its `walls`,
    its `flow` through it (m³/s: ρ·c_p·V̇ to the ambient), the inside convection `h` `(nominal, low, high)` W/(m²·K),
    and its own node `key`."""

    key: object
    members: tuple
    walls: tuple
    flow: float
    h: tuple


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
                  scale_c="nominal", airs: tuple = (), h_end: int = 0) -> dict:
    """Each node's temperature, °C: `nodes` key -> `ThermalNode`, `links` (key a, key b) -> `ThermalLink`, `heat` key
    -> W, `h` the convection coefficient, `scale_e` which end of every emissivity ("nominal", "low", "high") and
    `scale_c` of every contact conductance (the same, or a dict family -> end, `_end`); `airs` the enclosures'
    inside air (`ThermalAir`, each one more node, its temperature keyed by its `key`), at their `h` end `h_end` (0
    nominal, 1 low, 2 high).

    A group of nodes with no exposed surface and no contact out to one that has (an island: `_islands`) is held at
    the ambient when it gives no heat; one that gives heat is `missing-input`: nothing says where its heat goes."""
    keys = sorted(nodes)
    index = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    m = n + len(airs)
    g = np.zeros((m, m))
    rhs = np.zeros(m)
    t_amb = ambient + KELVIN
    g_amb = np.zeros(m)
    pairs = []

    def link(i: int, j: int, c: float) -> None:
        pairs.append((i, j))
        g[i, i] += c
        g[j, j] += c
        g[i, j] -= c
        g[j, i] -= c

    inside = {}  # node index -> (air index, the share of its exposed surface inside)
    for j, air in enumerate(airs):
        for k in air.walls:
            inside[index[k]] = (n + j, 0.5)
        for k in air.members:
            inside.setdefault(index[k], (n + j, 1.0))
        g_amb[n + j] = AIR_RHO_CP * air.flow if air.flow * AIR_RHO_CP > 1e-12 else 0.0  # a vanishing flow: sealed
    for k, node in nodes.items():
        i = index[k]
        rad = 4.0 * node.emissivity[PICK[scale_e]] * SIGMA * t_amb ** 3
        a, share = inside.get(i, (None, 0.0))
        g_amb[i] = (h + rad) * node.exposed * (1.0 - share)
        if a is not None and node.exposed > 0:
            link(i, a, (airs[a - n].h[h_end] + rad) * node.exposed * share)
    for (a, b), lk in links.items():
        c = _per_area(lk, scale_c) * lk.area
        if c > 0:
            link(index[a], index[b], c)
    g[np.diag_indices(m)] += g_amb
    for k, i in index.items():
        rhs[i] = heat.get(k, 0.0)
    names = [k.path for k in keys] + [str(air.key) for air in airs]
    for group in _islands(m, pairs, g_amb):
        given = sum(rhs[i] for i in group)
        if given > 0:
            more = f" (+{len(group) - 4} more)" if len(group) > 4 else ""
            shown = ", ".join(names[i] for i in group[:4]) + more
            raise AnalysisError(f"{shown} give {given:g}W and have no exposed surface, nor a contact out to a part "
                                f"that has: nothing says where the heat goes (a part in contact with them missing, "
                                f"a body that encloses them, or an enclosure with no flow and no walls)",
                                path=names[group[0]], code="missing-input")
        for i in group:  # no heat and no way out: held at the ambient
            g[i, :] = 0.0
            g[i, i] = 1.0
    rise = np.linalg.solve(g, rhs)
    out = {k: float(ambient + rise[index[k]]) for k in keys}
    out.update({air.key: float(ambient + rise[n + j]) for j, air in enumerate(airs)})
    return out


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


def flows(nodes: dict, temps: dict, ambient: float, h: float, scale_e: str = "nominal", airs: tuple = ()) -> float:
    """The heat to ambient, W, at `temps`: every node's g_amb·(T − T_amb) (its outside share where it is inside an
    enclosure: a wall's half), and each enclosure's air's ρ·c_p·V̇·(T_air − T_amb)."""
    pick = PICK[scale_e]
    t_amb = ambient + KELVIN
    share = {}
    for air in airs:
        share.update({k: 0.5 for k in air.walls})
        for k in air.members:
            share.setdefault(k, 1.0)
    return sum((h + 4.0 * nd.emissivity[pick] * SIGMA * t_amb ** 3) * nd.exposed * (1.0 - share.get(k, 0.0))
               * (temps[k] - ambient) for k, nd in nodes.items()) + sum(
        AIR_RHO_CP * air.flow * (temps[air.key] - ambient) for air in airs)


BAND_COVERS = ("h and every emissivity anywhere in their bands, and each joint family's (metal, polymer, unknown) "
               "contact conductance anywhere in its band, its joints together; a joint whose own conductance strays "
               "from its family's is not covered")


def families(links: dict) -> dict:
    """family -> its joints' contact conductance band per area `(low, high)`, W/(m²·K)."""
    return {link.family: (link.conductance[1], link.conductance[2])
            for link in sorted(links.values(), key=lambda lk: lk.family) if link.family != "conductor"}


def node_heat(nodes: dict, heat) -> tuple:
    """`(q, missing)`: each node's heat, W, from the `heat` facet: a leaf's own; a node that is a group of parts (a
    unit of `kernel.units`: a rigid sub-assembly) the sum of the parts below it, unknown where any of them is.
    `missing` node -> why."""
    known = [*heat.values, *heat.missing]
    q, missing = {}, {}
    for k, nd in nodes.items():
        if nd.of is not None:  # a segment: its share of its part's
            if nd.of in heat.values:
                q[k] = heat.values[nd.of] * nd.share
            else:
                missing[k] = heat.missing.get(nd.of, f"{nd.of}: no heat known")
            continue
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
    airs: tuple = ()  # heat round two: `Air`s, each an enclosure's inside air by the paths it holds
    name: ClassVar[str] = "thermal.network"
    version: ClassVar[int] = 2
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
        airs = self._airs(nodes)
        nominal = solve_network(nodes, links, q, self.ambient, self.h[0], airs=airs)
        corners_solved = [solve_network(nodes, links, q, self.ambient, self.h[i], e, c, airs, i)
                          for i, e, c in corners(links)]
        values, origins, bands = {}, {}, {}
        for k, nd in nodes.items():
            t = nominal[k]
            lo = min(min(c[k] for c in corners_solved), t)
            hi = max(max(c[k] for c in corners_solved), t)
            if nd.of is None:
                keys = (k, CableKey(k.path)) if nd.cable else (k,)
                for key in keys:
                    values[key], origins[key], bands[key] = t, self.name, (lo, hi)
        for part, segs in _segments(nodes).items():
            t = max(nominal[k] for k in segs)
            each = [max(c[k] for k in segs) for c in corners_solved]
            lo, hi = min(min(each), t), max(max(each), t)
            cable = nodes[segs[0]].cable
            for key in ((part, CableKey(part.path)) if cable else (part,)):
                values[key], bands[key] = t, (lo, hi)
                origins[key] = (f"{self.name}: its hottest of {len(segs)} segments along it" if len(segs) > 1 else
                                f"{self.name}: one node, its conductors linked to its ends")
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
                         "each part's emissivity band (aicad.kits.thermal.thermal_data)"),
                   Input("contact conductance", "h_c by the joint's materials: " + ", ".join(
                       f"{f} joints {lo:g} to {hi:g} W/m²K" for f, (lo, hi) in families(links).items())
                       if families(links) else "no contacts", "typical", "aicad.kits.thermal.thermal_data"),
                   Input("band", BAND_COVERS, "derived", "thermal.network's corners (aicad help thermal)")]
        if biot:
            assumed.append(Input("not isothermal", ", ".join(biot), "derived",
                                 f"Biot number h·(V/A)/k over {BIOT:g}: such a part's hot side runs above its node"))
        segs = _segments(nodes)
        if segs:
            split = sum(1 for v in segs.values() if len(v) > 1)
            assumed.append(Input("cables", f"{len(segs)} cable(s) linked through their conductors to the parts their "
                                 f"ends land on, {split} of them split along their length (at most {SEGMENT_MM:g}mm "
                                 f"a segment): each at its hottest", "derived",
                                 "each segment's share of its I²R, its conductors' axial conductance to the next, "
                                 "each contact on the segment nearest it (by its distance from the cable's ends: "
                                 "assumed)"))
        for air in airs:
            t = nominal[air.key]
            each = [c[air.key] for c in corners_solved]
            assumed.append(Input(f"inside air {air.key.path}", f"{t:.1f}°C ({min(each + [t]):.1f} to "
                                 f"{max(each + [t]):.1f})", "derived",
                                 f"{air.flow * 3600:g}m³/h through it (ρ·c_p {AIR_RHO_CP:g} J/m³K), inside h "
                                 f"{air.h[0]:g} W/m²K ({air.h[1]:g} to {air.h[2]:g}), {len(air.walls)} wall(s) "
                                 f"half inside, {len(air.members)} part(s) in it"))
        return {"temperature": FacetValue(values, self.name, origins, tuple(assumed), "", {}, bands)}

    def _airs(self, nodes: dict) -> tuple:
        """`ThermalAir`s of `self.airs` over `nodes`: each node whose part (a segment's) is a wall, or is inside it."""
        out = []
        for j, air in enumerate(self.airs):
            def within(k, paths) -> bool:
                path = (nodes[k].of or k).path
                return any(path == p or path.startswith(p + ".") for p in paths)
            walls = tuple(k for k in sorted(nodes) if within(k, air.walls))
            members = tuple(k for k in sorted(nodes) if k not in walls and within(k, air.inside))
            out.append(ThermalAir(EntityKey("air", air.name or f"{self.scope}#air{j}"), members, walls, air.flow,
                                  air.h))
        return tuple(out)


@dataclass(frozen=True)
class Air:
    """An enclosure as `thermal.network` takes it (plain data, so the plugin stays a frozen value): the paths of what
    is `inside` it and of its `walls`, its `flow` (m³/s), its inside convection `h` `(nominal, low, high)`, its
    `name`."""

    inside: tuple
    walls: tuple
    flow: float
    h: tuple
    name: str = ""


SEGMENT_MM = 250.0  # a cable is split into segments of at most this length (heat round two)
MAX_SEGMENTS = 8


def _segments(nodes: dict) -> dict:
    """part key -> its segments' node keys, in order."""
    out: dict = {}
    for k in sorted(nodes):
        if nodes[k].of is not None:
            out.setdefault(nodes[k].of, []).append(k)
    return out


__all__ = ["AIR_RHO_CP", "Air", "BAND_COVERS", "BIOT", "MAX_SEGMENTS", "SEGMENT_MM", "STEPS", "ThermalAir",
           "ThermalLink", "ThermalNode", "SIGMA", "ThermalNetwork", "corners",
           "family_points", "families", "flows", "node_heat", "solve_network"]
