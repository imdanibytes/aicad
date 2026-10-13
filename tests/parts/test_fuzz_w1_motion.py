"""Fuzzing the premise of `turns`' cable bounds (W1 review fixes, soundness 1 and 2): a re-solved cable's motion is
measured at a few poses, and the sweep takes it `MOTION_SAFETY` times over.

- A box of two slides (`kernel.measure._cable_box`): a cell is proved from its centre against how far each point of
  the cable's centre line moves to the cell's corners and its edges' middles. Any pose inside the cell moves each
  point no further than `MOTION_SAFETY` times that, while the cable's pieces stay the same across the cell.
- A stroke or a swing (`_refine` with `_cable_motion`): between two poses read, a pose between them lies no further
  from the two, summed, than `MOTION_SAFETY` times the distance the points moved from one to the other.

Spans are pure (`parts.cable_path.span`); the points are the kernel's (`_piece_points`, at fixed fractions).
"""
import itertools
import math

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kernel.measure import MOTION_SAFETY, _piece_points
from aicad.parts.cable_path import Way, span


@st.composite
def directions(draw):
    z, t = draw(st.floats(-1, 1)), draw(st.floats(0, 2 * math.pi))
    return np.array([math.sqrt(1 - z * z) * math.cos(t), math.sqrt(1 - z * z) * math.sin(t), z])


def _square_to(v, w):
    """A unit vector square to `v`, from `w`."""
    u = w - (w @ v) * v
    n = np.linalg.norm(u)
    return u / n if n > 1e-6 else np.cross(v, [1.0, 0.0, 0.0]) / max(np.linalg.norm(np.cross(v, [1.0, 0.0, 0.0])), 1e-9)


def _points(s, counts):
    return [_piece_points(p, n) for p, n in zip(s.pieces, counts)]


def _read(a, b, at, radius, counts=None):
    """The span from `a` to `b` moved by `at` (a vector), and its points (`counts` per piece, else 9 for an arc and
    2 for a line); None when it can't turn."""
    s = span(a, Way(tuple(np.asarray(b.point) + at), b.direction), radius)
    if s is None:
        return None
    counts = counts or tuple(2 if type(p).__name__ == "Line" else 9 for p in s.pieces)
    return tuple(type(p).__name__ for p in s.pieces), counts, _points(s, counts)


coords = st.floats(-250, 250, allow_nan=False)


@given(st.tuples(coords, coords, coords), directions(), directions(), directions(), directions(),
       st.floats(15, 60), st.floats(1, 30), st.floats(1, 30), st.lists(st.tuples(st.floats(-1, 1), st.floats(-1, 1)),
                                                                        min_size=4, max_size=4))
def test_a_cells_inside_moves_no_further_than_its_lattice_shows(q, u, v, e1, e2, radius, h1, h2, inside):
    a, b = Way((0.0, 0.0, 0.0), tuple(u)), Way(q, tuple(v))
    x = e1
    y = _square_to(x, e2)  # two square slides moving b
    centre = _read(a, b, np.zeros(3), radius)
    assume(centre is not None and all(len(p) for p in centre[2]))
    keys, counts, here = centre
    moved = [np.zeros(len(p)) for p in here]
    for sx, sy in itertools.product((-1, 0, 1), repeat=2):
        if not (sx or sy):
            continue
        there = _read(a, b, sx * h1 * x + sy * h2 * y, radius, counts)
        assume(there is not None and there[0] == keys)  # its pieces change in the cell: the prover proves nothing
        moved = [np.maximum(m, np.linalg.norm(t - p, axis=1)) for m, t, p in zip(moved, there[2], here)]
    for fx, fy in inside:
        there = _read(a, b, fx * h1 * x + fy * h2 * y, radius, counts)
        assume(there is not None and there[0] == keys)
        for m, t, p in zip(moved, there[2], here):
            assert np.all(np.linalg.norm(t - p, axis=1) <= MOTION_SAFETY * m + 1e-6), (fx, fy)


@given(st.tuples(coords, coords, coords), directions(), directions(), directions(), st.floats(15, 60),
       st.floats(1, 60), st.floats(0.05, 0.95))
def test_a_pose_between_two_lies_within_the_measured_motion(q, u, v, e, radius, step, f):
    a, b = Way((0.0, 0.0, 0.0), tuple(u)), Way(q, tuple(v))
    first = _read(a, b, np.zeros(3), radius)
    assume(first is not None and all(len(p) for p in first[2]))
    last = _read(a, b, step * e, radius, first[1])
    middle = _read(a, b, f * step * e, radius, first[1])
    assume(last is not None and middle is not None and last[0] == first[0] == middle[0])
    whole = max(float(np.linalg.norm(t - p, axis=1).max()) for t, p in zip(last[2], first[2]))
    for p0, pm, p1 in zip(first[2], middle[2], last[2]):
        apart = np.linalg.norm(pm - p0, axis=1) + np.linalg.norm(p1 - pm, axis=1)
        assert np.all(apart <= max(MOTION_SAFETY * whole, step) + 1e-6)
