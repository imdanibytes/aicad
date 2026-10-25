"""Fuzz M6c's box culling (spec §6, §11): on random boxes (on a coarse grid, so many touch, and degenerate ones of
zero thickness, with gaps or a tolerance, strict or not, negative tolerances included) the sort-and-sweep
`overlapping_pairs` returns exactly the pairs the double loop does, in its order, one set against itself and two
sets; `bnd_meeting` is `not IsOut` on OCCT `Bnd_Box`es with gaps; the exploded view's `_meeting` is its `_meet`
double loop. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given
from hypothesis import strategies as st
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Pnt

from aicad.kernel import boxes as B
from aicad.kernel import exploded as X

# coordinates on a 0.25 grid (touching boxes are common) or anywhere; sizes zero (degenerate) or not
coord = st.one_of(st.integers(-8, 8).map(lambda k: k * 0.25), st.floats(-3, 3, allow_nan=False))
size = st.one_of(st.just(0.0), st.integers(1, 8).map(lambda k: k * 0.25), st.floats(0, 3, allow_nan=False))


@st.composite
def box(draw):
    lo = [draw(coord) for _ in range(3)]
    return tuple(lo) + tuple(c + draw(size) for c in lo)


boxes = st.lists(box(), max_size=30)
tols = st.one_of(st.just(0.0), st.sampled_from([0.25, 1e-9, -0.25, -1e-9]), st.floats(-1, 1, allow_nan=False))
gaps = st.one_of(st.just(0.0), st.sampled_from([0.125, 1e-7]), st.floats(0, 0.5, allow_nan=False))


@given(boxes, tols, st.booleans())
def test_the_sweep_is_the_double_loop_on_one_set(rows, tol, strict):
    assert B.overlapping_pairs(rows, None, tol, strict=strict) == B.double_loop(rows, None, tol, strict=strict)


@given(boxes, boxes, tols, st.booleans())
def test_the_sweep_is_the_double_loop_on_two_sets(a, b, tol, strict):
    assert B.overlapping_pairs(a, b, tol, strict=strict) == B.double_loop(a, b, tol, strict=strict)


@given(st.data(), boxes, boxes, st.booleans())
def test_the_sweep_is_the_double_loop_with_gaps(data, a, b, same):
    ga = data.draw(st.lists(gaps, min_size=len(a), max_size=len(a)))
    if same:
        assert B.overlapping_pairs(a, gaps_a=ga) == B.double_loop(a, gaps_a=ga)
    else:
        gb = data.draw(st.lists(gaps, min_size=len(b), max_size=len(b)))
        assert B.overlapping_pairs(a, b, gaps_a=ga, gaps_b=gb) == B.double_loop(a, b, gaps_a=ga, gaps_b=gb)


def _bnd(row, gap):
    b = Bnd_Box(gp_Pnt(*row[:3]), gp_Pnt(*row[3:]))
    b.SetGap(gap)
    return b


@given(st.data(), boxes, boxes, st.booleans())
def test_bnd_meeting_is_not_isout(data, a, b, same):
    xs = [_bnd(r, data.draw(gaps)) for r in a]
    ys = xs if same else [_bnd(r, data.draw(gaps)) for r in b]
    ref = [(i, j) for i, x in enumerate(xs) for j, y in enumerate(ys) if (not same or i < j) and not x.IsOut(y)]
    few = B._FEW
    try:
        B._FEW = 0  # the sweep, however few the pairs
        assert (B.bnd_meeting(xs) if same else B.bnd_meeting(xs, ys)) == ref
    finally:
        B._FEW = few


@given(st.lists(st.one_of(st.none(), box().map(lambda r: (r[:3], r[3:]))), max_size=30))
def test_exploded_meeting_is_its_meet_double_loop(bounds):
    ref = [(i, j) for i in range(len(bounds)) for j in range(i + 1, len(bounds)) if X._meet(bounds[i], bounds[j])]
    assert X._meeting(bounds) == ref
