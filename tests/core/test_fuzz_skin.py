"""Fuzz freeform skins (organic shapes, 2026-10-28): a random Fourier radius `Skin.radial` is one valid solid of the
volume its formula integrates to; a random ellipse cylinder's inset (`core.inset`) keeps the wall off the outer rings
by the wall along their normals; a random ball's blob rings (`core.blob.rings`) lie on the sphere, and the blended
field is never above either part's own. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Part, Skin, mm
from aicad.core.blob import _smin, field, rings
from aicad.core.inset import inset
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of, volume_props

def examples(n: int) -> int:
    """`n` under the ci profile (each example a build), the profile's own count under fuzz."""
    return min(n, settings.default.max_examples) if settings.default.derandomize else settings.default.max_examples


harmonic = st.tuples(st.integers(1, 6), st.floats(-1.0, 1.0), st.floats(0, 2 * math.pi))


@settings(max_examples=examples(8))
@given(r0=st.floats(8, 30), terms=st.lists(harmonic, max_size=3), bulge=st.floats(-0.3, 0.3),
       height=st.floats(10, 60))
def test_a_fourier_radial_skin_holds_its_integral(r0, terms, bulge, height):
    def r(t, s):
        wave = sum(a * math.cos(n * t + p) for n, a, p in terms)  # at most 3mm against a radius of 8mm or more
        return (r0 * (1 + bulge * math.sin(math.pi * s)) + wave) * mm

    class Body(Part):
        def build(self):
            self.body = Skin.radial(r, height * mm, around=48, along=16)

    shape = evaluate(Body()).body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    # the volume is the integral of r^2 / 2 round each slice, up the height: exact in t (a cosine series), Simpson in s
    def slice_area(s):
        base = r0 * (1 + bulge * math.sin(math.pi * s))
        return math.pi * base ** 2 + math.pi / 2 * sum(a * a for _, a, _ in terms) + 0.5 * sum(
            a * b * math.cos(p - q) * 2 * math.pi for i, (n, a, p) in enumerate(terms)
            for j, (m, b, q) in enumerate(terms) if i != j and n == m)
    k = 200
    expected = height / (3 * k) * sum((1 if j in (0, k) else 4 if j % 2 else 2) * slice_area(j / k)
                                      for j in range(k + 1))
    assert volume_props(shape, exact=True).Mass() == pytest.approx(expected, rel=4e-3)


@given(a=st.floats(10, 40), b=st.floats(10, 40), wall=st.floats(0.5, 3), lean=st.floats(-0.3, 0.3))
def test_an_inset_keeps_the_wall_along_the_normals(a, b, wall, lean):
    n = 48
    rings_ = [[(a * math.cos(2 * math.pi * i / n) + lean * z, b * math.sin(2 * math.pi * i / n), z)
               for i in range(n)] for z in (0.0, 10.0, 20.0, 30.0, 40.0)]
    inner = inset(rings_, wall, "end")
    middle = inner[2]  # ring 2, square to nothing in particular: its points moved `wall` along the surface normal
    for p, q in zip(rings_[2], middle):
        assert math.dist(p, q) == pytest.approx(wall, rel=1e-9)
    # inside the outer ellipse of its slice (the lean slides the slice, not its shape)
    for x, y, z in middle:
        assert ((x - lean * z) / a) ** 2 + (y / b) ** 2 < 1
    assert inner[-1][0][2] == pytest.approx(40.0)  # the open end stays in its cap's plane


@given(c=st.tuples(st.floats(-50, 50), st.floats(-50, 50), st.floats(-50, 50)), r=st.floats(3, 40),
       axis=st.integers(0, 2))
def test_a_balls_blob_rings_lie_on_its_sphere(c, r, axis):
    out = rings((Skin.ball(tuple(v * mm for v in c), r * mm),), 0.0, axis, 32, 12)
    assert all(isinstance(v, float) for v in (*out[0], *out[-1]))  # a tip, one point, at each end
    for ring in out:
        for p in ([ring] if isinstance(ring[0], float) else ring):
            assert math.dist(p, c) == pytest.approx(r, abs=2e-3 * r + 1e-6)


@given(a=st.floats(-20, 20), b=st.floats(-20, 20), k=st.floats(0, 15))
def test_the_blend_is_never_above_either_part(a, b, k):
    v = float(_smin(np.array(a), np.array(b), k))
    assert v <= min(a, b) + 1e-12
    assert v >= min(a, b) - k / 4 - 1e-12  # by at most k / 4, where the two are equal


def test_a_single_balls_field_is_its_distance():
    ball = Skin.ball((1 * mm, 2 * mm, 3 * mm), 5 * mm)
    p = np.array([[1.0, 2.0, 3.0], [11.0, 2.0, 3.0], [1.0, 2.0, -1.0]])
    assert field((ball,), 4.0, p) == pytest.approx([-5.0, 5.0, -1.0])

