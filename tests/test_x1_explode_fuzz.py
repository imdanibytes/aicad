"""Fuzzing X1's exploded-view offsets (`aicad.explode`, spec §7) over random assembly trees: up to three levels, each
assembly's plan a random fitting order of its children along axis directions (so equal directions are common) or
none, a plan that passed or not, flexible children, sub-assemblies at signed-permutation world rotations, and a
random `depth`:

- factor 0 gives zero offsets everywhere;
- offsets scale linearly with the factor;
- the first-fitted part of each exploded level never moves relative to its assembly;
- every moved part's offset at its own level has a non-negative component along its own way off, in world terms;
- a co-base (a later step resting on nothing fitted before it, supports `()`, and passing nothing) stays put;
- a part goes at least its own `c` further, along its way off, than a moving support (whichever way it went, unless
  against the part's own way) or a passed part going the same way, and exactly its own `c` along its way with none
  (`c`: its shown distance, raised to clear each part it passes and a gap);
- parts on the base alone (the feet under a plate), or a foot as step 1 and the other feet co-bases, sit level: not a
  staircase;
- a shuffled input order of the same nodes (as a list, or as a mapping) gives the same result."""
import itertools

from hypothesis import given
from hypothesis import strategies as st

from aicad.explode import SAME_DIRECTION, ExplodeNode, ExplodeStep, gap, offsets, shown

AXES = [(1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, -1.0),
        (0.6, 0.0, 0.8)]
ROTATIONS = [tuple(tuple(float(s[i]) if p[i] == j else 0.0 for j in range(3)) for i in range(3))
             for p in itertools.permutations(range(3)) for s in itertools.product((1, -1), repeat=3)]


@st.composite
def trees(draw, path="r", level=1):
    """Most levels pass and move parts: 2-5 children, a passing plan nine times in ten, directions from a few axes
    with +x and +z favoured (so same-direction pairs are common), None one time in fifteen, sometimes an "already
    off" part (direction None, a later moving step's companion, as `build_order.try_off` records it), and above the
    third level a sub-assembly one child in two. Each step's supports are None (unknown), `()` (a co-base) or up to
    three of the names fitted before it (or "ghost", which no step names); its passes None or up to two earlier names
    with a clearing distance; its extent None or a size, and the node's size None or one up to 3m, so every cut of
    the shown distance is reached."""
    n = draw(st.integers(2, 5))
    names = [f"p{i}" for i in range(n)]
    subs = [nm for nm in names if level < 3 and draw(st.booleans())]
    order = draw(st.permutations(names))
    flexible = tuple(nm for nm in names if nm not in subs and draw(st.integers(0, 7)) == 0)
    ways = st.sampled_from([None] + [AXES[0]] * 4 + [AXES[4]] * 4 + AXES[1:4] + AXES[5:])  # +x and +z favoured
    rows = [[nm, [], draw(ways), draw(st.one_of(st.sampled_from([0.0, 5.0, 10.0]), st.floats(0, 600))),
             draw(st.one_of(st.none(), st.just(()), st.lists(st.sampled_from(order[:i] + ["ghost"]), min_size=1,
                                                             max_size=3, unique=True).map(tuple))) if i else (),
             draw(st.one_of(st.none(), st.sampled_from([5.0, 40.0]), st.floats(0, 500))),
             draw(st.one_of(st.none(), st.lists(st.tuples(st.sampled_from(order[:i] + ["ghost"]), st.floats(0, 300)),
                                                max_size=2).map(tuple))) if i else None]
            for i, nm in enumerate(order)]
    for i, row in enumerate(rows[1:], 1):
        later = [r for r in rows[i + 1:] if r[2] is not None]
        if row[2] is None and later and draw(st.booleans()):
            draw(st.sampled_from(later))[1].append(row[0])
    steps = tuple(ExplodeStep(nm, tuple(comps), way, travel, ups, extent, by)
                  for nm, comps, way, travel, ups, extent, by in rows)
    has_plan = draw(st.integers(0, 9)) > 0
    node = ExplodeNode(path, rotation=draw(st.sampled_from(ROTATIONS)), steps=steps if has_plan else (),
                       passed=draw(st.integers(0, 9)) > 0, has_plan=has_plan, children=tuple(names), flexible=flexible,
                       size=draw(st.one_of(st.none(), st.floats(0, 3000))))
    out = [node]
    for s in subs:
        out += draw(trees(f"{path}.{s}", level + 1))
    return out


depths = st.sampled_from([None, 1, 2, 3])


def _rot(r, v):
    return tuple(sum(r[i][j] * v[j] for j in range(3)) for i in range(3))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _levels(nodes, depth):
    """The exploded levels with a passing plan: (node, {child: offset relative to the node, in world terms})."""
    off, _ = offsets(nodes, 1.0, depth)
    for n in nodes:
        level = n.path.count(".") + 1
        if (depth is not None and level > depth) or not n.has_plan or not n.passed or not n.steps:
            continue
        yield n, {c: _sub(off[f"{n.path}.{c}"], off[n.path]) for c in n.children}


@given(trees(), depths)
def test_factor_zero_moves_nothing(nodes, depth):
    off, _ = offsets(nodes, 0.0, depth)
    assert all(v == (0.0, 0.0, 0.0) for v in off.values())


@given(trees(), depths, st.floats(0, 10, allow_nan=False))
def test_offsets_scale_linearly_with_the_factor(nodes, depth, f):
    one, s1 = offsets(nodes, 1.0, depth)
    many, s2 = offsets(nodes, f, depth)
    assert s1 == s2 and one.keys() == many.keys()
    for p, v in one.items():
        assert all(abs(f * a - b) <= 1e-9 * max(1.0, f) for a, b in zip(v, many[p]))


@given(trees(), depths)
def test_the_first_fitted_part_never_moves(nodes, depth):
    for n, rel in _levels(nodes, depth):
        assert rel[n.steps[0].part] == (0.0, 0.0, 0.0)


@given(trees(), depths)
def test_moved_parts_go_along_their_own_way_off(nodes, depth):
    for n, rel in _levels(nodes, depth):
        for s in n.steps[1:]:
            if s.direction is not None:
                for c in (s.part, *s.companions):
                    assert _dot(rel[c], _rot(n.rotation, s.direction)) >= -1e-9


def _moving(n):
    flexible = set(n.flexible)
    return [s for s in n.steps[1:] if s.direction is not None and s.part not in flexible]


def _same(a, b):
    return all(abs(x - y) <= SAME_DIRECTION for x, y in zip(a, b))


def _co_base(s):
    return s.supports == () and not s.passes


def _own(n):
    """The moving steps whose part's offset is its own (a name goes with the last-fitted moving step naming it)."""
    moving = _moving(n)
    last = {}
    for s in moving:
        for c in (s.part, *s.companions):
            last[c] = s
    return moving, {id(s) for s in moving if last.get(s.part) is s}


@given(trees(), depths)
def test_a_co_base_stays_put(nodes, depth):
    for n, rel in _levels(nodes, depth):
        moving, own = _own(n)
        for s in moving:
            if _co_base(s) and id(s) in own:
                assert rel[s.part] == (0.0, 0.0, 0.0)


@given(trees(), depths)
def test_never_closer_than_a_support_by_its_own_distance(nodes, depth):
    for n, rel in _levels(nodes, depth):
        moving, own = _own(n)
        for i, b in enumerate(moving):
            if id(b) not in own or _co_base(b):
                continue
            c = max([shown(b.travel, b.extent, n.size)] + [clr + gap(n.size) for _, clr in b.passes or ()])
            w = _rot(n.rotation, b.direction)
            d_b = _dot(rel[b.part], w)
            eps = 1e-9 * max(1.0, abs(d_b), *(abs(x) for x in rel[b.part]))
            passed = {nm for nm, _ in b.passes or ()}
            ridden = [a for a in moving[:i] if not _co_base(a) and (
                (set(b.supports or ()) & {a.part, *a.companions} and _dot(rel[a.part], w) >= -1e-9)
                or (passed & {a.part, *a.companions} and _same(a.direction, b.direction)))]
            assert d_b >= c - eps
            for a in ridden:
                if id(a) in own:
                    assert d_b >= _dot(rel[a.part], w) + c - eps
            if not ridden:
                assert all(abs(x - c * y) <= eps for x, y in zip(rel[b.part], w))


@given(st.integers(2, 6), st.floats(0, 600), st.one_of(st.none(), st.floats(0, 500)),
       st.one_of(st.none(), st.floats(0, 3000)), st.sampled_from(AXES), st.sampled_from(ROTATIONS))
def test_parts_on_the_base_alone_sit_level(k, travel, extent, size, way, rot):
    feet = tuple(ExplodeStep(f"f{i}", direction=way, travel=travel, supports=("base",), extent=extent)
                 for i in range(k))
    node = ExplodeNode("a", rotation=rot, size=size, steps=(ExplodeStep("base", direction=way, travel=9.0), *feet))
    off, _ = offsets([node])
    want = _rot(rot, tuple(c * shown(travel, extent, size) for c in way))
    for i in range(k):
        assert all(abs(x - y) <= 1e-9 * max(1.0, travel) for x, y in zip(off[f"a.f{i}"], want))


@given(st.integers(2, 6), st.floats(0, 600), st.sampled_from(AXES), st.sampled_from(ROTATIONS))
def test_a_foot_as_step_one_and_its_co_bases_sit_level(k, travel, way, rot):
    feet = tuple(ExplodeStep(f"f{i}", direction=way, travel=travel, supports=()) for i in range(1, k))
    top = ExplodeStep("top", direction=way, travel=travel, supports=tuple(f"f{i}" for i in range(k)))
    off, _ = offsets([ExplodeNode("a", rotation=rot, steps=(ExplodeStep("f0", direction=way, travel=travel), *feet,
                                                             top))])
    assert {off[f"a.f{i}"] for i in range(k)} == {(0.0, 0.0, 0.0)}
    assert all(abs(x - y) <= 1e-9 * max(1.0, travel) for x, y in zip(off["a.top"], _rot(rot, tuple(c * travel
                                                                                                 for c in way))))


@given(trees(), depths, st.randoms(use_true_random=False))
def test_shuffled_input_gives_the_same_result(nodes, depth, rnd):
    want = offsets(nodes, 1.5, depth)
    shuffled = list(nodes)
    rnd.shuffle(shuffled)
    assert offsets(shuffled, 1.5, depth) == want
    assert offsets({n.path: n for n in shuffled}, 1.5, depth) == want
