"""The scheduler (analysis layer spec §2.4, research R§1 OpenMDAO's auto_order, R§5.4): from the plugins in scope and
the facets a reader wants, pick each facet's one writer (a plugin in scope, else the facet's fallback), add the
writers of their reads transitively, find the strongly connected components (Tarjan), and order them
topologically, ties broken by plugin name, never by listing order. A loop is refused with `analysis-loop` naming
it, unless every back edge in it is declared `Coupled`; two writers of one facet with `facet-two-writers` naming both
lines.

A strongly connected component whose loops all pass a `Coupled` read is a **coupling group** (P7, spec §2.4): `run`
solves it as one Gauss-Seidel over the whole group (never as chained pairs), its members in the order their one-way
reads give (ties by name), on the vector of its coupled facets (those read through a `Coupled` edge inside it), each
sweep's step relaxed by Aitken's factor (ω₀ = `OMEGA0`, clamped to `OMEGA`). It has converged when every coupled
value moved by no more than its facet's `tol`; the last sweep's values are published, each with a "coupled" input
naming the group, its sweeps and its residual. At `CAP` sweeps, or when the residual grows on `GROWING` sweeps in a
row, it is refused with `analysis-unconverged` naming the group, its last residuals and the worst value: a reader never
sees a half-solved value. The first sweep starts each coupled facet at its fallback's values where a fallback that
reads nothing is given (`temperature`: each part's service_temp), else at none.

Pure Python: never imports OCP or `aicad.kernel`."""
import hashlib
import heapq
from collections.abc import Mapping
import math
from dataclasses import dataclass, replace

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError, facet_named
from aicad.analysis import store as facet_store
from aicad.analysis.plugin import Coupled, FacetValue, FacetView, band_ok, finite, read_name
from aicad.checks import Input

CAP = 50  # sweeps a coupling group may take (assumed, spec §5 item 9)
GROWING = 3  # sweeps in a row whose residual grows: diverging, stopped early
OMEGA0 = 0.5  # Aitken's first relaxation factor (assumed)
OMEGA = (0.05, 1.0)  # its clamp: never past a full step, so a runaway (loop gain over 1) is reported, not "solved"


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


@dataclass(frozen=True)
class Schedule:
    """The plugins to run, in `order`, and each facet's chosen writer (`writers`: facet -> plugin); `groups` the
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
    """facet -> its one writer among `plugins`; two is `facet-two-writers` naming both lines."""
    by_facet: dict = {}
    for p in plugins:
        for f in p.writes:
            by_facet.setdefault(f, []).append(p)
    for f in sorted(by_facet):
        found = sorted(by_facet[f], key=lambda p: p.name)
        if len(found) > 1:
            a, b = found[:2]
            raise AnalysisError(f"{f}: two writers, {a.name} ({_where(a)}) and {b.name} ({_where(b)}): a facet has one "
                                f"writer in a run; keep one", source=b.source or a.source, code="facet-two-writers")
    return {f: ps[0] for f, ps in by_facet.items()}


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


def schedule(plugins=(), *, wanted=(), fallbacks: Mapping | None = None) -> Schedule:
    """The run for `wanted` (facet names) from `plugins` (the analyses in scope) and `fallbacks` (facet -> its
    fallback writer, used only where no plugin in scope writes it). Every plugin in scope is checked (one writer
    per facet) whether or not it is needed; the order holds only what the wanted facets need."""
    plugins = tuple(plugins)
    fallbacks = dict(fallbacks or {})
    wanted = (wanted,) if isinstance(wanted, str) else tuple(wanted)
    for p in (*plugins, *fallbacks.values()):
        _check_plugin(p)
    names: dict = {}
    for p in sorted(plugins, key=lambda p: (p.name, _where(p))):
        if p.name in names:
            first = names[p.name]
            raise AnalysisError(f"plugin {p.name}: asked for twice ({_where(first)} and {_where(p)}): ask once",
                                source=p.source, code="bad-analysis")
        names[p.name] = p
    for f, p in sorted(fallbacks.items(), key=lambda kv: kv[0]):
        if f not in p.writes or facet_named(f).fallback != p.name:
            raise AnalysisError(f"{p.name} is not {f}'s fallback ({facet_named(f).fallback or 'none'})",
                                code="bad-analysis")
        if p.name in names and names[p.name] is not p:
            raise AnalysisError(f"plugin {p.name} ({_where(names[p.name])}) has the name of {f}'s fallback: name it "
                                f"otherwise", source=names[p.name].source, code="bad-analysis")
        names[p.name] = p
    writers = _writers(plugins)
    chosen: dict = {}
    todo = [(f, None) for f in sorted(set(wanted))]
    while todo:
        f, reader = todo.pop()
        facet_named(f)
        if f in chosen:
            continue
        w = writers.get(f) or fallbacks.get(f)
        if w is None:
            by = f"{reader.name} reads {f}" if reader is not None else f"{f} is read"
            fb = facet_named(f).fallback
            raise AnalysisError(f"{by}; nothing writes it here" + (f" and its fallback ({fb}) was not given" if fb
                                                                   else " and it has no fallback"),
                                source=None if reader is None else reader.source, code="missing-input")
        chosen[f] = w
        todo.extend((read_name(r), w) for r in w.reads)
    selected = {p.name: p for p in chosen.values()}
    # an edge writer -> reader per facet read; `declared` keeps the Coupled ones
    edges: dict = {}
    undeclared: dict = {}
    for p in selected.values():
        for r in p.reads:
            w = chosen[read_name(r)]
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
                      if isinstance(r, Coupled) and chosen[r.facet].name in inside})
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
        h.update(f"\0{f}".encode())
        for k in sorted(inputs[f].values):
            h.update(f"\0{k.kind}:{k.path}={inputs[f].values[k]!r}".encode())
    return h.hexdigest()


def run(plan: Schedule, backbone, store=None, *, aitken: bool = True) -> dict:
    """Each plugin of `plan` solved in order on `backbone`: facet -> `FacetValue`. A plugin that writes other than
    its `writes`, a key the backbone does not have or a value that is not finite is `bad-analysis`.

    P4: with `store` (an `aicad.analysis.store.FacetStore`), a stored plugin whose key the store holds is replayed,
    not solved, and one solved is stored. Its key is made from its inputs' value digests, so one whose upstream
    re-solved to equal values still replays (early cutoff).

    P7: a coupling group (`plan.groups`) is solved as one Gauss-Seidel over its members (`solve_group`), with
    Aitken's relaxation unless `aitken` is False (plain Gauss-Seidel: what the fuzz tests compare it to)."""
    out: dict = {}
    first = {g.members[0].name: g for g in plan.groups}
    inside = {p.name for g in plan.groups for p in g.members}
    for p in plan.order:
        if p.name in first:
            out.update(solve_group(first[p.name], plan, out, backbone, aitken=aitken))
        elif p.name not in inside:
            _publish(p, *_solve_one(p, out, backbone, store), plan, out)
    return out


def _solve_one(p, out: dict, backbone, store) -> tuple:
    """`(written, digest)`: `p` solved (or replayed from `store`) on the facets in `out`."""
    inputs = {read_name(r): out[read_name(r)] for r in p.reads}
    key = None if store is None else store.key(p, inputs, backbone)
    got = None if key is None else store.get(key, p, inputs)
    if got is not None:
        facet_store.counted("replays", p)
        store.replayed.append(p.name)
    else:
        got = p.solve(FacetView(backbone, out, p))
        facet_store.counted("solves", p)
        if store is not None:
            store.solved.append(p.name)
        _check_written(p, got, backbone)
        if key is not None:
            store.put(key, p, got, inputs)
    return got, _digest(p, inputs)


def _publish(p, got: dict, digest: str, plan: Schedule, out: dict) -> None:
    for f in sorted(got):
        if plan.writers.get(f, p) is p:
            out[f] = replace(got[f], writer=p.name, inputs_digest=digest)


def _numbers(value: FacetValue, shape) -> dict:
    """key -> its value's numbers (`Shape.flat`)."""
    return {k: shape.flat(v) for k, v in value.values.items()}


def _step(x: FacetValue, new: FacetValue, shape, omega: float) -> FacetValue:
    """`new` relaxed toward from `x`: each value `x + ω·(new − x)` (a key `x` has not: `new`'s), each band moved with
    its value (so it still holds it)."""
    values, bands = dict(new.values), dict(new.bands)
    for k, v in new.values.items():
        if k not in x.values:
            continue
        a, b = shape.flat(x.values[k]), shape.flat(v)
        moved = [ai + omega * (bi - ai) for ai, bi in zip(a, b)]
        values[k] = shape.unflat(moved)
        if k in new.bands:
            lo, hi = (shape.flat(e) for e in new.bands[k])
            shift = [m - bi for m, bi in zip(moved, b)]
            bands[k] = (shape.unflat([e + d for e, d in zip(lo, shift)]), shape.unflat([e + d for e, d in zip(hi, shift)]))
    return replace(new, values=values, bands=bands)


def _residual(x: dict, new: dict) -> tuple:
    """`(r, norm, worst)`: each coupled number's move `new − x` by `(facet, key, index)` (inf where only one of them has
    a value: a key come or gone), the largest move over its facet's `tol`, and that one's `(facet, key, move)`."""
    r, norm, worst = {}, 0.0, None
    for f in sorted(new):
        spec = facet_named(f)
        shape, tol = spec.form, spec.tol
        was, now = _numbers(x[f], shape), _numbers(new[f], shape)
        for k in sorted({*was, *now}, key=str):
            both = k in was and k in now
            for i, b in enumerate(now.get(k) or was[k]):
                d = b - was[k][i] if both else math.inf
                r[(f, k, i)] = d
                if abs(d) / tol > norm or worst is None:
                    norm, worst = max(norm, abs(d) / tol), (f, k, d)
    return r, norm, worst


def _aitken(omega: float, r_prev: dict, r: dict) -> float:
    """Aitken's next factor (spec §2.4): −ω·(r_prev·(r − r_prev))/|r − r_prev|², clamped to `OMEGA`; `OMEGA0` again
    where the two residuals are not over the same numbers (a value came or went) or did not change."""
    if set(r) != set(r_prev) or any(math.isinf(v) for v in (*r.values(), *r_prev.values())):
        return OMEGA0
    dr = {k: r[k] - r_prev[k] for k in r}
    den = sum(d * d for d in dr.values())
    if den == 0:
        return OMEGA0
    w = -omega * sum(r_prev[k] * dr[k] for k in r) / den
    return min(max(w, OMEGA[0]), OMEGA[1])


def _diff_unit(f: str) -> str:
    unit = facet_named(f).unit
    return "K" if unit == "°C" else unit


def solve_group(group: CouplingGroup, plan: Schedule, out: dict, backbone, *, aitken: bool = True) -> dict:
    """`group` solved (spec §2.4): facet -> `FacetValue` for every facet its members write (as `run` publishes
    them), each with a "coupled" input; else `analysis-unconverged`. Its members are solved every sweep, never
    replayed from the facet store: a `Coupled` read's tolerance lookup would hand a sweep an earlier sweep's answer."""
    x = {}
    for f in group.coupled:
        seed = group.seeds.get(f)
        if seed is None:
            x[f] = FacetValue({}, "start")
            continue
        got = seed.solve(FacetView(backbone, out, seed))
        _check_written(seed, got, backbone)
        x[f] = got[f]
    omega, r_prev, history = OMEGA0, None, []
    for sweep in range(1, CAP + 1):
        local = {**out, **x}
        for p in group.members:
            _publish(p, *_solve_one(p, local, backbone, None), plan, local)
        new = {f: local[f] for f in group.coupled}
        r, norm, worst = _residual(x, new)
        history.append((norm, worst))
        if norm <= 1.0:
            f, k, d = worst if worst is not None else (group.coupled[0], None, 0.0)
            nothing = "" if worst is not None else ", nothing coupled to solve"
            said = Input("coupled", f"{group.label}: {sweep} sweep{'s' if sweep > 1 else ''}, residual "
                                    f"{abs(d):.2g}{_diff_unit(f)} (tol {facet_named(f).tol:g}){nothing}", "derived",
                         "Gauss-Seidel over the group with Aitken relaxation (aicad help analyses)" if aitken else
                         "Gauss-Seidel over the group")
            written = {f for p in group.members for f in p.writes if plan.writers.get(f, p) is p}
            return {f: replace(local[f], assumed=(*local[f].assumed, said)) for f in sorted(written)}
        growing = len(history) > GROWING and all(history[-i][0] > history[-i - 1][0] for i in range(1, GROWING + 1))
        if growing:
            break
        omega = (OMEGA0 if r_prev is None else _aitken(omega, r_prev, r)) if aitken else 1.0
        x = {f: _step(x[f], new[f], facet_named(f).form, omega) for f in group.coupled}
        r_prev = r
    f, k, d = history[-1][1]
    last = ", ".join(f"{abs(h[1][2]):.3g}" if not math.isinf(h[1][2]) else "none" for h in history[-3:])
    why = (f"its residual grew on {GROWING} sweeps in a row (diverging: a loop gain over 1, a runaway)" if growing
           else f"it was still moving at the cap of {CAP} sweeps")
    raise AnalysisError(f"coupling group {group.label}: not converged after {len(history)} sweeps: {why}; the last "
                        f"residuals {last} {_diff_unit(f)}, the largest at {f}[{k.path}] (tol {facet_named(f).tol:g}): "
                        f"no value of the group is used; weaken the loop (less heat, a larger conductor, more cooling) "
                        f"or read the facet one way", path=k.path, source=group.members[0].source,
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
