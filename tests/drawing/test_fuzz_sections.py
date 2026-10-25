"""M9 fuzz (spec §16): the hatch lines of a random section lie inside its outer loop and cross no hole; every
primitive a detail clips lies inside its circle."""
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.drawing import clip, hatch
from aicad.drawing.model import Arc, Hatch, Poly, Seg, samples

coord = st.floats(-50, 50, allow_nan=False).map(lambda x: round(x, 3))
point = st.tuples(coord, coord)


@st.composite
def faces(draw):
    """A random convex-or-not star polygon about the origin and up to three round holes well inside it."""
    n = draw(st.integers(3, 9))
    radii = draw(st.lists(st.floats(20, 40), min_size=n, max_size=n))
    turn = draw(st.floats(0, 360))
    outer = [(r * math.cos(math.radians(turn + 360 * k / n)), r * math.sin(math.radians(turn + 360 * k / n)))
             for k, r in enumerate(radii)]
    inner_r = min(radii) * math.cos(math.pi / n)  # the star holds the disc of this radius
    holes, centres = [], []
    for _ in range(draw(st.integers(0, 3))):
        r = draw(st.floats(0.5, 4))
        a, d = draw(st.floats(0, 2 * math.pi)), draw(st.floats(0, max(0.0, inner_r - r - 1)))
        c = (d * math.cos(a), d * math.sin(a))
        if any(math.dist(c, c2) < r + r2 + 0.5 for c2, r2 in centres):
            continue
        centres.append((c, r))
        holes.append(tuple((c[0] + r * math.cos(2 * math.pi * k / 24), c[1] + r * math.sin(2 * math.pi * k / 24))
                           for k in range(25)))
    return tuple(outer + outer[:1]), tuple(holes)


@given(faces(), st.sampled_from([45.0, 135.0, 0.0, 30.0]), st.floats(0.5, 4))
def test_hatch_lines_lie_inside_the_loops(face, angle, pitch):
    outer, holes = face
    lines = hatch.lines(Hatch((outer, *holes), angle, pitch))
    for s in lines:
        for t in (0.02, 0.25, 0.5, 0.75, 0.98):
            q = (s.a[0] + (s.b[0] - s.a[0]) * t, s.a[1] + (s.b[1] - s.a[1]) * t)
            if math.dist(q, s.a) < 1e-6 or math.dist(q, s.b) < 1e-6:
                continue
            assert hatch.inside(q, (outer,)), (s, q)
            assert not any(hatch.inside(q, (h,)) for h in holes), (s, q)


prim = st.one_of(
    st.builds(Seg, point, point).filter(lambda s: s.a != s.b),
    st.builds(lambda c, r, a0, sw: Arc(c, r, a0, a0 + sw), point, st.floats(0.1, 60), st.floats(0, 360),
              st.floats(1, 360)),
    st.builds(Poly, st.lists(point, min_size=2, max_size=6).map(tuple)),
)


@given(st.lists(prim, max_size=10), point, st.floats(0.5, 40))
def test_clipped_primitives_lie_inside_the_circle(prims, centre, radius):
    assume(radius > 0)
    for p in clip.clip(prims, centre, radius):
        for q in samples(p, 17):
            assert math.dist(q, centre) <= radius + 1e-6, (p, q)
