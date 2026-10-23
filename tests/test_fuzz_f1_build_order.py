"""Fuzzing F1's greedy plan (`kernel.build_order.plan_greedy`, Task 9) with a stub step and no geometry, over random
blocking relations "a blocks b" (b comes off only once every a blocking it is off), cyclic or not:

- the plan finds an order exactly when the relation is acyclic over the children;
- every part was free when it came off (each of its blockers off before it);
- memo and lazy: the steps run, less the picks run again because what was off had changed, are at most n + the sum
  of the blockers (each part tested once, then once more for each of its blockers that comes off); with the picks
  run again, at most 2n + that;
- the same relation gives the same plan twice (ties are settled);
- support-first: a part marked as a support never comes off while a free part that is not a support remains;
- `order=` (a build order) is kept where it can be: the parts listed come off latest-listed first, and where it
  cannot, the plan says where it breaks (`broken`), never a plan that drops it."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.kernel.build_order import Try, plan_greedy


@st.composite
def relations(draw, acyclic=None):
    n = draw(st.integers(1, 8))
    kids = [f"p{i}" for i in range(n)]
    pairs = draw(st.sets(st.tuples(st.integers(0, n - 1), st.integers(0, n - 1)), max_size=n * 2))
    if acyclic is True:  # a DAG: blockers come earlier in a random ranking
        rank = draw(st.permutations(list(range(n))))
        pairs = {(a, b) for a, b in pairs if rank[a] < rank[b]}
    blocks = {k: frozenset(kids[a] for a, b in pairs if kids[b] == k and a != b) for k in kids}
    vols = {k: draw(st.integers(1, 5)) for k in kids}
    supports = {k for k in kids if draw(st.booleans())}
    return kids, blocks, vols, supports


def _acyclic(kids, blocks) -> bool:
    seen, done = set(), set()

    def visit(k) -> bool:
        if k in done:
            return True
        if k in seen:
            return False
        seen.add(k)
        ok = all(visit(b) for b in blocks[k])
        done.add(k)
        return ok

    return all(visit(k) for k in kids)


def _run(kids, blocks, vols, supports, order=()):
    log = []

    def step(k, left):
        missing = tuple(sorted(blocks[k] - left))
        log.append((k, left))
        return Try(not missing, frozenset([k]), "free" if not missing else "blocked", missing)

    def tie(k, remaining):
        return (k in supports, vols[k])

    return plan_greedy(kids, step, tie, order), log


@settings(deadline=None)
@given(relations())
def test_an_order_exactly_when_acyclic_each_part_free_and_the_calls_bounded(rel):
    kids, blocks, vols, supports = rel
    found, _ = _run(kids, blocks, vols, supports)
    assert (found.stuck is None) == _acyclic(kids, blocks), (blocks, found)
    off = set()
    for k, r, comps in found.off:
        assert blocks[k] <= off, (k, blocks[k], off)
        assert comps == []
        off.add(k)
    edges = sum(len(b) for b in blocks.values())
    assert found.calls - found.reruns <= len(kids) + edges, (found.calls, found.reruns, len(kids), edges)
    assert found.calls <= 2 * len(kids) + edges
    assert found.breaks == 0  # the stub is monotone


@settings(deadline=None)
@given(relations())
def test_the_same_relation_gives_the_same_plan(rel):
    a, _ = _run(*rel)
    b, _ = _run(*rel)
    assert [k for k, _, _ in a.off] == [k for k, _, _ in b.off]
    assert (a.stuck is None) == (b.stuck is None)


@settings(deadline=None)
@given(relations(acyclic=True))
def test_support_first(rel):
    kids, blocks, vols, supports = rel
    found, _ = _run(kids, blocks, vols, supports)
    assert found.stuck is None
    off = set()
    for k, _, _ in found.off:
        if k in supports:
            free = [j for j in kids if j not in off and j != k and j not in supports and blocks[j] <= off]
            assert not free, (k, free)
        off.add(k)


@settings(deadline=None)
@given(relations(acyclic=True), st.data())
def test_order_is_kept_or_broken_where_it_breaks(rel, data):
    kids, blocks, vols, supports = rel
    order = data.draw(st.lists(st.sampled_from(kids), unique=True, max_size=len(kids)))
    found, _ = _run(kids, blocks, vols, supports, order)
    assert found.stuck is None
    if found.broken is None:
        took = [k for k, _, _ in found.off if k in order]
        assert took == list(reversed(order)), (order, took)
        assert _keepable(kids, blocks, order)
    else:
        i, part, previous, r = found.broken
        assert order[i] == part and (previous == (order[i - 1] if i else None)) and not r.ok
        assert not _keepable(kids, blocks, order), (order, blocks)  # broken only where no disassembly keeps it


def _keepable(kids, blocks, order) -> bool:
    """Whether some disassembly takes every part off with `order`'s parts latest-listed first (a search of every
    set of parts off)."""
    seen = set()

    def go(off: frozenset) -> bool:
        if len(off) == len(kids):
            return True
        if off in seen:
            return False
        seen.add(off)
        nxt = next((k for k in reversed(order) if k not in off), None)
        return any(go(off | {k}) for k in kids if k not in off and blocks[k] <= off and (k not in order or k == nxt))

    return go(frozenset())
