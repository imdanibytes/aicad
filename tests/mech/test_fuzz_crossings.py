"""Fuzzing the hump's invariants (crossings spec §6, pure).

- For any angle of at least CROSS_MIN and any lift h ≤ 2R, the humped axis keeps r_a + r_b from b's axis.
- The added length is the pieces' sum less the straight they replace; every joint is tangent; merged humps too.
- An approach is the same pair of points whichever way either run is ordered."""
import itertools
import math

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kits.wiring import crossing_path as cp
from aicad.kits.wiring.path import PathArc, PathLine, _arc, reversed_piece

thetas = st.floats(cp.CROSS_MIN.value, math.pi / 2)
radii = st.floats(0.5, 10.0)
bends = st.floats(10.0, 200.0)
margins = st.floats(0.0, 50.0)


def _points(piece, step=0.05):
    if isinstance(piece, PathLine):
        m = max(2, math.ceil(piece.length / step))
        return np.linspace(piece.start, piece.end, m + 1)
    side = np.subtract(piece.centre, piece.start) / piece.radius
    a = np.linspace(0, piece.angle, max(2, math.ceil(piece.length / step)) + 1)[:, None]
    return np.asarray(piece.centre) - piece.radius * np.cos(a) * side + piece.radius * np.sin(a) * np.asarray(
        piece.tangent)


def _joints_tangent(pieces):
    for p, q in itertools.pairwise(pieces):
        assert np.linalg.norm(np.subtract(p.end, q.start)) < 1e-9
        assert np.linalg.norm(np.subtract(p.end_tangent, q.tangent)) < 1e-9


def _crossing(theta, r_a, r_b, R, lead, tail):
    """a along x, b's axis through a's crossing point at theta in z = 0 (the axes meet): a's hump laid over it."""
    h = r_a + r_b
    c = h / math.sin(theta)
    L = cp.ramp_run(h, R)
    x0 = lead + c + L
    line = PathLine((0.0, 0.0, 0.0), (x0 + c + L + tail, 0.0, 0.0))
    tb = np.array([math.cos(theta), math.sin(theta), 0.0])
    b = [PathLine(tuple(np.array([x0, 0, 0]) - 300 * tb), tuple(np.array([x0, 0, 0]) + 300 * tb))]
    return line, b, x0, tb


@given(thetas, radii, radii, bends, margins, margins)
def test_the_hump_keeps_clear_of_b(theta, r_a, r_b, R, lead, tail):
    line, b, x0, tb = _crossing(theta, r_a, r_b, R, lead, tail)
    ap, = cp.approaches([line], b, r_a + r_b + 1.0)
    lift = cp.lift_of(ap, r_a, r_b)
    assert lift.chosen and lift.n == (0.0, 0.0, 1.0)
    assert abs(lift.h - (r_a + r_b)) < 1e-9 and abs(lift.theta - theta) < 1e-9
    hp = cp.hump(line, ap.x, lift.c, lift.h, lift.n, R)
    assert hp.reason is None
    pts = np.concatenate([_points(p) for p in hp.pieces])
    rel = pts - np.array([x0, 0.0, 0.0])
    off = rel - np.outer(rel @ tb, tb)
    assert np.linalg.norm(off, axis=1).min() >= r_a + r_b - 1e-6


@given(thetas, radii, radii, bends, margins, margins, st.floats(0.0, 1.0), st.floats(20.0, 500.0),
       st.floats(0.1, 1.5), st.booleans())
def test_a_partial_lift_over_a_line_or_an_arc_keeps_clear(theta, r_a, r_b, R, lead, tail, part, Rb, alpha, bent):
    """b's axis `part` of r_a + r_b below a's, so a is lifted the rest; b a line, or an arc in the plane of its
    tangent and n, bending away from a."""
    r = r_a + r_b
    gap = part * r
    assume(gap == 0 or gap > 1e-5)  # a gap under MEET_TOL is a meeting, signed by aicad's rule
    line, _, x0, tb = _crossing(theta, r_a, r_b, R, lead, tail)
    n = np.array([0.0, 0.0, 1.0])
    top = np.array([x0, 0.0, -gap])
    if bent:
        centre = top - Rb * n
        start = centre + Rb * (math.cos(alpha) * n - math.sin(alpha) * tb)
        b = [_arc(start, math.sin(alpha) * n + math.cos(alpha) * tb, -(math.cos(alpha) * n - math.sin(alpha) * tb),
                  2 * alpha, Rb)]
    else:
        b = [PathLine(tuple(top - 300 * tb), tuple(top + 300 * tb))]
    found = cp.approaches([line], b, r + 1.0)
    assert len(found) == 1
    lift = cp.lift_of(found[0], r_a, r_b)
    assert lift.n == pytest.approx((0, 0, 1), abs=1e-12)
    assert abs(lift.h - (r - gap)) < 1e-9
    hp = cp.hump(line, found[0].x, lift.c, lift.h, lift.n, R)
    assert hp.reason is None
    pts = np.concatenate([_points(p, 0.1) for p in hp.pieces])
    if bent:
        v = pts - centre
        psi = np.clip(np.arctan2(v @ tb, v @ n), -alpha, alpha)
        near = centre + Rb * (np.cos(psi)[:, None] * n + np.sin(psi)[:, None] * tb)
        dist = np.linalg.norm(pts - near, axis=1)
    else:
        rel = pts - top
        dist = np.linalg.norm(rel - np.outer(rel @ tb, tb), axis=1)
    assert dist.min() >= r - 1e-6


@given(thetas, radii, radii, bends, margins, margins)
def test_extra_is_the_pieces_less_the_straight_and_joints_are_tangent(theta, r_a, r_b, R, lead, tail):
    line, _, x0, _ = _crossing(theta, r_a, r_b, R, lead, tail)
    hp = cp.hump(line, x0, (r_a + r_b) / math.sin(theta), r_a + r_b, (0, 0, 1), R)
    assert hp.reason is None
    assert abs(sum(p.length for p in hp.pieces) - line.length - hp.extra) < 1e-6
    for p in hp.pieces:
        if isinstance(p, PathArc):
            assert p.radius == R
    _joints_tangent(hp.pieces)


@given(st.floats(0.0, 1.0), st.floats(0.2, 10.0), st.floats(0.2, 10.0), st.floats(1.0, 15.0), st.floats(1.0, 15.0),
       st.floats(-60.0, 60.0), bends)
def test_merged_humps_cover_both_and_stay_tangent(where, h1, h2, c1, c2, apart, R):
    R = max(R, 10.0)
    L = cp.ramp_run(max(h1, h2), R)
    room = 2 * (c1 + c2 + 2 * L + abs(apart) + 5)
    line = PathLine((0.0, 0.0, 0.0), (room + 100 * where, 0.0, 0.0))
    x1 = room / 2
    hp = cp.hump_many(line, [(x1, c1, h1), (x1 + apart, c2, h2)], (0, 1, 0), R)
    assert hp.reason is None
    assert abs(sum(p.length for p in hp.pieces) - line.length - hp.extra) < 1e-6
    _joints_tangent(hp.pieces)
    # every top's extent lies at its lift or higher
    pts = np.concatenate([_points(p, 0.2) for p in hp.pieces])
    for x, c, h in ((x1, c1, h1), (x1 + apart, c2, h2)):
        on = np.abs(pts[:, 0] - x) <= c - 1e-6
        assert (pts[on, 1] >= h - 1e-9).all()


@given(st.floats(20.0, 140.0), st.floats(5.0, 110.0), st.floats(15.0, 165.0), st.floats(10.0, 60.0),
       st.floats(-3.0, 3.0), st.booleans())
def test_an_approach_is_the_same_whichever_way_runs_go(bend_deg, at, cross_deg, R, z, b_back):
    first = PathLine((0.0, 0.0, 0.0), (50.0, 0.0, 0.0))
    bend = _arc(first.end, first.tangent, (0.0, 1.0, 0.0), math.radians(bend_deg), R)
    last = PathLine(bend.end, tuple(np.add(bend.end, np.multiply(bend.end_tangent, 60.0))))
    a = [first, bend, last]
    # b runs across a, never along it (nor tangent to its bend): at least CROSS_MIN to every tangent of a
    off = min(abs(cross_deg - g) for g in (0.0, bend_deg)) if not 0 <= cross_deg <= bend_deg else 0.0
    assume(off >= 15.0 and min(abs(cross_deg - 180), abs(cross_deg - 180 - bend_deg)) >= 15.0)
    # b crosses a's path somewhere along it, at an angle to the x axis
    total = sum(p.length for p in a)
    s = at / 110.0 * total
    for k, p in enumerate(a):
        if s <= p.length or k == 2:
            break
        s -= p.length
    point = np.asarray(cp._at(p, s if isinstance(p, PathLine) else s / p.radius)) + (0, 0, z)
    d = np.array([math.cos(math.radians(cross_deg)), math.sin(math.radians(cross_deg)), 0.0])
    b = [PathLine(tuple(point - 80 * d), tuple(point + 80 * d))]
    if b_back:
        b = [reversed_piece(b[0])]
    rev = [reversed_piece(q) for q in reversed(a)]
    fwd, back = cp.approaches(a, b, 4.0), cp.approaches(rev, b, 4.0)
    assert len(fwd) == len(back)
    for f, r in zip(fwd, reversed(back)):
        assert np.linalg.norm(np.subtract(f.p_a, r.p_a)) < 1e-9
        assert np.linalg.norm(np.subtract(f.p_b, r.p_b)) < 1e-9
        if r.index == len(a) - 1 - f.index:  # (at a joint the point may be read on either piece)
            assert abs(r.x - (rev[r.index].length - f.x)) < 1e-9
