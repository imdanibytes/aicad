"""Fuzzing W1's cable path (W1 spec §10.2, pure Python): random oriented ends, radii and motions.

- The path (`parts.cable_path.span`): never shorter than the straight line between its ends; it leaves its first end
  and arrives at its last along their directions; tangent and continuous at every joint; every arc at R (nowhere
  tighter than 1/R) and at most a half turn.
- The bound's premise: moving one end by δ changes the span's length by at most |δ|.
- Never short (`sample`): over one slide, the reported worst is at least a 0.1mm sweep's maximum and at most that plus
  its bound, the shortest at most the sweep's minimum plus the bound; over a box of two or three slides, at least
  every random pose's length, and the worst less its bound is the length at its own pose. A swing the same, swept
  at a tenth of its step.
- The chain (`chain_line`): the in-chain section is `DragChain.length` long at any place of its moving end, for any
  catalogue chain and stroke, tangent throughout.
"""
import math

import numpy as np
import pytest
from hypothesis import assume, event, given
from hypothesis import strategies as st

from aicad.core.units import mm
from aicad.parts import DragChain, frame_data as fd
from aicad.parts.cable_path import PIECE_TOL, Arc, Motion, Way, _rotate, chain_line, sample, solve, span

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
        if isinstance(p, Arc):
            assert p.radius == pytest.approx(radius) and 0 <= p.angle <= math.pi + 1e-9
            assert math.dist(p.start, p.centre) == pytest.approx(radius, abs=1e-6)
            assert math.dist(p.end, p.centre) == pytest.approx(radius, abs=1e-6)


@given(ways(), ways(), radii, st.tuples(*[st.floats(-1, 1)] * 3))
def test_an_end_moved_by_delta_changes_the_length_by_at_most_delta(a, b, radius, delta):
    """The bound's premise (Measured 3: |ΔL|/|ΔQ| at most 0.99994 over 19,297 random pairs), while the span keeps its
    shape: where the shortest word changes, the length jumps (Decision 33: an end 1mm behind the other, both along
    +y, is a loop of 2πR + 1 where it was 0 long), and no step bounds that."""
    moved = Way(tuple(p + d for p, d in zip(b.point, delta)), b.direction)
    before, after = span(a, b, radius), span(a, moved, radius)
    assume(before is not None and after is not None)
    assume(abs(after.turns[0] - before.turns[0]) + abs(after.turns[1] - before.turns[1]) < 0.3)  # one word
    assert abs(after.length - before.length) <= math.hypot(*delta) + 1e-6


def _lengths(a, b, radius, moves_a, moves_b, motions, poses) -> np.ndarray:
    """The span's length at each of `poses` (N, len(motions)), slides only: each end shifted along its moves."""
    pa = np.tile(np.asarray(a.point, dtype=float), (len(poses), 1))
    pb = np.tile(np.asarray(b.point, dtype=float), (len(poses), 1))
    for k, m in enumerate(motions):
        if k in moves_a:
            pa += np.outer(poses[:, k] - m.at, moves_a[k][1])
        if k in moves_b:
            pb += np.outer(poses[:, k] - m.at, moves_b[k][1])
    da = np.tile(np.asarray(a.direction, dtype=float), (len(poses), 1))
    db = np.tile(np.asarray(b.direction, dtype=float), (len(poses), 1))
    lengths, _ = solve(pa, da, pb, db, radius)
    return lengths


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
    m = motions[0]
    fine = np.linspace(m.lo, m.hi, max(2, math.ceil((m.hi - m.lo) / 0.1)) + 1)[:, None]
    lengths = _lengths(a, b, radius, moves_a, moves_b, motions, fine)
    assume(not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6  # never short, whatever the span does between samples
    rate = s.bound / (s.steps[0] / 2)  # mm of length per mm of the slide, at most
    finer = (fine[1, 0] - fine[0, 0]) / 2 * rate  # the sweep's own bound
    if np.abs(np.diff(lengths)).max() > 2 * finer + 1e-6:  # a jump: the word changed (Decision 33)
        event("the span's word changes within the stroke")
        return
    assert s.worst <= lengths.max() + finer + s.bound + 1e-6
    assert lengths.min() - finer - 1e-6 <= s.shortest <= lengths.min() + s.bound + 1e-6


@given(ways(), ways(), radii, st.integers(2, 3).flatmap(lambda n: slides(n, 20)), st.integers(0, 2 ** 32 - 1))
def test_a_box_of_slides_is_never_short_of_any_pose(a, b, radius, moves, seed):
    moves_a, moves_b, motions = moves
    s = sample(a, b, radius, moves_a, moves_b, motions)
    assume(s.motions and s.broken is None)
    rng = np.random.default_rng(seed)
    poses = np.stack([rng.uniform(m.lo, m.hi, 500) for m in motions], axis=-1)
    lengths = _lengths(a, b, radius, moves_a, moves_b, motions, poses)
    assume(not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6
    at = np.array([[m.at for m in motions]])
    for j, k in enumerate(s.motions):
        at[0, k] = s.worst_at[j]
    assert _lengths(a, b, radius, moves_a, moves_b, motions, at)[0] + s.bound == pytest.approx(s.worst, abs=1e-6)


near = st.tuples(*[st.floats(-100, 100)] * 3)


@given(st.tuples(near, directions()).map(lambda x: Way(*x)), ways(), radii, near, directions(), st.floats(-45, 0),
       st.floats(1, 45))
def test_a_swing_is_never_short_of_a_fine_sweep(a, b, radius, origin, axis, lo, width):
    """Decision 5: a swing's step keeps its bound at 0.5mm; swept at a tenth of it."""
    motion = Motion(lo, lo + width, lo, turn=True)
    s = sample(a, b, radius, {0: ("turn", origin, axis)}, {}, [motion])
    assume(s.motions and s.broken is None)
    fine = np.linspace(motion.lo, motion.hi, 10 * round(width / s.steps[0]) + 1)
    pa, da = _rotate(np.tile(a.point, (len(fine), 1)), np.tile(a.direction, (len(fine), 1)), origin, axis,
                     fine - motion.at)
    lengths, _ = solve(pa, da, np.tile(b.point, (len(fine), 1)), np.tile(b.direction, (len(fine), 1)), radius)
    assume(not np.isnan(lengths).any())
    assert lengths.max() - 1e-6 <= s.worst <= lengths.max() + s.bound + 1e-6


@given(st.sampled_from(sorted(n for n, c in fd.CHAINS.items() if c.pitch is not None)), st.integers(100, 1200),
       st.floats(-0.5, 0.5), st.floats(-10, 10))
def test_the_in_chain_section_is_the_chains_length_at_any_place(name, stroke, where, slot):
    chain = DragChain(name, stroke=stroke * mm, position=where * stroke * mm)
    s = chain.spec
    pieces = chain_line(chain.length.value, s.r.value, s.outer_h.value, where * stroke, slot)
    assert sum(p.length for p in pieces) == pytest.approx(chain.length.value, abs=1e-6)
    assert pieces[0].start == pytest.approx((0, slot, s.outer_h.value / 2))
    assert pieces[-1].end == pytest.approx((where * stroke, slot, 2 * s.r.value + s.outer_h.value / 2))
    for p, q in zip(pieces, pieces[1:]):
        assert _close(p.end, q.start) and _close(p.end_tangent, q.tangent)
