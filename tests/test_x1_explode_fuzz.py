"""Fuzzing X1's exploded-view offsets (`aicad.explode`, spec §7) over random assembly trees: up to three levels, each
assembly's plan a random fitting order of its children along axis directions (so equal directions are common) or
none, a plan that passed or not, flexible children, sub-assemblies at signed-permutation world rotations, and a
random `depth`:

- factor 0 gives zero offsets everywhere;
- offsets scale linearly with the factor;
- the first-fitted part of each exploded level never moves relative to its assembly;
- every moved part's offset at its own level has a non-negative component along its own way off, in world terms;
- a part removed after another along the same direction (fitted before it) is never offset further than it;
- a shuffled input order of the same nodes (as a list, or as a mapping) gives the same result."""
import itertools

from hypothesis import given
from hypothesis import strategies as st

from aicad.explode import SAME_DIRECTION, ExplodeNode, ExplodeStep, offsets

AXES = [(1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, -1.0),
        (0.6, 0.0, 0.8)]
ROTATIONS = [tuple(tuple(float(s[i]) if p[i] == j else 0.0 for j in range(3)) for i in range(3))
             for p in itertools.permutations(range(3)) for s in itertools.product((1, -1), repeat=3)]


@st.composite
def trees(draw, path="r", level=1):
    """Most levels pass and move parts: 2-5 children, a passing plan nine times in ten, directions from a few axes
    with +x and +z favoured (so same-direction pairs are common), None one time in fifteen, sometimes an "already
    off" part (direction None, a later moving step's companion, as `build_order.try_off` records it), and above the
    third level a sub-assembly one child in two. At the ci size about 21 of 25 examples move parts, 18 have a
    same-direction pair and 11 a moved sub-assembly."""
    n = draw(st.integers(2, 5))
    names = [f"p{i}" for i in range(n)]
    subs = [nm for nm in names if level < 3 and draw(st.booleans())]
    order = draw(st.permutations(names))
    flexible = tuple(nm for nm in names if nm not in subs and draw(st.integers(0, 7)) == 0)
    ways = st.sampled_from([None] + [AXES[0]] * 4 + [AXES[4]] * 4 + AXES[1:4] + AXES[5:])  # +x and +z favoured
    rows = [[nm, [], draw(ways), draw(st.one_of(st.sampled_from([0.0, 5.0, 10.0]), st.floats(0, 100)))]
            for nm in order]
    for i, row in enumerate(rows[1:], 1):
        later = [r for r in rows[i + 1:] if r[2] is not None]
        if row[2] is None and later and draw(st.booleans()):
            draw(st.sampled_from(later))[1].append(row[0])
    steps = tuple(ExplodeStep(nm, tuple(comps), way, travel) for nm, comps, way, travel in rows)
    has_plan = draw(st.integers(0, 9)) > 0
    node = ExplodeNode(path, rotation=draw(st.sampled_from(ROTATIONS)), steps=steps if has_plan else (),
                       passed=draw(st.integers(0, 9)) > 0, has_plan=has_plan, children=tuple(names), flexible=flexible)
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


@given(trees(), depths)
def test_the_stack_order_holds(nodes, depth):
    for n, rel in _levels(nodes, depth):
        flexible = set(n.flexible)
        steps = [s for s in n.steps if s.direction is not None and s.part not in flexible]
        for i, a in enumerate(steps):  # a fitted before b: removed after it
            for b in steps[i + 1:]:
                if all(abs(x - y) <= SAME_DIRECTION for x, y in zip(a.direction, b.direction)):
                    w = _rot(n.rotation, a.direction)
                    assert _dot(rel[a.part], w) <= _dot(rel[b.part], w) + 1e-9


@given(trees(), depths, st.randoms(use_true_random=False))
def test_shuffled_input_gives_the_same_result(nodes, depth, rnd):
    want = offsets(nodes, 1.5, depth)
    shuffled = list(nodes)
    rnd.shuffle(shuffled)
    assert offsets(shuffled, 1.5, depth) == want
    assert offsets({n.path: n for n in shuffled}, 1.5, depth) == want
