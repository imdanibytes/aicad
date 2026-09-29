"""Pattern-joint fuzz (spec §3.6, the pattern-joints row of §8.8): random
point sets (squares, regular n-gons for n = 3..8, rectangles and random
asymmetric sets), each turned by a random angle and permuted. The candidate
turns of `candidate_turns` equal a brute-force search (every 0.01deg, each
local best refined to 1e-9deg; as sets, within 1e-6deg); moving one point
by more than the 1e-3 mm tolerance leaves no candidate; a rectangle with
unequal sides has exactly 2."""
import math
import random

import numpy as np
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad.kernel.frames import candidate_turns

TOL = 1e-3
ANGLE_TOL = 1e-6


def _turned(points, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(c * u - s * v, s * u + c * v) for u, v in points]


def _error(anchor: np.ndarray, moving: np.ndarray, deg: np.ndarray) -> np.ndarray:
    """For each turn in `deg`: the largest distance from a turned moving
    point to its nearest anchor point (the pairing is a bijection whenever
    this is below half the smallest anchor spacing, which the sets here keep
    far above the tolerance)."""
    a = np.radians(deg)[:, None]
    c, s = np.cos(a), np.sin(a)
    u = c * moving[None, :, 0] - s * moving[None, :, 1]
    v = s * moving[None, :, 0] + c * moving[None, :, 1]
    d = np.hypot(u[:, :, None] - anchor[None, None, :, 0], v[:, :, None] - anchor[None, None, :, 1])
    return d.min(axis=2).max(axis=1)


def brute_force(anchor, moving) -> list[float]:
    """Every turn (in [0, 360)) that lands each moving point within TOL of
    an anchor point, found without `candidate_turns`' construction: a scan
    every 0.01deg, each local minimum refined by golden-section search to
    1e-9deg, kept when its error is (numerically) zero."""
    if len(anchor) != len(moving):
        return []
    a, m = np.array(anchor, float), np.array(moving, float)
    grid = np.arange(0.0, 360.0, 0.01)
    err = _error(a, m, grid)
    found = []
    for i in np.nonzero((err <= np.roll(err, 1)) & (err <= np.roll(err, -1)))[0]:
        lo, hi = grid[i] - 0.01, grid[i] + 0.01
        g = (math.sqrt(5) - 1) / 2
        while hi - lo > 1e-9:
            x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
            e1, e2 = _error(a, m, np.array([x1, x2]))
            if e1 <= e2:
                hi = x2
            else:
                lo = x1
        best = (lo + hi) / 2
        if _error(a, m, np.array([best]))[0] <= TOL:
            found.append(best % 360.0)
    out = []
    for t in sorted(found):
        if not any(_close(t, o) for o in out):
            out.append(t)
    return out


def _close(a: float, b: float, tol: float = ANGLE_TOL) -> bool:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d) <= tol


def _same_turns(got, want):
    assert len(got) == len(want), (got, want)
    for t in got:
        assert any(_close(t, w) for w in want), (got, want)


def _regular(n: int, r: float, start: float):
    return [(r * math.cos(math.radians(start + 360 * i / n)), r * math.sin(math.radians(start + 360 * i / n)))
            for i in range(n)]


def _asymmetric(rng: random.Random, n: int):
    """`n` points in a 100mm square, at least 5mm apart, centred; resampled
    until no turn but 0 maps the set onto itself (checked by brute force)."""
    while True:
        pts = []
        while len(pts) < n:
            p = (rng.uniform(-50, 50), rng.uniform(-50, 50))
            if all(math.dist(p, q) >= 5 for q in pts):
                pts.append(p)
        cu, cv = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
        pts = [(u - cu, v - cv) for u, v in pts]
        if len(brute_force(pts, pts)) == 1:
            return pts


@st.composite
def point_sets(draw):
    """`(anchor points, expected symmetry count)`: a square, a regular
    n-gon, a rectangle or an asymmetric set."""
    kind = draw(st.sampled_from(["square", "ngon", "rect", "asym"]))
    if kind == "square":
        return _regular(4, draw(st.floats(3, 80)), draw(st.floats(0, 360))), 4
    if kind == "ngon":
        n = draw(st.integers(3, 8))
        return _regular(n, draw(st.floats(3, 80)), draw(st.floats(0, 360))), n
    if kind == "rect":
        w, h = draw(st.floats(3, 80)), draw(st.floats(3, 80))
        assume(abs(w - h) > 1)
        return [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], 2
    rng = random.Random(f"m2a-pattern-joints-{draw(st.integers(0, 10 ** 6))}")
    return _asymmetric(rng, draw(st.integers(3, 7))), 1


@st.composite
def moved(draw):
    """`(anchor, moving, turn, symmetry)`: `moving` is `anchor` turned by
    `-turn` and permuted, so turning it by `turn` lands it back."""
    anchor, symmetry = draw(point_sets())
    turn = draw(st.floats(0, 360, exclude_max=True))
    moving = _turned(anchor, -turn)
    order = draw(st.permutations(range(len(moving))))
    return anchor, [moving[i] for i in order], turn, symmetry


@settings(deadline=None)
@given(moved())
def test_candidate_turns_equal_a_brute_force_search(case):
    anchor, moving, turn, symmetry = case
    got = candidate_turns(anchor, moving)
    assert got == sorted(got) and all(0 <= t < 360 for t in got)
    _same_turns(got, brute_force(anchor, moving))
    assert len(got) == symmetry
    assert any(_close(t, turn % 360.0, 1e-6) for t in got)


@settings(deadline=None)
@given(moved(), st.floats(1.01 * TOL, 1.0), st.floats(0, 360), st.data())
def test_a_point_off_by_more_than_the_tolerance_leaves_no_turn(case, off, direction, data):
    anchor, moving, _, _ = case
    # The candidates are exact: the moving point farthest from the centre
    # is put on an anchor point and every other point is checked. So move a
    # point that stays nearer the centre than the farthest one.
    k = data.draw(st.integers(0, len(moving) - 1))
    u, v = moving[k]
    a = math.radians(direction)
    shifted = (u + off * math.cos(a), v + off * math.sin(a))
    others = max(math.hypot(*p) for i, p in enumerate(moving) if i != k)
    assume(math.hypot(*shifted) < others - 1e-6)
    moving = moving[:k] + [shifted] + moving[k + 1:]
    assert candidate_turns(anchor, moving) == []


@settings(deadline=None)
@given(st.floats(3, 80), st.floats(3, 80), st.floats(0, 360), st.permutations(range(4)))
def test_a_rectangle_with_unequal_sides_has_exactly_two(w, h, turn, order):
    assume(abs(w - h) > 10 * TOL)
    rect = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    moving = _turned(rect, turn)
    turns = candidate_turns(rect, [moving[i] for i in order])
    assert len(turns) == 2
    assert _close(turns[1] - turns[0], 180.0, 1e-6)
