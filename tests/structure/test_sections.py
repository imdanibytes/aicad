"""Section properties (E1 Task 2, spec §3, §9.1): a rectangle's J by Roark, the classes' torsion constants, principal
axes, the walls-plus-infill section, composites."""
import math

import numpy as np
import pytest

from aicad.structure.sections import bredt, composite, effective, make, open_thin, principal, roark_rectangle, round_j


def test_a_rectangles_j_by_roark():
    assert roark_rectangle(20, 10) == pytest.approx(20 * 1000 / 3 - 0.21 * 1e4 + 0.0175 * 1e8 / 20 ** 4)
    assert roark_rectangle(20, 10) == pytest.approx(0.229 * 20 * 10 ** 3, rel=2e-3)  # the series' β at 2:1
    assert roark_rectangle(10, 10) == pytest.approx(0.1406 * 10 ** 4, rel=2e-3)  # a square's exact 0.1406a⁴
    assert roark_rectangle(10, 20) == roark_rectangle(20, 10)


def test_the_other_classes():
    assert round_j(8) == pytest.approx(math.pi * 8 ** 4 / 32)
    assert round_j(10, 8) == pytest.approx(math.pi * (10 ** 4 - 8 ** 4) / 32)
    assert open_thin(2 * (50 + 1), 50) == pytest.approx(51 * (50 / 51) ** 3 / 3)  # a 50 x 1 strip: bt³/3
    assert bredt(76, 19 * 19, 76) == pytest.approx(4 * 361 ** 2 * 76 / 76 ** 2)  # a 20 x 20 x 1 tube: 6859


def _rect_S(b, h):
    """S = ∫ r rᵀ dA of a b (x) by h (y) rectangle about its centre."""
    return np.diag([h * b ** 3 / 12, b * h ** 3 / 12, 0.0])


def test_principal_axes_of_a_rectangle():
    i1, i2, e1, e2 = principal(_rect_S(20, 10), (0, 0, 1))
    assert i1 == pytest.approx(10 * 20 ** 3 / 12) and i2 == pytest.approx(20 * 10 ** 3 / 12)
    assert abs(np.dot(e1, (0, 1, 0))) == pytest.approx(1)  # i1 is about the axis across the 20mm width
    assert abs(np.dot(e2, (1, 0, 0))) == pytest.approx(1)


def test_four_walls_carry_half_a_20mm_squares_bending_stiffness():
    """The research: four 0.4mm walls round a 20 x 20 section carry 1 − (16.8/20)⁴ ≈ 0.50 of its solid stiffness."""
    S = _rect_S(20, 20)
    core = [(16.8 ** 2, (0, 0, 0), _rect_S(16.8, 16.8), 1.0)]
    area, S_eff = effective(S, 400.0, core, 0.0, (0, 0, 0))
    assert S_eff[1, 1] / S[1, 1] == pytest.approx(1 - (16.8 / 20) ** 4) and S_eff[1, 1] / S[1, 1] == pytest.approx(
        0.50, abs=0.01)
    area, S_eff = effective(S, 400.0, core, 0.563, (0, 0, 0))  # 40% infill: the core at φ 0.563
    assert S_eff[1, 1] / S[1, 1] == pytest.approx(0.502 + 0.563 * (16.8 / 20) ** 4, abs=1e-3)
    assert effective(S, 400.0, [], 0.5, (0, 0, 0))[0] == 400.0  # no core: all walls


def test_a_composite_of_two_bars_is_one_section_about_their_joint_centroid():
    a = make(100, (-10, 0, 0), (0, 0, 1), _rect_S(10, 10), "solid", 1406.0, 100, _rect_S(10, 10),
             [(-15, -5, 0), (-5, 5, 0)], 0)
    b = make(100, (10, 0, 0), (0, 0, 1), _rect_S(10, 10), "solid", 1406.0, 100, _rect_S(10, 10),
             [(5, -5, 0), (15, 5, 0)], 0)
    c = composite([a, b], (0, 0, 1))
    assert c.area == 200 and c.centre == pytest.approx((0, 0, 0)) and c.kind == "composite"
    assert c.i1 == pytest.approx(2 * (10 ** 4 / 12 + 100 * 10 ** 2))  # parallel axes
    assert c.j == pytest.approx(2 * 1406.0) and c.holes == 1
    assert c.extent((1, 0, 0)) == pytest.approx(30)


def test_a_composite_of_one_section_is_that_section():
    a = make(100, (-10, 0, 0), (0, 0, 1), _rect_S(10, 10), "solid", 1406.0, 100, _rect_S(10, 10),
             [(-15, -5, 0), (-5, 5, 0)], 0)
    assert composite([a], (0, 0, 1)) is a
