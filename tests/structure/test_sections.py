"""Section properties (E1 Task 2, spec §3, §9.1): a rectangle's J by Roark, the classes' torsion constants, principal
axes, the walls-plus-infill section, composites."""
import math

import numpy as np
import pytest

from aicad.structure.sections import (bredt, composite, effective, least_width, make, open_thin, open_wall,
                                      principal, roark_rectangle, round_j, torsion, walls, wall_circuit)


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


def _strip_pieces(step_bottom, step_top):
    """A 50 x 2 strip's loop as pieces, clockwise (either way round), its bottom and top cut at different steps."""
    corners = [(0, 0), (0, 2), (50, 2), (50, 0)]
    steps = [0.01, step_top, 0.01, step_bottom]
    starts, ends = [], []
    for ((x0, y0), (x1, y1)), step in zip(zip(corners, corners[1:] + corners[:1]), steps):
        k = round(math.hypot(x1 - x0, y1 - y0) / step)
        for i in range(k):
            starts.append((x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k))
            ends.append((x0 + (x1 - x0) * (i + 1) / k, y0 + (y1 - y0) * (i + 1) / k))
    return np.array(starts), np.array(ends)


def test_an_open_walls_thickness_is_read_round_it():
    """A 50 x 2 strip read round its loop: the inscribed circle is the wall's 2mm except within 1mm of a corner, so
    ½∮t³/3 is bt³/3 − t⁴/6 (Roark's bt³/3 − 0.21t⁴: its ends' corners are its end correction). Each point's circle
    is against the far face's pieces, not its points: faces cut at 0.7 and 0.5 still read 2mm (points 0.35 off the
    nearest gave (2² + 0.35²)/2 = 2.06, J up to +9%)."""
    ds, t = walls(*_strip_pieces(0.05, 0.05))
    assert t.max() == pytest.approx(2.0) and t[200] == pytest.approx(0.05)  # by a corner: the circle touching both
    assert open_wall(ds, t) == pytest.approx(50 * 8 / 3 - 16 / 6, rel=1e-4)
    assert open_wall(ds, t) == pytest.approx(roark_rectangle(50, 2), rel=0.01)
    ds, t = walls(*_strip_pieces(0.7, 0.5))
    assert t[np.abs(ds - 0.5) < 1e-9][3:-3] == pytest.approx(2.0, abs=1e-9)
    assert t[np.abs(ds - 0.7) < 1e-9][3:-3] == pytest.approx(2.0, abs=1e-9)


def _square_pieces(side, step):
    """A centred square loop of `side` as pieces about `step` long (3D, z = 0: the kernel's points)."""
    h = side / 2
    corners = [(-h, -h), (h, -h), (h, h), (-h, h)]
    starts, ends = [], []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        k = round(side / step)
        for i in range(k):
            starts.append((x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k, 0.0))
            ends.append((x0 + (x1 - x0) * (i + 1) / k, y0 + (y1 - y0) * (i + 1) / k, 0.0))
    return np.array(starts), np.array(ends)


def test_a_closed_walls_circuit_is_read_against_the_far_loops_pieces():
    """A 20mm square round a 19.6mm square, 0.2 walls, cut at 0.7 and 0.5: ∮ds/t is ½(the outline's 4·(19.6/0.2 +
    2·asinh 1), its corners' walls read to the hole's corners, + the hole's 4·19.6/0.2) = 395.5, its pieces cut
    anywhere (read at the far loop's points it was 19% low: Bredt's J 24% high)."""
    exact = 0.5 * (4 * (19.6 / 0.2 + 2 * math.asinh(1)) + 4 * 19.6 / 0.2)
    assert wall_circuit([_square_pieces(20, 0.7), _square_pieces(19.6, 0.5)]) == pytest.approx(exact, rel=2e-3)
    assert wall_circuit([_square_pieces(20, 0.05), _square_pieces(19.6, 0.05)]) == pytest.approx(exact, rel=1e-4)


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


@pytest.mark.parametrize("turn", [0, 17, 30, 45])
def test_a_squares_thinnest_width_is_its_side_whatever_its_axes(turn):
    """Fuzz B7 (SQUARE-T): the torsion stress's t is the outline's least width over every direction; a square's
    principal axes are any (Ix = Iy), so read along them its t rose to 20√2 turned 45°."""
    c, s_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    corners = [(x * c - y * s_, x * s_ + y * c, 0.0) for x, y in ((-10, -10), (10, -10), (10, 10), (-10, 10))]
    sec = make(400.0, (0, 0, 0), (0, 0, 1), _rect_S(20, 20), "solid", 1.0, 400.0, _rect_S(20, 20), corners, 0)
    assert sec.thinnest == pytest.approx(20.0)
    assert least_width([(0, 0), (30, 0), (30, 8), (0, 8), (15, 4)]) == pytest.approx(8.0)  # a 30 x 8 rectangle


@pytest.mark.parametrize("turn", [0, 30, 45])
def test_a_squares_depth_for_any_bending_is_its_diagonal_whatever_its_axes(turn):
    """Fuzz B9: L/d's depth where the bending is not known is the larger extent along the principal axes; a square's
    are any, so its largest width any way (its diagonal), not its width along world-set axes (a 60mm 3030 pushed
    along its axis warned needs-fea in one pose and not in another)."""
    c, s_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    corners = [(x * c - y * s_, x * s_ + y * c, 0.0) for x, y in ((-15, -15), (15, -15), (15, 15), (-15, 15))]
    sec = make(900.0, (0, 0, 0), (0, 0, 1), _rect_S(30, 30), "solid", 1.0, 900.0, _rect_S(30, 30), corners, 0)
    assert sec.deepest == pytest.approx(30 * math.sqrt(2))
    oblong = make(600.0, (0, 0, 0), (0, 0, 1), _rect_S(20, 30), "solid", 1.0, 600.0, _rect_S(20, 30),
                  [(-10, -15, 0), (10, -15, 0), (10, 15, 0), (-10, 15, 0)], 0)
    assert oblong.deepest == pytest.approx(30.0)


def test_a_closed_section_with_holes_off_its_centre_keeps_a_positive_j():
    """100 x 10 with a Ø6 hole at x ±40: the holes take their own J from the outline's, never their area's
    parallel-axis term, which only a polar moment has and which left J negative (#197)."""
    hole_area, hole_j = math.pi * 9, round_j(6.0, 0.0)
    outer = (1000.0, 1000.0 * 100 / 12)
    j = torsion("closed", 1000 - 2 * hole_area, 220.0, outer[1], outer=outer, enclosed=500.0, median=100.0,
                holes_j=2 * hole_j)
    assert 0 < j <= roark_rectangle(100.0, 10.0) - 2 * hole_j


def test_a_section_the_solve_fails_on_reads_between_its_bounds(monkeypatch):
    """The class rule on a real face: a 100 x 20 outline with a 40 x 16 cell each side of its centre (#197)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt

    from aicad.structure.kernel import sections_solved, warping

    def loop(x0, y0, x1, y1):
        return BRepBuilderAPI_MakePolygon(*(gp_Pnt(x, y, 0) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))),
                                          True).Wire()

    def fails(*a, **k):
        raise RuntimeError("no solve")

    monkeypatch.setattr(warping, "solve_section", fails)
    face = BRepBuilderAPI_MakeFace(loop(-50, -10, 50, 10), True)
    for x in (-45, 5):
        face.Add(loop(x + 40, -8, x, 8))  # a hole's wire runs the other way round
    s = sections_solved.region(face.Face(), (0.0, 0.0, 1.0))
    assert s.kind == "closed" and s.area == pytest.approx(720.0)
    assert open_thin(2 * (120 + 2 * 56), 720.0) <= s.j < roark_rectangle(100.0, 20.0)
