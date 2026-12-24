"""Fuzzing the premise of `turns`' cable bounds (W1 review fixes, soundness 1 and 2): a re-solved cable's motion is
measured at a few poses, and the sweep takes it `MOTION_SAFETY` times over.

- A box of two slides (`kernel.measure._strung_box`): a cell is proved from its centre against how far each point of
  the cable's centre line moves to the cell's corners and its edges' middles. Any pose inside the cell moves each
  point no further than `MOTION_SAFETY` times that, while the span turns throughout the cell.
- The same, past a part the slides shift whole (fix batch 2: the prover reads the cable's motion less the other's
  shift, pose by pose, when that is less): the points less the part's shift move no further inside the cell than
  `MOTION_SAFETY` times they do at its lattice, the part carried by one slide or by both (a bracket on the head,
  beside the cable's moving end).
- A stroke or a swing (`_refine` with `_strung_motion`): between two poses read, a pose between them lies no further
  from the two, summed, than `MOTION_SAFETY` times the distance the points moved from one to the other.

Spans are pure (`parts.cable_path.span`); the points are the kernel's (`_span_points`, at fixed fractions of the
span's length, matched across a change of its pieces).
"""
import itertools
import math
from types import SimpleNamespace

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kernel.measure import MOTION_SAFETY, SPAN_POINTS, _span_points
from aicad.kits.wiring.path import Way, span


@st.composite
def directions(draw):
    z, t = draw(st.floats(-1, 1)), draw(st.floats(0, 2 * math.pi))
    return np.array([math.sqrt(1 - z * z) * math.cos(t), math.sqrt(1 - z * z) * math.sin(t), z])


def _square_to(v, w):
    """A unit vector square to `v`, from `w`."""
    u = w - (w @ v) * v
    n = np.linalg.norm(u)
    return u / n if n > 1e-6 else np.cross(v, [1.0, 0.0, 0.0]) / max(np.linalg.norm(np.cross(v, [1.0, 0.0, 0.0])), 1e-9)


def _read(a, b, at, radius, n=None):
    """The span from `a` to `b` moved by `at` (a vector), read at `n` points (else at most 2mm apart, as a cell's
    centre is); None when it can't turn."""
    s = span(a, Way(tuple(np.asarray(b.point) + at), b.direction), radius)
    if s is None:
        return None
    n = n or max(3, min(256, math.ceil(s.length / 2.0) + 1))
    return n, _span_points(SimpleNamespace(pieces=s.pieces, way_a=a), n)


coords = st.floats(-250, 250, allow_nan=False)


@given(st.tuples(coords, coords, coords), directions(), directions(), directions(), directions(),
       st.floats(15, 60), st.floats(1, 30), st.floats(1, 30), st.lists(st.tuples(st.floats(-1, 1), st.floats(-1, 1)),
                                                                        min_size=4, max_size=4))
def test_a_cells_inside_moves_no_further_than_its_lattice_shows(q, u, v, e1, e2, radius, h1, h2, inside):
    a, b = Way((0.0, 0.0, 0.0), tuple(u)), Way(q, tuple(v))
    x = e1
    y = _square_to(x, e2)  # two square slides moving b
    centre = _read(a, b, np.zeros(3), radius)
    assume(centre is not None)
    n, here = centre
    moved = np.zeros(n)
    for sx, sy in itertools.product((-1, 0, 1), repeat=2):
        if not (sx or sy):
            continue
        there = _read(a, b, sx * h1 * x + sy * h2 * y, radius, n)
        assume(there is not None)  # a span that can't turn in the cell: a jump, the prover's floor
        moved = np.maximum(moved, np.linalg.norm(there[1] - here, axis=1))
    for fx, fy in inside:
        there = _read(a, b, fx * h1 * x + fy * h2 * y, radius, n)
        assume(there is not None)
        assert np.all(np.linalg.norm(there[1] - here, axis=1) <= MOTION_SAFETY * moved + 1e-6), (fx, fy)


@given(st.tuples(coords, coords, coords), directions(), directions(), directions(), directions(),
       st.floats(15, 60), st.floats(0.3, 30), st.floats(0.3, 30), st.sampled_from([(1, 0), (0, 1), (1, 1)]),
       st.lists(st.tuples(st.floats(-1, 1), st.floats(-1, 1)), min_size=4, max_size=4))
def test_a_cells_inside_moves_past_a_shifted_part_no_further_than_its_lattice_shows(q, u, v, e1, e2, radius, h1, h2,
                                                                                    carried, inside):
    a, b = Way((0.0, 0.0, 0.0), tuple(u)), Way(q, tuple(v))
    x = e1
    y = _square_to(x, e2)

    def shift(fx, fy):  # the part's: the slides that carry it
        return carried[0] * fx * h1 * x + carried[1] * fy * h2 * y

    centre = _read(a, b, np.zeros(3), radius)
    assume(centre is not None)
    n, here = centre
    moved = np.zeros(n)
    for sx, sy in itertools.product((-1, 0, 1), repeat=2):
        if not (sx or sy):
            continue
        there = _read(a, b, sx * h1 * x + sy * h2 * y, radius, n)
        assume(there is not None)
        moved = np.maximum(moved, np.linalg.norm(there[1] - shift(sx, sy) - here, axis=1))
    for fx, fy in inside:
        there = _read(a, b, fx * h1 * x + fy * h2 * y, radius, n)
        assume(there is not None)
        past = np.linalg.norm(there[1] - shift(fx, fy) - here, axis=1)
        assert np.all(past <= MOTION_SAFETY * moved + 1e-6), (fx, fy)


@given(st.tuples(coords, coords, coords), directions(), directions(), directions(), st.floats(15, 60),
       st.floats(1, 60), st.floats(0.05, 0.95))
def test_a_pose_between_two_lies_within_the_measured_motion(q, u, v, e, radius, step, f):
    a, b = Way((0.0, 0.0, 0.0), tuple(u)), Way(q, tuple(v))
    first, last, middle = (_read(a, b, k * step * e, radius, SPAN_POINTS) for k in (0.0, 1.0, f))
    assume(first is not None and last is not None and middle is not None)
    whole = float(np.linalg.norm(last[1] - first[1], axis=1).max())
    apart = np.linalg.norm(middle[1] - first[1], axis=1) + np.linalg.norm(last[1] - middle[1], axis=1)
    assert np.all(apart <= max(MOTION_SAFETY * whole, step) + 1e-6)
