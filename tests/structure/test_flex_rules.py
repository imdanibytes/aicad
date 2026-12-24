"""The flexure rules (`aicad.kits.flex.flex_rules`): a leaf root's Kt by Pilkey's fit, Goodman's line, printed PETG's S-N
points turned to fully reversed amplitudes, the fatigue strength between and past them, extrusion lines, Euler."""
import math

import pytest

from aicad.kits.flex import flex_rules as rules


def test_a_sharp_root_concentrates_more_than_a_filleted_one():
    sharp = rules.kt_root(0.9, 0.0)
    assert 2.0 < sharp < 3.0
    assert rules.kt_root(0.9, 0.2) > rules.kt_root(0.9, 0.5) > rules.kt_root(0.9, 1.0) >= 1.0
    assert rules.kt_root(0.9, 5.0) == 1.0  # a wide fillet: no concentration (the fit read at its floor)


def test_pilkeys_fit_reads_a_known_step():
    # D/d 3 is the kit's step: h = d; at h/r 5 (r = d/5) the second range's fit
    q = math.sqrt(5)
    c = (1.058 + 1.002 * q - 0.038 * 5, -3.652 + 1.639 * q - 0.436 * 5, 6.170 - 5.687 * q + 1.175 * 5,
         -2.558 + 3.046 * q - 0.701 * 5)
    x = 2 / 3
    assert rules.kt_root(1.0, 0.2) == pytest.approx(c[0] + c[1] * x + c[2] * x ** 2 + c[3] * x ** 3)


def test_goodman_counts_a_tensile_mean_and_not_a_compressive_one():
    assert rules.reversed_amplitude(10, 0, 52) == 10
    assert rules.reversed_amplitude(10, -20, 52) == 10
    assert rules.reversed_amplitude(10, 26, 52) == pytest.approx(20)
    assert rules.reversed_amplitude(10, 52, 52) == math.inf


def test_the_petg_curve_falls_with_life():
    curve = rules.sn_curve("petg")
    assert [p[0] for p in curve] == sorted(p[0] for p in curve)
    amps = [p[1] for p in curve]
    assert all(a >= b for a, b in zip(amps, amps[1:]))
    # Kim and Huang's longest life: σmax 20MPa at R 0.4, so 6MPa about 14MPa, 8.21MPa fully reversed
    assert curve[-1] == (5.27, pytest.approx(6 / (1 - 14 / 52)))
    assert rules.sn_curve("pla") is None


def test_the_fatigue_strength_interpolates_and_says_when_it_extrapolates():
    s, extrapolated = rules.fatigue_strength("petg", 10 ** 5.27)
    assert not extrapolated and s == pytest.approx(rules.sn_curve("petg")[-1][1])
    mid, _ = rules.fatigue_strength("petg", 1e5)
    assert rules.sn_curve("petg")[-1][1] < mid < rules.sn_curve("petg")[0][1]
    far, extrapolated = rules.fatigue_strength("petg", 1e7)
    assert extrapolated and far < s
    assert rules.fatigue_strength("abs", 1e5) is None


def test_lines_and_euler():
    assert rules.lines(0.9, 0.4) == pytest.approx(2.0)
    assert rules.euler(1500, 0.6, 40) == pytest.approx(4 * math.pi ** 2 * 1500 * 0.6 / 1600)


def test_a_notchs_kt_runs_from_one_to_a_sharp_notchs_and_agrees_with_the_other_fit():
    assert rules.kt_notch(1e-6, 5.0) == pytest.approx(1.0, abs=1e-5)  # a shallow neck in a wide notch
    assert rules.kt_notch(1.0, 1e-9) == pytest.approx(3.025, abs=1e-6)  # a sharp one
    for ratio in (0.05, 0.2, 0.5, 0.8, 1.0):  # t/R: the flexure literature's (1 + t/2R)^(9/20) within 2.5%
        assert rules.kt_notch(ratio, 1.0) == pytest.approx((1 + ratio / 2) ** 0.45, rel=0.025)
    assert rules.notch_rho("circular", 4.0, 4.0) == 4.0
    assert rules.notch_rho("elliptical", 6.0, 3.0) == 12.0  # a²/b: a long ellipse is a mild notch
    assert rules.kt_notch(0.9, rules.notch_rho("elliptical", 6.0, 3.0)) < rules.kt_notch(0.9, 3.0)


@pytest.mark.parametrize("t, r", [(0.9, 5.0), (0.3, 6.0), (2.0, 2.5)])
def test_paros_and_weisbords_closed_form_is_the_integral_it_comes_from(t, r):
    e, b = 2000.0, 8.0
    n = 200001
    xs = [-r + 2 * r * k / (n - 1) for k in range(n)]
    f = [12 / (e * b * (t + 2 * r - 2 * math.sqrt(max(0.0, r * r - x * x))) ** 3) for x in xs]
    h = 2 * r / (n - 1)
    integral = h * (sum(f) - (f[0] + f[-1]) / 2)
    assert rules.notch_compliance(e, b, t, r) == pytest.approx(integral, rel=1e-6)
    # the thin form: within 3% at t/r 0.05, the gap growing with t/r
    if t / r < 0.1:
        assert 1 / rules.notch_stiffness_thin(e, b, t, r) == pytest.approx(integral, rel=0.03)
