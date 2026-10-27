"""Fuzz path sweeps: for a random bent spine (random legs, random corners, a random bend radius), the least-rotation
transport keeps the profile's u a unit vector square to the tangent at every leg; a circle swept along it (a path
that stays clear of itself) is one valid solid of its area times the developed centreline (Pappus); and an ovalised
end (`weld._major`) keeps the round tube's girth. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from aicad import Part, Sketch, Spine, Sweep, mm
from aicad.core.graph import ModelError
from aicad.core.spine import cross, dot, norm, unit
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of, volume
from aicad.kits.weld import _major

coord = st.floats(-150, 150, allow_nan=False)
point = st.tuples(coord, coord, coord)


def _spine(points, bend):
    try:
        return Spine.lines([tuple(c * mm for c in p) for p in points], bend=bend * mm)
    except ModelError:
        assume(False)


def _centreline(spine, step=1.0):
    """`(s, point)` along the spine's legs and arcs, about every `step` mm."""
    out, at = [], 0.0
    legs, bends = spine.legs(), spine.bends()
    for i, (a, b) in enumerate(legs):
        n = max(int(math.dist(a, b) / step), 1)
        out += [(at + math.dist(a, b) * k / n, tuple(x + (y - x) * k / n for x, y in zip(a, b))) for k in range(n)]
        at += math.dist(a, b)
        if i < len(bends):
            k_ = bends[i]
            v0, v1 = [tuple(x - c for x, c in zip(p, k_.centre)) for p in (k_.a, k_.b)]
            n = max(int(k_.radius * k_.angle / step), 1)
            for j in range(n):
                t = j / n
                w0, w1 = math.sin((1 - t) * k_.angle), math.sin(t * k_.angle)
                out.append((at + k_.radius * k_.angle * t, tuple(c + (w0 * x + w1 * y) / math.sin(k_.angle)
                                                                 for c, x, y in zip(k_.centre, v0, v1))))
            at += k_.radius * k_.angle
    return out + [(at, legs[-1][1])]


def _clear_of_itself(spine, r):
    """No two places on the centreline further apart along it than 4r come within 2.2r of each other."""
    pts = _centreline(spine)
    return all(math.dist(p, q) > 2.2 * r for i, (s, p) in enumerate(pts) for t, q in pts[i + 1:] if t - s > 4 * r)


@given(points=st.lists(point, min_size=3, max_size=5), bend=st.floats(8, 40),
       up=st.tuples(st.floats(-1, 1), st.floats(-1, 1), st.floats(-1, 1)))
def test_transport_keeps_u_unit_and_square_to_each_leg(points, bend, up):
    spine = _spine(points, bend)
    d0 = spine.start_tangent()
    u0 = cross(up, d0)
    assume(norm(u0) > 0.1)
    for d, u in spine.frames(unit(u0)):
        assert norm(u) == pytest.approx(1, abs=1e-9)
        assert dot(u, d) == pytest.approx(0, abs=1e-9)


@given(points=st.lists(point, min_size=3, max_size=4), bend=st.floats(12, 40), frac=st.floats(0.2, 0.8))
@example(points=[(0.0, 13.0, 0.0), (0.0, 0.0, 0.0), (0.0, 6.103515625e-05, 120.0), (0.0, 27.0, 0.0)], bend=12.0,
         frac=0.5)  # two bends 6e-6mm apart: the sliver of leg between them was an edge OCCT could not read
@example(points=[(27.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 120.0), (27.0, 0.0, 0.0)], bend=12.0,
         frac=0.5)  # ends where it starts: not clear of itself, so left out
def test_a_circle_swept_along_a_bent_spine_is_its_area_times_its_length(points, bend, frac):
    spine = _spine(points, bend)
    assume(all(math.dist(a, b) > 1 for a, b in zip(points, points[1:])))
    r = bend * frac
    assume(_clear_of_itself(spine, r))  # a tube that runs into itself is refused (not one valid solid), rightly

    class Pipe(Part):
        def build(self):
            self.pipe = Sweep(Sketch.circle(r * mm), spine)

    shape = evaluate(Pipe()).body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(math.pi * r * r * spine.length, rel=1e-4)


@given(r=st.floats(3, 40), squash=st.floats(0.3, 1.0))
def test_an_ovalised_end_keeps_the_round_tubes_girth(r, squash):
    b = r * squash
    a = _major(r, b)
    assert a >= r - 1e-9
    perimeter = math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
    assert perimeter == pytest.approx(2 * math.pi * r, rel=1e-9)
