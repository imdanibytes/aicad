"""Fuzzing W1's off-plane solver (Task 1 review I1, pure Python): wherever Newton's method closes a span from some
direction of a dense fan (the reviewer's oracle: plain Newton from 200 Fibonacci directions, each seed on its own),
`solve` finds one too, deterministically: never a false "can't turn", which the `turn` rule would fail with a fix
(`room`) that moves nothing. Its ends are a CAD model's (axis-aligned directions, whole millimetres) or any."""
import math

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts.cable_path import _newton, _residual, _unit, solve

AXES = [(1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, -1.0)]
ORACLE = 200


@st.composite
def directions(draw):
    z, t = draw(st.floats(-1, 1)), draw(st.floats(0, 2 * math.pi))
    return (math.sqrt(1 - z * z) * math.cos(t), math.sqrt(1 - z * z) * math.sin(t), z)


@st.composite
def ends(draw):
    """`(point, direction)`: a CAD port (whole mm, along an axis) or any."""
    if draw(st.booleans()):
        whole = st.integers(-300, 300).map(float)
        return (draw(whole), draw(whole), draw(whole)), draw(st.sampled_from(AXES))
    coord = st.floats(-300, 300, allow_nan=False)
    return (draw(coord), draw(coord), draw(coord)), draw(directions())


def _oracle(w, u, v, R):
    """The shortest span plain Newton closes from any of `ORACLE` Fibonacci directions (nan: none)."""
    i = np.arange(ORACLE) + 0.5
    phi, th = np.arccos(1 - 2 * i / ORACLE), math.pi * (1 + 5 ** 0.5) * i + 0.3  # turned off the solver's own fan
    fan = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], axis=-1)
    n = len(w)
    rows = np.repeat(np.arange(n), ORACLE)
    d, ok = _newton(w[rows], u[rows], v[rows], R[rows], np.tile(fan, (n, 1)))
    _, s, t1, t2 = _residual(w[rows], u[rows], v[rows], R[rows], d)
    return np.where(ok, R[rows] * (t1 + t2) + s, np.inf).reshape(n, ORACLE).min(axis=1)


@given(st.lists(st.tuples(ends(), ends()), min_size=20, max_size=40), st.floats(15, 60))
def test_a_span_newton_closes_from_some_direction_is_found(spans, radius):
    P = np.array([a[0] for a, _ in spans])
    U = _unit(np.array([a[1] for a, _ in spans]))
    Q = np.array([b[0] for _, b in spans])
    V = _unit(np.array([b[1] for _, b in spans]))
    R = np.full(len(spans), radius)
    lengths, _ = solve(P, U, Q, V, R)
    lost = np.nonzero(np.isnan(lengths))[0]
    if not len(lost):
        return
    found = _oracle(Q[lost] - P[lost], U[lost], V[lost], R[lost])
    missed = [(spans[k], round(float(x), 3)) for k, x in zip(lost, found) if np.isfinite(x)]
    assert not missed, f"solve found no span where Newton closes one (span, its length): {missed[:3]}"
    again, _ = solve(P, U, Q, V, R)  # deterministic: the same poses, the same lengths
    assert np.array_equal(np.isnan(again), np.isnan(lengths)) and np.allclose(again, lengths, equal_nan=True)
