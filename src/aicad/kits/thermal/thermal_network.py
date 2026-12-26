"""`thermal.network` as a plugin (analysis layer spec §4 row P3): a steady-state lumped model of one assembly's leaf
parts in still room air. Pure: it reads the backbone's nodes and links for its scope and the `heat` facet, and writes
`temperature` for each node, with a band.

- **Nodes.** Each leaf part with a body is one node, or several where it is not at one temperature (`thermal_split`: a
  long part heated at its end, a plate round a small hot part); a part whose Biot number h·(V/A)/k is over 0.1 is not
  isothermal through its thickness: the reply names it. The ambient is one more, held at `ambient` °C.
- **Links.** A contact patch between two parts (the connection graph's planar contacts) conducts h_c·A, h_c by the
  joint's materials (`thermal_data.contact_conductance`); each node sheds (h + h_r)·A_exposed to ambient, its exposed
  area its surface less its contacts, h the convection coefficient (stated, or still air's by how the part's skin stands, its
  size and its rise: `thermal_still`) and h_r = εσ(T² + T_amb²)(T + T_amb), its radiation. Both go by the part's own temperature, so
  the network is solved again until they agree (`_settled`). Skin that faces
  more of its own part, as fins do, gives off less of both (`thermal_still`).
- **The solve.** G·T = q + g_amb·T_amb, G the conductance matrix (a Laplacian plus each node's g_amb on its diagonal):
  a symmetric M-matrix, so a source raises no node below the ambient and raising any source lowers no temperature.
- **Enclosures** (heat round two, `ThermalAir`): the air inside a box is one more node. The parts inside shed to it,
  not to the ambient, at the enclosure's own convection (a fan's draught: `thermal.convection(...)`); each wall sheds
  half its exposed surface to it and half outside, or to the next bay's air (a thin panel's two faces, assumed:
  `_couplings`); the air sheds to the ambient by the flow through it, ρ·c_p·V̇
  (`AIR_RHO_CP`). Where the way it runs is given (`along`) it is several nodes in a row, each fed by the one before
  (`in_a_row`), so a part sees the air as warm as what it has passed. Radiation inside goes to the air node (the walls it would reach are at
  about its temperature, assumed).
- **Segments** (heat round two): a long cable is several nodes along its length (`ThermalNode.of`: the part a segment
  belongs to, its `share` of that part's heat), each linked to the next by its conductors' axial conductance; the
  part's temperature is its hottest segment's. A part split where it is not at one temperature (`thermal_split`) reads
  its hottest node's too, and its mean is written beside it (`mean_temperature`): what it grows by.
- **The band.** Each node's least and most temperature over the assumed parameters: convection h and every
  emissivity at their low and high ends (every temperature is monotone in them), and each joint family's contact
  conductance (metal, polymer, unknown: one value per family, its joints together) at `STEPS` points from its low to
  its high (not monotone: a better joint cools the hot side and warms the cold one, so the ends alone miss the most),
  then each node's least and most refined between those points (`extremes`: a peak between two points is found).
  G is assembled in key order, so one network gives the same temperatures to the bit however its links are listed.
  What it does not cover: one joint's conductance strays from the others' of its family (`BAND_COVERS`).

Temperatures in °C, differences in K, areas in m², conductances in W/K, heat in W.

Pure Python: never imports OCP or `aicad.kernel`."""
import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cached_property, partial
from typing import ClassVar

import numpy as np

from aicad.analysis.entity_keys import CableKey, EntityKey, PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input
from aicad.core.vec import dot
from aicad.kits.thermal.thermal_nodes import AIR_RHO_CP, CONDUCTOR, ThermalAir, ThermalLink
from aicad.kits.thermal.thermal_split import BIOT, refine
from aicad.kits.thermal.thermal_still import StillAir, StillSkins, coefficient, emitted, radiated

FIRST_RISE = 10.0  # K: where `_settled` begins
ROUNDS, STEP, SETTLED = 50, 1e-5, 1e-9  # `_settled`'s: K
NEARER = 0.5  # a step on an old slope that is more of the one before it than this asks for a new one


PICK = {"nominal": 0, "low": 1, "high": 2}


def _couplings(airs: tuple) -> dict:
    """Which enclosures' air each part sheds to: node key -> `[(its air's index in `airs`, the share of its exposed
    surface in it)]`; the rest of its surface sheds to the ambient, and a key not listed is all outside. A wall gives
    each enclosure it bounds half (a bulkhead between two bays has no outside face); a part inside one gives it what
    its walls' faces leave (an inner box's wall stands in the outer box's air). A wall of more than two, or a part
    inside two, is refused: nothing says which air it sheds to."""
    sides: dict = {}  # key -> ({the enclosure it is a wall of: [(air, share)]}, {the one it is inside: ...})
    for j, air in enumerate(airs):
        for held, keys in enumerate((air.walls, air.members)):
            for k in keys:
                share = 1.0 if air.shares is None else air.shares[k]
                sides.setdefault(k, ({}, {}))[held].setdefault(air.box or air.key, []).append((j, share))
    for k, (walls, within) in sides.items():
        if len(walls) > 2 or len(within) > 1:
            said = ", ".join(box.path for box in (walls if len(walls) > 2 else within))
            raise AnalysisError(f"{k.path} is {'a wall of' if len(walls) > 2 else 'inside'} several enclosures "
                                f"({said}): a wall bounds at most two, and a part sheds to the air of the one it is "
                                f"in: list it there only", path=k.path, code="bad-check-args")
    return {k: [(j, 0.5 * share) for each in walls.values() for j, share in each]
            + [(j, (1.0 - 0.5 * len(walls)) * share) for each in within.values() for j, share in each]
            for k, (walls, within) in sides.items()}


def _outside(coupled: dict, key) -> float:
    """The share of `key`'s exposed surface that sheds to the ambient (`coupled`: `_couplings`)."""
    return 1.0 - sum(share for _, share in coupled.get(key, ()))


def _radiated(node, end: int, rise: float, around: float) -> float:
    """What `node`'s skin radiates per K of its `rise` over what is at `around` °C, W/(m²·K), its emissivity at `end`."""
    return float(radiated(emitted(node.emissivity[end], node.sees), rise, around))


def _convected(node, h: float, still: StillAir | None, rise: float, around: float) -> float:
    """What `node`'s skin gives the air at `around` °C by convection, W/(m²·K), `rise` K over it: `h`, or that times still air's own."""
    return h * coefficient(node.in_still_air(), rise, around, still) if still else h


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
                  scale_c="nominal", airs: tuple = (), h_end: int = 0, still: StillAir | None = None) -> dict:
    """Each node's temperature, °C: `nodes` key -> `ThermalNode`, `links` (key a, key b, family) -> `ThermalLink` (two
    parts joined in two ways, a cable's jacket and its conductors, are two links in parallel), `heat` key -> W, `h`
    the convection coefficient (`still`: what still air's own is times), `scale_e` which end of every emissivity ("nominal", "low", "high") and `scale_c` of
    every contact conductance (the same, or a dict family -> end, `_end`); `airs` the enclosures' inside air
    (`ThermalAir`, each one more node, its temperature keyed by its `key`), at their `h` end `h_end` (0 nominal, 1
    low, 2 high).

    A group of nodes with no exposed surface and no contact out to one that has (an island: `_islands`) is held at
    the ambient when it gives no heat; one that gives heat is `missing-input`: nothing says where its heat goes."""
    g, rhs, keys, sheds, held = _system(nodes, links, heat, ambient, h, scale_e, scale_c, airs, h_end, still)
    if len(rhs) > SMALL:
        from scipy.sparse import csc_matrix  # here, not at the top: the kit's import stays light

        g = csc_matrix(g)
    rise = _settled(g, rhs, sheds, held, _solver)[0]
    return {k: float(ambient + rise[i]) for i, k in enumerate(keys)}


SMALL = 150  # nodes: a network up to this is solved as a full matrix, which is quicker than setting up a sparse one


def _solver(g) -> Callable:
    """What solves `g`·x = q for a q."""
    if isinstance(g, np.ndarray):
        return partial(np.linalg.solve, g)
    from scipy.sparse.linalg import spsolve

    return lambda q: np.atleast_1d(spsolve(g, q))


def _factored(g) -> Callable:
    """The same for many a q. G is sparse (a few links a node) and an M-matrix, so its diagonal pivots are stable: ordered for a symmetric
    pattern (minimum degree on Gᵀ+G) it fills little, and costs about what its fill does, not n³."""
    from scipy.sparse import csc_matrix  # here, not at the top: the kit's import stays light
    from scipy.sparse.linalg import splu

    return splu(csc_matrix(g), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True}).solve


def _alike(still: StillAir | None, airs: tuple) -> StillAir | None:
    """The still air of a network: one gas stands round it all, in its enclosures and out."""
    return next((air for air in (still, *(a.still for a in airs)) if air is not None), None)


class Shedding:
    """What each node's skin gives the room and each enclosure's air: the ways it goes, from the `node` (its index) to the `air` (its index in G,
    `size` for the room), and what each conducts at a rise, W/K (`at`): a stated coefficient's, still air's own and what it radiates."""

    def __init__(self, nodes: dict, ambient: float, h: float, emissivity: int, airs: tuple, h_end: int, still: StillAir | None):
        keys, coupled = sorted(nodes), _couplings(airs)
        self.airs, self.size, self.ambient = len(airs), len(keys) + len(airs), ambient
        ways, skins = [], []
        for i, k in enumerate(keys):
            emits = emitted(nodes[k].emissivity[emissivity], nodes[k].sees)
            for air, share, figure, calm in ((self.size, _outside(coupled, k), h, still), *(
                    (len(keys) + a, share, airs[a].h[h_end], airs[a].still) for a, share in coupled.get(k, ()))):
                area = nodes[k].exposed * share
                if area > 0:
                    ways.append((i, air, 0.0 if calm else figure * area, figure * area if calm else 0.0, emits * area))
                    skins.append(nodes[k].in_still_air())
        self.node, self.air, self.stated, self.calm, self.emits = np.array(ways, float).reshape(-1, 5).T
        self.node, self.air = self.node.astype(int), self.air.astype(int)
        gas = _alike(still, airs)
        self.skins = StillSkins(skins, gas) if gas else None

    def at(self, rise, around) -> np.ndarray:
        given = self.stated + radiated(self.emits, rise, around)
        return given if self.skins is None else given + self.calm * self.skins.coefficients(rise, around)

    @cached_property
    def first(self) -> np.ndarray:
        return self.at(np.full(len(self.node), FIRST_RISE), self.ambient)


def _settled(g, rhs, sheds: Shedding, held: list, solver: Callable, start: np.ndarray | None = None) -> tuple:
    """`(ΔT, solve)`: each node's rise over the ambient where its skin gives off what it does at that rise, `g` being assembled with
    `sheds.first`; and what solves the network's slope there (`solver`'s, of how what is given off changes with the rises). `start`: rises
    near the answer.

    What skin gives off climbs ever faster with its rise, so Newton's steps come down on the answer from one side and do not swing about it."""
    free = ~np.isin(sheds.node, held)
    node, air, first, m = sheds.node, sheds.air, sheds.first, sheds.size
    out, inside = np.flatnonzero(free), np.flatnonzero(free & (air < m))
    if not len(out):
        solve = solver(g)
        return solve(rhs), solve
    i, j = node[inside], air[inside]
    rows, cols = np.concatenate([node[out], j, i, j]), np.concatenate([node[out], j, j, i])
    whose = np.concatenate([out, inside, inside, inside])
    sign = np.concatenate([np.ones(len(out) + len(inside)), -np.ones(2 * len(inside))])

    def sloped(slope):
        more = sign * (slope - first)[whose]
        if isinstance(g, np.ndarray):
            now = g.copy()
            np.add.at(now, (rows, cols), more)
            return now
        from scipy.sparse import coo_matrix

        return g + coo_matrix((more, (rows, cols)), shape=(m, m)).tocsc()

    def over(t) -> tuple:
        whole = np.append(t, 0.0)  # the room's last
        return whole[node] - whole[air], sheds.ambient + whole[air]

    def left(t) -> np.ndarray:
        """What is given at the rises `t` and goes nowhere, W."""
        rise, around = over(t)
        more = np.where(free, (sheds.at(rise, around) - first) * rise, 0.0)
        q = np.append(rhs - g @ t, 0.0)
        np.subtract.at(q, node, more)
        np.add.at(q, air, more)
        return q[:-1]

    t = np.append(np.full(m - sheds.airs, FIRST_RISE), np.zeros(sheds.airs)) if start is None else start
    t[held] = 0.0
    for _ in range(ROUNDS):
        rise, around = over(t)
        now = sheds.at(rise, around)
        solve = solver(sloped(np.maximum(((1 + STEP) * sheds.at(rise * (1 + STEP), around) - now) / STEP, now)))
        moved = math.inf
        for _ in range(ROUNDS):  # on the same slope, which costs little, while that brings it much nearer
            step = solve(left(t))
            was, moved = moved, float(np.abs(step).max())
            if moved > NEARER * was:
                break
            t = t + step
            if moved < SETTLED:
                return t, solve
    return t, solve


def _system(nodes: dict, links: dict, heat: dict, ambient: float, h: float, scale_e: str = "nominal",
            scale_c="nominal", airs: tuple = (), h_end: int = 0, still: StillAir | None = None) -> tuple:
    """`(G, q, keys, sheds, held)` of `solve_network`'s G·ΔT = q: `keys` the nodes' in G's order (sorted, the airs' after
    them), its skin giving off what it does `FIRST_RISE` over the ambient, `sheds` the `Shedding` that says what else, `held` the indices of the islands held at the ambient (their rows the identity)."""
    keys = sorted(nodes)
    index = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    m = n + len(airs)
    g = np.zeros((m, m))
    rhs = np.zeros(m)
    g_amb = np.zeros(m)
    pairs = []

    def link(i: int, j: int, c: float) -> None:
        pairs.append((i, j))
        g[i, i] += c
        g[j, j] += c
        g[i, j] -= c
        g[j, i] -= c

    sheds = Shedding(nodes, ambient, h, PICK[scale_e], airs, h_end, still)
    for j, air in enumerate(airs):
        g_amb[n + j] = air.carries * air.flow if air.flow * air.carries > 1e-12 else 0.0  # a vanishing flow: sealed
    for i, air, c in zip(sheds.node, sheds.air, sheds.first):  # in key order too: the links to an enclosure's air add on its diagonal
        if air == m:
            g_amb[i] = c
        else:
            link(i, air, c)
    # in key order, not listing order: G's diagonal is a float sum over a node's links, and the solve of a stiff network
    # (strong joints, a weak way to the ambient) amplifies its last-bit rounding to about 1e-12 of a temperature, so
    # one network listed two ways would give two answers
    for j, air in enumerate(airs):
        if air.after is not None:  # its air comes from the one before it, warmed, not from the room
            g[n + j, n + next(i for i, x in enumerate(airs) if x.key == air.after)] -= g_amb[n + j]
    for (a, b, _), lk in sorted(links.items(), key=lambda item: _link_order(index, item)):
        c = _per_area(lk, scale_c) * lk.area
        if c > 0:
            link(index[a], index[b], c)
    g[np.diag_indices(m)] += g_amb
    way_out = g_amb.copy()
    whole: dict = {}  # in a step of time: each part -> its nodes. It warms as one, by its mean, and what that takes
    for i, k in enumerate(keys):  # comes evenly out of it, so its nodes differ as the heat through it now has them
        if nodes[k].keeps * nodes[k].share > 0:
            whole.setdefault(nodes[k].of or k, []).append(i)
    for held_by in whole.values():
        shares = np.array([nodes[keys[i]].share for i in held_by])
        g[np.ix_(held_by, held_by)] += nodes[keys[held_by[0]]].keeps * np.outer(shares, shares)
        way_out[held_by] = 1.0
    for k, i in index.items():
        rhs[i] = heat.get(k, 0.0)
    names = [k.path for k in keys] + [str(air.key) for air in airs]
    held = []
    for group in _islands(m, pairs, way_out):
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
            held.append(i)
    return g, rhs, keys + [air.key for air in airs], sheds, held


def _link_order(index: dict, item: tuple) -> tuple:
    """A link's place in G's assembly: by its nodes' indices whichever way round it is listed, then by its figures."""
    (a, b, _), lk = item
    i, j = sorted((index[a], index[b]))
    return i, j, lk.area, lk.family, lk.conductance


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


SWEEPS = 4  # `extremes`: rounds over the families, each a Newton search along one family's conductance
NEWTON = 12  # the most Newton steps along one family in a round
GAIN = 1e-6  # a Newton step that would gain less than this share of a temperature rise is not taken: under a tenth of a mK
STARTS = 4  # the grid points each node's least and most climb from: its best few
FACTORS = 2000  # `extremes` keeps the LU of this many of the latest points it solved at: a few links a node, they are small


def extremes(nodes: dict, links: dict, heat: dict, ambient: float, h: tuple, airs: tuple = (),
             groups: tuple = (), still: StillAir | None = None) -> tuple:
    """`(solved, ends)`: the temperatures at each of the `corners` grid's points (`solved`, in its order, each key ->
    °C), and each node's (and each enclosure's air's) `(least, most)` temperature over the band (`ends`): the grid's
    refined between its points. The grid's G is the first point's at each h and emissivity end plus each family's
    joints' change (Σ Δc·B): one assembly per end, not one per point.

    A family's conductance is a grid of `STEPS` points, but a temperature is not monotone in it (a better joint cools
    the hot side and warms the cold one), and its least or most can fall between two points: the grid alone missed by
    up to about 0.2% of the band's width (a 0.5K miss on a 327K band, found by the P3 fuzz). So from each node's
    `STARTS` least and most grid points it climbs, at that point's h and emissivity ends, along each family's
    conductance in turn (Newton's method in its logarithm: dT/dc = −G⁻¹·B·T, d²T/dc² = −2·G⁻¹·B·dT/dc, G the network's slope there and
    B the family's joints' Laplacian per W/(m²·K); how that slope itself bends is left out), each step kept within the family's band
    and taken only where it improves the node's extreme. Several starts, as two peaks can share a grid cell: a climb
    finds the one nearest its start.

    `groups`: the node keys of each part of several nodes, whose hottest is the part's temperature: only those that
    are the hottest at some grid point are climbed from, and the others are left out of `ends`."""
    from scipy.sparse import csc_matrix  # here, not at the top: the kit's import stays light

    keys = sorted(nodes) + [air.key for air in airs]
    points = corners(links)
    bands = {lk.family: (lk.conductance[1], lk.conductance[2]) for lk in links.values()}
    varied = sorted(f for f, (lo, hi) in bands.items() if 0 < lo < hi)
    index = {k: i for i, k in enumerate(sorted(nodes))}
    m = len(keys)
    lap = {f: np.zeros((m, m)) for f in varied}
    for (a, b, _), lk in sorted(links.items(), key=lambda item: _link_order(index, item)):
        if lk.family in lap and lk.area > 0:
            i, j = index[a], index[b]
            lap[lk.family][[i, j], [i, j]] += lk.area
            lap[lk.family][[i, j], [j, i]] -= lk.area
    base: dict = {}  # (h end, emissivity end) -> (G, its conductances, q, its `Shedding`, the islands held): G elsewhere is G + Σ Δc·B
    near: dict = {}  # and the rises last found there, where the next point's begin
    sparse: dict = {}  # family -> its B as a sparse matrix, the held islands' rows zero
    values: dict = {}
    factors: dict = {}  # a point's key -> what solves the network's slope there, the last `FACTORS`
    slopes: dict = {}

    def rise(i: int, e: str, c: dict) -> np.ndarray:
        key = (i, e, tuple(sorted(c.items())))
        if key not in values or key not in factors:
            if (i, e) not in base:
                g, rhs, _, sheds, held = _system(nodes, links, heat, ambient, h[i], e, c, airs, i, still)
                for f in varied:
                    lap[f][held, :] = 0.0  # an island held at the ambient: its rows stay the identity's
                    sparse[f] = csc_matrix(lap[f])
                base[i, e] = csc_matrix(g), dict(c), rhs, sheds, held
            g, c0, rhs, sheds, held = base[i, e]
            for f in varied:
                if c[f] != c0[f]:
                    g = g + (c[f] - c0[f]) * sparse[f]
            if len(factors) >= FACTORS:  # the oldest out: a climb asks for the slopes where it just solved
                del factors[next(iter(factors))]
            near[i, e], factors[key] = _settled(g, rhs, sheds, held, _factored, near.get((i, e)))
            values.setdefault(key, near[i, e])
        return values[key]

    def slope(i: int, e: str, c: dict, f: str) -> tuple:
        """`(dΔT/du, d²ΔT/du²)` along family `f`, u = ln c."""
        point = (i, e, tuple(sorted(c.items())))
        key = (*point, f)
        if key not in slopes:
            t = rise(i, e, c)
            d = -factors[point](sparse[f] @ t)
            dd = -2.0 * factors[point](sparse[f] @ d)
            slopes[key] = (c[f] * d, c[f] * d + c[f] ** 2 * dd)
        return slopes[key]

    def climb(r: int, sense: float, point: tuple) -> float:
        """The most of `sense`·ΔT at node `r` from grid point `point`, by Newton along each family in turn."""
        i, e, c = point
        c = {f: float(v) for f, v in c.items()}
        best = sense * float(rise(i, e, c)[r])
        for _ in range(SWEEPS):
            before = best
            for f in varied:
                lo, hi = math.log(bands[f][0]), math.log(bands[f][1])
                for _ in range(NEWTON):
                    d, dd = slope(i, e, c, f)
                    g1, g2 = sense * d[r], sense * dd[r]
                    u = math.log(c[f])
                    step = -g1 / g2 if g2 < 0 else (hi - u if g1 > 0 else lo - u)
                    step = min(hi, max(lo, u + step)) - u
                    if g1 * step <= GAIN * max(1.0, abs(best)):  # at the band's end, or nothing left to gain
                        break
                    moved = False
                    for _ in range(30):  # halve a step that does not improve
                        trial = {**c, f: math.exp(u + step)}
                        value = sense * float(rise(i, e, trial)[r])
                        if value > best:
                            c, best, moved = trial, value, True
                            break
                        step /= 2.0
                    if not moved:
                        break
            if best <= before:
                break
        return best

    grid = [rise(i, e, {f: float(v) for f, v in c.items()}) for i, e, c in points]
    solved = [{k: float(ambient + t[r]) for r, k in enumerate(keys)} for t in grid]
    cooler = {k for group in groups for k in group} - {max(group, key=t.__getitem__) for t in solved for group in groups}
    out = {k: (min(t[k] for t in solved), max(t[k] for t in solved)) for k in keys if k not in cooler}
    if not varied:
        return solved, out
    table = np.array(grid)  # point × node: ΔT
    for r, k in enumerate(keys):
        if k in cooler:
            continue
        for sense in (-1.0, 1.0):
            # from the grid's best few points: two peaks can share a grid cell (the fuzz found one along the polymer
            # joints from the best point, the higher one along the unknown joints from the second best)
            starts = np.argsort(-sense * table[:, r], kind="stable")[:STARTS]
            best = max(climb(r, sense, points[p]) for p in starts)
            lo_t, hi_t = out[k]
            out[k] = (min(lo_t, ambient - best), hi_t) if sense < 0 else (lo_t, max(hi_t, ambient + best))
    return solved, out


def flows(nodes: dict, temps: dict, ambient: float, h: float, scale_e: str = "nominal", airs: tuple = (),
          still: StillAir | None = None) -> float:
    """The heat to ambient, W, at `temps`: every node's g_amb·(T − T_amb) (its outside share where it is inside an
    enclosure: a wall's half), and each enclosure's air's ρ·c_p·V̇·(T_air − T_amb)."""
    coupled = _couplings(airs)
    return sum((_convected(nd, h, still, temps[k] - ambient, ambient) + _radiated(nd, PICK[scale_e], temps[k] - ambient, ambient)) * nd.exposed * _outside(coupled, k)
               * (temps[k] - ambient) for k, nd in nodes.items()) + sum(
        air.carries * air.flow * (temps[air.key] - ambient) for air in airs
        if not any(x.after == air.key for x in airs))  # a row of them gives it off at its end


SHEDDING = "convection and radiation"  # with each joint family's conductance, the figures a network is not sure of
BAND_IN_TIME = ("h with every emissivity, and each joint family's contact conductance (evenly in its logarithm), each one figure "
                "from start to finish, at places across its band; at their ends in every combination, where they are few")
BAND_COVERS = ("h and every emissivity anywhere in their bands, and each joint family's (metal, polymer, unknown) "
               "contact conductance anywhere in its band, its joints together; a joint whose own conductance strays "
               "from its family's is not covered")


def _held_at(place: float | None, triple: tuple, by=(float, float)) -> tuple:
    """`triple` (nominal, low, high) as one figure, at `place` in its band (`FacetView.leaning`): even steps from the nominal to
    either end of what `by[0]` makes of it, which `by[1]` undoes."""
    if place is None or place == 0.5:
        return (triple[0],) * 3
    if place in (0, 1):
        return (triple[1 + int(place)],) * 3
    (to, back), end = by, triple[1 if place < 0.5 else 2]
    share = abs(2 * place - 1)
    return (back(to(triple[0]) * (1 - share) + to(end) * share),) * 3


def _unsure(links: dict) -> list:
    """The joint families of `links` whose conductance is a band."""
    return [f for f, (lo, hi) in families(links).items() if 0 < lo < hi]


def families(links: dict) -> dict:
    """family -> its joints' contact conductance band per area `(low, high)`, W/(m²·K)."""
    return {link.family: (link.conductance[1], link.conductance[2])
            for link in sorted(links.values(), key=lambda lk: lk.family) if link.family != CONDUCTOR}


def heat_home(key, homes):
    """The one of `homes` (keys) that takes the heat stated at `key`: its own, or the nearest part's above it that is one;
    None where none does."""
    while key not in homes:
        up = key.path.rpartition(".")[0]
        if not up:
            return None
        key = PartKey(up)
    return key


def node_heat(nodes: dict, heat) -> tuple:
    """`(q, missing, stray)`: each node's heat, W, from the `heat` facet, every entry of it on the node of its part or
    of the nearest part above it that is one: a node that is a group of parts gives the sum of the parts below it,
    unknown where any of them is, a segment its share of its part's. `missing` node -> why. `stray`: the parts whose
    heat reaches no node (none at or above them: a part with no body, an assembly of several nodes), in order, each of
    a known heat over 0 or of an unknown one: the network would solve without it."""
    homes = {nd.of or k for k, nd in nodes.items()}
    given, why, stray = {}, {}, []
    for k in (*heat.values, *heat.missing):
        home = heat_home(k, homes)
        if home is None:
            if k in heat.missing or heat.values[k] > 0:
                stray.append(k)
        elif k in heat.missing:
            why.setdefault(home, []).append(heat.missing[k])
        else:
            given[home] = given.get(home, 0.0) + heat.values[k]
    q, missing = {}, {}
    for k, nd in nodes.items():
        home = nd.of or k
        if home in why:
            missing[k] = "; ".join(why[home])
        elif home in given:
            q[k] = given[home] * nd.share
        else:
            missing[k] = f"{home}: no heat known"
    return q, missing, sorted(stray)


@dataclass(frozen=True)
class ThermalNetwork:
    """The plugin `thermal.network` for one scope (`scope`: the checking assembly's path): `ambient` (°C, or the entity
    whose temperature the case gives: a room) and the
    convection coefficient `h` `(nominal, low, high)` W/(m²·K), with `h_source` its words. It reads `heat` and the
    backbone's `thermal_nodes:<scope>` and `thermal_links:<scope>`; writes `temperature` for each node (a cable's as
    temperature[cable] too), `mean_temperature` for each part and the `air` round each part, each value's band in `bands`."""

    scope: str
    ambient: float | EntityKey
    h: tuple
    h_source: str = ""
    source: str | None = None
    airs: tuple = ()  # heat round two: `Air`s, each an enclosure's inside air by the paths it holds
    still: StillAir | None = None  # where set, `h` is what still air's own coefficients are times (`thermal_still`)
    insulated: tuple = ()  # paths, whose skin gives nothing off
    covers: tuple = ()  # `Cover`s: faces that give nothing off
    joints: tuple = (1.0, 1.0, 1.0)  # what every joint's conductance is times here (`thermal_still.AirRound`)
    ambient_by: str = "thermal.network(ambient=)"  # who says `ambient`
    name: ClassVar[str] = "thermal.network"
    version: ClassVar[int] = 11
    reads: ClassVar[tuple] = ("heat",)
    writes: ClassVar[tuple] = ("temperature", "mean_temperature", "air")
    starts_as: ClassVar[dict] = {"mean_temperature": "temperature"}
    remembers: ClassVar[tuple] = ("mean_temperature",)  # what heat a part holds, wherever in it that is
    rises: ClassVar[tuple] = ("heat", "temperature", "mean_temperature")  # the module's: G is an M-matrix, so no source cools a node
    takes: ClassVar[tuple] = ("temperature",)

    def _around(self, view, nodes) -> float:
        """The temperature round the scope, °C; refused where the case gives a node's, which this solves."""
        given = view.given("temperature")
        held = sorted(k for k in given if k in nodes or k.kind == "cable" and PartKey(k.path) in nodes)
        if held:
            raise AnalysisError(f"temperature of {held[0]} is given and {self.name} on {self.scope} solves it: give the "
                                f"room's (ambient=self.room) or its heat instead", path=held[0].path, code="bad-sim")
        if not isinstance(self.ambient, EntityKey):
            return self.ambient
        if self.ambient not in given:
            raise AnalysisError(f"{self.name} on {self.scope}: nothing gives {self.ambient} a temperature: state its own "
                                f"(temperature = 21 * degC) or give it in each sim", path=self.ambient.path,
                                source=self.source, code="missing-input")
        return given[self.ambient]

    @property
    def views(self) -> tuple:
        """The backbone attributes it reads (P4: the facet store keys it on their digests)."""
        return (f"thermal_nodes:{self.scope}", f"thermal_links:{self.scope}")

    def solve(self, view) -> dict:
        nodes = {k: v for k, (v, _) in view.attribute(f"thermal_nodes:{self.scope}").items()}
        links = {k: v if v.family == CONDUCTOR else replace(v, conductance=tuple(c * by for c, by in zip(v.conductance, self.joints)))
                 for k, (v, _) in view.attribute(f"thermal_links:{self.scope}").items()}
        ambient, heat = self._around(view, nodes), view.read("heat")
        q, missing, stray = node_heat(nodes, heat)
        if stray:
            raise AnalysisError(f"thermal.network on {self.scope}: the heat of {len(stray)} part(s) reaches no "
                                f"node, so no temperature here would hold it: {self._strays(stray, nodes, heat)}",
                                path=stray[0].path, source=self.source, code="missing-input")
        if missing:
            shown = "; ".join(missing[k] for k in sorted(missing)[:6])
            more = f" (and {len(missing) - 6} more: aicad analyse --facet heat lists them)" if len(missing) > 6 else ""
            raise AnalysisError(f"thermal.network on {self.scope}: {len(missing)} part(s) with no heat known: "
                                f"{shown}{more}", source=self.source, code="missing-input")
        nodes = self._insulated(nodes, links)
        if view.now is not None:
            nodes = self._holding(view.now, nodes)
        lean = {name: view.leaning(self._figure(name)) for name in (SHEDDING, *_unsure(links))}
        one = view.now is not None or any(end is not None for end in lean.values())  # one history of many: each figure one number
        h, joints = self.h, families(links)
        if one:
            shed = lean[SHEDDING]
            h = _held_at(shed, h)
            nodes = {k: replace(nd, emissivity=_held_at(shed, nd.emissivity)) for k, nd in nodes.items()}
            links = {k: replace(lk, conductance=_held_at(lean[lk.family], lk.conductance, (math.log, math.exp)))
                     if lk.family in lean else lk for k, lk in links.items()}

        def warmed(over: dict) -> dict:
            q = node_heat(over, heat)[0]
            return q if view.now is None else self._kept(view.now, over, q, ambient)

        def airs_of(over: dict) -> tuple:
            airs = self._airs(over)
            return tuple(replace(air, h=_held_at(lean[SHEDDING], air.h)) for air in airs) if one else airs
        parts = nodes
        split, nodes, links, nominal = refine(parts, links, q, ambient, lambda nds, lks: solve_network(
            nds, lks, warmed(nds), ambient, h[0], airs=airs_of(nds), still=self.still), self._warming(parts, ambient))
        q, airs, segs = warmed(nodes), airs_of(nodes), _segments(nodes)
        corners_solved, ends = ([nominal], {k: (t, t) for k, t in nominal.items()}) if one else extremes(
            nodes, links, q, ambient, self.h, airs, tuple(map(tuple, segs.values())), self.still)
        values, origins, bands = {}, {}, {}
        means = {}  # a part of several nodes -> its mean and that one's band
        for k, nd in nodes.items():
            if nd.of is None and k not in segs:
                t = nominal[k]
                lo, hi = min(ends[k][0], t), max(ends[k][1], t)
                keys = (k, CableKey(k.path)) if nd.cable else (k,)
                for key in keys:
                    values[key], origins[key], bands[key] = t, self.name, (lo, hi)
        for part, held in segs.items():
            t = max(nominal[k] for k in held)
            each = [max(c[k] for k in held) for c in corners_solved]
            hot = [ends[k] for k in held if k in ends]
            # its hottest segment's least is at least each segment's own least (`extremes`), and at most the grid's
            lo, hi = min(min(each), max(x for x, _ in hot), t), max(max(x for _, x in hot), t)
            cable = nodes[held[0]].cable
            for key in ((part, CableKey(part.path)) if cable else (part,)):
                values[key], bands[key] = t, (lo, hi)
                origins[key] = (f"{self.name}: its hottest of {len(held)} {'segments along it' if cable else 'nodes'}"
                                if len(held) > 1 else f"{self.name}: one node, its conductors linked to its ends")
            # the climb past the grid's corners is made for the hottest alone; the mean moves no more than it does
            mean, over = _mean(held, nodes, nominal), [_mean(held, nodes, c) for c in corners_solved]
            means[part] = (mean, (min(*over, mean) - (min(*each, t) - lo), max(*over, mean) + (hi - max(*each, t))))
        coupled, biot, given = _couplings(self._airs(parts)), [], []
        for k, nd in sorted(parts.items()):
            t, outside = nominal[k] if k in nominal else values[k], _outside(coupled, k)
            h_room = _convected(nd, self.h[0], self.still, t - ambient, ambient)
            if nd.exposed > 0 and outside > 0:
                given.append(h_room)
            if nd.conductivity is None or nd.area <= 0:
                continue
            h_air = h_room * outside + sum(_convected(nd, airs[j].h[0], airs[j].still, t - nominal[airs[j].key], nominal[airs[j].key]) * share
                                           for j, share in coupled.get(k, ()))
            h_all = h_air + _radiated(nd, 0, t - ambient, ambient)
            bi = h_all * nd.length / nd.conductivity
            if bi > BIOT:
                biot.append(f"{self._short(k)} (Bi {bi:.2g})")
        assumed = [Input("ambient", f"{ambient:g}°C", "declared", self.ambient_by),
                   Input("convection h", self._coefficients(given), "typical",
                         self.h_source or "thermal.network(convection=)"),
                   Input("radiation", "εσ(T⁴ - T_amb⁴) per m² of what faces the room", "derived",
                         "each part's emissivity band (aicad.kits.thermal.thermal_data)"),
                   Input("contact conductance", "h_c by the joint's materials: " + ", ".join(
                       f"{f} joints {lo:g} to {hi:g} W/m²K" for f, (lo, hi) in joints.items())
                       if joints else "no contacts", "typical", "aicad.kits.thermal.thermal_data"),
                   Input("band", BAND_IN_TIME if view.now is not None else BAND_COVERS, "derived",
                         "thermal.network's corners (aicad help thermal)")]
        unread = [self._short(k) for k, nd in sorted(parts.items()) if nd.conductivity is None and not nd.cable]
        if unread:
            assumed.append(Input("read at one temperature", ", ".join(unread[:6]) + (
                f" (and {len(unread) - 6} more)" if len(unread) > 6 else ""), "derived",
                                 "no conductivity known for its material, so no fall along it is read: give it one "
                                 "([materials.<name>] conductivity in project.toml)"))
        assumed.append(Input("own heat", "each part's given off evenly through it", "derived",
                             "where in a motor or a supply its heat arises is not known, so a fall from it is not read"))
        assumed += self._narrow(nodes, airs, nominal, ambient)
        if biot:
            assumed.append(Input("not isothermal", ", ".join(biot), "derived",
                                 f"Biot number h·(V/A)/k over {BIOT:g}: such a part's hot side runs above its node"))
        if split.slabs or split.crowded:
            assumed.append(Input("not at one temperature", self._splits(split, parts), "derived",
                                 f"split where the temperature falls over {BIOT:.0%} of a part's rise, along it or round "
                                 f"a contact: each at its hottest"))
        cables = [v for v in segs.values() if nodes[v[0]].cable]
        if cables:
            longer = sum(1 for v in cables if len(v) > 1)
            assumed.append(Input("cables", f"{len(cables)} cable(s) linked through their conductors to the parts their "
                                 f"ends land on, {longer} of them split along their length (at most {SEGMENT_MM:g}mm "
                                 f"a segment): each at its hottest", "derived",
                                 "each segment's share of its I²R, its conductors' axial conductance to the next, "
                                 "each contact on the segment nearest it (by its distance from the cable's ends: "
                                 "assumed)"))
        solved = {air.key: (nominal[air.key], min(ends[air.key][0], nominal[air.key]),
                            max(ends[air.key][1], nominal[air.key])) for air in airs}
        for given, row in zip(self.airs, self._rows(airs)):
            t, lo, hi = solved[row[-1].key]
            order = (f"read in {len(row)} steps the way it runs, each taking its air from the one before; at its outlet"
                     if given.along else "one temperature all through" + (UNORDERED if given.flow else ""))
            walls, members = ({(nodes[k].of or k) for air in row for k in getattr(air, held)}
                              for held in ("walls", "members"))
            assumed.append(Input(f"inside air {row[-1].key.path}", f"{t:.1f}°C ({lo:.1f} to {hi:.1f})", "derived",
                                 f"{given.flow * 3600:g}m³/h through it (ρ·c_p {given.carries:g} J/m³K), {order}, inside h "
                                 f"{_said(given.h, given.still)}, {len(walls)} wall(s) "
                                 f"half inside, {len(members)} part(s) in it"))
        whole = [k for k in values if k.kind == "part"]
        mean = {k: means.get(k, (values[k], bands[k])) for k in whole}
        words = {k: f"{self.name}: its mean over {len(segs[k])} nodes" if k in means else origins[k] for k in whole}
        got = {"temperature": FacetValue(values, self.name, origins, tuple(assumed), "", {}, bands),
               "mean_temperature": FacetValue({k: t for k, (t, _) in mean.items()}, self.name, words, tuple(assumed), "",
                                              {}, {k: band for k, (_, band) in mean.items()}),
               "air": self._air_round(view.entities("part"), nodes, ambient, airs, solved, tuple(assumed))}
        return {f: replace(v, figures=tuple(map(self._figure, lean))) for f, v in got.items()}

    def _insulated(self, nodes: dict, links: dict) -> dict:
        """`nodes` with nothing given off by the parts and faces said to be insulated. What a contact covers of a
        flat face is off its part's exposed skin already."""
        off = {k for k in nodes if any(_holds(p, (nodes[k].of or k).path) for p in self.insulated)}
        out = {k: replace(nd, exposed=0.0) if k in off else nd for k, nd in nodes.items()}
        for c in self.covers:
            touched = sum(patch.area for (a, b, _), lk in links.items() if c.path in (a.path, b.path)
                          for patch in lk.patches if patch.normal is not None and abs(dot(patch.normal, c.normal)) > 0.999
                          and abs(dot(patch.points[0], c.normal) - dot(c.point, c.normal)) < 2e-5) if c.normal else 0.0
            for k, nd in nodes.items():
                if (nd.of or k).path == c.path and k not in off:
                    out[k] = out[k].covered(max(c.area - touched, 0.0) * nd.share, c.normal)
        return out

    def _coefficients(self, given: list) -> str:
        """The room's convection coefficient, of `given` over the parts at their rise where it is still air's."""
        if not self.still or not given:
            return _said(self.h, self.still)
        return f"{min(given):.2g} to {max(given):.2g} W/m²K by the part, {_said(self.h, self.still)}"

    def _narrow(self, nodes: dict, airs: tuple, temps: dict, ambient: float) -> list:
        """What the report says of parts whose skin faces itself."""
        held: dict = {}
        coupled = _couplings(airs)
        for k, nd in nodes.items():
            if nd.exposed > 0 and nd.sees:
                around = [(ambient, self.still, _outside(coupled, k))] + [
                    (temps[airs[j].key], airs[j].still, share) for j, share in coupled.get(k, ())]
                left = sum(share * (_passed(nd, temps[k] - t, t, still) if still else 1.0) for t, still, share in around)
                area, air, room = held.get(nd.of or k, (0.0, 0.0, 0.0))
                held[nd.of or k] = (area + nd.exposed, air + nd.exposed * left,
                                    room + nd.exposed * (1 - sum(share * (1 - seen) for share, seen in nd.sees)))
        said = [f"{self._short(k)} ({air / area:.0%} of the convection, {room / area:.0%} of the room in view)"
                for k, (area, air, room) in sorted(held.items()) if min(air, room) < 0.95 * area]
        return [Input("skin facing itself", ", ".join(said[:6]) + (f" (and {len(said) - 6} more)" if len(said) > 6 else ""),
                      "derived", "of what as much open skin has: between fins and in hollows, still air by Bar-Cohen and Rohsenow "
                      "1984 (a stated coefficient is taken as it is); a gap between two parts is not read")] if said else []

    def _figure(self, name: str) -> str:
        return f"{self.name} on {self.scope}: {name}"

    def _short(self, key) -> str:
        return key.path[len(self.scope) + 1:] if key.path.startswith(self.scope + ".") else key.path

    def _splits(self, split, parts: dict) -> str:
        """Which parts `split` splits, and how."""
        said = {k: [f"{n} slabs along {parts[k].body[i].length * 1e3:.0f}mm"] for k, (i, n) in split.slabs.items()}
        round_it: dict = {}
        for key, _, side in split.crowded:
            round_it.setdefault(key[side], set()).add(self._short(key[1 - side]))
        for k, others in round_it.items():
            said.setdefault(k, []).append(f"hotter or cooler at {', '.join(sorted(others))}")
        return "; ".join(f"{self._short(k)} ({', '.join(said[k])})" for k in sorted(said))

    def _strays(self, stray: list, nodes: dict, heat) -> str:
        """Each part of `stray` (`node_heat`) with its heat and why no node takes it, six at most."""
        said = []
        for k in stray[:6]:
            watts = f"{heat.values[k]:g}W" if k in heat.values else f"unknown ({heat.missing[k]})"
            whole = any((nd.of or n).path.startswith(k.path + ".") for n, nd in nodes.items())
            said.append(f"{k} {watts}, " + ("a thing with no body, and this network solves bodies alone: make it in the "
                                            "build() of the part it warms, or join what it warms by thermal.HeatPath and leave "
                                            "thermal.network out" if k.kind == "thing"
                                            else "an assembly of several nodes: state it on the part in it that gives it "
                                            "off" if whole else
                                            "a part with no body to give it off from: give it one, or state its heat "
                                            "on the part it warms"))
        return "; ".join(said) + (f" (and {len(stray) - 6} more)" if len(stray) > 6 else "")

    def _air_round(self, parts: tuple, nodes: dict, ambient: float, airs: tuple, solved: dict, assumed: tuple) -> FacetValue:
        """`air` for each of `parts`: the inside air (`solved`: its node key -> `(nominal, low, high)`) of each
        enclosure it is in or a wall of, or that holds something in it, the hottest where several do; else the room's,
        `ambient`. Of an enclosure read along its flow, the steps its own nodes are in (all, where it has none). By
        its path alone, so a part with no body has one too."""
        values, origins, bands = {}, {}, {}
        rows = self._rows(airs)
        for k in parts:
            round_it = []
            for given, row in zip(self.airs, rows):
                if any(_holds(p, k.path) or _holds(k.path, p) for p in (*given.inside, *given.walls)):
                    own = [air for air in row if any(_holds(k.path, (nodes[n].of or n).path)
                                                     for n in (*air.members, *air.walls))]
                    round_it.append((*max(solved[air.key] for air in own or row), row[-1].key.path))
            if round_it:
                values[k], *band, name = max(round_it)
                bands[k], origins[k] = tuple(band), f"{self.name}: inside air {name}"
            else:
                values[k], origins[k] = ambient, self.ambient_by
        return FacetValue(values, self.name, origins, assumed, "", {}, bands)

    def _holding(self, now, nodes: dict) -> dict:
        """`nodes`, each part keeping what it holds over a step of time (backward Euler, `_system`)."""
        unknown = sorted(k.path for k, nd in nodes.items() if nd.holds is None)
        if unknown:
            raise AnalysisError(f"thermal.network on {self.scope}: how fast {', '.join(unknown[:6])} warms is not known: its "
                                f"material gives no specific_heat or no density (project.toml, [materials.NAME])",
                                path=unknown[0], source=self.source, code="missing-input")
        return {k: replace(nd, keeps=nd.holds / now.lasting) for k, nd in nodes.items()}

    @staticmethod
    def _kept(now, nodes: dict, q: dict, ambient: float) -> dict:
        """`q` with what each part gives back of the heat it held at the step's start, C/Δt·(T_before − T_amb), by its
        mean temperature then. An enclosure's air holds nothing (assumed: it follows its walls in seconds)."""
        before = now.before["mean_temperature"].values
        return {k: q.get(k, 0.0) + nd.keeps * nd.share * (before[nd.of or k] - ambient) for k, nd in nodes.items()}

    def _airs(self, nodes: dict) -> tuple:
        """`ThermalAir`s of `self.airs` over `nodes`: each node whose part (a segment's) is a wall, or is inside it."""
        out = []
        for j, air in enumerate(self.airs):
            def within(k, paths) -> bool:
                path = (nodes[k].of or k).path
                return any(_holds(p, path) for p in paths)
            walls = tuple(k for k in sorted(nodes) if within(k, air.walls))
            members = tuple(k for k in sorted(nodes) if k not in walls and within(k, air.inside))
            whole = ThermalAir(EntityKey("air", air.name or f"{self.scope}#air{j}"), members, walls, air.flow, air.h,
                               still=air.still, carries=air.carries)
            out += in_a_row(whole, nodes, air.along) if air.along else [whole]
        return tuple(out)

    def _warming(self, parts: dict, ambient: float):
        """For `refine`: the heat, W, into a part (of `parts`) from each step of an enclosure's air read along its
        flow, and where along it the step is."""
        airs = self._airs(parts)
        ways = [a.along for a, row in zip(self.airs, self._rows(airs)) for _ in row]
        coupled = _couplings(airs)

        def into(k, temps: dict) -> list:
            out = []
            for j, share in coupled.get(k, ()):
                if airs[j].shares is not None:
                    lo, hi = airs[j].span
                    over = temps[k] - temps[airs[j].key]
                    g = (_convected(parts[k], airs[j].h[0], airs[j].still, over, temps[airs[j].key])
                         + _radiated(parts[k], 0, over, temps[airs[j].key])) * parts[k].exposed * share
                    out.append((ways[j], lo, hi, -g * over))
            return out
        return into

    @staticmethod
    def _rows(airs: tuple) -> list:
        """`airs`' nodes by enclosure, each in the order the air meets them."""
        rows: dict = {}
        for air in airs:
            rows.setdefault(air.box or air.key, []).append(air)
        return list(rows.values())


STEPS_ALONG = 10  # an enclosure whose air's way is known is this many air nodes in a row
UNORDERED = ": which part the air meets first is not read (thermal.enclosure(along=))"


def in_a_row(air: ThermalAir, nodes: dict, along: tuple) -> list:
    """`air` as `STEPS_ALONG` nodes in a row the way `along` it runs, over the length its walls and members span: each
    takes its air from the one before (the first from the room), and each part sheds to the ones its skin is beside.
    The last, the outlet, keeps the enclosure's key."""
    spans = {k: nodes[k].along(along) for k in (*air.members, *air.walls)}
    ends = [x for spread in spans.values() for lo, hi, _ in spread for x in (lo, hi)]
    if not ends or max(ends) - min(ends) <= 0:
        return [air]
    n, lo = STEPS_ALONG, min(ends)
    step = (max(ends) - lo) / n
    shares: list = [{} for _ in range(n)]
    for k, spread in spans.items():
        for a, b, part in spread or [(lo, max(ends), 1.0)]:  # a body not read: all along it
            for i in range(n):
                over = min(b, lo + (i + 1) * step) - max(a, lo + i * step)
                if over > 1e-12 and part > 0:
                    shares[i][k] = shares[i].get(k, 0.0) + part * min(1.0, over / (b - a))
    keys = [EntityKey("air", f"{air.key.path}/{i}") for i in range(n - 1)] + [air.key]
    return [replace(air, key=keys[i], after=keys[i - 1] if i else None, box=air.key, shares=shares[i],
                    span=(lo + i * step, lo + (i + 1) * step),
                    members=tuple(k for k in air.members if k in shares[i]),
                    walls=tuple(k for k in air.walls if k in shares[i])) for i in range(n)]


def _said(h: tuple, still: StillAir | None) -> str:
    """A convection figure `(nominal, low, high)` in words."""
    return (f"still air's by each part's skin and rise ({h[1]:g} to {h[2]:g} times it)" if still
            else f"{h[0]:g} W/m²K ({h[1]:g} to {h[2]:g})")


def _passed(node, rise: float, around: float, still: StillAir) -> float:
    """The share of open skin's convection `node`'s own gaps leave it."""
    skins = StillSkins([node.in_still_air()], still)
    whole = skins.coefficients([rise], around, gaps=False)[0]
    return float(skins.coefficients([rise], around)[0] / whole) if whole else 1.0


def _holds(top: str, path: str) -> bool:
    """Whether the part at `path` is the one at `top` or below it."""
    return path == top or path.startswith(top + ".")


@dataclass(frozen=True)
class Air:
    """An enclosure as `thermal.network` takes it (plain data, so the plugin stays a frozen value): the paths of what
    is `inside` it and of its `walls`, its `flow` (m³/s), its inside convection `h` `(nominal, low, high)`, its
    `name`, and the way the air runs through it (`along`, a unit vector; None: not said)."""

    inside: tuple
    walls: tuple
    flow: float
    h: tuple
    name: str = ""
    along: tuple | None = None
    still: StillAir | None = None
    carries: float = AIR_RHO_CP


@dataclass(frozen=True)
class Cover:
    """A face that gives nothing off: the `path` of its part, its `area` (m²) and, where it is flat, a `point` on it (m)
    and its `normal`."""

    path: str
    area: float
    point: tuple | None = None
    normal: tuple | None = None


SEGMENT_MM = 250.0  # a cable is split into segments of at most this length (heat round two)
MAX_SEGMENTS = 8


def _segments(nodes: dict) -> dict:
    """part key -> its nodes' keys, in order, for each part of several: its segments, and its own node where only its
    contacts have others."""
    out: dict = {}
    for k in sorted(nodes):
        if nodes[k].of is not None:
            out.setdefault(nodes[k].of, []).append(k)
    return {part: [part] * (part in nodes) + held for part, held in out.items()}


def _mean(held: list, nodes: dict, temps: dict) -> float:
    """The mean temperature of a part of the nodes `held`, by their shares of its volume."""
    return sum(nodes[k].share * temps[k] for k in held) / sum(nodes[k].share for k in held)


__all__ = [
    "AIR_RHO_CP",
    "MAX_SEGMENTS",
    "SEGMENT_MM",
    "STEPS",
    "UNORDERED",
    "Air",
    "Cover",
    "ThermalNetwork",
    "corners",
    "extremes",
    "families",
    "family_points",
    "flows",
    "in_a_row",
    "node_heat",
    "solve_network",
]
