"""R2 fix batch A's properties (spec §1, §11.1 "Solver"): `Linear` agrees with `solve` on every frame, sound or a
mechanism: both raise `Unsolved` or both solve, to rounding, with springs zeroed at random (a zero spring in turned
rows left a singular pivot at +1e-16 that `Linear`'s Cholesky took as positive definite: 45 of 300 driven mechanisms
came back as 1e12mm, the Task 1 review's probe), with ties holding random dofs in random rows, and with loads of
force and moment at any node. A load that drives no free motion keeps none of it."""
import numpy as np
from hypothesis import example, given
from hypothesis import strategies as st

from aicad.structure.frame import Beam, Frame, Linear, Spring, Tie, Unsolved, solve
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _frame, _section, pairs, stiff, trans

ZERO = (0.0,) * 6


def _rot(a, b, c):
    ca, sa, cb, sb, cc, sc = np.cos(a), np.sin(a), np.cos(b), np.sin(b), np.cos(c), np.sin(c)
    rz = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])
    ry = np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
    rx = np.array([[1, 0, 0], [0, cc, -sc], [0, sc, cc]])
    return rz @ ry @ rx


def _agree(f, fixed, load, ks):
    """`Linear` at `ks` and `solve` on the frame with its springs at `ks`: both raise or both solve alike."""
    try:
        got = Linear(f, fixed).solve([load], ks=ks).u[0]
    except Unsolved:
        got = None
    for s, k in zip(f.springs, ks):
        s.k = tuple(k)
    try:
        want = solve(f, fixed, load).u
    except Unsolved:
        want = None
    assert (got is None) == (want is None), (got, want)
    if want is not None:
        scale = max(float(np.abs(want).max()), 1e-300)
        assert float(np.abs(got - want).max()) <= 1e-5 * scale + 1e-12, (got, want)
    return want


# the fuzz profile's: rounding lifted this zero spring's pivot over 1e-9 (a Cholesky gate on the reference, tried and
# dropped, then missed it: 1.8e8mm along z, and 62µm of free motion left with the load in the plane)
STIFF_SOFT = [(3201950046.0, 100.0), (100000.0, 1913394.0), (100000.0, 100.0), (100000.0, 100.0)]


@given(pairs, st.floats(0, 6.283), st.integers(0, 3), st.integers(0, 3), st.integers(0, 2))
@example(STIFF_SOFT, 1.0, 0, 0, 0)
@example(STIFF_SOFT, 1.0, 0, 0, 1)
def test_linear_and_solve_agree_with_a_spring_zeroed(ks, turn, which, zeroed, along):
    """The fuzz file's chain, one spring's translational, rotational or both dofs zeroed, loaded along z (driving the
    freed motion), along the bar or across it in the plane (driving none)."""
    f, fixed, nodes = _frame(ks, turn)
    which %= len(ks)
    k = list(f.springs[which].k)
    if zeroed in (0, 2):
        k[2] = 0.0
    if zeroed in (1, 2):
        k[4] = 0.0
    if zeroed == 3:
        k = list(ZERO)
    band = [tuple(k) if i == which else s.k for i, s in enumerate(f.springs)]
    c, s = np.cos(turn), np.sin(turn)
    force = [np.array([0, 0, 30.0]), np.array([30.0 * c, 30.0 * s, 0]), np.array([-30.0 * s, 30.0 * c, 0])][along]
    load = {nodes[-1]: np.r_[force, 0, 0, 0]}
    want = _agree(f, fixed, load, band)
    if along == 0:
        assert want is None  # z drives the freed motion
    else:  # in the plane: the freed motion (z, about y) keeps none of itself (rounding: 4e-8 of the in-plane motion
        # measured with springs from 1e2 N/mm to 1e11 N·mm/rad; the bug left up to 14µm)
        assert want is not None and np.abs(want[:, 2]).max() <= 1e-6 * np.abs(want[:, :3]).max()


dof_sets = st.sets(st.integers(0, 5), max_size=6)


@st.composite
def frames(draw):
    """A chain of 1 to 3 beams turned anyhow, each joint a tie holding a random set of dofs in random rows and a
    spring on a random set of the rest (a dof neither held nor sprung is free: a mechanism, or not, by the load)."""
    R = _rot(*(draw(st.floats(0, 6.283)) for _ in range(3)))
    x, y = R[:, 0], R[:, 1]
    rows = tuple(map(tuple, R.T))
    A, Iy, Iz, J = _section(20.0, 40.0)
    f = Frame()
    nodes = [f.node((0, 0, 0))]
    for i in range(draw(st.integers(1, 3))):
        a = f.node(tuple(100.0 * i * x))
        held = draw(dof_sets)
        sprung = draw(st.sets(st.sampled_from(sorted(set(range(6)) - held)), max_size=6)) if len(held) < 6 else set()
        k = tuple((draw(trans) if d < 3 else draw(stiff)) if d in sprung else 0.0 for d in range(6))
        if held:
            f.ties.append(Tie(nodes[-1], a, rows, tuple(sorted(held))))
        f.springs.append(Spring(nodes[-1], a, k, rows))
        b = f.node(tuple(100.0 * (i + 1) * x))
        f.beams.append(Beam(a, b, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(y)))
        nodes.append(b)
    at = draw(st.sampled_from(nodes[1:]))
    load = np.array([draw(st.sampled_from([0.0, draw(st.floats(-50, 50))])) for _ in range(3)] +
                    [draw(st.sampled_from([0.0, draw(st.floats(-5e3, 5e3))])) for _ in range(3)])
    return f, {nodes[0]: range(6)}, {at: load}


@given(frames(), st.floats(0.05, 1.0))
def test_linear_agrees_with_solve_on_random_frames(frame, by):
    """Both raise or both solve alike, at the springs' own stiffnesses and softened (a band's other end)."""
    f, fixed, load = frame
    _agree(f, fixed, load, [tuple(np.asarray(s.k) * by) for s in f.springs])
