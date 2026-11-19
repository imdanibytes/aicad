"""R2 Task 1's properties (spec §11.1 "Solver"): a cantilever on a rotational spring matches its closed form over
stiffnesses from a 2020 bracket's to rigid; springs in series add their compliances; the strain energies sum to the
load's work (Clapeyron) and each spring's share is its closed form's; `Linear` equals `solve`; softening any spring
never stiffens the loaded point (so a band's ends bound its inside); a turned spring is the same spring."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.structure.frame import Beam, BeamFrame, Spring, Tie, solve
from aicad.structure.frame_linear import Linear

E, G = 69000.0, 26000.0
KAPPA = 5 / 6

stiff = st.floats(1e5, 1e11)  # N·mm/rad: a 2020 bracket's soft end 0.4 kN·m/rad is 4e5
trans = st.floats(1e2, 1e7)  # N/mm: 0.1 N/µm (the study's softest band end) to 10000 N/µm
size = st.floats(5.0, 60.0)
length = st.floats(20.0, 500.0)


def _section(b, h):
    A = b * h
    return A, b * h ** 3 / 12, h * b ** 3 / 12, 0.2 * h * b ** 3


@given(stiff, size, size, length, st.floats(1.0, 100.0), st.booleans())
def test_a_cantilever_on_a_spring_matches_its_closed_form(k, b, h, L, P, shear):
    A, Iy, Iz, J = _section(b, h)
    f = BeamFrame()
    n0, n1, n2 = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((L, 0, 0))
    ay = KAPPA * A if shear else 0.0
    f.beams.append(Beam(n1, n2, E, G, A, Iy, Iz, J, ay, ay, (0, 1, 0)))
    f.ties.append(Tie(n0, n1, held=(0, 1, 2, 3, 5)))
    f.springs.append(Spring(n0, n1, (0, 0, 0, 0, k, 0)))
    sol = solve(f, {n0: range(6)}, {n2: np.array([0, 0, P, 0, 0, 0.0])})
    bend, sh, sp = P * L ** 3 / (3 * E * Iy), (P * L / (KAPPA * G * A) if shear else 0.0), P * L ** 2 / k
    assert abs(sol.u[n2][2] / (bend + sh + sp) - 1) < 1e-6
    work = 0.5 * P * sol.u[n2][2]
    assert abs((sol.beam_energy.sum() + sol.spring_energy.sum()) / work - 1) < 1e-6
    assert abs(sol.spring_energy.sum() / work - sp / (bend + sh + sp)) < 1e-6


@given(st.lists(trans, min_size=1, max_size=6), st.floats(1.0, 100.0))
def test_springs_in_series_add_their_compliances(ks, P):
    f = BeamFrame()
    nodes = [f.node((0, 0, 0))]
    for k in ks:
        nodes.append(f.node((0, 0, 0)))
        f.springs.append(Spring(nodes[-2], nodes[-1], (k, 0, 0, 0, 0, 0)))
        f.ties.append(Tie(nodes[-2], nodes[-1], held=(1, 2, 3, 4, 5)))
    sol = solve(f, {nodes[0]: range(6)}, {nodes[-1]: np.array([P, 0, 0, 0, 0, 0.0])})
    assert abs(sol.u[nodes[-1]][0] / (P * sum(1 / k for k in ks)) - 1) < 1e-8


def _frame(ks, turn):
    """A bar of len(ks) beams turned `turn` rad about z, each joint a rotational spring about the bar's local y and
    a translational one across it, tied in the rest."""
    c, s = np.cos(turn), np.sin(turn)
    x, y = np.array([c, s, 0.0]), np.array([-s, c, 0.0])
    rows = (tuple(x), tuple(y), (0.0, 0.0, 1.0))
    A, Iy, Iz, J = _section(20.0, 40.0)
    f = BeamFrame()
    nodes = [f.node((0, 0, 0))]
    for i, (kr, kt) in enumerate(ks):
        a = f.node(tuple(100.0 * i * x))
        f.ties.append(Tie(nodes[-1], a, rows, (0, 1, 3, 5)))
        f.springs.append(Spring(nodes[-1], a, (0, 0, kt, 0, kr, 0), rows))
        b = f.node(tuple(100.0 * (i + 1) * x))
        f.beams.append(Beam(a, b, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(y)))
        nodes.append(b)
    return f, {nodes[0]: range(6)}, nodes


pairs = st.lists(st.tuples(stiff, trans), min_size=1, max_size=4)


@given(pairs, st.floats(0, 6.283), st.floats(1.0, 50.0))
def test_linear_and_solve_both_match_the_chains_closed_form_and_their_energies_sum_to_the_work(ks, turn, fz):
    """The bar is statically determinate: its tip moves PL³/3EI + PL/κGA, plus P/k_t and P·a²/k_r at each joint a
    from the tip. Both numerical routes (condensed arms and Cholesky; the ties' null space and the reference) match it
    (300 random cases measured while planning: within 7e-7)."""
    f, fixed, nodes = _frame(ks, turn)
    A, Iy, Iz, J = _section(20.0, 40.0)
    span = 100.0 * len(ks)
    exact = fz * (span ** 3 / (3 * E * Iy) + span / (KAPPA * G * A))
    exact += fz * sum(1 / kt + (span - 100.0 * i) ** 2 / kr for i, (kr, kt) in enumerate(ks))
    load = {nodes[-1]: np.array([0, 0, fz, 0, 0, 0])}
    got = Linear(f, fixed).solve([load])
    assert abs(got.u[0][nodes[-1]][2] / exact - 1) < 1e-5
    assert abs(solve(f, fixed, load).u[nodes[-1]][2] / exact - 1) < 1e-5
    assert abs((got.beam_energy[0].sum() + got.spring_energy[0].sum()) / got.work[0] - 1) < 1e-5


@given(pairs, st.floats(0, 6.283), st.integers(0, 3), st.floats(0.05, 0.95))
def test_softening_a_spring_never_stiffens_the_loaded_point(ks, turn, which, by):
    """For a linear frame the loaded point's direct compliance is monotone in every spring: a band's soft end bounds
    every combination inside it (spec §4 "The ends bound the inside")."""
    f, fixed, nodes = _frame(ks, turn)
    which %= len(ks)
    load = [{nodes[-1]: np.array([0, 0, 10.0, 0, 0, 0])}]
    lin = Linear(f, fixed)
    softer = [tuple(np.asarray(s.k) * (by if i == which else 1.0)) for i, s in enumerate(f.springs)]
    before, after = lin.solve(load).u[0][nodes[-1]][2], lin.solve(load, ks=softer).u[0][nodes[-1]][2]
    # rounding: the fuzz profile found 2.3e-6 with springs from 10 N/mm to 8e10 N·mm/rad (Linear and solve differ by
    # as much there)
    assert after >= before * (1 - 1e-5)


@given(stiff, st.floats(0, 6.283), st.floats(0, 6.283))
def test_a_turned_spring_is_the_same_spring(k, a, b):
    """A rotational spring about world y given in rows turned about y (so one row stays along y) reads the same."""
    from tests.structure.test_r2_springs import _rot, cantilever

    R = _rot("y", np.degrees(a)) @ np.eye(3)
    f0, fixed, loads, tip = cantilever(k)
    f1, _, _, _ = cantilever(k, rows=R)
    assert abs(solve(f1, fixed, loads).u[tip][2] / solve(f0, fixed, loads).u[tip][2] - 1) < 1e-8
