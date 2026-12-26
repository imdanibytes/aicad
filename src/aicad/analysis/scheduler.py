"""The scheduler (analysis layer spec §2.4, research R§1 OpenMDAO's auto_order, R§5.4): from the plugins in scope and
the facets a reader wants, pick each facet's writers, add the
writers of their reads transitively, find the strongly connected components (Tarjan), and order them
topologically, ties broken by plugin name, never by listing order. A loop is refused with `analysis-loop` naming
it, unless every back edge in it is declared `Coupled`; two writers of one facet with `facet-two-writers` naming both
lines.

A strongly connected component whose loops all pass a `Coupled` read is a **coupling group** (P7, spec §2.4): `run`
settles it as one loop over the whole group (never as chained pairs), its members in the order their one-way
reads give (ties by name), on the vector of its coupled facets (those read through a `Coupled` edge inside it), by
quasi-Newton steps (`aicad.analysis.coupling`). It has converged when every coupled
value moved by no more than its facet's `tol`; the last sweep's values are published, each with a "coupled" input
naming the group, its sweeps and its residual. At `CAP` sweeps, or in a state a small push runs away from, it is
refused with `analysis-unconverged` naming the group, its last residuals and the worst value: a reader never
sees a half-solved value. The first sweep starts each coupled facet at its fallback's values where a fallback that
reads nothing is given (`temperature`: each part's service_temp), else at none.

A facet has one writer per entity. The analysis the design asked for (one plugin in scope) and those that stand ready
for any design (`standing`) share it, each at its own entities; two that write one entity are refused. Its fallback
gives the rest where the design asked for none. A total (`Facet.total`: heat) is every writer's added up.

Pure Python: never imports OCP or `aicad.kernel`."""
import hashlib
import heapq
import itertools
from collections.abc import Mapping
from contextlib import nullcontext
import math
from dataclasses import dataclass, replace

import numpy as np

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError, facet_named
from aicad.analysis import coupling, store as facet_store
from aicad.analysis.program import program_of
from aicad.analysis.plugin import Coupled, FacetValue, FacetView, SolvedOver, band_ok, carries_bands, finite, one_way, read_name, remembers, takes
from aicad.checks import Input
from aicad.core.part import solving

FIGURE = ""  # in `BandEnds`, where a facet's name is: what moves is a figure its writer names
CORNERS = 5  # bands whose every combination of ends is tried; what rests on more is doubted
STEPS = 8  # even: how many a band is read across in where nothing says which way it counts (`tried`)
CAP = 50  # sweeps a coupling group may take (assumed, spec §5 item 9)


@dataclass(frozen=True)
class OnlyGiven:
    """The writer of a facet nothing solves here and nothing stands in for: the case's givens are all it has."""

    facet: str
    version = 1
    reads = ()
    source = None

    @property
    def name(self) -> str:
        return f"given.{self.facet}"

    @property
    def writes(self) -> tuple:
        return (self.facet,)

    def solve(self, view) -> dict:
        return {self.facet: FacetValue({}, self.name)}


@dataclass(frozen=True)
class CouplingGroup:
    """A coupling group (spec §2.4): its `members` in sweep order, its `coupled` facets (read through a `Coupled`
    edge inside it, sorted) and each one's `seeds` (facet -> the fallback whose values the first sweep reads)."""

    members: tuple
    coupled: tuple
    seeds: Mapping

    @property
    def label(self) -> str:
        return " ⇄ ".join(p.name for p in self.members)

    @property
    def writes(self) -> tuple:
        """Every facet its members write."""
        return tuple(sorted({f for p in self.members for f in p.writes}))


@dataclass(frozen=True)
class Schedule:
    """The plugins to run, in `order`, and each facet's writers (`writers`: facet -> plugins, its fallback last); `groups` the
    coupling groups among them (each group's members are consecutive in `order`)."""

    order: tuple
    writers: Mapping
    groups: tuple = ()

    @property
    def names(self) -> tuple:
        return tuple(p.name for p in self.order)


def _where(plugin) -> str:
    return plugin.source or "aicad's own"


def _check_plugin(plugin) -> None:
    """A plugin's declaration is well-formed: a name, an int version, reads and writes of known facets, each written
    once. Else `bad-analysis` at its line."""
    def bad(why: str):
        return AnalysisError(f"plugin {plugin.name!r}: {why}", source=plugin.source, code="bad-analysis")

    if not isinstance(plugin.name, str) or not plugin.name:
        raise bad("its name is a non-empty string")
    if isinstance(plugin.version, bool) or not isinstance(plugin.version, int):
        raise bad("its version is an int")
    if not isinstance(plugin.reads, tuple) or not isinstance(plugin.writes, tuple):
        raise bad("reads and writes are tuples of facet names")
    for r in plugin.reads:
        if not isinstance(r, (str, Coupled)):
            raise bad(f"reads names facets (or Coupled(facet, why=)), got {r!r}")
        facet_named(read_name(r))
    for w in plugin.writes:
        if not isinstance(w, str):
            raise bad(f"writes names facets, got {w!r}")
        facet_named(w)
    if len(set(plugin.writes)) != len(plugin.writes):
        raise bad("it writes a facet twice")


def _writers(plugins) -> dict:
    """facet -> its writers among `plugins`; two of a facet that is no total is `facet-two-writers` naming both lines."""
    by_facet: dict = {}
    for p in plugins:
        for f in p.writes:
            by_facet.setdefault(f, []).append(p)
    for f in sorted(by_facet):
        found = sorted(by_facet[f], key=lambda p: p.name)
        if len(found) > 1 and not facet_named(f).total:
            a, b = found[:2]
            raise AnalysisError(f"{f}: two writers, {a.name} ({_where(a)}) and {b.name} ({_where(b)}): a facet has one "
                                f"writer in a run; keep one", source=b.source or a.source, code="facet-two-writers")
    return by_facet


def _sccs(nodes: list, edges: dict) -> list:
    """Tarjan's strongly connected components of `nodes` (names) over `edges` (name -> successor names), visited
    in name order, each component's names sorted."""
    index, low, on, stack, out = {}, {}, set(), [], []
    counter = [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in sorted(edges.get(v, ())):
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            out.append(sorted(comp))

    for v in sorted(nodes):
        if v not in index:
            visit(v)
    return out


def _cycle(comp: list, edges: dict) -> list:
    """A shortest cycle through `comp`'s first name over `edges` inside `comp`, as names, first repeated last."""
    start, inside = comp[0], set(comp)
    prev, todo, seen = {}, [start], {start}
    while todo:
        nxt = []
        for v in todo:
            for w in sorted(edges.get(v, ())):
                if w not in inside:
                    continue
                if w == start:
                    path = [v]
                    while path[-1] != start:
                        path.append(prev[path[-1]])
                    return [start, *reversed(path[:-1]), start] if v != start else [start, start]
                if w not in seen:
                    seen.add(w)
                    prev[w] = v
                    nxt.append(w)
        todo = nxt
    return [start, start]  # unreachable for a strongly connected component


def _is_loop(comp: list, edges: dict) -> bool:
    return len(comp) > 1 or comp[0] in edges.get(comp[0], ())


def schedule(plugins=(), *, wanted=(), fallbacks: Mapping | None = None, standing=(),
             given=()) -> Schedule:
    """The run for `wanted` (facet names) from `plugins` (the analyses in scope) and `fallbacks` (facet -> its
    fallback writer, used only where no plugin in scope writes it). Every plugin in scope is checked (one writer
    per facet) whether or not it is needed; the order holds only what the wanted facets need. `standing`: the
    analyses that apply to any design (the module docstring). `given`: the facets the case gives somewhere, each its own writer (`OnlyGiven`)
    where nothing else writes it."""
    plugins = tuple(plugins)
    fallbacks = dict(fallbacks or {})
    wanted = (wanted,) if isinstance(wanted, str) else tuple(wanted)
    standing = tuple(standing)
    for p in (*plugins, *standing, *fallbacks.values()):
        _check_plugin(p)
    names: dict = {}
    for p in sorted((*plugins, *standing), key=lambda p: (p.name, _where(p))):
        if p.name in names:
            first = names[p.name]
            raise AnalysisError(f"plugin {p.name}: asked for twice ({_where(first)} and {_where(p)}): ask once",
                                source=p.source, code="bad-analysis")
        names[p.name] = p
    for f, p in sorted(fallbacks.items(), key=lambda kv: kv[0]):
        if f not in p.writes or facet_named(f).fallback != p.name:
            raise AnalysisError(f"{p.name} is not {f}'s fallback ({facet_named(f).fallback or 'none'})",
                                code="bad-analysis")
        if p.name in names and names[p.name] != p:  # one that writes several facets is made for each of them
            raise AnalysisError(f"plugin {p.name} ({_where(names[p.name])}) has the name of {f}'s fallback: name it "
                                f"otherwise", source=names[p.name].source, code="bad-analysis")
        names[p.name] = p
    writers = _writers(plugins)

    def writing(f: str) -> tuple:
        asked, under = writers.get(f, []), [fallbacks[f]] if f in fallbacks else []
        if asked and not facet_named(f).total and not isinstance(asked[0], SolvedOver):
            under = []  # what it leaves out has no value: a stand-in's would read as the analysis's
        found = (*asked, *(p for p in standing if f in p.writes), *under)
        return found or ((OnlyGiven(f),) if f in given else ())

    chosen: dict = {}
    todo = [(f, None) for f in sorted(set(wanted))]
    while todo:
        f, reader = todo.pop()
        facet_named(f)
        if f in chosen:
            continue
        ws = writing(f)
        if not ws:
            by = f"{reader.name} reads {f}" if reader is not None else f"{f} is read"
            fb = facet_named(f).fallback
            raise AnalysisError(f"{by}; nothing writes it here" + (f" and its fallback ({fb}) was not given" if fb
                                                                   else " and it has no fallback"),
                                source=None if reader is None else reader.source, code="missing-input")
        chosen[f] = ws
        todo.extend((read_name(r), w) for w in ws for r in w.reads)
    selected = {p.name: p for ws in chosen.values() for p in ws}
    # an edge writer -> reader per facet read; `declared` keeps the Coupled ones
    edges: dict = {}
    undeclared: dict = {}
    for p in selected.values():
        for r in p.reads:
            for w in chosen[read_name(r)]:
                edges.setdefault(w.name, set()).add(p.name)
                if not isinstance(r, Coupled):
                    undeclared.setdefault(w.name, set()).add(p.name)
    comps = _sccs(list(selected), edges)
    groups: dict = {}  # a group's first name -> CouplingGroup
    for comp in comps:
        if not _is_loop(comp, edges):
            continue
        loops = [c for c in _sccs(comp, {v: undeclared.get(v, set()) & set(comp) for v in comp})
                 if _is_loop(c, undeclared)]
        if loops:
            cycle = _cycle(loops[0], undeclared)
            raise AnalysisError(f"analysis loop: {' -> '.join(cycle)}; declare the back edge with "
                                f"Coupled(facet, why=...) in its reads, or break it",
                                source=selected[cycle[0]].source, code="analysis-loop")
        groups[comp[0]] = _group(comp, selected, chosen, undeclared, fallbacks)
    # Kahn's order over the components (each group one node), ties by each one's first name
    comp_of = {n: comp[0] for comp in comps for n in comp}
    succ: dict = {}
    preds = {comp[0]: 0 for comp in comps}
    for v, ws in edges.items():
        for w in ws:
            a, b = comp_of[v], comp_of[w]
            if a != b and b not in succ.setdefault(a, set()):
                succ[a].add(b)
                preds[b] += 1
    ready = [n for n, k in preds.items() if k == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        n = heapq.heappop(ready)
        order.extend(groups[n].members if n in groups else (selected[n],))
        for w in succ.get(n, ()):
            preds[w] -= 1
            if preds[w] == 0:
                heapq.heappush(ready, w)
    return Schedule(tuple(order), chosen, tuple(groups[n] for n in sorted(groups)))


def _group(comp: list, selected: dict, chosen: dict, undeclared: dict, fallbacks: dict) -> CouplingGroup:
    """`comp` (a strongly connected component whose loops each pass a `Coupled` read) as a `CouplingGroup`: its members in the
    order of its one-way edges (a DAG inside it: an undeclared loop was refused), ties by name; its coupled facets,
    each with a `tol` over 0 (else `bad-analysis`: equality within a loop needs one); each one's seed, its fallback
    where that reads nothing."""
    inside = set(comp)
    preds = {n: 0 for n in comp}
    for v in comp:
        for w in undeclared.get(v, ()):
            if w in inside:
                preds[w] += 1
    ready = [n for n in comp if preds[n] == 0]
    heapq.heapify(ready)
    members = []
    while ready:
        n = heapq.heappop(ready)
        members.append(selected[n])
        for w in sorted(undeclared.get(n, ())):
            if w in inside:
                preds[w] -= 1
                if preds[w] == 0:
                    heapq.heappush(ready, w)
    coupled = sorted({r.facet for n in comp for r in selected[n].reads
                      if isinstance(r, Coupled) and any(w.name in inside for w in chosen[r.facet])})
    for f in coupled:
        if not facet_named(f).tol > 0:
            p = next(selected[n] for n in comp if any(isinstance(r, Coupled) and r.facet == f
                                                     for r in selected[n].reads))
            raise AnalysisError(f"{p.name} reads {f} Coupled, but {f} has no tolerance (tol=0): a coupling group "
                                f"converges when each coupled value moves by no more than its facet's tol; give the "
                                f"facet one", source=p.source, code="bad-analysis")
    seeds = {f: fallbacks[f] for f in coupled if f in fallbacks and not fallbacks[f].reads}
    return CouplingGroup(tuple(members), tuple(coupled), seeds)


def _digest(plugin, inputs: dict) -> str:
    h = hashlib.sha256(f"{plugin.name}\0{plugin.version}".encode())
    for f in sorted(inputs):
        h.update(f"\0{f}={facet_store.value_digest(inputs[f])}".encode())
    return h.hexdigest()


def run(plan: Schedule, backbone, store=None, *, plain: bool = False, given: Mapping | None = None, now=None,
        last: dict | None = None, bands: bool = True, ends: "BandEnds | None" = None, held: Mapping | None = None) -> dict:
    """Each plugin of `plan` solved in order on `backbone`: facet -> `FacetValue`. A plugin that writes other than
    its `writes`, a key the backbone does not have or a value that is not finite is `bad-analysis`.

    `given`: what the case gives, facet -> {key: (value, words)}: laid over what each writer wrote, so every later reader
    sees it; a plugin that `takes` the facet solves from it (`FacetView.given`), and one that solves the value itself
    refuses it (`bad-sim`).

    P4: with `store` (an `aicad.analysis.store.FacetStore`), a stored plugin whose key the store holds is replayed,
    not solved, and one solved is stored. Its key is made from its inputs' value digests, so one whose upstream
    re-solved to equal values still replays (early cutoff).

    P7: a coupling group (`plan.groups`) is settled as one loop over its members (`solve_group`), by quasi-Newton steps
    unless `plain` (repeated substitution: what the fuzz tests compare it to).

    **Bands** (`widened`): whatever reads a value with a band is solved again with it at each of its ends, a loop to its
    own settled state there, and its own band widened by how far it swings.

    `now` (a `plugin.TimeStep`) asks for the end of a step of time, not the settled state; nothing of it is stored. `last`,
    kept from one such run to the next, is where each solve starts from. Without `bands`, each value has its own writer's
    band alone, all read at `ends`, where given (`march`, which widens them over the whole of a time). `held`: facets that
    whatever reads them sees as they are here, not as their writer leaves them (a switch, over a step)."""
    ask = _Ask(plan, backbone, store if now is None and held is None else None, given or {},
               {"plain": plain, "now": now, "last": last, "held": held or {}})
    out: dict = {}
    wrote: dict = {}
    for u in _units(plan):
        if isinstance(u, CouplingGroup):
            got, mine = _group_solved(ask, u, out, wrote, ends)
            swings = _swings(u, out | got) if bands else []
            if swings:  # each member's own band moves the loop too, so it is counted there, not again on its value
                def moved(e: BandEnds) -> dict:
                    settled, own = _group_solved(ask, u, out, wrote, e)
                    return {("", f): bare(e.of(f, v)) for f, v in settled.items()} | {
                        (n, f): v for n, m in own.items() for f, v in m.items()}
                wide = spread({("", f): bare(v) for f, v in got.items()} | {(n, f): v for n, m in mine.items() for f, v in m.items()},
                              swings, moved)
                got = {f: wide["", f] for f in got}
                mine = {n: {f: wide[n, f] for f in m} for n, m in mine.items()}
            out |= got
            for name, own in mine.items():
                for f, value in own.items():
                    wrote.setdefault(f, {})[name] = value
        else:
            got, digest = _alone(ask, u, out, ends)
            got = spread(got, _swings(u, out) if bands else [], lambda e: _alone(ask, u, out, e)[0])
            _publish(u, got, digest, plan, out, backbone, ask.given, wrote)
    return out


@dataclass(frozen=True)
class _Ask:
    """What one run is of: its plan, backbone, store and givens, and `how` its solves are made."""

    plan: Schedule
    backbone: object
    store: object
    given: Mapping
    how: dict


def _units(plan: Schedule) -> list:
    """What is solved as one, in order: each plugin alone or a coupling group."""
    first = {g.members[0].name: g for g in plan.groups}
    inside = {p.name for g in plan.groups for p in g.members}
    return [first.get(p.name, p) for p in plan.order if p.name in first or p.name not in inside]


def _alone(ask: _Ask, p, out: dict, ends: "BandEnds | None" = None) -> tuple:
    """`(what p wrote, its digest)`, what it reads at `ends`."""
    read = {**out, **ask.how["held"]}
    if ends is not None:
        read |= {f: ends.of(f, read[f]) for f in map(read_name, p.reads)}
    return _solve_one(p, read, ask.backbone, ask.store, ask.given, ask.how["last"], ask.how["now"], ends)


@dataclass(frozen=True)
class BandEnds:
    """Which banded values are read where in their band: `moved`, `(facet, its entity or None for all, a place)`, the place 0
    at the low end, 0.5 at the value itself, 1 at the high end; or `(FIGURE, a writer's own figure, a place)`
    (`FacetValue.figures`)."""

    moved: tuple

    @property
    def leans(self) -> dict:
        """Each figure moved and its place (`FacetView.leaning`)."""
        return {name: end for f, name, end in self.moved if f == FIGURE}

    def of(self, facet: str, value: FacetValue) -> FacetValue:
        """`value` (of `facet`) with those moved at their places, a band no more."""
        at = {k: place for f, only, place in self.moved if f == facet for k in value.bands if only is None or k == only}
        if not at:
            return value
        form = facet_named(facet).form

        def there(k, place):
            end = value.bands[k][place > 0.5]
            if place in (0, 1):
                return end
            here, end, part = form.flat(value.values[k]), form.flat(end), abs(2 * place - 1)
            return form.like(value.values[k], [a + part * (b - a) for a, b in zip(here, end)])
        return replace(value, values={**value.values, **{k: there(k, place) for k, place in at.items()}},
                       bands={k: b for k, b in value.bands.items() if k not in at})


def _swings(unit, out: dict) -> list:
    """What moves apart from the rest of the banded values `unit` reads: its `BandEnds` at one end and at the other, where a
    plugin says which way it counts, for then those bound it; else at each place across it (`tried`).
    What a plugin says it only `rises` or only `falls` with moves together, each to the end that raises it, and a loop
    whose members only rise with one another as one; every other value on its own, for nothing says which way each one
    counts, and two moved together may cancel."""
    group = isinstance(unit, CouplingGroup)
    members = unit.members if group else (unit,)
    if group:
        inside = {f for f in unit.writes if out[f].bands}
        outer = {read_name(r) for p in members if not carries_bands(p) for r in p.reads}
        return round_swings(members, {f: tuple(out[f].bands) for f in sorted(inside | outer) if out[f].bands})
    if carries_bands(unit):
        return []
    rises, falls = one_way(unit)
    apart, together = [], [[], []]
    for f in map(read_name, unit.reads):
        if f in rises or f in falls:
            for end in (0, 1) if out[f].bands else ():
                together[end].append((f, None, end if f in rises else 1 - end))
        else:
            apart += [tried(f, k) for k in out[f].bands]
    return [*([tuple(BandEnds(tuple(t)) for t in together)] if together[0] else []), *apart]


def round_swings(members, banded: Mapping) -> list:
    """`_swings` of what goes round among `members`, in a loop or from one moment to the next: of `banded` (facet -> its
    entities with a band). All as one where each member only rises with what it reads; each facet as one where each only
    rises or only falls with it; else every value on its own."""
    ways = [(set(map(read_name, p.reads)) | set(remembers(p)), *one_way(p)) for p in members]
    if not banded:
        return []
    if all(reads <= rises for reads, rises, _ in ways):
        return [tuple(BandEnds(tuple((f, None, end) for f in banded)) for end in (0, 1))]
    if all(reads <= rises | falls for reads, rises, falls in ways):  # what rises and falls with one thing by two ways may turn
        return [tried(f, None) for f in banded]
    return [tried(f, k) for f, keys in banded.items() for k in keys]


def tried(f: str, only) -> tuple:
    """The swing of a band that nothing says the way of: read at even steps from its low end to its high, but at its value."""
    return tuple(BandEnds(((f, only, n / STEPS),)) for n in range(STEPS + 1) if 2 * n != STEPS)


def at_end(solve, ends: "BandEnds"):
    """What `solve(ends)` gives, or the words of why there is no answer there."""
    try:
        return solve(ends)
    except AnalysisError as err:
        return f"within the band of what it rests on there is no answer: {err.message}"


def spread(got: dict, swings: list, solve) -> dict:
    """What a unit wrote (`got`) with each band as wide as `solve(ends)` gives where what it rests on moves (`swings`): each
    alone, then all of them together (`corners`), for two errors may multiply."""
    swung = [[at_end(solve, ends) for ends in swing] for swing in swings]
    return widened(got, swung, [at_end(solve, ends) for ends in corners(swings)])


def corners(swings: list) -> list:
    """The `BandEnds` with every one of `swings` at an end, in each combination; none of more than `CORNERS` (`widened`)."""
    if not 2 <= len(swings) <= CORNERS:
        return []
    return [BandEnds(tuple(m for ends in way for m in ends.moved))
            for way in itertools.product(*((swing[0], swing[-1]) for swing in swings))]


def _spec(f):
    """The facet `f` names: its name, or `(whose, its name)`."""
    return facet_named(f if isinstance(f, str) else f[1])


def bare(value: FacetValue) -> FacetValue:
    """`value` with each band drawn in to the value itself: what it was is counted elsewhere."""
    return replace(value, bands={k: (value.values[k],) * 2 for k in value.bands})


def widened(got: dict, swung: list, together: list = (), judged: tuple | None = None,
            play: Mapping | None = None) -> dict:
    """What a unit wrote (`got`: facet -> `FacetValue`) with each band as wide as what it rests on moves it: `swung`, what
    it is at each place of each band alone, its ends first and last, and `together`, with all of them at an end at once in
    every combination. What is in between is allowed for (`_between`). A value is doubted that has no answer somewhere, that
    is beyond both of its ends, for how far it turns is not known, or that rests on
    too many bands for every combination to be tried: how far each moves it alone says nothing of what two do. `judged`: what says
    so of each of `swung` (`hidden`), None where another judges what is between its places (`march`): they alone count here.
    `play`: how far a value may be off without a word, `(facet, key)` -> each of its numbers, where that is over its `tol`."""
    judged = (hidden,) * len(swung) if judged is None else judged
    untried = len(swung) > 1 and not together
    said = (TRIED,) if any(len(at) > 2 for at in swung) else ()
    out = {}
    for f, value in got.items():
        form, slack = _spec(f).form, _spec(f).tol
        bands, doubts = dict(value.bands), dict(value.doubts)

        def flat(x) -> np.ndarray:
            return np.asarray(form.flat(x), float)

        for k, v in value.values.items():
            tried = [e if isinstance(e, str) else e.get(f) for e in (*itertools.chain(*swung), *together)]
            why = next((e for e in tried if isinstance(e, str)), None)
            if why is None and any(e is None or k not in e.values for e in tried):
                why = "it has no value somewhere in the band of what it rests on"
            if why is not None:
                doubts.setdefault(k, why)
                continue

            def reach(e) -> np.ndarray:
                return np.array([flat(x) for x in e.bands.get(k, (e.values[k],) * 2)])

            here, own = flat(v), reach(value)
            alone, beyond = np.zeros_like(own), np.zeros_like(own)
            for at, judge in zip(swung, judged):
                places = [reach(e[f]) for e in at]
                moved = np.array([own, *places]) - own
                alone += [np.minimum(moved[:, 0].min(axis=0), 0), np.maximum(moved[:, 1].max(axis=0), 0)]
                if judge is None:
                    continue
                half = len(places) // 2
                if half > 1:
                    beyond += _between(np.array([*places[:half], own, *places[half:]]))
                there = [flat(e[f].values[k]) for e in at]
                off = np.maximum(slack, (play or {}).get((f, k), 0.0))
                if why := judge(np.array([*there[:half], here, *there[half:]]), off):
                    doubts.setdefault(k, why)
            if together:
                ways = np.array([own, *(reach(e[f]) for e in together)])
                low, high = np.array([ways[:, 0].min(axis=0), ways[:, 1].max(axis=0)]) + beyond
            else:
                low, high = own + alone + beyond
            if untried:
                doubts.setdefault(k, f"it rests on {len(swung)} values that each have a band, too many to try together")
            if k in bands or (low < high).any():
                bands[k] = (form.like(v, low), form.like(v, high))
            for e in tried:
                if k in e.doubts:
                    doubts.setdefault(k, e.doubts[k])
        out[f] = replace(value, bands=bands, doubts=doubts, assumed=(*value.assumed, *said))
    return out


TRIED = Input("range", f"tried at {STEPS} even steps across each band that nothing says the way of, not proven: it holds if "
              f"nothing changes over twice as fast as in its longest step", "derived", "aicad.analysis.scheduler")
TURNS = "it turns within the band of what it rests on, so its ends do not bound it"
STEEP = "it changes too fast in one place within the band of what it rests on for its steps to show how far it goes"


def hidden(across: np.ndarray, slack: float, alike: tuple | None = None, end: int | None = None) -> str | None:
    """Why what a value is at places evenly `across` a band does not bound it: one is beyond both ends, or its longest step
    is over twice those beside it, so a finer look may find a longer one. Two places that are not `alike` (a history that
    switches once more than the other) may differ by a jump, which says nothing of what is between those that are: each run
    of places alike is judged by itself. `end`: only what is under both ends counts (0), or over them (1)."""
    alike = (0,) * len(across) if alike is None else alike
    slack = np.maximum(slack, 1e-9 * np.abs(across).max(axis=0))
    for _, run in itertools.groupby(range(len(across)), key=alike.__getitem__):
        run = across[list(run)]
        ends = run[[0, -1]]
        if (end != 1 and (run < ends.min(axis=0) - slack).any()) or (end != 0 and (run > ends.max(axis=0) + slack).any()):
            return TURNS
    if len(across) == 3:
        return None
    steps = np.abs(np.diff(across, axis=0))
    beside = np.maximum(np.vstack([steps[1:], steps[:1] * 0]), np.vstack([steps[:1] * 0, steps[:-1]]))
    within = np.array([a == b for a, b in itertools.pairwise(alike)])[:, None] * steps
    longest = within.argmax(axis=0)[None]
    long, near = np.take_along_axis(within, longest, 0), np.take_along_axis(beside, longest, 0)
    return STEEP if ((long > 2 * slack) & (long > 2 * near)).any() else None  # a step is off by as much as both its ends


def _between(places: np.ndarray) -> np.ndarray:
    """How far under its lowest and over its highest a value may be between the evenly spaced `places` it was worked out at
    (each its low and high there), if it changes nowhere more than twice as fast as from one of them to the next where it
    changes the most: from two places as high as each other it then climbs no further than that step, and comes back."""
    steps = np.abs(np.diff(places, axis=0)).max(axis=0)
    middles = (places[1:] + places[:-1]) / 2
    return np.array([np.minimum(middles[:, 0].min(axis=0) - steps[0] - places[:, 0].min(axis=0), 0),
                     np.maximum(middles[:, 1].max(axis=0) + steps[1] - places[:, 1].max(axis=0), 0)])


def _group_solved(ask: _Ask, group: "CouplingGroup", out: dict, wrote: dict, ends: BandEnds | None = None) -> tuple:
    """`(every facet its members write, what each member wrote itself)`: `solve_group`'s answer, or the one the store kept
    of the same members on the same inputs: what they read from outside, and what the case gives and others wrote of the
    facets they write."""
    store, given = ask.store, ask.given
    beside = {f"{f} by {name}": v for f in group.writes for name, v in wrote.get(f, {}).items()}
    beside |= {f"{f} given": _given_value(given, f) for f in {*group.writes, *(f for p in group.members for f in takes(p))}}
    key = None if store is None else store.group_key(group, out, beside, ask.backbone, None if ends is None else ends.moved)
    got = None if key is None else store.group(key)
    if store is not None:
        for p in group.members:
            facet_store.counted("solves" if got is None else "replays", p)
            (store.solved if got is None else store.replayed).append(p.name)
    if got is None:
        beside = {f: dict(by) for f, by in wrote.items()}
        settled = solve_group(group, ask.plan, out, ask.backbone, given=given, wrote=beside, ends=ends, **ask.how)
        got = [settled, *({f: beside[f][p.name] for f in p.writes if p.name in beside.get(f, {})} for p in group.members)]
        if key is not None:
            store.put_group(key, got)
    return got[0], {p.name: own for p, own in zip(group.members, got[1:])}


def _given_value(given: Mapping, f: str) -> FacetValue:
    return FacetValue({k: v for k, (v, _) in given.get(f, {}).items()}, "given")


def _solve_one(p, out: dict, backbone, store, given: Mapping, last: dict | None = None, now=None,
               ends: "BandEnds | None" = None) -> tuple:
    """`(written, digest)`: `p` solved (or replayed from `store`) on the facets in `out`. `last`, in a loop, keeps what
    each member wrote the sweep before."""
    inputs = {read_name(r): out[read_name(r)] for r in p.reads}
    inputs |= {f: _given_value(given, f) for f in takes(p) - set(inputs)}
    leans = {} if ends is None else ends.leans
    key = None if store is None or leans else store.key(p, inputs, backbone)

    def kept() -> dict | None:
        return None if key is None else store.get(key, p, inputs)

    def solved() -> dict:
        with solving(p.name):
            got = p.solve(FacetView(backbone, out, p, last=None if last is None else last.get(p.name), given=given,
                                    now=now, leans=leans))
        facet_store.counted("solves", p)
        if store is not None:
            store.solved.append(p.name)
        _check_written(p, got, backbone)
        if (program := program_of(p)) is not None:
            got = {f: replace(v, assumed=(*v.assumed, program.used())) for f, v in got.items()}
        if key is not None:
            store.put(key, p, got, inputs)
        return got

    got = kept()
    with nullcontext() if got is not None or key is None else store.alone(key):
        replay = kept() if got is None else got  # another check's process may have been at it, and have it by now
        got = solved() if replay is None else replay
    if replay is not None:
        facet_store.counted("replays", p)
        store.replayed.append(p.name)
    if last is not None:
        last[p.name] = got
    return got, "" if now is not None else _digest(p, inputs)  # a step on the way is kept nowhere


def _publish(p, got: dict, digest: str, plan: Schedule, out: dict, backbone, given: Mapping, wrote: dict) -> None:
    """What `p` wrote into `out`, with the facet's other writers' so far (`wrote`: facet -> {writer's name: value})."""
    for f in sorted(got):
        ws = plan.writers.get(f, (p,))
        if p not in ws:
            continue
        mine = wrote.setdefault(f, {})
        here = {k: v for k, v in given.get(f, {}).items() if backbone.has(k)}
        _not_solved(p, f, got[f], here)
        mine[p.name] = replace(_doubted(p, got[f], out), writer=p.name, inputs_digest=digest)
        out[f] = _laid(mine[p.name] if len(ws) == 1 else _together(f, [mine[w.name] for w in ws if w.name in mine],
                                                                   isinstance(ws[0], SolvedOver)),
                       here)


def _together(f: str, written: list, solved: bool) -> FacetValue:
    """One facet's value of its writers' (`written`, its fallback's last): added up for a total, else each at its own
    entities, the fallback's where no other has one. `solved`: the first is another solve's answer, which holds these."""
    spec, first = facet_named(f), written[0]
    said = " + ".join(v.writer for v in written if v.values) or first.writer
    out = replace(first, writer=said, values=dict(first.values), origins=dict(first.origins), bands=dict(first.bands),
                  doubts=dict(first.doubts), missing=dict(first.missing))
    for v in written[1:]:
        for k, value in v.values.items():
            if k not in out.values:
                out.values[k] = value
                out.origins[k] = v.origins.get(k, v.writer)
                if k in v.bands:
                    out.bands[k] = v.bands[k]
            elif solved:
                continue
            elif spec.total:
                if k in out.bands or k in v.bands:
                    out.bands[k] = tuple(_sum(spec, a, b) for a, b in zip(out.bands.get(k, (out.values[k],) * 2),
                                                                          v.bands.get(k, (value,) * 2)))
                out.values[k] = _sum(spec, out.values[k], value)
                out.origins[k] = f"{out.origins.get(k, first.writer)} + {v.origins.get(k, v.writer)}"
            elif v.writer != spec.fallback:
                raise AnalysisError(f"{f} of {k}: {v.writer} and {said.split(' + ')[0]} both solve it: a facet has one "
                                    f"writer for an entity", path=k.path, code="facet-two-writers")
            else:
                continue
            if k in v.doubts:
                out.doubts.setdefault(k, v.doubts[k])
        out.missing.update({k: why for k, why in v.missing.items() if k not in out.values})
        out = replace(out, assumed=(*out.assumed, *(a for a in v.assumed if a not in out.assumed)))
    for k in [k for k in out.missing if k in out.values]:
        del out.missing[k]
    return replace(out, inputs_digest=hashlib.sha256("\0".join(v.inputs_digest for v in written).encode()).hexdigest())


def _sum(spec, a, b):
    return spec.form.like(a, [x + y for x, y in zip(spec.form.flat(a), spec.form.flat(b))])


def _is_fallback(p, f: str) -> bool:
    return p.name == facet_named(f).fallback


def _doubted(p, value: FacetValue, out: dict) -> FacetValue:
    """`value` with what `p` read outside a model's range: a fallback's own entity's, another plugin's any (which of its
    values rest on it, only it knows)."""
    read = [(read_name(r), out[read_name(r)].doubts) for r in p.reads if out[read_name(r)].doubts]
    if not read:
        return value
    doubts = dict(value.doubts)
    for f, found in read:
        whole = not all(_is_fallback(p, w) for w in p.writes)
        for k in value.values:
            why = found.get(k) or (next(iter(found.values())) if whole else None)
            if why is not None:
                doubts.setdefault(k, f"it rests on {f}: {why}")
    return replace(value, doubts=doubts)


def _not_solved(p, f: str, value: FacetValue, here: Mapping) -> None:
    """Refuse what the case gives `here` of `f` where `p` solves it, unless `p` takes it as given or only stands in."""
    solved = sorted(k for k in here if k in value.values)
    if solved and not _is_fallback(p, f) and f not in takes(p):
        raise AnalysisError(f"{f} of {solved[0]} is given ({here[solved[0]][1]}) and {p.name} solves it: give what "
                            f"decides it instead, or leave the analysis out", path=solved[0].path, code="bad-sim")


def _laid(value: FacetValue, here: Mapping) -> FacetValue:
    """`value` with what the case gives `here` over it."""
    if not here:
        return value
    return replace(value, values={**value.values, **{k: v for k, (v, _) in here.items()}},
                   origins={**value.origins, **{k: said for k, (_, said) in here.items()}},
                   **{what: {k: x for k, x in kept.items() if k not in here}
                      for what, kept in (("bands", value.bands), ("doubts", value.doubts), ("missing", value.missing))})


def _diff_unit(f: str) -> str:
    unit = facet_named(f).unit
    return "K" if unit == "°C" else unit


def solve_group(group: CouplingGroup, plan: Schedule, out: dict, backbone, *, plain: bool = False,
                given: Mapping | None = None, wrote: dict | None = None, now=None, last: dict | None = None,
                ends: "BandEnds | None" = None, held: Mapping | None = None) -> dict:
    """`group` settled (spec §2.4, `aicad.analysis.coupling`): facet -> `FacetValue` for every facet its members write
    (as `run` publishes them), each with a "coupled" input; else `analysis-unconverged`. Its members are solved every
    sweep, never replayed one by one from the facet store (the settled group is, whole: `_group_solved`): a `Coupled`
    read's tolerance lookup would hand a sweep an earlier sweep's answer. Each is handed what it wrote the sweep before (`FacetView.last`), to start from. `ends`: which of the
    banded values its members read, from outside or of one another's, are at an end, so the loop settles there."""
    held = held or {}
    out = {**out, **held}
    out = out if ends is None else {f: ends.of(f, v) for f, v in out.items()}
    given, wrote = given or {}, {} if wrote is None else wrote
    x = {}
    for f in group.coupled:
        if f in held:
            x[f] = out[f]
            continue
        if now is not None and f in now.before:
            x[f] = now.before[f]
            continue
        seed = group.seeds.get(f)
        if seed is None:
            x[f] = FacetValue({}, "start")
            continue
        got = seed.solve(FacetView(backbone, out, seed))
        _check_written(seed, got, backbone)
        x[f] = _laid(got[f], {k: v for k, v in given.get(f, {}).items() if backbone.has(k)})
    last = {} if last is None else last  # each member's own last solution

    def sweep_on(x: dict) -> tuple:
        """`(every facet written, the coupled ones)` of one sweep on the coupled values `x`."""
        local, whole = {**out, **x}, {}
        for p in group.members:
            _publish(p, *_solve_one(p, local, backbone, None, given, last, now, ends), plan, local, backbone, given, wrote)
            for f in p.writes:
                if p in plan.writers.get(f, (p,)):
                    whole[f] = local[f]
                    if f in held:
                        local[f] = out[f]
                    elif ends is not None:
                        local[f] = ends.of(f, whole[f])
        return whole, {f: local[f] for f in group.coupled}

    history, moves = coupling.SweepHistory(), []
    at = coupling.FacetVector(x)
    for sweep in range(1, CAP + 1):
        whole, new = sweep_on(x)
        to = coupling.FacetVector(new)
        r, norm, worst = coupling.residual(at, to)
        moves.append((norm, worst))
        if r is None:
            history = coupling.SweepHistory()  # a value came or went: what was learnt is of another vector
        else:
            history.add(at.vector, to.vector)
        if norm <= 1.0:
            runaway = None if plain else _runaway(history, new, to, sweep_on)
            if runaway is not None:
                raise _unsettled(group, moves, f"it is diverging (a loop gain over 1, a runaway): pushed from the "
                                               f"state where its members agree, it goes {runaway:.3g} times as far")
            f, k, d = worst if worst is not None else (group.coupled[0], None, 0.0)
            nothing = "" if worst is not None else ", nothing coupled to solve"
            said = Input("coupled", f"{group.label}: {sweep} sweep{'s' if sweep > 1 else ''}, residual "
                                    f"{abs(d):.2g}{_diff_unit(f)} (tol {facet_named(f).tol:g}){nothing}", "derived",
                         "substitution over the group" if plain else
                         "interface quasi-Newton over the group (aicad help analyses)")
            return {f: replace(whole[f], assumed=(*whole[f].assumed, said)) for f in sorted(whole)}
        if r is None:
            x = new
        else:
            x = coupling.shifted(new, to, to.vector if plain else history.step())
        at = coupling.FacetVector(x)
    raise _unsettled(group, moves, f"it was still moving at the cap of {CAP} sweeps")


def _runaway(history, settled: dict, layout, sweep_on) -> float | None:
    """How many times as far a push comes back from the `settled` state, where that is over 1 (measured by one more
    sweep, and only where the sweeps so far say it may be); else None."""
    gain, way = history.gain()
    if gain < coupling.SUSPECT:
        return None
    push = coupling.PUSH * way
    _, answer = sweep_on(coupling.shifted(settled, layout, layout.vector + push))
    answer = coupling.FacetVector(answer)
    if answer.named != layout.named:
        return None
    back = coupling.came_back(push, answer.vector - layout.vector)
    return back if back > 1.0 else None


def _unsettled(group: CouplingGroup, moves: list, why: str) -> AnalysisError:
    f, k, d = moves[-1][1]
    last = ", ".join(f"{abs(m[1][2]):.3g}" if not math.isinf(m[1][2]) else "none" for m in moves[-3:])
    return AnalysisError(f"coupling group {group.label}: not converged after {len(moves)} sweeps: {why}; the last "
                         f"residuals {last} {_diff_unit(f)}, the largest at {f}[{k.path}] (tol {facet_named(f).tol:g}): "
                         f"no value of the group is used; weaken the loop (less heat, a larger conductor, more "
                         f"cooling) or read the facet one way", path=k.path, source=group.members[0].source,
                         code="analysis-unconverged")


def _check_written(p, got, backbone) -> None:
    if not isinstance(got, dict) or set(got) != set(p.writes):
        raise AnalysisError(f"plugin {p.name} wrote {sorted(got) if isinstance(got, dict) else got!r}, not its "
                            f"writes {sorted(p.writes)}", source=p.source, code="bad-analysis")
    for f in sorted(got):
        value = got[f]
        if not isinstance(value, FacetValue):
            raise AnalysisError(f"plugin {p.name}: {f} is a FacetValue, got {type(value).__name__}",
                                source=p.source, code="bad-analysis")
        spec = facet_named(f)
        if not isinstance(value.values, Mapping):
            raise AnalysisError(f"plugin {p.name}: {f}'s values are a mapping of entity keys to values, got "
                                f"{type(value.values).__name__}", source=p.source, code="bad-analysis")
        for k, v in value.values.items():
            if not isinstance(k, EntityKey) or k.kind not in spec.per or not backbone.has(k):
                raise AnalysisError(f"plugin {p.name}: {f}[{k}] is no {'/'.join(spec.per)} of the model",
                                    source=p.source, code="bad-analysis")
            if not finite(v, spec.form):
                raise AnalysisError(f"plugin {p.name}: {f}[{k}] = {v!r} is not a finite {spec.form.name} in "
                                    f"{spec.unit}", source=p.source, code="bad-analysis")
        if not isinstance(value.bands, Mapping):
            raise AnalysisError(f"plugin {p.name}: {f}'s bands are a mapping of entity keys to (low, high), got "
                                f"{type(value.bands).__name__}", source=p.source, code="bad-analysis")
        for k, band in value.bands.items():
            if not isinstance(k, EntityKey) or k.kind not in spec.per or not backbone.has(k):
                raise AnalysisError(f"plugin {p.name}: {f}'s band for {k} is no {'/'.join(spec.per)} of the model",
                                    source=p.source, code="bad-analysis")
            if not band_ok(band, spec.form):
                raise AnalysisError(f"plugin {p.name}: {f}'s band for {k} = {band!r} is not a (low, high) pair of "
                                    f"finite {spec.form.name} values in {spec.unit}, low first (at each place: a "
                                    f"vec3's on each axis)",
                                    source=p.source, code="bad-analysis")
