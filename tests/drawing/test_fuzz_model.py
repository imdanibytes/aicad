"""M9 fuzz (spec §16, Principle 3): the drawing model's canonical order does not depend on the input's: a shuffled,
reversed or duplicated list of primitives gives the same `View2D`; every sample of a primitive lies in its box."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.drawing.model import KINDS, Arc, Poly, Seg, View2D, box_of, samples

coord = st.floats(-500, 500, allow_nan=False).map(lambda x: round(x, 3))
point = st.tuples(coord, coord)
kind = st.sampled_from(KINDS)
seg = st.builds(Seg, point, point, kind).filter(lambda s: s.a != s.b)
arc = st.builds(lambda c, r, a0, sweep, k: Arc(c, r, a0, a0 + sweep, k), point, st.floats(0.1, 100).map(
    lambda x: round(x, 3)), st.floats(-720, 720).map(lambda x: round(x, 3)), st.floats(1, 360).map(
    lambda x: round(x, 3)), kind)
poly = st.builds(Poly, st.lists(point, min_size=2, max_size=6).map(tuple), kind)
prims = st.lists(st.one_of(seg, arc, poly), min_size=1, max_size=20)


def _flip(p):
    if isinstance(p, Seg):
        return Seg(p.b, p.a, p.kind)
    if isinstance(p, Poly):
        return Poly(p.points[::-1], p.kind)
    return Arc(p.c, p.r, p.a0 + 360, p.a1 + 360, p.kind)


@given(prims, st.randoms(use_true_random=False))
def test_the_order_is_canonical(ps, rnd):
    other = [_flip(p) for p in ps] + ps[: len(ps) // 2]
    rnd.shuffle(other)
    assert View2D.of("v", ps) == View2D.of("v", other)


@given(prims)
def test_samples_lie_in_the_box(ps):
    v = View2D.of("v", ps)
    x0, y0, x1, y1 = v.box
    for p in v.prims:
        for q in samples(p, 25):
            assert x0 - 1e-5 <= q[0] <= x1 + 1e-5 and y0 - 1e-5 <= q[1] <= y1 + 1e-5
    assert box_of(v.prims) == v.box


near = st.tuples(st.integers(-3, 3), st.integers(-3, 3)).map(lambda t: (1 + t[0] * 1e-5, 2 + t[1] * 1e-5))
close = st.lists(st.builds(Seg, st.just((0.0, 0.0)), near, kind), min_size=2, max_size=8)


@given(close, st.randoms(use_true_random=False))
def test_ties_at_the_key_place_are_ordered_in_full(ps, rnd):
    """Segments whose keys tie at 1e-4mm but differ at 1e-6mm: one order still, whatever the input's."""
    other = list(ps)
    rnd.shuffle(other)
    assert View2D.of("v", ps) == View2D.of("v", other)
