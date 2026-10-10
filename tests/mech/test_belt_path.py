"""The belt's path at its pitch line (G2b Task 5, spec §2): tangent spans and arcs from the wraps' pitch circles and the
clamps' points; wrap from the path's tangents; Gates' teeth in mesh; crossing spans and wraps too close refused."""
import math

import pytest

from aicad.kits.mech.belt_path import Circle2, PathError, Point2, solve, teeth_in_mesh, wrap_degrees

R = 20 * 2 / math.pi / 2  # a 20T pulley's pitch radius, 6.366mm


def test_a_closed_loop_round_two_20t_pulleys_is_2c_plus_pi_pd():
    path = solve([Circle2((0.0, 0.0), R, 1), Circle2((100.0, 0.0), R, 1)], None)
    assert path.length == pytest.approx(240.0, abs=1e-9) and path.closed
    assert wrap_degrees(path) == pytest.approx([180.0, 180.0])
    assert [teeth_in_mesh(a, 20) for a in wrap_degrees(path)] == [10, 10]


def test_an_open_belt_from_clamp_to_clamp():
    """The carriage's clamps on the top run at x 150 and 180; the motor at 0, the idler at 300."""
    path = solve([Circle2((0.0, 0.0), R, 1), Circle2((300.0, 0.0), R, 1)],
                 (Point2((150.0, R)), Point2((180.0, R))))
    assert [round(s.length, 9) for s in path.spans] == [150.0, 300.0, 120.0]
    assert path.length == pytest.approx(570 + 2 * math.pi * R)
    assert wrap_degrees(path) == pytest.approx([180.0, 180.0])
    assert path.spans[0].direction == pytest.approx((-1.0, 0.0)) and path.spans[2].direction == pytest.approx((-1, 0))


def test_a_belt_leaving_a_20t_at_a_right_angle_has_5_teeth():
    """Spec §9.2's geometry: 90deg of wrap on a 20T is 5 teeth in mesh (Gates' x0.8)."""
    path = solve([Circle2((0.0, 0.0), R, -1), Circle2((R + 6.0, -200.0), 6.0, 1)],
                 (Point2((-80.0, R)), Point2((R + 56.0, -206.0))))
    assert wrap_degrees(path) == pytest.approx([90.0, 90.0])
    assert teeth_in_mesh(wrap_degrees(path)[0], 20) == 5


@pytest.mark.parametrize("arc, teeth, n", [(180, 20, 10), (90, 20, 5), (108, 20, 6), (135, 16, 6), (134.9, 16, 5)])
def test_gates_teeth_in_mesh(arc, teeth, n):
    assert teeth_in_mesh(arc, teeth) == n


def test_three_wraps_take_each_wrap_from_the_tangents():
    """An omega round a motor pulley: the belt turns back by the motor's wrap what the two idlers turn it."""
    path = solve([Circle2((-20.0, 15.0), 6.0, -1), Circle2((0.0, 0.0), R, 1), Circle2((20.0, 15.0), 6.0, -1)],
                 (Point2((-150.0, 15.0 + 6.0 + 0.0)), Point2((150.0, 15.0 + 6.0))))
    degrees = wrap_degrees(path)
    assert degrees[1] == pytest.approx(degrees[0] + degrees[2]) and degrees[0] == pytest.approx(degrees[2])


def test_crossing_spans_are_refused():
    with pytest.raises(PathError, match="cross"):
        solve([Circle2((0.0, 0.0), R, 1), Circle2((100.0, 0.0), R, -1)], None)


def test_wraps_too_close_are_refused():
    with pytest.raises(PathError, match="too close"):
        solve([Circle2((0.0, 0.0), R, 1), Circle2((5.0, 0.0), R, -1)], None)


def test_one_wrap_is_refused():
    with pytest.raises(PathError, match="two pulleys or idlers at least"):
        solve([Circle2((0.0, 0.0), R, 1)], (Point2((50.0, R)), Point2((60.0, -R))))
