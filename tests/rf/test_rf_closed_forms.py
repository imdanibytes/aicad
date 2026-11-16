"""The rf kit's maths against textbook closed forms (analysis layer spec §4.1, P6):

- a uniform linear array's half-power beamwidth 0.886λ/(Nd) at broadside and its first sidelobe −13.26 dB;
- the directivity of a uniform aperture, 4πA/λ² (an array of ideal cells, field √cos θ);
- a Dolph-Chebyshev taper's equal sidelobes as designed, a Taylor taper's near it, each against scipy's windows;
- steering by progressive phase: sin θ₀ = −β/(kd), scan broadening ≈ 1/cos θ₀, and no grating lobe while
  d/λ < 1/(1 + |sin θ₀|);
- Ruze: random displacements along the beam of rms δ lower the peak by exp(−(2πδ/λ)²) (one way);
- a uniform expansion ε of a steered array: sin θ' = sin θ₀/(1 + ε) (its phases set for the drawn spacing);
- the patch's transmission-line model against Balanis's Example 14.1, and f₀/(1 + ε) under strain."""
import math

import numpy as np
import pytest

from aicad.kits.rf.array import (
    Array,
    ElementPattern,
    Taper,
    beam,
    chebyshev_weights,
    direction,
    grating_free,
    ruze,
    taylor_weights,
    wavelength,
)
from aicad.kits.rf.patch import design, effective, fringe, resonance, resonance_at

F = 10e9
LAM = wavelength(F)


def ula(n, *, d=LAM / 2, taper=Taper(), steer=(0.0, 0.0), element="isotropic", shifts=()):
    return Array(F, n, 1, d, LAM / 2, ElementPattern(element), taper, Taper(), steer, None, shifts)


def test_beamwidth_and_first_sidelobe_of_a_uniform_linear_array():
    got = beam(ula(32))
    assert got.beamwidth[0] == pytest.approx(math.degrees(0.886 * LAM / (32 * LAM / 2)), rel=0.01)
    assert got.sidelobe == pytest.approx(-13.26, abs=0.05)
    assert got.pointing[0] == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize("n", [8, 16])
def test_directivity_of_a_uniform_aperture_is_4_pi_a_over_lambda_squared(n):
    """At λ/2 the cells' cross terms cancel and the array factor's directivity is the aperture's; wider, with no
    mutual coupling modelled, it falls short of it (0.12 dB at 0.7λ, 16 x 16)."""
    d = LAM / 2
    got = beam(Array(F, n, n, d, d, ElementPattern("aperture")))
    assert got.gain == pytest.approx(10 * math.log10(4 * math.pi * (n * d) ** 2 / LAM ** 2), abs=0.05)
    wide = beam(Array(F, 16, 16, 0.7 * LAM, 0.7 * LAM, ElementPattern("aperture")))
    assert wide.gain == pytest.approx(10 * math.log10(4 * math.pi * (16 * 0.7 * LAM) ** 2 / LAM ** 2), abs=0.2)


def test_chebyshev_sidelobes_all_at_the_design_level():
    got = beam(ula(24, taper=Taper("chebyshev", -30)))
    assert got.sidelobe == pytest.approx(-30.0, abs=0.05)


def test_taylor_sidelobes_near_the_design_level():
    got = beam(ula(32, taper=Taper("taylor", -30, 5)))
    assert got.sidelobe == pytest.approx(-30.0, abs=0.6)
    plain = beam(ula(32))
    assert got.beamwidth[0] > plain.beamwidth[0]  # a taper widens the beam it lowers the sidelobes of


@pytest.mark.filterwarnings("ignore:This window is not suitable")
def test_tapers_match_scipys_windows():
    windows = pytest.importorskip("scipy.signal.windows")
    for n in (7, 8, 24, 33):
        ours = chebyshev_weights(n, -35)
        assert np.allclose(ours / ours.max(), windows.chebwin(n, 35) / windows.chebwin(n, 35).max(), atol=1e-9)
        ours = taylor_weights(n, -30, 4)
        theirs = windows.taylor(n, nbar=4, sll=30, norm=False)
        assert np.allclose(ours, theirs, atol=1e-9)


@pytest.mark.parametrize("theta0", [10.0, 25.0, 40.0])
def test_steering_puts_the_peak_at_sin_theta0_and_broadens_it(theta0):
    n = 32
    got = beam(ula(n, steer=(theta0, 0.0)))
    # the progressive phase β = −k·d·sin θ₀ the excitation sets: the peak where sin θ = −β/(kd)
    exc = ula(n, steer=(theta0, 0.0)).excitation()[0]
    beta = float(np.angle(exc[1] / exc[0]))
    k = 2 * math.pi / LAM
    assert math.sin(math.radians(got.pointing[0])) == pytest.approx(-beta / (k * LAM / 2), abs=1e-6)
    assert got.pointing[0] == pytest.approx(theta0, abs=1e-4)
    broadside = beam(ula(n)).beamwidth[0]
    assert got.beamwidth[0] == pytest.approx(broadside / math.cos(math.radians(theta0)), rel=0.01)


@pytest.mark.parametrize("theta0", [0.0, 30.0])
def test_no_grating_lobe_under_the_limit_one_over_it(theta0):
    limit = 1 / (1 + math.sin(math.radians(theta0)))
    under = beam(ula(16, d=0.93 * limit * LAM, steer=(theta0, 0.0)))
    over = beam(ula(16, d=1.07 * limit * LAM, steer=(theta0, 0.0)))
    assert grating_free(0.93 * limit * LAM, F, theta0) and not grating_free(1.07 * limit * LAM, F, theta0)
    assert under.sidelobe < -12.0
    assert over.sidelobe > -3.0  # a second main lobe in visible space


def test_ruze_random_displacements_lower_the_peak_by_exp_minus_sigma_squared():
    arr = Array(F, 32, 32, LAM / 2, LAM / 2, ElementPattern("aperture"))
    boresight = direction(0.0, 0.0)[None, :]
    top = float(arr.power(F, boresight)[0])
    rng = np.random.default_rng(7)
    rms = 0.8  # mm along the beam, λ/37 at 10 GHz
    ratios = []
    for _ in range(40):
        dz = rng.normal(0.0, rms, arr.n)
        moved = Array(F, 32, 32, LAM / 2, LAM / 2, ElementPattern("aperture"),
                      shifts=tuple((0.0, 0.0, float(z)) for z in dz))
        ratios.append(float(moved.power(F, boresight)[0]) / top)
    assert float(np.mean(ratios)) == pytest.approx(ruze(rms, F), rel=0.01)


@pytest.mark.parametrize("eps", [-1e-3, 5e-4, 2e-3])
def test_a_uniform_expansion_moves_a_steered_beam_to_sin_theta0_over_one_plus_eps(eps):
    n, theta0 = 16, 35.0
    arr = Array(F, n, n, LAM / 2, LAM / 2, ElementPattern("isotropic"), steer=(theta0, 0.0))
    shifts = tuple((float(x) * eps, float(y) * eps, 0.0) for x, y, _ in arr.positions())
    got = beam(Array(F, n, n, LAM / 2, LAM / 2, ElementPattern("isotropic"), steer=(theta0, 0.0), shifts=shifts))
    want = math.degrees(math.asin(math.sin(math.radians(theta0)) / (1 + eps)))
    assert got.pointing[0] == pytest.approx(want, abs=1e-4)
    assert want - theta0 == pytest.approx(-math.degrees(eps * math.tan(math.radians(theta0))), rel=0.01)


def test_patch_by_balanis_example_14_1():
    """Balanis, Antenna Theory (4th ed.) Example 14.1: RT/duroid 5880 (εr 2.2), h 0.1588 cm, 10 GHz: W 1.186 cm,
    εeff 1.972, ΔL 0.081 cm, L 0.906 cm."""
    length, width = design(10e9, 2.2, 1.588)
    assert width == pytest.approx(11.86, abs=0.01)
    assert effective(2.2, 1.588, width) == pytest.approx(1.972, abs=0.001)
    assert fringe(2.2, 1.588, width) == pytest.approx(0.81, abs=0.01)
    assert length == pytest.approx(9.06, abs=0.01)
    assert resonance(length, width, 1.588, 2.2) == pytest.approx(10e9, rel=1e-12)


def test_patch_under_strain_is_f0_over_one_plus_eps_and_drifts_with_its_permittivity():
    length, width = design(10e9, 3.55, 0.813)
    for eps in (-1e-3, 1e-4, 2e-3):
        assert resonance_at(length, width, 0.813, 3.55, strain=eps) == pytest.approx(10e9 / (1 + eps), rel=1e-12)
    # a higher εr lowers it: +40 ppm/K over 50 K on εr, about half that on f (εeff ~ εr)
    warm = resonance_at(length, width, 0.813, 3.55, tc=40e-6, dt=50.0)
    assert 10e9 * (1 - 40e-6 * 50 / 2) < warm < 10e9


@pytest.mark.parametrize("nx, ny, steer", [(1, 1, (0.0, 0.0)), (1, 8, (0.0, 0.0)), (8, 1, (0.0, 0.0)),
                                           (1, 16, (20.0, 90.0)), (32, 1, (30.0, 0.0))])
def test_a_linear_array_of_patches_reports_its_own_sidelobes_not_its_main_lobes_edge(nx, ny, steer):
    """A cut whose main lobe falls to the horizon has no null: its side is all main lobe (the review's -3.9 dB)."""
    length, width = design(F, 3.55, 0.813)
    arr = Array(F, nx, ny, LAM / 2, LAM / 2, ElementPattern("patch", length + 2 * fringe(3.55, 0.813, width), width),
                steer=steer)
    got = beam(arr)
    if nx * ny == 1:
        assert got.sidelobe == -math.inf
    else:
        # steered, the element pattern lifts the lobe on the broadside side (-12.6 dB at 20°)
        assert got.sidelobe == pytest.approx(-13.2, abs=0.4 if not steer[0] else 0.8), got.sidelobe
    assert got.pointing[0] == pytest.approx(steer[0], abs=0.5)
    if steer[0]:
        assert got.pointing[1] == pytest.approx(steer[1], abs=1e-6)  # on its steer's plane, not off along the ridge


def test_squint_at_the_bands_ends_follows_sin_theta0_f0_over_f():
    arr = ula(32, steer=(30.0, 0.0))
    for f in (9.5e9, 10.5e9):
        got = beam(arr, f)
        assert got.pointing[0] == pytest.approx(math.degrees(math.asin(0.5 * F / f)), abs=0.02)
