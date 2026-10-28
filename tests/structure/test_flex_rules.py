"""The flexure rules (`aicad.flex_rules`): a leaf root's Kt by Pilkey's fit, Goodman's line, printed PETG's S-N
points turned to fully reversed amplitudes, the fatigue strength between and past them, extrusion lines, Euler."""
import math

import pytest

from aicad import flex_rules as rules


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
