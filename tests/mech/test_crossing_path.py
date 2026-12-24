"""The hump's geometry (crossings spec §2, §6): its lift, top and ramps, the sign rules, merging, the failures, and
where two runs approach."""
import itertools
import math

import numpy as np
import pytest

from aicad.kits.wiring import crossing_path as cp
from aicad.kits.wiring.path import PathArc, PathLine, _arc, reversed_piece


def _start_tangent(p):
    return np.asarray(p.tangent)


def assert_joints(pieces, tol=1e-9):
    for p, q in itertools.pairwise(pieces):
        assert np.linalg.norm(np.subtract(p.end, q.start)) < tol
        assert np.linalg.norm(np.subtract(p.end_tangent, _start_tangent(q))) < tol


def total(pieces):
    return sum(p.length for p in pieces)


def _ap(t_a, t_b, p_a=(0, 0, 0), p_b=(0, 0, 0)):
    d = float(np.linalg.norm(np.subtract(p_a, p_b)))
    return cp.Approach(0, 0.0, tuple(map(float, p_a)), tuple(map(float, p_b)), tuple(map(float, t_a)),
                       tuple(map(float, t_b)), d)


def test_cross_min_is_15_degrees_and_sourced():
    assert cp.CROSS_MIN.value == pytest.approx(math.radians(15))
    assert "assumed" in cp.CROSS_MIN.source.note


def test_lift_c_and_run_for_a_known_case():
    # square crossing, axes meeting: h = r_a + r_b, c = r_a + r_b
    lift = cp.lift_of(_ap((1, 0, 0), (0, 1, 0)), 3.0, 2.0)
    assert lift.n == pytest.approx((0, 0, 1))
    assert lift.h == pytest.approx(5.0)
    assert lift.theta == pytest.approx(math.pi / 2)
    assert lift.c == pytest.approx(5.0)
    # 30deg: c = 5 / sin 30 = 10; L at h=5, R=40: 2·√(5·38.75)
    lift = cp.lift_of(_ap((1, 0, 0), (math.cos(math.radians(30)), math.sin(math.radians(30)), 0)), 3.0, 2.0)
    assert lift.c == pytest.approx(10.0)
    assert cp.ramp_run(5.0, 40.0) == pytest.approx(2 * math.sqrt(5 * 38.75))
    # axes already 1mm apart along n, a above: h = 4
    lift = cp.lift_of(_ap((1, 0, 0), (0, 1, 0), p_a=(0, 0, 1)), 3.0, 2.0)
    assert lift.h == pytest.approx(4.0) and lift.n == pytest.approx((0, 0, 1)) and not lift.chosen
    # already clear
    assert cp.lift_of(_ap((1, 0, 0), (0, 1, 0), p_a=(0, 0, 6)), 3.0, 2.0).h == 0.0


def _laid(h=5.0, R=40.0, c=10.0, x=100.0, length=200.0):
    line = PathLine((0.0, 0.0, 0.0), (length, 0.0, 0.0))
    return line, cp.hump(line, x, c, h, (0, 0, 1), R)


def test_hump_pieces_extra_radius_joints_and_top():
    h, R, c, x = 5.0, 40.0, 10.0, 100.0
    line, hp = _laid(h, R, c, x)
    assert hp.reason is None
    kinds = [type(p) for p in hp.pieces]
    assert kinds == [PathLine, PathArc, PathArc, PathLine, PathArc, PathArc, PathLine]
    phi = math.acos(1 - h / (2 * R))
    assert hp.extra == pytest.approx(4 * R * (phi - math.sin(phi)), rel=1e-12)
    assert total(hp.pieces) - line.length == pytest.approx(hp.extra, abs=1e-9)
    for p in hp.pieces:
        if isinstance(p, PathArc):
            assert p.radius == R
            assert p.angle == pytest.approx(phi)
            assert np.linalg.norm(np.subtract(p.centre, p.start)) == pytest.approx(R)
            assert np.linalg.norm(np.subtract(p.centre, p.end)) == pytest.approx(R)
    assert_joints(hp.pieces)
    L = cp.ramp_run(h, R)
    top = hp.pieces[3]
    assert top.start == pytest.approx((x - c, 0, h), abs=1e-9)
    assert top.end == pytest.approx((x + c, 0, h), abs=1e-9)
    assert hp.pieces[0].end == pytest.approx((x - c - L, 0, 0), abs=1e-12)
    assert hp.pieces[-1].start == pytest.approx((x + c + L, 0, 0), abs=1e-9)
    assert hp.pieces[-1].end == line.end


def test_hump_on_a_slanted_line_lifts_along_n():
    line = PathLine((1.0, 2.0, 3.0), (101.0, 52.0, 3.0))
    t = np.asarray(line.tangent)
    n = np.cross(t, (0, 0, 1.0))
    hp = cp.hump(line, 50.0, 8.0, 4.0, n, 30.0)
    assert hp.reason is None
    assert_joints(hp.pieces)
    top = hp.pieces[3]
    assert np.dot(np.subtract(top.start, line.start), n) == pytest.approx(4.0, abs=1e-9)
    assert np.dot(np.subtract(top.start, line.start), t) == pytest.approx(42.0, abs=1e-9)


def test_hump_ends_flush_leave_out_the_lines():
    h, R, c = 5.0, 40.0, 10.0
    L = cp.ramp_run(h, R)
    line = PathLine((0.0, 0.0, 0.0), (2 * (c + L), 0.0, 0.0))
    hp = cp.hump(line, c + L, c, h, (0, 0, 1), R)
    assert [type(p) for p in hp.pieces] == [PathArc, PathArc, PathLine, PathArc, PathArc]
    assert hp.pieces[0].start == line.start


def test_no_lift_is_the_line():
    line, hp = _laid(h=0.0)
    assert hp.pieces == (line,) and hp.extra == 0 and hp.reason is None


def test_no_room_says_need_and_have():
    line, hp = _laid(x=20.0)
    assert hp.pieces == (line,) and hp.extra == 0
    need = 2 * (10.0 + cp.ramp_run(5.0, 40.0))
    assert hp.reason.startswith("no room") and f"{need:.1f}mm" in hp.reason and "200.0mm" in hp.reason
    _, hp = _laid(x=190.0)
    assert hp.reason.startswith("no room")


def test_h_over_2R():
    line, hp = _laid(h=81.0, R=40.0, length=1000, x=500)
    assert hp.pieces == (line,) and hp.extra == 0 and hp.reason.startswith("h > 2R")


def test_sign_follows_the_side_a_lies_on():
    lift = cp.lift_of(_ap((1, 0, 0), (0, 1, 0), p_a=(0, 0, -1)), 3.0, 2.0)
    assert lift.n == pytest.approx((0, 0, -1)) and lift.h == pytest.approx(4.0) and not lift.chosen
    # b's direction reversed: the same n
    lift = cp.lift_of(_ap((1, 0, 0), (0, -1, 0), p_a=(0, 0, -1)), 3.0, 2.0)
    assert lift.n == pytest.approx((0, 0, -1))


def test_sign_from_the_declared_side_where_axes_meet():
    lift = cp.lift_of(_ap((1, 0, 0), (0, 1, 0)), 3.0, 2.0, side="-z")
    assert lift.n == pytest.approx((0, 0, -1)) and not lift.chosen
    lift = cp.lift_of(_ap((1, 0, 0), (0, 1, 0)), 3.0, 2.0, side="+z")
    assert lift.n == pytest.approx((0, 0, 1))
    # the axes already apart: the side is not read
    lift = cp.lift_of(_ap((1, 0, 0), (0, 1, 0), p_a=(0, 0, 1)), 3.0, 2.0, side="-z")
    assert lift.n == pytest.approx((0, 0, 1))


def test_a_side_with_no_component_is_refused():
    with pytest.raises(ValueError, match="no x component"):
        cp.lift_of(_ap((1, 0, 0), (0, 1, 0)), 3.0, 2.0, side="+x")
    with pytest.raises(ValueError, match="not one of"):
        cp.lift_of(_ap((1, 0, 0), (0, 1, 0)), 3.0, 2.0, side="up")


def test_aicad_chooses_toward_z_then_y_then_x():
    lift = cp.lift_of(_ap((0, 1, 0), (1, 0, 0)), 3.0, 2.0)  # y × x = −z, flipped
    assert lift.n == pytest.approx((0, 0, 1)) and lift.chosen
    lift = cp.lift_of(_ap((1, 0, 0), (0, 0, 1)), 3.0, 2.0)  # x × z = −y, flipped to +y
    assert lift.n == pytest.approx((0, 1, 0)) and lift.chosen
    lift = cp.lift_of(_ap((0, 0, 1), (0, 1, 0)), 3.0, 2.0)  # z × y = −x
    assert lift.n == pytest.approx((1, 0, 0)) and lift.chosen


def test_parallel_lines_have_no_lift_direction():
    lift = cp.lift_of(_ap((1, 0, 0), (-1, 0, 0), p_a=(0, 0, 1)), 3.0, 2.0)
    assert lift.theta == 0 and lift.c == math.inf and lift.n == (0, 0, 0)
    assert lift.theta < cp.CROSS_MIN.value


def test_overlapping_humps_merge_at_the_higher_lift():
    R = 40.0
    line = PathLine((0.0, 0.0, 0.0), (400.0, 0.0, 0.0))
    wanted = [(150.0, 10.0, 3.0), (185.0, 8.0, 5.0)]
    lo1, hi1 = 150 - 10 - cp.ramp_run(3, R), 150 + 10 + cp.ramp_run(3, R)
    lo2, hi2 = 185 - 8 - cp.ramp_run(5, R), 185 + 8 + cp.ramp_run(5, R)
    assert lo2 < hi1
    (lo, hi, h), = cp.merge([(lo1, hi1, 3.0), (lo2, hi2, 5.0)], R)
    L = cp.ramp_run(5.0, R)
    assert h == 5.0 and lo == pytest.approx(140 - L) and hi == pytest.approx(193 + L)
    hp = cp.hump_many(line, wanted, (0, 0, 1), R)
    assert hp.reason is None
    assert [type(p) for p in hp.pieces] == [PathLine, PathArc, PathArc, PathLine, PathArc, PathArc, PathLine]
    top = hp.pieces[3]
    assert top.start == pytest.approx((140, 0, 5), abs=1e-9) and top.end == pytest.approx((193, 0, 5), abs=1e-9)
    phi = math.acos(1 - 5 / (2 * R))
    assert hp.extra == pytest.approx(4 * R * (phi - math.sin(phi)))
    assert total(hp.pieces) - line.length == pytest.approx(hp.extra, abs=1e-9)
    assert_joints(hp.pieces)


def test_merge_cascades_and_keeps_apart_ones_apart():
    R = 40.0
    spans = [(0.0, 10.0, 1.0), (300.0, 310.0, 1.0), (9.0, 30.0, 2.0)]
    out = cp.merge(spans, R)
    assert len(out) == 2 and out[1] == (300.0, 310.0, 1.0)
    line = PathLine((0.0, 0.0, 0.0), (500.0, 0.0, 0.0))
    hp = cp.hump_many(line, [(100.0, 5.0, 2.0), (300.0, 5.0, 3.0)], (0, 0, 1), R)
    assert [type(p) for p in hp.pieces] == [PathLine, PathArc, PathArc, PathLine, PathArc, PathArc, PathLine, PathArc, PathArc, PathLine, PathArc, PathArc, PathLine]
    assert total(hp.pieces) - line.length == pytest.approx(hp.extra, abs=1e-9)
    assert_joints(hp.pieces)


def test_approach_of_two_crossing_lines():
    a = [PathLine((0.0, 0.0, 0.0), (100.0, 0.0, 0.0))]
    b = [PathLine((40.0, -50.0, 3.0), (40.0, 50.0, 3.0))]
    found = cp.approaches(a, b, 5.0)
    assert len(found) == 1
    ap = found[0]
    assert ap.index == 0 and ap.x == pytest.approx(40.0, abs=1e-12)
    assert ap.p_a == pytest.approx((40, 0, 0), abs=1e-12) and ap.p_b == pytest.approx((40, 0, 3), abs=1e-12)
    assert ap.distance == pytest.approx(3.0, abs=1e-12)
    assert ap.t_a == pytest.approx((1, 0, 0)) and ap.t_b == pytest.approx((0, 1, 0))


def test_approach_of_a_line_against_an_arc():
    # an arc of radius 30 round (50, 0, 2) in z=2, from (50, -30, 2) a quarter turn to (80, 0, 2)
    arc = _arc((50.0, -30.0, 2.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), math.pi / 2, 30.0)
    s = math.sqrt(0.5)
    # a runs through the arc's 45deg point, radially in plan, 2mm below it
    a = [PathLine((50.0 + 30 * s - 40 * s, -30 * s + 40 * s, 0.0), (50.0 + 30 * s + 40 * s, -30 * s - 40 * s, 0.0))]
    found = cp.approaches(a, [arc], 4.0)
    assert len(found) == 1
    ap = found[0]
    assert ap.p_b == pytest.approx((50 + 30 * s, -30 * s, 2.0), abs=1e-9)
    assert ap.p_a == pytest.approx((50 + 30 * s, -30 * s, 0.0), abs=1e-9)
    assert ap.distance == pytest.approx(2.0, abs=1e-9)
    assert ap.x == pytest.approx(40.0, abs=1e-9)
    assert ap.t_b == pytest.approx((s, s, 0), abs=1e-9)


def test_runs_apart_have_no_approach():
    a = [PathLine((0.0, 0.0, 0.0), (100.0, 0.0, 0.0))]
    b = [PathLine((40.0, -50.0, 30.0), (40.0, 50.0, 30.0))]
    assert cp.approaches(a, b, 5.0) == []


def test_two_crossings_are_two_approaches():
    a = [PathLine((0.0, 0.0, 0.0), (100.0, 0.0, 0.0))]
    b = [PathLine((20.0, -50.0, 1.0), (20.0, 50.0, 1.0)), _arc((20.0, 50.0, 1.0), (0, 1, 0), (1, 0, 0), math.pi, 30.0),
         PathLine((80.0, 50.0, 1.0), (80.0, -50.0, 1.0))]
    found = cp.approaches(a, b, 3.0)
    assert [round(ap.x, 9) for ap in found] == [20.0, 80.0]


def _run_with_arcs():
    first = PathLine((0.0, 0.0, 0.0), (60.0, 0.0, 0.0))
    bend = _arc(first.end, first.tangent, (0.0, 1.0, 0.0), math.radians(70), 25.0)
    last = PathLine(bend.end, tuple(np.add(bend.end, np.multiply(bend.end_tangent, 80.0))))
    return [first, bend, last]


def _reversed(run):
    return [reversed_piece(p) for p in reversed(run)]


@pytest.mark.parametrize("b", [
    [PathLine((30.0, -40.0, 1.5), (35.0, 40.0, 2.5))],  # over a's first line
    [PathLine((60.0, -10.0, -1.0), (90.0, 40.0, 1.0))],  # over a's bend
    [_arc((70.0, -20.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0), math.pi / 2, 35.0)],  # an arc over the bend
])
def test_reversing_a_run_gives_the_same_points(b):
    a = _run_with_arcs()
    for bb in (b, _reversed(b)):
        fwd = cp.approaches(a, bb, 6.0)
        back = cp.approaches(_reversed(a), bb, 6.0)
        assert len(fwd) == len(back) >= 1
        for f, r in zip(fwd, reversed(back)):
            assert np.linalg.norm(np.subtract(f.p_a, r.p_a)) < 1e-9
            assert np.linalg.norm(np.subtract(f.p_b, r.p_b)) < 1e-9
            assert r.index == len(a) - 1 - f.index
            assert r.x == pytest.approx(a[f.index].length - f.x, abs=1e-9)
            assert abs(f.distance - r.distance) < 1e-9
    # and swapping which run is b reads the same pair of points
    f = cp.approaches(a, b, 6.0)[0]
    g = cp.approaches(b, a, 6.0)[0]
    assert np.linalg.norm(np.subtract(f.p_a, g.p_b)) < 1e-9 and np.linalg.norm(np.subtract(f.p_b, g.p_a)) < 1e-9


def test_refined_points_are_the_true_closest():
    a = _run_with_arcs()
    b = [PathLine((60.0, -10.0, -1.0), (90.0, 40.0, 1.0))]
    ap = cp.approaches(a, b, 6.0)[0]  # the crossing on the bend (the second is b's end, by a's last line)
    assert ap.index == 1
    # the gap is square to both tangents at a true closest pair
    gap = np.subtract(ap.p_a, ap.p_b)
    assert abs(np.dot(gap, ap.t_a)) < 1e-9 and abs(np.dot(gap, ap.t_b)) < 1e-9


def test_two_crossings_with_neighbouring_pieces_of_b_stay_two():
    a = [PathLine((0.0, 0.0, 0.0), (100.0, 0.0, 0.0))]
    b = [PathLine((10.0, -30.0, 0.0), (20.0, 30.0, 0.0)), PathLine((20.0, 30.0, 0.0), (30.0, -30.0, 0.0))]
    found = cp.approaches(a, b, 4.0)
    assert [ap.x for ap in found] == pytest.approx([15.0, 25.0], abs=1e-9)
    assert all(ap.distance < 1e-9 for ap in found)


def test_a_zig_zag_crosses_three_times():
    a = [PathLine((0.0, 0.0, 0.0), (100.0, 0.0, 0.0))]
    corners = [(10.0, -20.0, 1.0), (20.0, 20.0, 1.0), (30.0, -20.0, 1.0), (40.0, 20.0, 1.0)]
    b = [PathLine(p, q) for p, q in itertools.pairwise(corners)]
    found = cp.approaches(a, b, 4.0)
    assert [ap.x for ap in found] == pytest.approx([15.0, 25.0, 35.0], abs=1e-9)
    assert [ap.distance for ap in found] == pytest.approx([1.0] * 3, abs=1e-9)
    back = cp.approaches([reversed_piece(a[0])], [reversed_piece(p) for p in reversed(b)], 4.0)
    assert [ap.x for ap in back] == pytest.approx([65.0, 75.0, 85.0], abs=1e-9)


def test_a_crossing_near_a_joint_of_a_is_one_approach():
    a = _run_with_arcs()  # a line to (60, 0, 0), then a bend
    for x in (59.5, 60.0, 60.5):
        b = [PathLine((x, -30.0, 1.0), (x, 30.0, 1.0))]
        found = [ap for ap in cp.approaches(a, b, 3.0) if ap.distance < 1.5]
        assert len(found) == 1


def test_a_tiny_lift_is_no_hump():
    line = PathLine((0.0, 0.0, 0.0), (200.0, 0.0, 0.0))
    for h in (1e-15, 1e-9, 5e-7):
        hp = cp.hump(line, 100.0, 10.0, h, (0, 0, 1), 10.0)
        assert hp.pieces == (line,) and hp.extra == 0 and hp.reason is None
    hp = cp.hump(line, 100.0, 10.0, 1e-6, (0, 0, 1), 10.0)
    assert all(p.length >= 1e-6 for p in hp.pieces)


def test_the_box_holds_every_piece_and_far_runs_have_no_approach():
    """T4 (the router's cost): `approaches` skips two runs whose boxes are more than reach apart, so the box must
    hold every point of each piece (an arc's whole circle's); runs just within reach still meet."""
    arc = _arc((50.0, -30.0, 2.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), math.pi / 2, 30.0)
    run = [PathLine((0.0, -30.0, 2.0), (50.0, -30.0, 2.0)), arc]
    lo, hi = cp._box(run)
    pts = [cp._at(arc, s) for s in np.linspace(0.0, arc.angle, 50)] + [np.asarray(run[0].start)]
    assert all(np.all(p >= lo - 1e-9) and np.all(p <= hi + 1e-9) for p in pts)
    top = max(p[1] for p in pts)
    near = [PathLine((70.0, top + 4.0, 2.0), (90.0, top + 4.0, 2.0))]
    far = [PathLine((70.0, top + 60.0, 2.0), (90.0, top + 60.0, 2.0))]
    assert cp.approaches(run, near, 5.0) and not cp.approaches(run, far, 5.0)
