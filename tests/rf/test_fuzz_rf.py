"""The rf kit's invariants on random arrays (analysis layer spec §4.1, P6):

- a steered planar array factor at λ/2 points where it is steered (θ₀ up to 50°, any φ₀); an array of cells has
  a gain no more than its aperture's 4πA/λ² (a taper or a scan only lowers it), every pattern cell under its peak;
- more elements never widen a uniform beam;
- a uniform expansion ε of a steered array moves its beam to sin θ₀/(1 + ε);
- the patch model: design then resonance gives the frequency back, a strain ε gives f₀/(1 + ε) exactly, and a
  higher permittivity never raises it;
- a taper's amplitudes are symmetric, positive, at most 1.

    uv run pytest tests/rf/test_fuzz_rf.py --hypothesis-profile=fuzz
"""
import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.kits.rf.array import Array, ElementPattern, Taper, beam, wavelength
from aicad.kits.rf.patch import design, resonance, resonance_at

pytestmark = pytest.mark.fuzz

F = 10e9
LAM = wavelength(F)
TAPERS = st.one_of(st.just(Taper()), st.builds(Taper, st.just("taylor"), st.floats(-45, -20), st.integers(2, 6)),
                   st.builds(Taper, st.just("chebyshev"), st.floats(-45, -20)))


@settings(deadline=None)
@given(nx=st.integers(4, 10), ny=st.integers(4, 10), theta=st.floats(0, 50), phi=st.floats(0, 359.9), tx=TAPERS,
       ty=TAPERS)
def test_a_steered_array_factor_points_where_it_is_steered(nx, ny, theta, phi, tx, ty):
    """Isotropic elements: the array factor's own peak (an element pattern pulls a broad beam's peak toward its own,
    as it should: a 4 x 4 array of cells steered to 1° peaks at 0.96°)."""
    got = beam(Array(F, nx, ny, LAM / 2, LAM / 2, ElementPattern("isotropic"), tx, ty, (theta, phi)))
    t, p = (math.radians(x) for x in got.pointing)
    want = math.sin(math.radians(theta)) * np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi))])
    assert np.allclose(math.sin(t) * np.array([math.cos(p), math.sin(p)]), want, atol=2e-4)


@settings(deadline=None)
@given(nx=st.integers(4, 10), ny=st.integers(4, 10), theta=st.floats(0, 50), phi=st.floats(0, 359.9), tx=TAPERS,
       ty=TAPERS)
def test_an_array_of_cells_never_beats_its_aperture(nx, ny, theta, phi, tx, ty):
    got = beam(Array(F, nx, ny, LAM / 2, LAM / 2, ElementPattern("aperture"), tx, ty, (theta, phi)))
    aperture = 10 * math.log10(4 * math.pi * nx * ny * (LAM / 2) ** 2 / LAM ** 2)
    assert got.gain <= aperture + 0.05
    assert max(max(row) for row in got.grid) <= got.gain + 1e-4  # the grid is kept to 1e-4 dB


@settings(deadline=None)
@given(n=st.integers(2, 30), more=st.integers(1, 10))
def test_more_elements_never_widen_a_uniform_beam(n, more):
    a = beam(Array(F, n, 1, LAM / 2, LAM / 2, ElementPattern("isotropic")))
    b = beam(Array(F, n + more, 1, LAM / 2, LAM / 2, ElementPattern("isotropic")))
    assert b.beamwidth[0] <= a.beamwidth[0] + 1e-6


@settings(deadline=None)
@given(n=st.integers(6, 12), theta=st.floats(5, 45), eps=st.floats(-2e-3, 2e-3))
def test_a_uniform_expansion_moves_the_beam_to_sin_theta0_over_one_plus_eps(n, theta, eps):
    arr = Array(F, n, n, LAM / 2, LAM / 2, ElementPattern("isotropic"), steer=(theta, 0.0))
    shifts = tuple((float(x) * eps, float(y) * eps, 0.0) for x, y, _ in arr.positions())
    got = beam(Array(F, n, n, LAM / 2, LAM / 2, ElementPattern("isotropic"), steer=(theta, 0.0), shifts=shifts))
    want = math.sin(math.radians(theta)) / (1 + eps)
    assert math.sin(math.radians(got.pointing[0])) * math.cos(math.radians(got.pointing[1])) == \
        pytest.approx(want, abs=1e-6)


@given(f=st.floats(1e9, 30e9), er=st.floats(1.5, 12.0), h=st.floats(0.1, 3.0), eps=st.floats(-5e-3, 5e-3),
       tc=st.floats(-2e-4, 2e-4), dt=st.floats(-60, 120))
def test_the_patch_model_round_trips_and_scales(f, er, h, eps, tc, dt):
    length, width = design(f, er, h)
    assert resonance(length, width, h, er) == pytest.approx(f, rel=1e-12)
    assert resonance_at(length, width, h, er, strain=eps) == pytest.approx(f / (1 + eps), rel=1e-12)
    up = resonance_at(length, width, h, er, tc=abs(tc), dt=abs(dt))
    assert up <= f * (1 + 1e-12)


@given(n=st.integers(1, 64), taper=TAPERS)
def test_taper_amplitudes_are_symmetric_positive_and_at_most_one(n, taper):
    w = taper.weights(n)
    assert len(w) == n and np.all(w > 0) and w.max() == pytest.approx(1.0)
    assert np.allclose(w, w[::-1], atol=1e-9)
