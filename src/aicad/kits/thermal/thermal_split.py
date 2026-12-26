"""Which parts of a `thermal.network` are not at one temperature, and the nodes they are split into.

A lumped node says one temperature for a whole part. That holds while heat crosses the part easily, and the Biot
number h·(V/A)/k says only whether it crosses its thickness: a bar heated at its end has a small one and a steep fall
along it. So the network is solved, the heat through each contact read, and from those flows, for each part:

- **Its fall along each of its body's axes** (`_fall`): the heat that comes in at some of its contacts goes out at the
  others and off its skin; what passes each section, over k·(the section's area), is the fall. Heat of its own is not
  counted (`_through`): one number says nothing of where in a motor or a supply it arises. A part whose largest is over `BIOT` of its rise (and over `LEAST` K) becomes slabs
  along that axis, `STATIONS` or a half or a quarter of them.
- **The crowding at each contact** (`_crowding`): heat from a patch smaller than the part spreads out through its
  thickness behind it (Lee, Song, Au & Moran's closed form, `spreading`), so the part is hotter there than round it. A
  contact whose crowding is over the same limit gets a node of its own.

The network is solved again with those nodes, and more are split until none is over (`refine`). A split part's
temperature is its hottest node's, as a long cable's is, and its mean is by its nodes' volume. It is not read: a fall round a bend (a C-shaped part's own
path is longer than its extent), nor one across a split part's width beyond the crowding at its contacts. A hot block on a plate (in its middle, by an edge, in
a corner, on a strip) reads within 15% of a finite-difference sheet.

Lengths in m, areas in m², volumes in m³, conductances in W/K. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, replace

import numpy as np

from aicad.analysis.entity_keys import EntityKey
from aicad.core.vec import dot
from aicad.kits.thermal.thermal_nodes import CONDUCTOR, WIRE, TouchArea, Slabs, ThermalLink

BIOT = 0.1  # the lumped model's usual limit (a part under it is isothermal within about 5%)
LEAST = 1.0  # K: a smaller fall is not worth a node
STATIONS = 20  # the slabs a body is read in along each axis (`Slabs`); a part is split into these, 10 or 5
SPLITS = ((0.25, 5), (1.0, 10), (math.inf, STATIONS))  # (the most fall as a share of the rise, the slabs for it)
ROUNDS = 8  # of splitting and solving again: each only adds nodes
ALONG = 0.7  # |cos|: a contact facing along the axis a part is split on meets its slab at the end, not on its side


@dataclass(frozen=True)
class HeatSplit:
    """How the parts are split: `slabs` part key -> `(its axis's index in its body, how many)`, `crowded` the contacts
    with a node of their own in one part, `(link key, the patch's index, 0 or 1: which side)` -> its resistance, K/W."""

    slabs: dict
    crowded: dict


def spreading(area: float, base: float, depth: float, k: float, sink: float) -> float:
    """The resistance, K/W, of heat spreading from a patch of `area` through a plate `depth` thick to the `base` area
    behind it, which gives it off at `sink` W/K in all: the patch's mean temperature over the plate's (Lee, Song, Au &
    Moran 1995, "Constriction/spreading resistance model for electronics packaging": within about 5% of the exact
    series for a disc on a disc; a square is taken as the disc of its area)."""
    a, b = math.sqrt(area / math.pi), math.sqrt(max(base, area) / math.pi)
    eps, tau = a / b, depth / b
    if eps >= 1.0:
        return 0.0
    lam = math.pi + 1.0 / (math.sqrt(math.pi) * eps)
    t = math.tanh(lam * tau)
    bi = max(sink, 1e-12) / (math.pi * b * k)  # h·b/k, its h the sink over the base's area
    phi = (bi * t + lam) / (bi + lam * t)
    return 0.5 * (1.0 - eps) ** 1.5 * phi / (math.sqrt(math.pi) * k * a)


def _through(given: list, own: float) -> list:
    """`given`, the heat into a part `[(where, W)]`, as what passes through it: what leaves, less its share of the
    part's `own`."""
    into = sum(w for _, w in given if w > 0)
    share = into / (into + own) if into > 0 else 0.0
    return [(where, w if w > 0 else w * share) for where, w in given]


def _fall(slabs: Slabs, k: float, given: list) -> float:
    """The most the temperature differs, K, between two places along `slabs`' axis: `given` the heat into the body,
    `(an even share of it at each of these slabs, W)`, the rest off its skin (by surface)."""
    v, s = np.array(slabs.volumes), np.array(slabs.surfaces)
    if v.sum() <= 0 or s.sum() <= 0:
        return 0.0
    q = np.zeros(len(v))
    for at, w in given:
        np.add.at(q, at, w / len(at))
    q -= q.sum() * s / s.sum()
    passing = np.cumsum(q)[:-1]
    half = np.where(v > 0, slabs.pitch ** 2 / (2 * k * np.where(v > 0, v, 1.0)), 0.0)  # K/W: half a slab's
    falls = np.concatenate([[0.0], np.cumsum(passing * (half[:-1] + half[1:]))])[v > 0]
    return float(falls.max() - falls.min())


def _crowding(node, patch: TouchArea, side: int, sharing: int, watts: float, rise: float, along: int | None) -> float:
    """The resistance, K/W, `watts` meet spreading out in `node`'s body from `patch` (`side`: the first or the second
    of its two parts; `sharing`: how many contacts share the face), `rise` the body's over the ambient, `along` the
    axis it is split on. The heat spreads into the body's narrower width across the patch, squared at most: further
    along it, the fall is the split's. An edge near the patch turns heat back as a second patch beyond it would (an
    image: across a sheet a line source, in a deep body a point one, the larger)."""
    depth, k = patch.depth[side], node.conductivity
    if patch.normal is None or not depth or not node.body or watts == 0:
        return 0.0
    across = sorted(range(3), key=lambda i: abs(dot(node.body[i].axis, patch.normal)))[:2]
    w, length = sorted(node.body[i].length for i in across)
    base = w * min(w, length) / sharing
    out = spreading(patch.area, base, depth, k, abs(watts) / max(rise, 1e-9))
    b = math.sqrt(base / math.pi)
    centre = tuple(sum(x) / len(patch.points) for x in zip(*patch.points))
    for i in across:
        s = node.body[i]
        at = dot(s.axis, centre) - s.lo
        image = 2 * max(min(at, s.length - at), math.sqrt(patch.area) / 2)
        if i != along and out and image < b:
            out += max(math.log(b / image) / depth, 1 / image - 1 / b) / (2 * math.pi * k)
    return out


def _splittable(node) -> bool:
    return node.of is None and not node.cable and node.conductivity is not None and bool(node.body)


def _more(split: HeatSplit, nodes: dict, links: dict, heat: dict, temps: dict, watts: dict, ambient: float, air,
          at: dict) -> HeatSplit:
    """`split` with what `temps` (each part's, its nodes' mean) and `watts` (the heat through each contact, `(link
    key, patch index)` -> W from its first part to its second) show is not at one temperature split too (`air`:
    `refine`'s; `at`: each contact's points' slabs in its body, by axis); the same `split` where all are."""
    slabs, crowded = dict(split.slabs), dict(split.crowded)
    by: dict = {}  # part key -> [(link key, patch index, side, heat into it, W)]
    for (key, j), w in watts.items():
        if links[key].patches:
            by.setdefault(key[0], []).append((key, j, 0, -w))
            by.setdefault(key[1], []).append((key, j, 1, w))
    for k, node in nodes.items():
        if not _splittable(node):
            continue
        rise = abs(temps[k] - ambient)
        limit = max(LEAST, BIOT * rise)
        meets, own = by.get(k, []), heat.get(k, 0.0)
        passing = _through([(m[:3], m[3]) for m in meets] + [(step[:3], step[3]) for step in air(k, temps)], own)
        meets = [(*where, w) for where, w in passing[:len(meets)]]
        falls = []
        for i, s in enumerate(node.body):
            given = [(at[key, j, side][i], w) for key, j, side, w in meets]
            for (way, lo, hi), w in passing[len(meets):]:
                sense = dot(s.axis, way)
                beside = [n for n in range(STATIONS) if lo <= math.copysign(1.0, sense) * s.centre(n) <= hi]
                if abs(sense) > ALONG and beside:
                    given.append((beside, w))
            falls.append(_fall(s, node.conductivity, given))
        i, had = slabs.get(k, (max(range(3), key=falls.__getitem__), 0))
        if falls[i] > limit:
            n = next(n for most, n in SPLITS if falls[i] <= most * max(rise, LEAST))
            slabs[k] = (i, max(n, had))
        for key, j, side, w in meets:
            patch = links[key].patches[j]
            if (key, j, side) in crowded or patch.normal is None:
                continue
            sharing = sum(1 for other, m, _, x in meets if x * w > 0 and links[other].patches[m].normal is not None
                          and abs(dot(links[other].patches[m].normal, patch.normal)) > ALONG)
            r = _crowding(node, patch, side, max(sharing, 1), w, rise, slabs[k][0] if k in slabs else None)
            if abs(w) * r > limit:
                crowded[key, j, side] = r
    return HeatSplit(slabs, crowded)


def _slabs(k, node, i: int, n: int, placed: list) -> dict:
    """`node`'s slabs' nodes, slab index -> `(key, node)`: `n` along its body's axis `i`, each with its share of the
    heat by volume and of the surface, `placed` the contacts' area on each."""
    s = node.body[i].merged(n)
    volume, surface = sum(s.volumes), sum(s.surfaces)
    free = [max(node.area * a / surface - c, 0.0) for a, c in zip(s.surfaces, placed)]
    scale = node.exposed / sum(free) if sum(free) > 0 else 0.0  # a slab's contacts past its surface: the rest's
    return {j: (EntityKey("segment", f"{k.path}#{j}"),
                replace(node, area=node.area * s.surfaces[j] / surface, exposed=free[j] * scale, of=k,
                        share=s.volumes[j] / volume, reach=(i, s.lo + j * s.pitch, s.lo + (j + 1) * s.pitch)))
            for j in range(n) if s.volumes[j] > 0}


def applied(split: HeatSplit, nodes: dict, links: dict) -> tuple:
    """`(nodes, links, carried)` with `split`'s parts and contacts as nodes of their own (each `of` its part);
    `carried` what each contact is now: `[(link key, patch index, node, node, W/K)]`."""
    placed = {k: [0.0] * n for k, (_, n) in split.slabs.items()}
    where: dict = {}  # (link key, patch index, side) -> each of its points' slab there
    for key, link in links.items():
        for side, k in enumerate(key[:2]):
            if k not in split.slabs:
                continue
            i, n = split.slabs[k]
            s = nodes[k].body[i].merged(n)
            for j, patch in enumerate(link.patches):
                where[key, j, side] = s.near(patch.points)
                if link.family != CONDUCTOR:
                    for a in where[key, j, side]:
                        placed[k][a] += patch.area / len(patch.points)
    out_nodes, out_links, segments = {}, {}, {}
    for k, node in nodes.items():
        if k not in split.slabs:
            out_nodes[k] = node
            continue
        i, n = split.slabs[k]
        segments[k] = _slabs(k, node, i, n, placed[k])
        out_nodes.update(segments[k].values())
        s = node.body[i].merged(n)
        held = sorted(segments[k])
        for a, b in zip(held, held[1:]):
            if b == a + 1:  # a gap between two of a part's solids conducts nothing
                g = 2 * node.conductivity / s.pitch ** 2 / (1 / s.volumes[a] + 1 / s.volumes[b])
                _add(out_links, segments[k][a][0], segments[k][b][0], g, WIRE, CONDUCTOR)
    carried = []
    touched = {k for k, *_ in split.crowded}
    for key, link in links.items():
        total = sum(p.area for p in link.patches)
        if key not in touched and not any(k in split.slabs for k in key[:2]):
            out_links[key] = link
            carried += [(key, j, key[0], key[1], link.conductance[0] * link.area * p.area / total)
                        for j, p in enumerate(link.patches)]
            continue
        for j, patch in enumerate(link.patches or (None,)):
            area = link.area if patch is None else link.area * patch.area / total
            sides = [_landing(split, nodes, segments, where, key, j, side, patch, out_nodes, out_links)
                     for side in (0, 1)]
            m = max(len(x) for x in sides)
            for a, b in zip(*(x if len(x) == m else x * m for x in sides)):
                _add(out_links, a, b, area / m, link.conductance, link.family)
                carried.append((key, j, a, b, link.conductance[0] * area / m))
    return out_nodes, out_links, carried


def _landing(split, nodes, segments, where, key, j, side, patch, out_nodes, out_links) -> list:
    """The node each of a contact's points meets on one `side` (one node for all where the part is whole): its slab,
    or the contact's own node where the part is `crowded` there or its slab is met at the end."""
    k = key[side]
    node, spread = nodes[k], split.crowded.get((key, j, side), 0.0)
    if k in segments:
        i, n = split.slabs[k]
        s = node.body[i].merged(n)
        ats = where.get((key, j, side)) or [min(segments[k], key=lambda x: abs(x + 0.5 - n / 2))]
        ends = patch is not None and patch.normal is not None and abs(dot(patch.normal, s.axis)) > ALONG
        if not spread and not ends:
            return [segments[k][at][0] for at in ats]
        into = [(segments[k][at][0], spread + (
            abs(dot(s.axis, p) - s.centre(at)) * s.pitch / (node.conductivity * s.volumes[at]) if ends else 0.0))
            for at, p in zip(ats, patch.points)]
    elif spread:
        into = [(k, spread)]
    else:
        return [k]
    other = key[1 - side].path
    mine = EntityKey("segment", f"{k.path}@{other}/{key[2]}#{j}")
    out_nodes[mine] = replace(node, area=0.0, exposed=0.0, of=k, share=0.0)
    for seg, r in into:
        _add(out_links, mine, seg, 1.0 / (max(r, 1e-9) * len(into)), WIRE, CONDUCTOR)
    return [mine]


def _add(links: dict, a, b, area: float, conductance: tuple, family: str) -> None:
    key = (a, b, family)
    had = links.get(key)
    links[key] = ThermalLink(area + (had.area if had else 0.0), conductance, family)


def refine(nodes: dict, links: dict, heat: dict, ambient: float, solve, air=lambda k, temps: ()) -> tuple:
    """`(split, nodes, links, temperatures)`: the network with every part not at one temperature split (the module docstring),
    the same ones where none is, solved. `heat` part key -> W; `solve(nodes, links)` their temperatures, °C (and any
    air's); `air(part key, temperatures)` the heat into a part from air that warms along its way: `[(the way, from, to,
    W)]`."""
    at = {(key, j, side): tuple(s.near(patch.points) for s in nodes[k].body) for key, link in links.items()
          for j, patch in enumerate(link.patches) for side, k in enumerate(key[:2])}
    split = HeatSplit({}, {})
    now = applied(split, nodes, links)
    for _ in range(ROUNDS):
        solved = solve(*now[:2])
        temps, held = {k: t for k, t in solved.items() if k not in now[0]}, {}
        for k, node in now[0].items():
            held.setdefault(node.of or k, []).append((solved[k], node.area))
        for k, each in held.items():
            total = sum(a for _, a in each) or 1.0
            temps[k] = sum(t * a for t, a in each) / total
        watts: dict = {}
        for key, j, a, b, g in now[2]:
            watts[key, j] = watts.get((key, j), 0.0) + g * (solved[a] - solved[b])
        found = _more(split, nodes, links, heat, temps, watts, ambient, air, at)
        if found == split:
            return split, *now[:2], solved
        split, now = found, applied(found, nodes, links)
    return split, *now[:2], solve(*now[:2])


__all__ = ["BIOT", "STATIONS", "HeatSplit", "applied", "refine", "spreading"]
