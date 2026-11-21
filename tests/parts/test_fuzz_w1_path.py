"""Fuzzing W1's cable path (W1 spec §10.2, pure Python): random oriented ends, radii and motions.

- The path (`parts.cable_path.span`): never shorter than the straight line between its ends; it leaves its first end
  and arrives at its last along their directions; tangent and continuous at every joint; every arc at R (nowhere
  tighter than 1/R) and at most a half turn.
- The bound's premise: moving one end by δ changes the span's length by at most |δ| while it keeps its word (the
  same sides, from `_solve`) along the whole move (W1 fix batch 4: read along it, not at its two ends only); over a
  sweep, no step within a word changes it by more than the test's own rate (the ends' relative speed |va − vb| for a
  slide, (r + 2R) per radian for a swing) times the step.
- Close passes (W1 fix batch 4): a stroke whose ends pass close at mismatched angles, where the word changes between
  samples, is refined there: its worst is never under a 0.004mm sweep's, and it never reports a length where that
  sweep finds a window it can't turn wider than twice `FINE`.
- The bound itself: `sample`'s bound is at least half its spacing times that rate, summed over its motions, the rate
  computed here and not read from `sample` (W1 fixes, task 8 review 1: within a word a slide's longest pose is at a
  stroke's end, always sampled, so a sweep alone can't see a bound too small).
- Never short (`sample`): over one slide, the reported worst is at least a 0.1mm sweep's maximum and at most that plus
  its bound, the shortest at most the sweep's minimum plus the bound; over a box of two or three slides, at least
  every random pose's length, and the worst less its bound is the length at its own pose, also with the grid
  widened past `MAX_POSES` (Decision 4). A swing the same, swept at a tenth of its step and turned here by
  Rodrigues' formula, not `cable_path._rotate`. Where the word changes the length can jump (Decision 33): the
  sampler refines there down to `FINE` (W1 fix batch 4), so only a jump narrower than that is the documented gap.
- The chain (`chain_line`): the in-chain section is `DragChain.length` long at any place of its moving end, for any
  catalogue chain and stroke, tangent throughout.
"""
import math
from unittest import mock

import numpy as np
import pytest
from hypothesis import assume, event, example, given
from hypothesis import strategies as st

from aicad.core.units import mm
from aicad.kits.cnc import chain_data
from aicad.kits.cnc import DragChain
from aicad.cables import path as cable_path
from aicad.cables.path import PIECE_TOL, PathArc, Motion, Way, _solve, chain_line, sample, solve, span

TOL = 1e-6

coords = st.floats(-300, 300, allow_nan=False)
points = st.tuples(coords, coords, coords)
radii = st.floats(5, 60)


@st.composite
def directions(draw):
    """A unit vector, uniform on the sphere (shrinking to +x)."""
    z, t = draw(st.floats(-1, 1)), draw(st.floats(0, 2 * math.pi))
    return (math.sqrt(1 - z * z) * math.cos(t), math.sqrt(1 - z * z) * math.sin(t), z)


@st.composite
def planar_directions(draw):
    t = draw(st.floats(0, 2 * math.pi))
    return (math.cos(t), math.sin(t), 0.0)


@st.composite
def ways(draw, planar=False):
    p = draw(points)
    d = draw(planar_directions() if planar else directions())
    return Way((p[0], p[1], 0.0) if planar else p, d)


def _close(a, b, tol=TOL) -> bool:
    return math.dist(a, b) <= tol * max(1.0, math.hypot(*a))


@given(st.one_of(st.tuples(ways(), ways()), st.tuples(ways(planar=True), ways(planar=True))), radii)
def test_the_path_is_tangent_at_r_and_never_under_its_chord(ends, radius):
    a, b = ends
    found = span(a, b, radius)
    assume(found is not None)
    pieces = found.pieces
    assert found.length >= math.dist(a.point, b.point) - TOL
    if not pieces:  # its ends one oriented point: nothing to draw
        assert found.length <= 3 * PIECE_TOL
        return
    assert found.length == pytest.approx(sum(p.length for p in pieces), abs=1e-6)
    assert _close(pieces[0].start, a.point, 1e-6) and _close(pieces[-1].end, b.point, 1e-6)
    assert _close(pieces[0].tangent, a.direction, 1e-6) and _close(pieces[-1].end_tangent, b.direction, 1e-6)
    for p, q in zip(pieces, pieces[1:]):
        assert _close(p.end, q.start, 1e-6) and _close(p.end_tangent, q.tangent, 1e-6)
    for p in pieces:
        if isinstance(p, PathArc):
            assert p.radius == pytest.approx(radius) and 0 <= p.angle <= math.pi + 1e-9
            assert math.dist(p.start, p.centre) == pytest.approx(radius, abs=1e-6)
            assert math.dist(p.end, p.centre) == pytest.approx(radius, abs=1e-6)


def _same_word(s1, s2, t1, t2) -> np.ndarray:
    """Whether each neighbouring pair of solutions keeps its word: both arcs turning toward the same sides (from
    `_solve`), and no arc's turn jumping by a quarter turn or more (another branch of the 3D solve)."""
    sides = (np.sum(s1[1:] * s1[:-1], axis=-1) > 0.9) & (np.sum(s2[1:] * s2[:-1], axis=-1) > 0.9)
    return sides & (np.abs(np.diff(t1)) + np.abs(np.diff(t2)) < math.pi / 2)


def _turns(P, U, Q, V, R):
    """`(lengths, side1, side2, turn1, turn2)` of the spans from (P, U) to (Q, V) at R (arrays (N, 3))."""
    lengths, d, s1, s2 = _solve(P, U, Q, V, R)
    u, v = cable_path._unit(np.asarray(U, dtype=float)), cable_path._unit(np.asarray(V, dtype=float))
    t1 = np.arccos(np.clip(np.sum(u * d, axis=-1), -1, 1))
    t2 = np.arccos(np.clip(np.sum(d * v, axis=-1), -1, 1))
    return lengths, s1, s2, t1, t2


ALONG = 65  # points along a move at which `test_an_end_moved_by_delta...` checks the word holds


# the fuzz profile's falsifying example (W1 fix batch 4): a = b, R 5, moved 1mm on along -y. Both ends of the move
# read as the same S-word, but for 0 < t < 0.498 none exists (the lateral offset is too large for the distance), so
# the length went 0 to 1.0000322, over |δ|: the word must hold along the whole move, not at its two ends only
@example(Way((0.0, 0.0, 0.0), (-0.02488641083740215, -0.9996902853162234, 0.0)),
         Way((0.0, 0.0, 0.0), (-0.02488641083740215, -0.9996902853162234, 0.0)), 5.0, (0.0, -1.0, 0.0))
@given(ways(), ways(), radii, st.tuples(*[st.floats(-1, 1)] * 3))
def test_an_end_moved_by_delta_changes_the_length_by_at_most_delta(a, b, radius, delta):
    """The bound's premise (Measured 3: |ΔL|/|ΔQ| at most 0.99994 over 19,297 random pairs), while the span keeps its
    word along the whole move (Decision 33's premise, read at `ALONG` points: both ends in one word is not enough, as
    the fuzz profile's example shows): where the shortest word changes, the length jumps (an end 1mm behind the
    other, both along +y, is a loop of 2πR + 1 where it was 0 long), and no step bounds that."""
    t = np.linspace(0.0, 1.0, ALONG)[:, None]
    moved = np.asarray(b.point, dtype=float) + t * np.asarray(delta, dtype=float)
    lengths, s1, s2, t1, t2 = _turns(np.tile(a.point, (ALONG, 1)), np.tile(a.direction, (ALONG, 1)), moved,
                                     np.tile(b.direction, (ALONG, 1)), radius)
    assume(not np.isnan(lengths).any() and _same_word(s1, s2, t1, t2).all())
    assert abs(lengths[-1] - lengths[0]) <= math.hypot(*delta) + 1e-6
    assert (np.abs(np.diff(lengths)) <= math.hypot(*delta) / (ALONG - 1) + 1e-6).all()


def _placed(a, b, moves_a, moves_b, motions, poses) -> tuple:
    """`(pa, da, pb, db)`: the span's ends at each of `poses` (N, len(motions)), slides only: each end shifted along
    its moves."""
    pa = np.tile(np.asarray(a.point, dtype=float), (len(poses), 1))
    pb = np.tile(np.asarray(b.point, dtype=float), (len(poses), 1))
    for k, m in enumerate(motions):
        if k in moves_a:
            pa += np.outer(poses[:, k] - m.at, moves_a[k][1])
        if k in moves_b:
            pb += np.outer(poses[:, k] - m.at, moves_b[k][1])
    da = np.tile(np.asarray(a.direction, dtype=float), (len(poses), 1))
    db = np.tile(np.asarray(b.direction, dtype=float), (len(poses), 1))
    return pa, da, pb, db


def _lengths(a, b, radius, moves_a, moves_b, motions, poses) -> np.ndarray:
    """The span's length at each of `poses` (N, len(motions)), slides only."""
    lengths, _ = solve(*_placed(a, b, moves_a, moves_b, motions, poses), radius)
    return lengths


def _rate(moves_a, moves_b, k) -> float:
    """How fast slide `k` moves the span's ends apart, mm per mm: |va − vb| from the drawn moves (the test's own)."""
    va = np.asarray(moves_a[k][1] if k in moves_a else (0.0, 0.0, 0.0), dtype=float)
    vb = np.asarray(moves_b[k][1] if k in moves_b else (0.0, 0.0, 0.0), dtype=float)
    return float(np.linalg.norm(va - vb))


def _slides_bound(s, moves_a, moves_b) -> float:
    """The least bound the premise allows a sample of slides: half its spacing on each sampled motion times that
    motion's rate (`_rate`), summed."""
    return sum(h / 2 * _rate(moves_a, moves_b, k) for h, k in zip(s.steps, s.motions))


@st.composite
def slides(draw, count, span_max):
    """`count` slides, each moving end a, end b or both (differently), over up to `span_max` mm."""
    moves_a, moves_b, motions = {}, {}, []
    for k in range(count):
        lo = draw(st.floats(-span_max, 0))
        hi = draw(st.floats(lo + 1, lo + span_max))
        motions.append(Motion(lo, hi, draw(st.floats(lo, hi))))
        which = draw(st.sampled_from(["a", "b", "both"]))
        va, vb = draw(directions()), draw(directions())
        if which in ("a", "both"):
            moves_a[k] = ("shift", va)
        if which in ("b", "both"):
            moves_b[k] = ("shift", vb)
    return moves_a, moves_b, motions


@given(ways(), ways(), radii, slides(1, 200))
def test_one_slide_is_never_short_of_a_fine_sweep(a, b, radius, moves):
    moves_a, moves_b, motions = moves
    s = sample(a, b, radius, moves_a, moves_b, motions)
    assume(s.motions and s.broken is None)
    rate = _rate(moves_a, moves_b, 0)  # mm of length per mm of the slide, at most, within a word
    assert s.bound >= _slides_bound(s, moves_a, moves_b) - 1e-9  # the bound the premise needs, at the test's rate
    m = motions[0]
    fine = np.linspace(m.lo, m.hi, max(2, math.ceil((m.hi - m.lo) / 0.1)) + 1)[:, None]
    lengths, s1, s2, t1, t2 = _turns(*_placed(a, b, moves_a, moves_b, motions, fine), radius)
    assume(not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6  # never short (Decision 33: refined to FINE where the word changes)
    h = fine[1, 0] - fine[0, 0]
    steps = np.abs(np.diff(lengths))
    assert (steps[_same_word(s1, s2, t1, t2)] <= rate * h + 1e-6).all()  # the premise, within a word
    finer = h / 2 * rate  # the sweep's own bound
    if (steps > rate * h + 1e-6).any():  # a jump: the word changed (Decision 33)
        event("the span's word changes within the stroke")
        return
    assert s.worst <= lengths.max() + finer + s.bound + 1e-6
    assert lengths.min() - finer - 1e-6 <= s.shortest <= lengths.min() + s.bound + 1e-6


SWEEP = 0.004  # mm: the close-pass test's sweep, finer than the refinement's FINE


def _widest_cant_turn(lengths, h) -> float:
    """The widest run of poses where the span can't turn (nan) in a sweep at `h`, at least: (its points − 1)·h (-1:
    none)."""
    run = best = 0
    for bad in np.isnan(lengths):
        run = run + 1 if bad else 0
        best = max(best, run)
    return (best - 1) * h if best else -1.0


@st.composite
def close_passes(draw):
    """A stroke whose ends pass close at mismatched angles (W1 fix batch 4): end a still at the origin, end b along
    `e` (mostly near ±a's direction) within a few mm of it, its direction a's or a little off, or any; planar or not;
    built at the stroke's middle, or exactly on end a."""
    planar = draw(st.booleans())
    u = draw(planar_directions() if planar else directions())
    tilt = st.floats(-0.3, 0.3)

    def near(base):
        off = np.asarray([draw(tilt), draw(tilt), 0.0 if planar else draw(tilt)])
        v = np.asarray(base, dtype=float) + off * draw(st.sampled_from([0.003, 0.1, 1]))
        return tuple(float(c) for c in v / np.linalg.norm(v))

    kind = draw(st.sampled_from(["same", "near", "any"]))
    v = u if kind == "same" else near(u) if kind == "near" else draw(planar_directions() if planar else directions())
    e = near(tuple(draw(st.sampled_from([1, -1])) * c for c in u)) if draw(st.booleans()) else \
        draw(planar_directions() if planar else directions())
    side = np.cross(e, (0.0, 0.0, 1.0) if planar else draw(directions()))
    side = side / max(np.linalg.norm(side), 1e-12)
    lo, width = -draw(st.floats(0, 4)), draw(st.floats(0.5, 8))
    at = 0.0 if draw(st.booleans()) and lo + width >= 0 else lo + width / 2
    b = tuple(float(c) for c in side * draw(st.sampled_from([0.0, 0.2, 2.0])) * draw(st.floats(0, 1))
              + at * np.asarray(e))
    return Way((0.0, 0.0, 0.0), u), Way(b, v), draw(st.floats(5, 30)), e, Motion(lo, lo + width, at)


# the fuzz profile's falsifying example as a stroke: b starts on a and moves 1mm on, and for 0 < t < 0.498 it can't
# turn; the 1mm grid read 0 and 1.00003 and reported a length
@example((Way((0.0, 0.0, 0.0), (-0.02488641083740215, -0.9996902853162234, 0.0)),
          Way((0.0, 0.0, 0.0), (-0.02488641083740215, -0.9996902853162234, 0.0)), 5.0, (0.0, -1.0, 0.0),
          Motion(0.0, 1.0, 0.0)))
# W1 fix batch 5 (the fix-batch-4 re-review's N1): off a plane, a can't-turn window 0.52mm (and 0.23mm) wide between
# two samples whose word read as outer but ended where its straight reached 0; a length was reported across it
@example((Way((0.0, 0.0, 0.0), (0.3881269960482114, 0.7315016443511361, -0.5605914548494081)),
          Way((-8.633351488128493, -13.117118269445506, -17.353534871834235),
              (0.2567351895112098, -0.7177732518885624, 0.6472160391553669)), 11.526859191397044,
          (0.7637490893696899, -0.6447095643763564, -0.03220102620442543),
          Motion(-3.1348837128022518, 3.2448915851, 0.0)))
@example((Way((0.0, 0.0, 0.0), (0.12238192281965145, 0.3804892332597969, -0.9166518468537205)),
          Way((-3.774101179860488, 13.617272436807628, -0.41269982371034225),
              (-0.567160132024455, -0.04959890870754335, 0.8221127251764344)), 6.904588630661117,
          (-0.9185240681289871, -0.386513587094807, -0.08319124508553037), Motion(-3.7156978445908133, 0.6858243, 0.0)))
@given(close_passes())
def test_a_stroke_passing_close_is_never_short_of_a_fine_sweep(case):
    """W1 fix batch 4 (Decision 33, plan carry-over 8): where the ends pass close at mismatched angles the span's word
    changes between samples, and the length can jump or the span stop turning there. The sampler refines between
    neighbouring samples that differ in word or sit near the end of one (`cable_path._refine`), down to `FINE`: its
    worst (its bound in) is never under a sweep's at `SWEEP`, and where the sweep finds a window it can't turn wider
    than twice `FINE`, it never reports a length."""
    a, b, radius, e, motion = case
    s = sample(a, b, radius, {}, {0: ("shift", e)}, [motion])
    fine = np.linspace(motion.lo, motion.hi, max(2, math.ceil((motion.hi - motion.lo) / SWEEP)) + 1)[:, None]
    lengths = _lengths(a, b, radius, {}, {0: ("shift", e)}, [motion], fine)
    wide = _widest_cant_turn(lengths, fine[1, 0] - fine[0, 0])
    if wide >= 2 * cable_path.FINE.value:
        event("a window it can't turn")
        assert s.broken is not None, (s.worst, wide)
        return
    assume(s.broken is None and not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6


def _box_never_short(a, b, radius, moves, seed, cap=None):
    moves_a, moves_b, motions = moves
    s = sample(a, b, radius, moves_a, moves_b, motions)
    assume(s.motions and s.broken is None)
    assert s.bound >= _slides_bound(s, moves_a, moves_b) - 1e-9  # the bound the premise needs, at the test's rates
    if cap is not None:
        assert s.poses <= cap
    rng = np.random.default_rng(seed)
    poses = np.stack([rng.uniform(m.lo, m.hi, 500) for m in motions], axis=-1)
    lengths = _lengths(a, b, radius, moves_a, moves_b, motions, poses)
    assume(not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6
    at = np.array([[m.at for m in motions]])
    for j, k in enumerate(s.motions):
        at[0, k] = s.worst_at[j]
    assert _lengths(a, b, radius, moves_a, moves_b, motions, at)[0] + s.bound == pytest.approx(s.worst, abs=1e-6)


@given(ways(), ways(), radii, st.integers(2, 3).flatmap(lambda n: slides(n, 20)), st.integers(0, 2 ** 32 - 1))
def test_a_box_of_slides_is_never_short_of_any_pose(a, b, radius, moves, seed):
    _box_never_short(a, b, radius, moves, seed)


@given(ways(), ways(), radii, st.integers(2, 3).flatmap(lambda n: slides(n, 60)), st.integers(0, 2 ** 32 - 1))
def test_a_grid_widened_past_its_cap_is_never_short(a, b, radius, moves, seed):
    """Decision 4: past `MAX_POSES` every motion's step widens and the bound grows with it; here the cap is 500 poses
    (a box of two 60mm slides has 3,721), so the widened grid is drawn on most examples."""
    with mock.patch.object(cable_path, "MAX_POSES", 500):
        _box_never_short(a, b, radius, moves, seed, cap=500)


near = st.tuples(*[st.floats(-100, 100)] * 3)


def _turned(point, direction, origin, axis, degrees) -> tuple:
    """`(points, directions)`: `point` and `direction` turned about the line through `origin` along `axis` by each of
    `degrees`, by Rodrigues' rotation matrix (written here, not `cable_path._rotate`)."""
    k = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    K = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    t = np.radians(np.asarray(degrees, dtype=float))[:, None, None]
    turn = np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)
    o = np.asarray(origin, dtype=float)
    return o + turn @ (np.asarray(point, dtype=float) - o), turn @ np.asarray(direction, dtype=float)


@given(st.tuples(near, directions()).map(lambda x: Way(*x)), ways(), radii, near, directions(), st.floats(-45, 0),
       st.floats(1, 45), st.booleans())
def test_a_swing_is_never_short_of_a_fine_sweep(moved, still, radius, origin, axis, lo, width, on_b):
    """Decision 5: a swing's step keeps its bound at 0.5mm; swept at a tenth of it. Its rate, (r + 2R) per radian,
    r the swung end's distance from the axis (end a's or end b's), is the test's own."""
    motion = Motion(lo, lo + width, lo, turn=True)
    a, b = (still, moved) if on_b else (moved, still)
    turn = {0: ("turn", origin, axis)}
    s = sample(a, b, radius, {} if on_b else turn, turn if on_b else {}, [motion])
    assume(s.motions and s.broken is None)
    k = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    rel = np.asarray(moved.point, dtype=float) - np.asarray(origin, dtype=float)
    rate = math.radians(1.0) * (float(np.linalg.norm(rel - (rel @ k) * k)) + 2 * radius)  # mm per degree, at most
    assert s.bound >= rate * s.steps[0] / 2 - 1e-9
    fine = np.linspace(motion.lo, motion.hi, 10 * round(width / s.steps[0]) + 1)
    pm, dm = _turned(moved.point, moved.direction, origin, axis, fine - motion.at)
    ps, ds = np.tile(still.point, (len(fine), 1)), np.tile(still.direction, (len(fine), 1))
    lengths, s1, s2, t1, t2 = _turns(ps, ds, pm, dm, radius) if on_b else _turns(pm, dm, ps, ds, radius)
    assume(not np.isnan(lengths).any())
    assert lengths.max() - 1e-6 <= s.worst <= lengths.max() + s.bound + 1e-6
    steps = np.abs(np.diff(lengths))
    assert (steps[_same_word(s1, s2, t1, t2)] <= rate * (fine[1] - fine[0]) + 1e-6).all()  # the premise, in a word


@given(st.sampled_from(sorted(n for n, c in chain_data.CHAINS.items() if c.pitch is not None)), st.integers(100, 1200),
       st.floats(-0.5, 0.5), st.floats(-10, 10))
def test_the_in_chain_section_is_the_chains_length_at_any_place(name, stroke, where, slot):
    chain = DragChain(name, stroke=stroke * mm, position=where * stroke * mm)
    s = chain.spec
    # W1 fix batch 4 (the final review's I3 (c): the drawn line summed to the length it was drawn from, an identity):
    # the length is the research's link arithmetic, S/2 + K in whole links (K igus' published loop, else Kabelschlepp's
    # LB = π·R + 2t for a plastic carrier), and long enough for both runs at both ends of the stroke (S/2 + π·R)
    pitch, length = s.pitch.value, chain.length.value
    k = s.k.value if s.k is not None else math.pi * s.r.value + 2 * pitch
    assert length / pitch == pytest.approx(round(length / pitch), abs=1e-9)
    assert stroke / 2 + k - 1e-9 <= length < stroke / 2 + k + pitch
    assert length >= stroke / 2 + math.pi * s.r.value - 1e-9
    pieces = chain_line(chain.length.value, s.r.value, s.outer_h.value, where * stroke, slot)
    assert sum(p.length for p in pieces) == pytest.approx(chain.length.value, abs=1e-6)
    assert pieces[0].start == pytest.approx((0, slot, s.outer_h.value / 2))
    assert pieces[-1].end == pytest.approx((where * stroke, slot, 2 * s.r.value + s.outer_h.value / 2))
    for p, q in zip(pieces, pieces[1:]):
        assert _close(p.end, q.start) and _close(p.end_tangent, q.tangent)
