"""A cable's path (W1 spec §4): a free span is the shortest arc-line-arc between two oriented points at its radius,
never shorter than the straight line between them; a chain section is the chain's own length at every pose; the
worst pose is sampled with a bound that makes the sample never short. Pure: no OpenCascade."""
import math

import numpy as np
import pytest

from aicad import mm
from aicad.kits.cnc import DragChain
from aicad.kits.wiring.path import (PathArc, PathLine, Motion, Way, chain_line, moved_span, reversed_piece, room, sample,
                                    solve, span)


def test_a_quarter_turn_off_an_end_is_an_arc_and_a_line():
    """Spec §10: an end leaving +x and a clip 35mm ahead and 200mm to its side running +y, at R35: a quarter arc and
    165mm of line, 220.0mm (the draft's filleted polyline gave 193.1, 27mm short)."""
    s = span(Way((0, 0, 0), (1, 0, 0)), Way((35, 200, 0), (0, 1, 0)), 35)
    assert [type(p) for p in s.pieces] == [PathArc, PathLine]
    assert s.pieces[0].length == pytest.approx(35 * math.pi / 2) and s.pieces[1].length == pytest.approx(165)
    assert round(s.length, 1) == 220.0
    assert s.pieces[-1].end == pytest.approx((35, 200, 0))  # through the clip, along it
    assert s.pieces[0].end_tangent == pytest.approx((0, 1, 0)) and s.pieces[1].tangent == pytest.approx((0, 1, 0))


def test_a_u_turn_with_too_little_room_has_no_span_and_says_how_much_it_needs():
    """Spec §10: two points 60mm apart that need a U-turn at R45: none; it needs 2R, 90mm."""
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((0, 60, 0), (-1, 0, 0))
    assert span(a, b, 45) is None
    assert room(a, b, 45) == 90.0
    half = span(Way((0, 0, 0), (1, 0, 0)), Way((0, 90, 0), (-1, 0, 0)), 45)  # at 2R: a half turn, drawn
    assert half.length == pytest.approx(45 * math.pi) and [type(p) for p in half.pieces] == [PathArc]
    assert half.pieces[0].mid == pytest.approx((45, 45, 0)) and half.pieces[0].end == pytest.approx((0, 90, 0))


def test_a_half_turn_each_way_is_drawn_round_its_own_centres():
    """Found by the FUZZ task's path property: an end 1mm behind the other, both along +x, at R5: two half turns and
    the 1mm between (LSL, 2πR + 1); u + d = 0 says no side, the word does."""
    s = span(Way((1, 0, 0), (1, 0, 0)), Way((0, 0, 0), (1, 0, 0)), 5)
    assert s.length == pytest.approx(10 * math.pi + 1) and [type(p) for p in s.pieces] == [PathArc, PathLine, PathArc]
    assert all(np.isfinite(p.end).all() for p in s.pieces) and s.pieces[-1].end == pytest.approx((0, 0, 0))
    assert s.pieces[0].end_tangent == pytest.approx((-1, 0, 0)) and s.pieces[-1].end_tangent == pytest.approx((1, 0, 0))


def test_a_span_is_never_shorter_than_its_chord_and_is_smooth():
    rng = np.random.default_rng(1)
    for _ in range(200):
        u, v = rng.normal(size=3), rng.normal(size=3)
        q = rng.uniform(-300, 300, size=3)
        s = span(Way((0, 0, 0), tuple(u / np.linalg.norm(u))), Way(tuple(q), tuple(v / np.linalg.norm(v))), 35)
        if s is None:
            continue
        assert s.length >= np.linalg.norm(q) - 1e-6
        assert sum(p.length for p in s.pieces) == pytest.approx(s.length, abs=1e-6)
        for x, y in zip(s.pieces, s.pieces[1:]):
            assert x.end == pytest.approx(y.start, abs=1e-6) and x.end_tangent == pytest.approx(y.tangent, abs=1e-6)
        assert s.pieces[-1].end == pytest.approx(tuple(q), abs=1e-6)
        assert s.pieces[-1].end_tangent == pytest.approx(tuple(v / np.linalg.norm(v)), abs=1e-6)


def test_the_planar_words_and_the_solver_agree_in_any_plane():
    """The same quarter turn laid in a tilted plane: the same 220.0mm, through the solver's planar path."""
    c, s = math.cos(0.7), math.sin(0.7)
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    a = Way((0, 0, 0), tuple(turn @ [1, 0, 0]))
    b = Way(tuple(turn @ [35, 200, 0]), tuple(turn @ [0, 1, 0]))
    assert span(a, b, 35).length == pytest.approx(219.978, abs=1e-3)


def test_the_chain_section_is_the_chains_length_at_every_pose():
    """Spec §7, §10: a 600mm stroke on R48: igus' 300 + 195 = 495mm, 25 links, 500mm; the section through it the
    same 500mm wherever its moving end is."""
    chain = DragChain("IGUS_08_30_R48", stroke=600 * mm)
    assert chain.length.value == pytest.approx(500) and chain.links == 25
    for q in (-300, -120, 0, 150, 300):
        pieces = chain_line(chain.length.value, 48, chain.spec.outer_h.value, q, 5.0)
        assert sum(p.length for p in pieces) == pytest.approx(500)
        assert pieces[0].start == pytest.approx((0, 5, 9.65)) and pieces[-1].end == pytest.approx((q, 5, 105.65))
    back = [reversed_piece(p) for p in reversed(chain_line(500, 48, 19.3, 0))]
    assert back[0].start == pytest.approx((0, 0, 105.65)) and back[-1].end == pytest.approx((0, 0, 9.65))
    assert back[1].tangent == pytest.approx((1, 0, 0)) and back[1].end_tangent == pytest.approx((-1, 0, 0))


def test_the_worst_pose_is_sampled_at_1mm_never_short():
    """A clip moved 300mm along y past an end: 301 poses, a 0.5mm bound; the reported worst is never under a 0.1mm
    sweep's, and at most the bound over it."""
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((200, 100, 0), (0, 1, 0))
    s = sample(a, b, 35, {}, {0: ("shift", (0, 1, 0))}, [Motion(-150, 150, 0)])
    assert (s.poses, s.steps, s.bound, s.broken) == (301, (1.0,), 0.5, None)
    ys = np.linspace(-150, 150, 3001)
    fine, _ = solve(np.zeros((3001, 3)), np.tile([1, 0, 0], (3001, 1)),
                    np.stack([np.full(3001, 200), 100 + ys, np.zeros(3001)], 1), np.tile([0, 1, 0], (3001, 1)), 35)
    assert np.nanmax(fine) <= s.worst <= np.nanmax(fine) + s.bound
    assert s.worst_at == (150.0,) and s.shortest == pytest.approx(219.978, abs=1e-3)


def test_two_slides_make_a_grid_and_a_bound_each():
    """Spec §4: a span on X's 300mm and Z's 80mm: 301 x 81 poses, 0.5mm a slide."""
    s = sample(Way((0, 0, 0), (0.6, 0.8, 0)), Way((150, 80, 60), (0, 0.6, 0.8)), 45, {0: ("shift", (1, 0, 0))},
               {1: ("shift", (0, 0, 1))}, [Motion(-150, 150, 0), Motion(-40, 40, 0)])
    assert (s.poses, s.bound, s.motions) == (301 * 81, 1.0, (0, 1))


def test_a_swing_is_sampled_at_the_step_that_keeps_its_bound():
    """Spec §4: (r + 2R)·Δφ/2 at most 0.5mm."""
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((100, 50, 0), (0, 1, 0)), 20, {},
               {0: ("turn", (100, 0, 0), (0, 0, 1))}, [Motion(-20, 20, 0, turn=True)])
    assert s.bound <= 0.5 and math.radians(s.steps[0]) * (50 + 40) / 2 <= 0.5 + 1e-9


def test_a_span_both_ends_of_which_move_together_is_one_length():
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((35, 200, 0), (0, 1, 0))
    same = ("shift", (1, 0, 0))
    s = sample(a, b, 35, {0: same}, {0: same}, [Motion(-150, 150, 0)])
    assert s.motions == () and s.poses == 1 and round(s.worst, 1) == 220.0 and s.bound == 0.0


def test_a_pose_where_it_cant_turn_is_named():
    """The clip slides until the U-turn has under 2R: the first such pose."""
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((0, 100, 0), (-1, 0, 0)), 45, {}, {0: ("shift", (0, -1, 0))},
               [Motion(0, 30, 0)])
    assert s.broken == (11.0,)


def test_a_span_shifted_whole_is_solved_once():
    """Measured 11: a sweep re-solves a cable at every step; a span both of whose ends a step shifts alike is the
    span solved before, shifted (to 1e-9mm)."""
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((35, 200, 10), (0, 1, 0))
    first = moved_span(a, b, 35)
    shifted = moved_span(Way((150, -20, 5), a.direction), Way((185, 180, 15), b.direction), 35)
    assert shifted.length == pytest.approx(first.length) == pytest.approx(span(a, b, 35).length)
    for p, q in zip(first.pieces, shifted.pieces):
        assert np.subtract(q.end, p.end) == pytest.approx((150, -20, 5), abs=1e-9)
