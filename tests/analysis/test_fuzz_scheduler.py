"""P1 fuzz (analysis layer spec §4 row P1): on random plugin graphs the scheduler gives one writer per facet or a
refusal (`facet-two-writers` naming both writers and their lines, `missing-input`, `analysis-loop`), each the one
an independent reading of the graph predicts; any permutation of the listing gives the same order and values; and
an undeclared cycle is refused, naming a real cycle.

    uv run pytest tests/analysis/test_fuzz_scheduler.py --hypothesis-profile=fuzz
"""
from contextlib import contextmanager
from dataclasses import dataclass
from typing import ClassVar

import pytest
from hypothesis import given, strategies as st

from aicad.analysis import FACETS, AnalysisError, Backbone, Facet, FacetValue, PartKey, run, schedule

NAMES = [f"f{i}" for i in range(6)]
BONE = Backbone({"part": [PartKey("r.a"), PartKey("r.b"), PartKey("r.c")]})


@contextmanager
def _facets():
    """Six scratch facets in the registry for the test's length."""
    added = [n for n in NAMES if n not in FACETS]
    for n in added:
        FACETS[n] = Facet(n, ("part",), "1")
    try:
        yield
    finally:
        for n in added:
            FACETS.pop(n, None)


@dataclass(frozen=True)
class Node:
    name: str
    reads: tuple
    writes: tuple
    k: float
    source: str
    version: ClassVar[int] = 1

    def solve(self, view):
        parts = view.entities("part")
        base = {p: sum(view.read(r).values[p] for r in self.reads) for p in parts}
        return {f: FacetValue({p: base[p] * 0.5 + self.k for p in parts}, self.name) for f in self.writes}


@st.composite
def graphs(draw):
    n = draw(st.integers(1, 6))
    names = draw(st.lists(st.sampled_from([f"p{i}" for i in range(9)]), min_size=n, max_size=n, unique=True))
    out = []
    for i, name in enumerate(names):
        writes = tuple(draw(st.lists(st.sampled_from(NAMES), min_size=1, max_size=2, unique=True)))
        reads = tuple(draw(st.lists(st.sampled_from(NAMES), max_size=3, unique=True)))
        out.append(Node(name, reads, writes, draw(st.integers(-5, 5)) * 1.0, f"case.py:{10 + i}"))
    return out


def _predict(nodes) -> str | None:
    """The refusal an independent reading predicts: two writers, then a read nothing writes, then a cycle."""
    writers: dict = {}
    for p in nodes:
        for f in p.writes:
            writers.setdefault(f, []).append(p)
    if any(len(ws) > 1 for ws in writers.values()):
        return "facet-two-writers"
    if any(r not in writers for p in nodes for r in p.reads):
        return "missing-input"
    edges = {p.name: {q.name for q in nodes if any(r in p.writes for r in q.reads)} for p in nodes}
    return "analysis-loop" if _cyclic(edges) else None


def _cyclic(edges) -> bool:
    state: dict = {}

    def visit(v) -> bool:
        state[v] = 1
        for w in edges[v]:
            if state.get(w) == 1 or (w not in state and visit(w)):
                return True
        state[v] = 2
        return False

    return any(v not in state and visit(v) for v in edges)


def _wanted(nodes) -> list:
    return sorted({f for p in nodes for f in (*p.reads, *p.writes)})


@given(graphs())
def test_one_writer_per_facet_or_the_predicted_refusal(nodes):
    with _facets():
        want = _predict(nodes)
        try:
            plan = schedule(nodes, wanted=_wanted(nodes))
        except AnalysisError as err:
            assert err.code == want, (err.code, want, err.message)
            if err.code == "facet-two-writers":
                f = err.message.split(":")[0]
                both = sorted((p for p in nodes if f in p.writes), key=lambda p: p.name)[:2]
                assert all(f"{p.name} ({p.source})" in err.message for p in both), err.message
            if err.code == "analysis-loop":
                cycle = err.message.split(": ")[1].split(";")[0].split(" -> ")
                by = {p.name: p for p in nodes}
                assert cycle[0] == cycle[-1]
                for a, b in zip(cycle, cycle[1:]):  # each step is an edge: a writes what b reads
                    assert set(by[a].writes) & set(by[b].reads), (a, b, err.message)
            return
        assert want is None, (want, [p.name for p in plan.order])
        for f, (w,) in plan.writers.items():
            assert [p for p in nodes if f in p.writes] == [w]
        seen = set()
        for p in plan.order:
            assert all(plan.writers[r][0].name in seen for r in p.reads)
            seen.add(p.name)


@given(graphs(), st.randoms(use_true_random=False))
def test_any_listing_gives_the_same_order_and_values(nodes, rnd):
    with _facets():
        if _predict(nodes) is not None:
            return
        first = schedule(nodes, wanted=_wanted(nodes))
        values = run(first, BONE)
        shuffled = list(nodes)
        rnd.shuffle(shuffled)
        again = schedule(shuffled, wanted=list(reversed(_wanted(nodes))))
        assert again.names == first.names
        other = run(again, BONE)
        assert {f: (v.values, v.writer, v.inputs_digest) for f, v in other.items()} == \
            {f: (v.values, v.writer, v.inputs_digest) for f, v in values.items()}


@given(st.integers(1, 5), st.lists(st.sampled_from([f"q{i}" for i in range(9)]), min_size=5, max_size=5, unique=True),
       st.randoms(use_true_random=False))
def test_an_undeclared_cycle_is_refused_naming_it(k, names, rnd):
    with _facets():
        ring = [Node(names[i], (NAMES[(i - 1) % k],), (NAMES[i],), 1.0, f"case.py:{i}") for i in range(k)]
        rnd.shuffle(ring)
        try:
            schedule(ring, wanted=[NAMES[0]])
        except AnalysisError as err:
            assert err.code == "analysis-loop"
            named = err.message.split(": ")[1].split(";")[0].split(" -> ")
            assert sorted(set(named)) == sorted(names[:k]) and named[0] == named[-1] == min(names[:k])
        else:
            pytest.fail("an undeclared cycle was scheduled")
