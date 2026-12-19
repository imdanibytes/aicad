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


@settings(deadline=None)
@given(relations())
def test_the_plan_is_the_plain_greedy_ones(rel):
    """Memo, lazy and the scan in tie order change only how often the step runs, never the plan: it is the greedy
    one that runs every step each round and takes the least by the tie-break."""
    kids, blocks, vols, supports = rel
    found, _ = _run(kids, blocks, vols, supports)
    off, plain = set(), []
    while len(off) < len(kids):
        free = [k for k in kids if k not in off and blocks[k] <= off]
        if not free:
            break
        pick = min(free, key=lambda k: (k in supports, vols[k], k))  # `_run`'s tie-break
        plain.append(pick)
        off.add(pick)
    assert [k for k, _, _ in found.off] == plain, (found.off, plain)


def test_a_part_the_tie_break_puts_later_is_not_stepped_while_an_earlier_one_comes_off():
    """Three free parts: each is stepped once, when it is the next off (the support last), never before: a step that
    passes but is not taken is a sweep wasted (the router's rails slid 500mm along their bed in the first round, and
    came off last)."""
    kids, blocks = ["a", "b", "s"], {"a": frozenset(), "b": frozenset(), "s": frozenset()}
    found, log = _run(kids, blocks, {"a": 1, "b": 2, "s": 1}, {"s"})
    assert [k for k, _, _ in found.off] == ["a", "b", "s"]
    assert [k for k, _ in log] == ["a", "b", "s"] and found.calls == 3, log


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


# --- the sweep: its first obstacle, every pair advanced together (the cost of a failing step) -------------------------

AXES = ((1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, -1.0))
small = st.tuples(st.tuples(st.integers(-12, 12), st.integers(-12, 12), st.integers(-12, 12)),
                  st.tuples(st.integers(2, 10), st.integers(2, 10), st.integers(2, 10)), st.booleans())


def _bodies(boxes, tag):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    from aicad.kernel import states

    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir

    out = []
    for i, (corner, size, *drilled) in enumerate(boxes):
        shape = BRepPrimAPI_MakeBox(gp_Pnt(*map(float, corner)), *map(float, size)).Shape()
        if drilled and drilled[0]:  # a hole down its middle: walls a sweep across them steps past where they touch
            axis = gp_Ax2(gp_Pnt(corner[0] + size[0] / 2, corner[1] + size[1] / 2, corner[2] - 1.0), gp_Dir(0, 0, 1))
            hole = BRepPrimAPI_MakeCylinder(axis, min(size[0], size[1]) / 4, size[2] + 2.0).Shape()
            shape = BRepAlgoAPI_Cut(shape, hole).Shape()
        out.append(states._Body(f"{tag}{i}", None, shape, states._box(shape)))
    return out


def _whole(mover, other, d, length):
    """`states._travel` as it was before its walk could stop and go on (d829bdf): every pair walked to its end."""
    from OCP.Bnd import Bnd_Box
    from OCP.TopLoc import TopLoc_Location

    from aicad.kernel import states

    swept = Bnd_Box()
    swept.Add(mover.box)
    swept.Add(mover.box.Transformed(states._shift(d, length)))
    if swept.IsOut(other.box):
        return None
    front, back = mover.facing(d, 1), other.facing(d, -1)
    if not front or not back:
        return None
    start, t, steps = None, 0.0, 0
    while t < length:
        gap = states._gap(front, back, d, t)
        if gap > states.TOUCH:
            t += gap
            continue
        if start is None:
            start = states._overlap(mover.shape, other.shape)
        t = min(t + states.STEP, length)
        steps += 1
        if states._overlap(mover.shape.Moved(TopLoc_Location(states._shift(d, t))), other.shape) > \
                start + states.BLOCK or steps > states.STEPS:
            return t
    return None


def _first(movers, others, d, length):
    """The sweep's answer as each pair's whole travel gives it: the least, the earliest pair on a tie."""
    from aicad.kernel import states

    first = None
    for m in movers:
        for o in others:
            hit = _whole(m, o, d, length)
            assert hit == states._travel(m, o, d, length)
            if hit is not None and (first is None or hit < first[0]):
                first = (hit, m.key, o.key)
    return first


@settings(deadline=None, max_examples=40 if settings.default.max_examples <= 25 else settings.default.max_examples)
@given(st.lists(small, min_size=1, max_size=2), st.lists(small, min_size=1, max_size=4), st.sampled_from(AXES),
       st.integers(1, 30))
def test_the_sweeps_first_obstacle_is_each_pairs_least_travel(movers, others, d, length):
    """Integer boxes, some drilled, touch often (a face on a face, a hole's wall on another's), so the stepped sweep is
    exercised as much as the gap's."""
    from aicad.kernel import states

    ms, os_ = _bodies(movers, "m"), _bodies(others, "o")
    hit = states._sweep(ms, os_, d, float(length))
    want = _first(ms, os_, d, float(length))
    assert (None if hit is None else (hit[0], hit[1].key, hit[2].key)) == want


def _drilled(corner, size, xs, r=2.0):
    """A box with holes of radius `r` down through it at each x of `xs` (y 0): their walls are faces a sweep along x
    steps past where they touch another's (a rail's holes over its bed's taps)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from aicad.kernel import states

    shape = BRepPrimAPI_MakeBox(gp_Pnt(*map(float, corner)), *map(float, size)).Shape()
    for x in xs:
        hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(float(x), 0.0, corner[2] - 1.0), gp_Dir(0.0, 0.0, 1.0)), r,
                                        size[2] + 2.0).Shape()
        shape = BRepAlgoAPI_Cut(shape, hole).Shape()
    return states._Body(f"{corner}", None, shape, states._box(shape))


def test_a_near_obstacle_ends_the_sweep_of_a_far_sliding_pair(monkeypatch):
    """A drilled block sliding along a drilled 200mm floor (its holes over the floor's, their walls touching: the sweep
    steps and cuts), a wall 1mm ahead: the floor's pair is stepped only as far as the wall, not to its own end (the
    cost of a failing step was every pair swept to its end)."""
    from aicad.kernel import states

    cuts = []
    overlap = states._overlap
    monkeypatch.setattr(states, "_overlap", lambda a, b: cuts.append(1) or overlap(a, b))
    floor = _drilled((0, -10, -5), (200, 20, 5), range(10, 200, 10))
    block = _drilled((5, -5, 0), (10, 10, 5), [10])
    [wall] = _bodies([((16, -10, 0), (5, 20, 10))], "o")
    alone = states._sweep([block], [floor], (1.0, 0.0, 0.0), 180.0)
    assert alone is None and len(cuts) > 40, (alone, len(cuts))  # the floor's pair alone: stepped all along
    cuts.clear()
    hit = states._sweep([block], [floor, wall], (1.0, 0.0, 0.0), 180.0)
    assert hit is not None and hit[2] is wall and 1.0 <= hit[0] <= 1.0 + states.STEP + 1e-6, hit
    assert len(cuts) < 20, len(cuts)
