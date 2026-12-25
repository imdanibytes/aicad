"""R3 Task 7 (spec §3, §10.1 "The first mode"): `aicad.kits.structure.modes` on a two-mass chain, ground–k1–m1–k2–m2,
whose three figures have closed forms: Dunkerley's 1/ω² = m1/k1 + m2(1/k1 + 1/k2), the chain's own first mode from
its 2x2 eigenproblem, and Rayleigh's quotient on the static shape under a load at m2. And `carry`: a node's motion
carried rigidly to a mass point, one node or the mean of several, a rigid motion read exactly."""
import math

import numpy as np
import pytest

from aicad.kits.structure.modes import MassPoint, band, carry, dunkerley, held, lumped_mode, mass_matrix, rayleigh

K1, K2, M1, M2 = 400.0, 250.0, 3.0, 1.5  # N/mm, kg


def hz(omega2: float) -> float:
    return math.sqrt(omega2) / (2 * math.pi)


def chain():
    F = np.array([[1 / K1, 1 / K1], [1 / K1, 1 / K1 + 1 / K2]])  # mm/N: the chain's compliance at its masses
    return F, np.diag([M1, M2])


def test_dunkerley_is_the_chains_closed_form():
    F, M = chain()
    assert dunkerley(F, M) == pytest.approx(hz(1000 / (M1 / K1 + M2 * (1 / K1 + 1 / K2))), rel=1e-12)


def test_the_lumped_mode_is_the_chains_first_eigenfrequency():
    F, M = chain()
    # det(K - ω²M/1000) = 0 for K = [[k1+k2, -k2], [-k2, k2]]: a quadratic in x = ω²/1000
    a, b, c = M1 * M2, -((K1 + K2) * M2 + K2 * M1), K1 * K2
    x = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    assert lumped_mode(F, M) == pytest.approx(hz(1000 * x), rel=1e-12)


def test_rayleigh_on_the_static_shape_is_the_chains_closed_form():
    F, M = chain()
    f = 10.0
    u = F[:, 1] * f  # the static shape under f at m2
    expected = hz(1000 * F[1, 1] / (M1 * F[0, 1] ** 2 + M2 * F[1, 1] ** 2))
    assert rayleigh(f * u[1], u, M) == pytest.approx(expected, rel=1e-12)
    got = band(F, M, f * u[1], u)
    assert got.dunkerley < got.lumped < got.rayleigh
    assert (got.dunkerley, got.lumped, got.rayleigh) == pytest.approx(
        (dunkerley(F, M), lumped_mode(F, M), expected), rel=1e-12)


def test_band_refuses_bounds_out_of_order():
    """A shape from another stiffness than F's (here ten times as soft, its work F's) puts Rayleigh under the lumped
    mode: the model is inconsistent with itself, and `band` says so rather than print it."""
    F, M = chain()
    u = F[:, 1] * 10.0
    with pytest.raises(ArithmeticError, match="out of order"):
        band(F, M, 10.0 * u[1], 10 * u)


def _point(nodes, places, centre=(0.0, 0.0, 0.0)):
    return MassPoint("p", 2.0, centre, tuple(map(tuple, np.diag([5.0, 6.0, 7.0]))), tuple(nodes), tuple(places))


def test_carry_is_rigid_from_one_node():
    """u + θ × r at the centre, θ itself: a rotation of 0.01 rad about z at a node 100mm along -x of the centre moves
    the centre 1mm along y."""
    T = carry([_point([0], [(-100.0, 0.0, 0.0)])], 1)
    q = T @ np.r_[0, 0, 0, 0, 0, 0.01]
    assert q == pytest.approx([0, 1.0, 0, 0, 0, 0.01])


def test_carry_from_several_nodes_reads_a_rigid_motion_exactly():
    places = [(-100.0, 20.0, 0.0), (80.0, -40.0, 10.0), (5.0, 90.0, -30.0)]
    centre = np.array([10.0, 5.0, 2.0])
    v, w = np.array([0.3, -0.2, 0.1]), np.array([0.002, -0.004, 0.003])
    u = np.concatenate([np.r_[v + np.cross(w, np.subtract(p, (0.0, 0.0, 0.0))), w] for p in places])
    T = carry([_point([0, 1, 2], places, tuple(centre))], 3)
    assert T @ u == pytest.approx(np.r_[v + np.cross(w, centre), w], rel=1e-12, abs=1e-15)


def test_mass_matrix_is_block_diagonal():
    M = mass_matrix([_point([0], [(0.0, 0.0, 0.0)]), _point([1], [(0.0, 0.0, 0.0)])])
    assert np.diag(M) == pytest.approx([2, 2, 2, 5, 6, 7] * 2)
    assert np.count_nonzero(M - np.diag(np.diag(M))) == 0


def test_held_is_the_chain_with_that_mass_held():
    """Holding m1 (its dof at zero) leaves m2 on k2 alone: F_c = 1/k2, and the static shape under f at m2 is f/k2."""
    from aicad.kits.structure.modes import held

    F, _ = chain()
    f = 10.0
    u = F[:, 1] * f  # the free chain's shape under f at m2
    F_c, work, q = held(F[1:, 1:], F[1:, :1], F[:1, :1], f * u[1], u[1:], u[:1])
    assert F_c.ravel() == pytest.approx([1 / K2], rel=1e-12)
    assert q == pytest.approx([f / K2], rel=1e-12) and work == pytest.approx(f * f / K2, rel=1e-12)
    assert lumped_mode(F_c, np.diag([M2])) == pytest.approx(hz(1000 * K2 / M2), rel=1e-12)


def test_held_is_the_frame_with_that_node_fixed():
    """A cantilever of three beams, masses carried from nodes 2 and 3: conditioning on unit loads at node 1's six dofs
    reads exactly the frame solved with node 1 fixed as well (one reduction, not two)."""
    from aicad.strength.frame import Beam, BeamFrame
    from aicad.strength.frame_linear import Linear
    from aicad.kits.structure.modes import held

    f = BeamFrame()
    nodes = [f.node((100.0 * i, 0.0, 0.0)) for i in range(4)]
    for a, b in zip(nodes, nodes[1:]):
        f.beams.append(Beam(a, b, 70000.0, 26000.0, 100.0, 800.0, 1200.0, 1500.0, 80.0, 80.0, (0, 1, 0)))
    masses = [_point([2], [(200.0, 0.0, 0.0)], (210.0, 5.0, -3.0)), _point([3], [(300.0, 0.0, 0.0)], (330.0, 0, 8.0))]
    T = carry(masses, len(nodes))
    load = {3: np.array([3.0, -7.0, 11.0, 0.0, 0.0, 0.0])}
    unit = [{n: row[6 * n:6 * n + 6] for n in range(4) if row[6 * n:6 * n + 6].any()} for row in T]
    holds = [{1: np.eye(6)[d]} for d in range(6)]
    free = Linear(f, {0: range(6)}).solve([load] + unit + holds)
    U = np.stack(free.u).reshape(len(free.u), -1).T  # (24, L)
    Q, H = T @ U, U[6:12]
    work = float(load[3] @ free.u[0][3])
    F_c, work_c, q_c = held(Q[:, 1:13], Q[:, 13:], H[:, 13:], work, Q[:, 0], H[:, 0])
    fixed = Linear(f, {0: range(6), 1: range(6)}).solve([load] + unit)
    V = np.stack(fixed.u).reshape(len(fixed.u), -1).T
    assert F_c == pytest.approx((T @ V)[:, 1:], rel=1e-7, abs=1e-12 * np.abs(F_c).max())
    assert q_c == pytest.approx(T @ V[:, 0], rel=1e-7, abs=1e-12 * np.abs(q_c).max())
    assert work_c == pytest.approx(float(load[3] @ fixed.u[0][3]), rel=1e-7)
    M = mass_matrix(masses)
    got = band(F_c, M, work_c, q_c)
    assert got.dunkerley <= got.lumped <= got.rayleigh


def test_a_stiff_rotation_beside_a_soft_translation_is_still_held():
    """F_ff's translations (mm/N) and rotations (rad/N·mm) differ by a length squared: 10 beside 1e-12 is a hold, not
    a redundant one (#201)."""
    F_c, work, q = held(np.array([[1e-2]]), np.array([[0.0, 1e-6]]), np.diag([10.0, 1e-12]), 0.0,
                        np.array([0.0]), np.array([0.0, 1.0]))
    assert q == pytest.approx([-1e6]) and work == pytest.approx(-1e12)
    # a true redundant hold (the same dof twice) is still read once
    one = held(np.eye(1), np.array([[0.5]]), np.array([[1.0]]), 1.0, np.array([1.0]), np.array([0.3]))
    two = held(np.eye(1), np.array([[0.5, 0.5]]), np.ones((2, 2)), 1.0, np.array([1.0]), np.array([0.3, 0.3]))
    assert two[0] == pytest.approx(one[0]) and two[1] == pytest.approx(one[1]) and two[2] == pytest.approx(one[2])
