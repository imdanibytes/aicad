"""Pattern-joint fuzz (spec §3.6, the pattern-joints row of §8.8): random
point sets (squares, regular n-gons for n = 3..8, rectangles and random
asymmetric sets), each turned by a random angle and permuted, exact or with
every point jittered by up to half the 1e-3 mm tolerance, or with one point
moved well off. `candidate_turns` finds exactly the pairings a brute-force
search finds (every 0.01deg, each local best refined to 1e-9deg, kept when
every point is within the tolerance): no fitting pattern is refused and
each candidate fits. A rectangle with unequal sides has exactly 2."""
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


def _pairing(anchor, moving, deg: float) -> tuple[int, ...]:
    """Which anchor point each moving point, turned `deg`, is nearest."""
    c, sn = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return tuple(min(range(len(anchor)), key=lambda i: math.dist((c * u - sn * v, sn * u + c * v), anchor[i]))
                 for u, v in moving)


def _fits(anchor, moving, deg: float) -> float:
    return float(_error(np.array(anchor, float), np.array(moving, float), np.array([deg]))[0])


def brute_force(anchor, moving) -> dict[tuple[int, ...], tuple[float, float]]:
    """`{pairing: (turn, error)}` for every turn (in [0, 360)) that lands
    each moving point within TOL of an anchor point, found without
    `candidate_turns`' construction: a scan every 0.01deg, each local
    minimum of the largest error refined by golden-section search to
    1e-9deg, kept when that error is within TOL; keyed by the pairing it
    makes (which anchor point each moving point lands on)."""
    if len(anchor) != len(moving):
        return {}
    a, m = np.array(anchor, float), np.array(moving, float)
    grid = np.arange(0.0, 360.0, 0.01)
    err = _error(a, m, grid)
    found = {}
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
        best = ((lo + hi) / 2) % 360.0
        e = _fits(anchor, moving, best)
        if e <= TOL:
            key = _pairing(anchor, moving, best)
            if key not in found or e < found[key][1]:
                found[key] = (best, e)
    return found


def _check_against_brute_force(anchor, moving):
    """The candidates are the brute force's fitting pairings, one turn each,
    and every candidate fits. Returns the candidates."""
    want = brute_force(anchor, moving)
    # a pattern whose best error sits on the tolerance itself is left out:
    # golden-section search and the closed form may round it either way
    assume(all(abs(e - TOL) > 1e-9 for _, e in want.values()))
    got = candidate_turns(anchor, moving)
    assert got == sorted(got) and all(0 <= t < 360 for t in got)
    for t in got:
        assert _fits(anchor, moving, t) <= TOL + 1e-12, (t, got)
    assert sorted(_pairing(anchor, moving, t) for t in got) == sorted(want), (got, want)
    return got


def _close(a: float, b: float, tol: float = ANGLE_TOL) -> bool:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d) <= tol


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
    got = _check_against_brute_force(anchor, moving)
    assert len(got) == symmetry
    # a reported turn may be snapped to a round one that also fits
    radius = max(math.hypot(*p) for p in moving)
    assert any(_close(t, turn % 360.0, math.degrees(2 * TOL / radius)) for t in got)


@settings(deadline=None)
@given(moved(), st.data())
def test_jittered_sets_equal_a_brute_force_search(case, data):
    """Every point jittered by up to half the tolerance: the pattern still
    fits (at the true turn every point is within 0.71 x TOL), and nothing
    that fits is refused."""
    anchor, moving, turn, symmetry = case
    # seeded, so every example jitters every point (drawn floats shrink to 0)
    rng = random.Random(f"m2a-pattern-jitter-{data.draw(st.integers(0, 10 ** 6))}")
    moving = [(u + rng.uniform(-TOL / 2, TOL / 2), v + rng.uniform(-TOL / 2, TOL / 2)) for u, v in moving]
    got = _check_against_brute_force(anchor, moving)
    assert len(got) >= 1


@settings(deadline=None)
@given(moved(), st.floats(0.01, 1.0), st.floats(0, 360), st.data())
def test_a_point_moved_well_off_equals_a_brute_force_search(case, off, direction, data):
    """One point moved 0.01-1mm: whether a best turn can still absorb it is
    the brute force's call, and `candidate_turns` agrees."""
    anchor, moving, _, _ = case
    k = data.draw(st.integers(0, len(moving) - 1))
    u, v = moving[k]
    a = math.radians(direction)
    moving = moving[:k] + [(u + off * math.cos(a), v + off * math.sin(a))] + moving[k + 1:]
    _check_against_brute_force(anchor, moving)


@settings(deadline=None)
@given(st.floats(3, 80), st.floats(3, 80), st.floats(0, 360), st.permutations(range(4)))
def test_a_rectangle_with_unequal_sides_has_exactly_two(w, h, turn, order):
    assume(abs(w - h) > 10 * TOL)
    rect = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    moving = _turned(rect, turn)
    turns = candidate_turns(rect, [moving[i] for i in order])
    assert len(turns) == 2
    assert _close(turns[1] - turns[0], 180.0, math.degrees(2 * TOL / math.hypot(w / 2, h / 2)))


def test_a_seeded_sweep_of_jittered_sets_equals_a_brute_force_search():
    """100 fixed-seed cases (the derandomized profile draws simple sets):
    rectangles, regular n-gons and asymmetric sets, turned, permuted and
    jittered by up to half the tolerance on every point."""
    rng = random.Random("m2a-pattern-joints-sweep")
    for _ in range(100):
        kind = rng.choice(["rect", "ngon", "asym"])
        if kind == "rect":
            w, h = rng.uniform(5, 80), rng.uniform(5, 80)
            anchor = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        elif kind == "ngon":
            anchor = _regular(rng.randint(3, 8), rng.uniform(3, 80), rng.uniform(0, 360))
        else:
            anchor = _asymmetric(rng, rng.randint(3, 6))
        moving = _turned(anchor, -rng.uniform(0, 360))
        rng.shuffle(moving)
        moving = [(u + rng.uniform(-TOL / 2, TOL / 2), v + rng.uniform(-TOL / 2, TOL / 2)) for u, v in moving]
        want = brute_force(anchor, moving)
        if any(abs(e - TOL) <= 1e-9 for _, e in want.values()):
            continue
        got = candidate_turns(anchor, moving)
        assert got and all(_fits(anchor, moving, t) <= TOL + 1e-12 for t in got)
        assert sorted(_pairing(anchor, moving, t) for t in got) == sorted(want), (kind, got, want)
