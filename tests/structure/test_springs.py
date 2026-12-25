"""R2 Task 1 (spec §1, the feasibility study §2.1): the frame's spring element against closed forms, each element's
strain energy as its share of the load's work, free motions classified with every spring stiff (a soft spring is
never a mechanism, a zero one may be), a free motion "driven" only when the load does work on it (the locked-load
repro), a spinning part named by its turning, and `Linear`, the reduced solver the tip check factors per band."""
from types import SimpleNamespace

import numpy as np
import pytest

from aicad.errors import AicadError
from aicad.strength.frame import REF_FORCE, Beam, BeamFrame, Spring, Tie, Unsolved, _relative, reference, solve
from aicad.strength.frame_linear import Linear

E, G = 69000.0, 26000.0  # 6061, MPa
B, H = 20.0, 40.0  # a 20 x 40 bar bending in z about y
A = B * H
IY, IZ = B * H ** 3 / 12, H * B ** 3 / 12
J = 0.229 * H * B ** 3
L, P = 200.0, 30.0
KAPPA = 5 / 6


def _rot(axis: str, deg: float) -> np.ndarray:
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def cantilever(k_theta: float, shear: bool = False, rows=None):
    """A 200mm 20 x 40 bar along x on a rotational spring about world y at its root (its other dofs tied), loaded
    P along z at its tip: `(frame, fixed, loads, tip)`."""
    f = BeamFrame()
    n0, n1, n2 = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((L, 0, 0))
    ay = KAPPA * A if shear else 0.0
    f.beams.append(Beam(n1, n2, E, G, A, IY, IZ, J, ay, ay, (0, 1, 0)))
    R = np.eye(3) if rows is None else np.asarray(rows, float)
    d = int(np.argmax(np.abs(R @ np.array([0.0, 1.0, 0.0]))))  # the row along ±y
    f.ties.append(Tie(n0, n1, tuple(map(tuple, R)), tuple(x for x in range(6) if x != 3 + d)))
    k = [0.0] * 6
    k[3 + d] = k_theta
    f.springs.append(Spring(n0, n1, tuple(k), tuple(map(tuple, R)), tag="root"))
    return f, {n0: range(6)}, {n2: np.array([0, 0, P, 0, 0, 0.0])}, n2


def closed(k_theta: float, shear: bool = False) -> tuple:
    """`(bending, shear, spring)` parts of the tip's deflection."""
    return P * L ** 3 / (3 * E * IY), (P * L / (KAPPA * G * A) if shear else 0.0), P * L ** 2 / k_theta


@pytest.mark.parametrize("k_theta", [1e5, 7e5, 2.66e6, 1e8, 1e10])  # N·mm/rad: a 2020 bracket, an MGN12H's roll
@pytest.mark.parametrize("shear", [False, True])
def test_a_cantilever_on_a_rotational_spring_is_pl3_over_3ei_plus_pl2_over_k(k_theta, shear):
    f, fixed, loads, tip = cantilever(k_theta, shear)
    sol = solve(f, fixed, loads)
    assert sol.u[tip][2] == pytest.approx(sum(closed(k_theta, shear)), rel=1e-9)
    # its moment on the spring is P·L, and its share of the work the closed form's
    assert abs(sol.spring_forces[0][4]) == pytest.approx(P * L, rel=1e-9)
    work = 0.5 * P * sol.u[tip][2]
    bend, sh, sp = closed(k_theta, shear)
    assert sol.spring_energy.sum() / work == pytest.approx(sp / (bend + sh + sp), rel=1e-8)
    assert (sol.beam_energy.sum() + sol.spring_energy.sum()) / work == pytest.approx(1.0, abs=1e-9)


def test_a_springs_rows_may_be_turned():
    R = _rot("x", 90) @ _rot("y", 30)
    f, fixed, loads, tip = cantilever(1e6, rows=R)
    assert solve(f, fixed, loads).u[tip][2] == pytest.approx(sum(closed(1e6)), rel=1e-9)


@pytest.mark.parametrize("k1, k2", [(63e3, 15e3), (1e2, 1e6), (1e6, 1e2)])  # a block, a drive; a band's ends
def test_springs_in_series_add_their_compliances(k1, k2):
    """No beam: the middle node's rotations are free and unloaded, a free motion the load does no work on."""
    f = BeamFrame()
    g, a, c = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((0, 0, 0))
    f.springs += [Spring(g, a, (k1, 0, 0, 0, 0, 0)), Spring(a, c, (k2, 0, 0, 0, 0, 0))]
    f.ties += [Tie(g, a, held=(1, 2, 3, 4, 5)), Tie(a, c, held=(1, 2, 3, 4, 5))]
    sol = solve(f, {g: range(6)}, {c: np.array([P, 0, 0, 0, 0, 0.0])})
    assert sol.u[c][0] == pytest.approx(P * (1 / k1 + 1 / k2), rel=1e-9)


def test_a_soft_spring_is_not_a_mechanism():
    """A post a thousand times stiffer than 6061 on a 1 N·mm/rad spring (the study's real loop sat 36x above the cut
    with no springs at all, and soft catalogue springs pushed live modes under it): with springs, the free motions
    are classified on the reference (every spring stiff), and the soft spring is solved."""
    f, fixed, loads, tip = cantilever(1.0)
    for b in f.beams:
        b.E, b.G = E * 1e3, G * 1e3
    sol = solve(f, fixed, loads)
    assert sol.u[tip][2] == pytest.approx(P * L ** 2 / 1.0 + P * L ** 3 / (3 * E * 1e3 * IY), rel=1e-3)
    # the relative cut alone reads it as a mechanism
    from aicad.strength.frame import _add_springs, _members, _null, _rows

    n = len(f.nodes)
    K = _add_springs(_members(f)[0], f.springs)
    rows = [r for t in f.ties for r, _ in _rows(f, t, n)] + [np.eye(6 * n)[6 * 0 + d] for d in range(6)]
    Z = _null(np.array(rows), 6 * n)
    F = np.zeros(6 * n)
    F[6 * tip + 2] = P
    x, motion = _relative(Z.T @ K @ Z, Z.T @ F, P)
    assert motion is not None


def test_a_spring_at_zero_frees_a_motion_the_loads_drive():
    f, fixed, loads, tip = cantilever(1e6)
    f.springs[0] = Spring(f.springs[0].i, f.springs[0].j, (0.0,) * 6, tag="root")
    with pytest.raises(Unsolved) as got:
        solve(f, fixed, loads)
    mode = got.value.mode
    assert abs(mode[tip][2]) == pytest.approx(1.0)  # the tip swings down: the bar turns about y at its root


def test_a_springs_nodes_are_one_point_and_its_stiffness_six_values_none_negative():
    f, fixed, loads, tip = cantilever(1e6)
    f.springs.append(Spring(0, tip, (1.0,) * 6, tag="apart"))
    with pytest.raises(AicadError, match="acts at one point"):
        solve(f, fixed, loads)
    f, fixed, loads, tip = cantilever(1e6)
    f.springs[0] = Spring(0, 1, (1.0, -1.0, 0, 0, 0, 0), tag="neg")
    with pytest.raises(AicadError, match="none negative"):
        solve(f, fixed, loads)


def test_the_reference_stiffens_only_a_springs_non_zero_dofs():
    """R2 fix A2 (the controller's I3 decision): each non-zero dof at the frame's own stiffness where the spring acts
    (`scale`), whatever its own (was: at least REF_FORCE or REF_MOMENT)."""
    scale = (REF_FORCE, REF_FORCE, REF_FORCE, 1e12, 1e12, 1e12)
    assert list(reference((63e3, 0, 0.5, 2e6, 0, 1e13), scale)) == [REF_FORCE, 0.0, REF_FORCE, 1e12, 0.0, 1e12]


def _locked(offset, theta, live: bool):
    """The study's locked-load repro: a cantilever whose root is tied to the ground, the load on a node hung off the
    root by an arm (so ZᵀF is rounding: the load is locked), and a separate rod held but for its spin about its own
    axis, which the load does no work on. `live`: the control, the load on the cantilever's free end."""
    E_, G_, A_, I_, J_ = 69000.0, 26000.0, 100.0, 833.0, 1400.0
    f = BeamFrame()
    g0, a = f.node((0, 0, 0)), f.node((0, 0, 0))
    b, c, d = f.node(tuple(offset)), f.node((0, 100.0, 0)), f.node((0, 200.0, 0))
    f.ties += [Tie(g0, a), Tie(a, b, arm=True)]
    f.beams += [Beam(a, c, E_, G_, A_, I_, I_, J_, 0.8 * A_, 0.8 * A_, (1, 0, 0)),
                Beam(c, d, E_, G_, A_, I_, I_, J_, 0.8 * A_, 0.8 * A_, (1, 0, 0))]
    ax = np.array([np.cos(theta), np.sin(theta), 0.3])
    ax /= np.linalg.norm(ax)
    p0 = np.array([300.0, 0, 50])
    r0, r1 = f.node(tuple(p0)), f.node(tuple(p0 + 150 * ax))
    g1, g2 = f.node(tuple(p0)), f.node(tuple(p0 + 150 * ax))
    other = np.cross(ax, (0, 0, 1.0))
    other /= np.linalg.norm(other)
    rows = (tuple(ax), tuple(other), tuple(np.cross(ax, other)))
    f.beams.append(Beam(r0, r1, E_, G_, A_, I_, I_, J_, 0.8 * A_, 0.8 * A_, tuple(other)))
    f.ties += [Tie(g1, r0, rows, (0, 1, 2, 4, 5)), Tie(g2, r1, rows, (1, 2))]  # free to spin about ax only
    node = d if live else b
    return solve(f, {g0: range(6), g1: range(6), g2: range(6)}, {node: np.array([10.0, 3.0, -7.0, 0, 0, 0])}), node


@pytest.mark.parametrize("seed", range(5))
def test_a_locked_load_is_not_a_mechanism(seed):
    """E1's relative test called the rod's unloaded spin driven in 20 of 20 such geometries (the study's c05c)."""
    rng = np.random.default_rng(seed)
    sol, node = _locked(rng.uniform(-80, 80, 3), rng.uniform(0, np.pi), live=False)
    assert np.linalg.norm(sol.u[node][:3]) < 1e-12


def test_the_locked_loads_control_moves():
    sol, node = _locked((40.0, 10.0, 5.0), 0.7, live=True)
    assert np.linalg.norm(sol.u[node][:3]) == pytest.approx(0.568, abs=1e-3)


def test_a_spinning_part_is_named_by_its_turning():
    """`_free_part` counts a node's turning at half its member's length: a screw spinning about its own axis (its
    nodes on the axis do not move) outranks a part moving by rounding."""
    from aicad.kits.structure.kernel.structure_readings import _free_motion, _free_part

    mode = np.zeros((4, 6))
    mode[0, :3] = (1e-9, 0, 0)  # the rail: rounding
    mode[2, 3:] = mode[3, 3:] = (1.0, 0, 0)  # the screw: spins about x
    frame = SimpleNamespace(nodes=[(0, 0, 0), (100, 0, 0), (0, 50, 0), (300, 50, 0)])
    members = {"x.rails[0]": SimpleNamespace(nodes={0: 0, 1: 1}, length=100.0),
               "x.screw": SimpleNamespace(nodes={0: 2, 1: 3}, length=300.0)}
    model = SimpleNamespace(members=members, joints=[])
    assert _free_part(model, mode) == "x.screw"
    assert _free_motion(model, frame, mode, "rigid").startswith("x.screw is free to turn about x")


def _chain(springs_k):
    """A three-beam bar along x on rotational springs between its beams (about y), tied but for that: Linear's and
    solve's common frame."""
    f = BeamFrame()
    nodes = [f.node((0, 0, 0))]
    x = 0.0
    for k in springs_k:
        a = f.node((x, 0, 0))
        f.ties.append(Tie(nodes[-1], a, held=(0, 1, 2, 3, 5)))
        f.springs.append(Spring(nodes[-1], a, (0, 0, 0, 0, k, 0), tag=f"k{k:g}"))
        x += 100.0
        b = f.node((x, 0, 0))
        f.beams.append(Beam(a, b, E, G, A, IY, IZ, J, KAPPA * A, KAPPA * A, (0, 1, 0)))
        nodes.append(b)
    return f, {nodes[0]: range(6)}, nodes


def test_linear_equals_solve_and_its_energies_sum_to_the_work():
    f, fixed, nodes = _chain([3e6, 1e7, 5e5])
    loads = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}, {nodes[2]: np.array([0, P, 0, 0, 0, 1e3])}]
    lin = Linear(f, fixed)
    got = lin.solve(loads)
    for c, load in enumerate(loads):
        want = solve(f, fixed, load)
        assert np.allclose(got.u[c], want.u, rtol=1e-9, atol=1e-9)
        assert got.beam_energy[c].sum() + got.spring_energy[c].sum() == pytest.approx(got.work[c], rel=1e-9)
        assert np.allclose(got.spring_energy[c], want.spring_energy, rtol=1e-8, atol=1e-12)


def test_linear_takes_other_stiffnesses_and_re_placed_springs():
    f, fixed, nodes = _chain([3e6, 1e7, 5e5])
    load = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}]
    lin = Linear(f, fixed)
    soft = [tuple(np.asarray(s.k) / 2) for s in f.springs]
    f2, _, _ = _chain([1.5e6, 5e6, 2.5e5])
    assert np.allclose(lin.solve(load, ks=soft).u[0], solve(f2, fixed, load[0]).u, rtol=1e-9, atol=1e-9)
    # softening a spring never stiffens the tip
    assert lin.solve(load, ks=soft).u[0][nodes[-1]][2] > lin.solve(load).u[0][nodes[-1]][2]
    lin.place(f2.springs)
    assert np.allclose(lin.solve(load).u[0], solve(f2, fixed, load[0]).u, rtol=1e-9, atol=1e-9)


def test_linear_refuses_one_way_ties_and_names_a_mechanism_the_loads_drive():
    f, fixed, nodes = _chain([3e6, 1e7, 5e5])
    lin = Linear(f, fixed)
    with pytest.raises(Unsolved):
        lin.solve([{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}], ks=[(0.0,) * 6] * 3)
    # a load the free motion does no work on (along the bar) solves
    got = lin.solve([{nodes[-1]: np.array([P, 0, 0, 0, 0, 0.0])}], ks=[(0.0,) * 6] * 3)
    assert got.u[0][nodes[-1]][0] == pytest.approx(P * 300 / (E * A), rel=1e-9)
    f.ties.append(Tie(f.springs[1].i, f.springs[1].j, held=(0,), one_way=True))
    with pytest.raises(AicadError, match="no one-way ties"):
        Linear(f, fixed)


def test_the_lever_reproduces_rosjordet_and_hovlands_three_stiffnesses():
    """MIC 40(1) 2019 Eqs. 4-6 (spec §11.1 "The lever"): the ATI Omega160's Ks 7e7, 7e7, 1.2e8 N/m and Kθ 3.3e5,
    3.3e5, 5.2e5 N·m/rad as one spring at the sensor, the tool on a rigid arm (0, Lz, Ly) from it in the sensor's
    axes (Fig. 14: Lz 241.8mm, Ly 267.8mm; the tool's y is the sensor's z): 2.907, 5.391 and 4.318 N/µm."""
    f = BeamFrame()
    n0, n1 = f.node((0, 0, 0)), f.node((0, 0, 0))
    n2 = f.node((0, 241.8, 267.8))
    f.springs.append(Spring(n0, n1, (7e4, 7e4, 1.2e5, 3.3e8, 3.3e8, 5.2e8), tag="sensor"))
    f.ties.append(Tie(n1, n2, arm=True))
    for along, want in ((0, 2.907), (2, 5.391), (1, 4.318)):  # the tool's x, y, z
        load = np.zeros(6)
        load[along] = 1000.0
        sol = solve(f, {n0: range(6)}, {n2: load})
        assert 1000.0 / sol.u[n2][along] / 1000 == pytest.approx(want, abs=0.0005), along
