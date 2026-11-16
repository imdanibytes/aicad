"""The scheduler (analysis layer spec §2.4, research R§1 OpenMDAO's auto_order, R§5.4): from the plugins in scope and
the facets a reader wants, pick each facet's one writer (a plugin in scope, else the facet's fallback), add the
writers of their reads transitively, find the strongly connected components (Tarjan), and order them
topologically, ties broken by plugin name, never by listing order. A loop is refused with `analysis-loop` naming
it, unless every back edge in it is declared `Coupled` (a coupling group: solved by P7, refused until then);
two writers of one facet with `facet-two-writers` naming both lines.

Pure Python: never imports OCP or `aicad.kernel`."""
import hashlib
import heapq
from collections.abc import Mapping
from dataclasses import dataclass, replace

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError, facet_named
from aicad.analysis import store as facet_store
from aicad.analysis.plugin import Coupled, FacetValue, FacetView, band_ok, finite, read_name


@dataclass(frozen=True)
class Schedule:
    """The plugins to run, in `order`, and each facet's chosen writer (`writers`: facet -> plugin)."""

    order: tuple
    writers: Mapping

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
    for comp in _sccs(list(selected), edges):
        if not _is_loop(comp, edges):
            continue
        loops = [c for c in _sccs(comp, {v: undeclared.get(v, set()) & set(comp) for v in comp})
                 if _is_loop(c, undeclared)]
        if loops:
            cycle = _cycle(loops[0], undeclared)
            raise AnalysisError(f"analysis loop: {' -> '.join(cycle)}; declare the back edge with "
                                f"Coupled(facet, why=...) in its reads, or break it",
                                source=selected[cycle[0]].source, code="analysis-loop")
        raise AnalysisError(f"coupling group {' <-> '.join(comp)}: declared Coupled, but coupled groups are not solved "
                            f"yet; read the facet one way", source=selected[comp[0]].source, code="analysis-loop")
    # Kahn's order, ties by name
    preds = {n: 0 for n in selected}
    for v, ws in edges.items():
        for w in ws:
            preds[w] += 1
    ready = [n for n, k in preds.items() if k == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        n = heapq.heappop(ready)
        order.append(selected[n])
        for w in edges.get(n, ()):
            preds[w] -= 1
            if preds[w] == 0:
                heapq.heappush(ready, w)
    return Schedule(tuple(order), chosen)


def _digest(plugin, inputs: dict) -> str:
    h = hashlib.sha256(f"{plugin.name}\0{plugin.version}".encode())
    for f in sorted(inputs):
        h.update(f"\0{f}".encode())
        for k in sorted(inputs[f].values):
            h.update(f"\0{k.kind}:{k.path}={inputs[f].values[k]!r}".encode())
    return h.hexdigest()


def run(plan: Schedule, backbone, store=None) -> dict:
    """Each plugin of `plan` solved in order on `backbone`: facet -> `FacetValue`. A plugin that writes other than
    its `writes`, a key the backbone does not have or a value that is not finite is `bad-analysis`.

    P4: with `store` (an `aicad.analysis.store.FacetStore`), a stored plugin whose key the store holds is replayed,
    not solved, and one solved is stored. Its key is made from its inputs' value digests, so one whose upstream
    re-solved to equal values still replays (early cutoff)."""
    out: dict = {}
    for p in plan.order:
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
        digest = _digest(p, inputs)
        for f in sorted(got):
            if plan.writers.get(f, p) is p:
                out[f] = replace(got[f], writer=p.name, inputs_digest=digest)
    return out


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
