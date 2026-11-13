"""The frame solver (E1 Task 3, spec §3, §9.1): a Timoshenko cantilever's tip within 1% of PL³/3EI + PL/κGA, a
portal's sway, arms, joints pinned about an axis, a mechanism the loads drive, one they do not, one-way contacts, the
forces a tie carries."""
import numpy as np
import pytest

from aicad.errors import AicadError
from aicad.structure.frame import Beam, BeamFrame, Tie, Unsolved, beam_local, solve

E, NU = 1500.0, 0.3
G = E / (2 * (1 + NU))
B, H = 14.0, 50.0  # a printed leg, 14 x 50mm
A, IY, IZ = B * H, B * H ** 3 / 12, H * B ** 3 / 12
KAPPA = 5 / 6


def _bar(frame, p, q, n=1):
    """`n` beams from p to q, local y along x (so a load along x bends about local z, IZ)."""
    nodes = [frame.node(np.add(p, np.subtract(q, p) * k / n)) for k in range(n + 1)]
    for a, b in zip(nodes, nodes[1:]):
        frame.beams.append(Beam(a, b, E, G, A, IY, IZ, 0.1 * A * B * B, KAPPA * A, KAPPA * A, (1, 0, 0)))
    return nodes


@pytest.mark.parametrize("n", [1, 4])
def test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear(n):
    f = BeamFrame()
    nodes = _bar(f, (0, 0, 0), (0, 0, 116.5), n)
    P = 44.5
    sol = solve(f, {nodes[0]: range(6)}, {nodes[-1]: np.array([P, 0, 0, 0, 0, 0])})
    expected = P * 116.5 ** 3 / (3 * E * IZ) + P * 116.5 / (G * KAPPA * A)
    assert sol.u[nodes[-1]][0] == pytest.approx(expected, rel=0.01)
    assert sol.u[nodes[-1]][0] == pytest.approx(expected, rel=1e-9)  # exact for end loads
    assert sol.reactions[nodes[0]][0] == pytest.approx(-P) and sol.reactions[nodes[0]][4] == pytest.approx(-P * 116.5)


def test_the_local_stiffness_is_symmetric_and_has_six_rigid_modes():
    k = beam_local(E, G, A, IY, IZ, 1000.0, KAPPA * A, KAPPA * A, 100.0)
    assert np.allclose(k, k.T)
    assert int((np.abs(np.linalg.eigvalsh(k)) < 1e-6 * np.abs(k).max()).sum()) == 6


def test_a_portal_with_a_rigid_top_sways_as_two_fixed_guided_legs():
    """The research's tower: two legs fixed at the base, joined at the top: δ = F·h³/(24EI) + the shear term."""
    f = BeamFrame()
    left = _bar(f, (-29, 0, 0), (-29, 0, 116.5), 4)
    right = _bar(f, (29, 0, 0), (29, 0, 116.5), 4)
    f.ties.append(Tie(left[-1], right[-1], arm=True))  # a rigid plate across the tops
    sol = solve(f, {left[0]: range(6), right[0]: range(6)}, {left[-1]: np.array([89.0, 0, 0, 0, 0, 0])})
    bending = 89.0 * 116.5 ** 3 / (24 * E * IZ)
    assert bending == pytest.approx(0.342, abs=1e-3)  # the research's 0.34mm
    plain = bending + 44.5 * 116.5 / (G * KAPPA * A)
    # the legs also stretch and shorten (one pulled, one pushed), tilting the top: a few % over the hand formula
    assert plain < sol.u[left[-1]][0] < 1.1 * plain


def test_an_arm_carries_a_load_from_beside_the_tip():
    f = BeamFrame()
    nodes = _bar(f, (0, 0, 0), (0, 0, 100))
    side = f.node((0, 0, 115))  # a pulley 15mm above the tip
    f.ties.append(Tie(nodes[-1], side, arm=True))
    sol = solve(f, {nodes[0]: range(6)}, {side: np.array([10.0, 0, 0, 0, 0, 0])})
    assert sol.reactions[nodes[0]][4] == pytest.approx(-10.0 * 115)
    assert sol.tie_forces[0][:3] == pytest.approx([-10.0, 0, 0])  # what the pulley's node takes from the tip: the load back


def test_a_joint_pinned_about_y_under_a_moment_is_a_mechanism():
    f = BeamFrame()
    a = _bar(f, (0, 0, 0), (0, 0, 50))
    b = _bar(f, (0, 0, 50), (0, 0, 100))
    f.ties.append(Tie(a[-1], b[0], held=(0, 1, 2, 3, 5)))  # free about y (dof 4)
    with pytest.raises(Unsolved) as found:
        solve(f, {a[0]: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])})
    mode = found.value.mode
    assert abs(mode[b[-1]][0]) > 0 and abs(mode[a[0]]).max() == pytest.approx(0)
    rigid = BeamFrame()
    a = _bar(rigid, (0, 0, 0), (0, 0, 50))
    b = _bar(rigid, (0, 0, 50), (0, 0, 100))
    rigid.ties.append(Tie(a[-1], b[0]))
    assert solve(rigid, {a[0]: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])}).u[b[-1]][0] > 0


def test_a_free_motion_the_loads_do_no_work_on_is_left():
    """A rod bearing endwise between two posts slides sideways freely; an end load does no work on that."""
    f = BeamFrame()
    rod = _bar(f, (0, 0, 0), (100, 0, 0))
    wall = f.node((0, 0, 0))
    f.ties.append(Tie(wall, rod[0], frame=((1, 0, 0), (0, 1, 0), (0, 0, 1)), held=(0,)))
    f.ties.append(Tie(wall, rod[0], frame=((1, 0, 0), (0, 1, 0), (0, 0, 1)), held=(3,)))
    sol = solve(f, {wall: range(6)}, {rod[-1]: np.array([-50.0, 0, 0, 0, 0, 0])})
    assert sol.u[rod[-1]][0] == pytest.approx(-50.0 * 100 / (E * A))
    with pytest.raises(Unsolved):
        solve(f, {wall: range(6)}, {rod[-1]: np.array([0, 5.0, 0, 0, 0, 0])})  # pushed sideways: it moves


def test_a_one_way_contact_holds_in_compression_and_lets_go_in_tension():
    def stack(load):
        f = BeamFrame()
        low = _bar(f, (0, 0, 0), (0, 0, 50))
        high = _bar(f, (0, 0, 50), (0, 0, 80))
        f.ties.append(Tie(low[-1], high[0], frame=((0, 0, 1), (1, 0, 0), (0, 1, 0)), held=(0,), one_way=True))
        f.ties.append(Tie(low[-1], high[0], frame=((0, 0, 1), (1, 0, 0), (0, 1, 0)), held=(1, 2, 3, 4, 5)))
        fixed = {low[0]: range(6), high[-1]: (2,)} if load > 0 else {low[0]: range(6)}
        return solve(f, fixed, {high[-1]: np.array([0, 0, load, 0, 0, 0])})

    pressed = stack(-10.0)
    assert pressed.tie_forces[0][0] == pytest.approx(10.0) and pressed.released == []
    pulled = stack(10.0)
    assert pulled.tie_forces[0][0] == pytest.approx(0.0, abs=1e-9)


# --- E1 Fix A (Task 3 review): the contacts' active set, the solver's guards, skew and torsion --------------------

UP = ((0, 0, 1), (1, 0, 0), (0, 1, 0))


def _on_contacts(xs, loads, engaged=None, passes=None):
    """A beam along x on one-way contacts (ground nodes fixed) at `xs`, held at its first node in x, y and about x and
    y; `engaged` (a mask) makes the contacts plain two-way ties or leaves them out (the brute force's states)."""
    f = BeamFrame()
    ns = [f.node((x, 0, 0)) for x in xs]
    for a, b in zip(ns, ns[1:]):
        f.beams.append(Beam(a, b, E, G, 300, 2000, 2000, 1000, 250, 250, (0, 1, 0)))
    gs = [f.node((x, 0, 0)) for x in xs]
    index = {}  # contact -> its tie (the contacts first: a tie's index is its contact's)
    for k, (g, nd) in enumerate(zip(gs, ns)):
        if engaged is None or engaged[k]:
            index[k] = len(f.ties)
            f.ties.append(Tie(g, nd, frame=UP, held=(0,), one_way=engaged is None))
    f.ties.append(Tie(gs[0], ns[0], frame=UP, held=(1, 2, 3, 4)))
    sol = solve(f, {g: range(6) for g in gs}, {ns[k]: np.array([0, 0, fz, 0, 0, 0]) for k, fz in loads.items()},
                passes=passes)
    return sol, ns, gs, index


def _valid_states(xs, loads):
    """Every contact state (brute force) in which the engaged contacts press and the released ones stand open."""
    import itertools

    found = []
    for mask in itertools.product([0, 1], repeat=len(xs)):
        try:
            sol, ns, gs, index = _on_contacts(xs, loads, engaged=mask)
        except Unsolved:
            continue
        if all(sol.tie_forces[index[k]][0] >= -1e-9 for k in index) and all(
                sol.u[ns[k]][2] >= -1e-9 for k in range(len(xs)) if not mask[k]):
            found.append(mask)
    return found


def test_a_contact_that_pulls_is_released():
    """The upper bar held at its top, the lower one pushed down off it: the contact lets go (released), the lower bar
    carries its load alone (PL/EA)."""
    f = BeamFrame()
    low = _bar(f, (0, 0, 0), (0, 0, 50))
    high = _bar(f, (0, 0, 50), (0, 0, 80))
    f.ties.append(Tie(low[-1], high[0], frame=UP, held=(0,), one_way=True))
    f.ties.append(Tie(low[-1], high[0], frame=UP, held=(1, 2, 3, 4, 5)))
    sol = solve(f, {low[0]: range(6), high[-1]: range(6)}, {low[-1]: np.array([0, 0, -10.0, 0, 0, 0])})
    assert sol.released == [0] and sol.tie_forces[0][0] == pytest.approx(0.0, abs=1e-9)
    assert sol.u[low[-1]][2] == pytest.approx(-10.0 * 50 / (E * A))


def test_several_one_way_contacts_settle_on_a_valid_state():
    """A beam on seven contacts under random loads (the Task 3 review's probe: releasing every pulling contact at
    once and never pressing one back gave 38 wrong states and 4 false mechanisms in 300): each solve presses only
    where it is engaged and opens only where it is released, and is a mechanism only when no valid state exists."""
    rng = np.random.default_rng(0)
    xs = [0, 60, 120, 180, 240, 300, 360]
    for _ in range(30):
        loads = {k: float(rng.normal(-5, 8)) for k in range(len(xs))}
        truth = _valid_states(xs, loads)
        try:
            sol, ns, gs, _ = _on_contacts(xs, loads)
        except Unsolved:
            assert not truth, loads
            continue
        got = tuple(0 if k in sol.released else 1 for k in range(len(xs)))
        assert got in truth, (loads, got, truth)
        assert sol.converged
        assert all(sol.tie_forces[k][0] >= -1e-9 for k in range(len(xs)) if k not in sol.released)
        assert all(sol.u[ns[k]][2] - sol.u[gs[k]][2] >= -1e-9 for k in sol.released)


def test_a_released_contact_the_load_presses_back_is_engaged_again():
    """The review's example: contact 2 released early would be left penetrating; the only valid state holds it."""
    loads = {0: -3.99, 1: -6.06, 2: 0.12, 3: -4.16, 4: -9.29, 5: -2.11, 6: 5.43}
    sol, ns, gs, _ = _on_contacts([0, 60, 120, 180, 240, 300, 360], loads)
    assert sol.released == [4, 5, 6]


def test_running_out_of_passes_says_so_and_stays_consistent():
    """A cap too small to settle: the solution is flagged, and the forces it reports are those of the state it
    names (no released contact still carrying force)."""
    xs, loads = [0, 60, 120, 180, 240, 300, 360], {0: -3.99, 1: -6.06, 2: 0.12, 3: -4.16, 4: -9.29, 5: -2.11, 6: 5.43}
    sol, ns, gs, _ = _on_contacts(xs, loads, passes=1)
    assert not sol.converged and len(sol.released) == 1
    assert all(abs(sol.tie_forces[k][0]) < 1e-9 for k in sol.released)
    assert _on_contacts(xs, loads)[0].converged


def test_a_tie_between_nodes_apart_is_refused():
    """A joint or contact holds two nodes at one point; nodes 20mm apart need an arm (statics: −2200 N·mm, not the
    −2000 a point tie silently gave)."""
    f = BeamFrame()
    a, b = f.node((0, 0, 0)), f.node((0, 0, 100))
    c, d = f.node((0, 0, 120)), f.node((0, 0, 220))
    f.beams += [Beam(a, b, E, G, 700, 1e5, 1e4, 3e4, 580, 580, (1, 0, 0)),
                Beam(c, d, E, G, 700, 1e5, 1e4, 3e4, 580, 580, (1, 0, 0))]
    f.ties.append(Tie(b, c))
    with pytest.raises(AicadError, match="arm"):
        solve(f, {a: range(6)}, {d: np.array([10.0, 0, 0, 0, 0, 0])})
    f.ties[0] = Tie(b, c, arm=True)
    assert solve(f, {a: range(6)}, {d: np.array([10.0, 0, 0, 0, 0, 0])}).reactions[a][4] == pytest.approx(-2200)


def test_bad_frames_are_refused_and_a_held_frame_stands():
    f = BeamFrame()
    a, b = f.node((0, 0, 0)), f.node((0, 0, 0))
    f.beams.append(Beam(a, b, E, G, 1, 1, 1, 1, 1, 1, (1, 0, 0)))
    with pytest.raises(AicadError, match="zero length"):
        solve(f, {a: range(6)}, {b: np.ones(6)})
    f = BeamFrame()
    a, b = f.node((0, 0, 0)), f.node((0, 0, 0))
    for held in ((0, 1), (1,)):
        f.ties = [Tie(a, b, frame=UP, held=held, one_way=True)]
        with pytest.raises(AicadError, match="one-way"):
            solve(f, {a: range(6)}, {})
    f = BeamFrame()  # every dof held: nothing moves, the supports take the load
    nodes = _bar(f, (0, 0, 0), (0, 0, 100))
    sol = solve(f, {k: range(6) for k in nodes}, {nodes[-1]: np.array([5.0, 0, 0, 0, 0, 0])})
    assert np.abs(sol.u).max() == 0 and sol.reactions[nodes[-1]][0] == pytest.approx(-5.0)


def test_the_mode_named_is_the_motion_the_loads_drive():
    """Two hinged bars, only one of them loaded: the named motion moves the loaded one alone (an eigenvector of the
    two free motions can mix them)."""
    f = BeamFrame()
    a = _bar(f, (0, 0, 0), (0, 0, 50))
    b = _bar(f, (100, 0, 0), (100, 0, 50))
    ga, gb = f.node((0, 0, 0)), f.node((100, 0, 0))
    f.ties += [Tie(ga, a[0], held=(0, 1, 2, 3, 5)), Tie(gb, b[0], held=(0, 1, 2, 3, 5))]  # each free about y
    with pytest.raises(Unsolved) as found:
        solve(f, {ga: range(6), gb: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])})
    mode = found.value.mode
    assert np.abs(mode[a[-1]]).max() < 1e-9 * np.abs(mode[b[-1]]).max()


def test_a_skew_member_bends_about_both_its_axes():
    """A cantilever on a skew axis, Iy ≠ Iz, loaded along its local y and z: each tip deflection its own closed form
    (the transform and the Iy/Iz orientation), and twisted, θ = TL/GJ."""
    x = np.array([1.0, 2.0, 2.0]) / 3.0
    hint = np.array([0.0, 0.0, 1.0])
    y = hint - x * (x @ hint)
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    L, Iy, Iz, J, A_ = 120.0, 4000.0, 900.0, 1500.0, 200.0
    f = BeamFrame()
    p, q = f.node((0, 0, 0)), f.node(tuple(L * x))
    f.beams.append(Beam(p, q, E, G, A_, Iy, Iz, J, KAPPA * A_, KAPPA * A_, tuple(hint)))
    P, T = 3.0, 500.0
    sol = solve(f, {p: range(6)}, {q: np.r_[P * y + 2 * P * z, T * x]})
    tip = sol.u[q]
    along_y = P * L ** 3 / (3 * E * Iz) + P * L / (G * KAPPA * A_)
    along_z = 2 * P * L ** 3 / (3 * E * Iy) + 2 * P * L / (G * KAPPA * A_)
    assert tip[:3] @ y == pytest.approx(along_y, rel=1e-9) and tip[:3] @ z == pytest.approx(along_z, rel=1e-9)
    assert tip[3:] @ x == pytest.approx(T * L / (G * J), rel=1e-9)


def _block_on_corners():
    """A post on a block bearing on the ground at its four corners (one-way, all on one rigid pair: one of them
    redundant), held in-plane and in twist at its centre."""
    f = BeamFrame()
    ground, block = f.node((0, 0, 0)), f.node((0, 0, 0))
    up = ((0, 0, 1), (1, 0, 0), (0, 1, 0))
    f.ties.append(Tie(ground, block, up, (1, 2, 3)))
    corners = []
    for x, y in ((10, 20), (-10, 20), (-10, -20), (10, -20)):
        a, b = f.node((x, y, 0)), f.node((x, y, 0))
        f.ties += [Tie(ground, a, arm=True), Tie(block, b, arm=True)]
        corners.append(len(f.ties))
        f.ties.append(Tie(a, b, up, (0,), one_way=True))
    top = f.node((0, 0, 50))
    f.beams.append(Beam(block, top, E, G, A, IY, IZ, 0.1 * A * B * B, KAPPA * A, KAPPA * A, (1, 0, 0)))
    return f, ground, top, corners


def test_a_redundant_contact_released_is_not_engaged_again_on_rounding(monkeypatch):
    # pressed by 1kN and tipped both ways: the even split pulls at one corner (250 - 150 - 150), yet the block stands
    # on the other three (the fourth corner is redundant); its release moves the frame by rounding alone, which must
    # not close it again (E1 Fix B: the probe's patches cycled until out of passes)
    import aicad.structure.frame as fr

    f, ground, top, corners = _block_on_corners()
    n = len(f.nodes)
    closing = -sum(row for k in corners for row, _ in fr._rows(f, f.ties[k], n))  # every corner pressed in
    real = fr._equilibrium
    calls = []

    def rounded(K, F, Z, *ref):  # each solve's rounding a little different: 1e-13mm more each time, closing every
        # corner (R3 review: `ref` the kinematic reference, which every frame now takes)
        u, motion = real(K, F, Z, *ref)
        calls.append(1)
        return (None if u is None else u + 1e-13 * len(calls) * closing), motion

    monkeypatch.setattr(fr, "_equilibrium", rounded)
    sol = solve(f, {ground: range(6)}, {top: np.array([0.0, 0.0, -1000.0, 12000.0, 6000.0, 0.0])})
    assert sol.converged
    pressing = [sol.tie_forces[k][0] for k in corners]
    assert min(pressing) >= -1e-6 and sum(pressing) == pytest.approx(1000.0)


def test_a_contact_redundant_with_a_rigid_joint_keeps_the_frame_in_balance():
    """E1 Fix C1: a rigid joint and a one-way contact beside it, both on arms between the same two members' nodes.
    The contact holds nothing the joint does not: its row on the joint's free space is rounding only, so the free
    space must not lose a motion to it (it did, and the reactions stopped balancing the load: 19.7N of 20)."""
    f = BeamFrame()
    a = _bar(f, (0, 0, 0), (0, -1.67, -5.1))  # the base's node, below and beside the joint
    b = _bar(f, (0, 14.61, 0), (0, 14.61, 40))  # the post, its foot's node off the screws
    def tie(p, held, one_way=False):
        i, k = f.node(p), f.node(p)
        f.ties += [Tie(a[-1], i, arm=True), Tie(b[0], k, arm=True)]
        f.ties.append(Tie(i, k, ((0, 0, -1), (0, 1, 0), (-1, 0, 0)), held, one_way=one_way))
    tie((0, 28, 0), (0, 1, 2, 3, 4, 5))
    for y in (-10, 40):
        tie((0, y, 0), (0,), one_way=True)
    load = np.array([0.0, 10.0, 20.0, 0, 0, 0])
    sol = solve(f, {a[0]: range(6)}, {b[-1]: load})
    assert sol.reactions[a[0]][:3] == pytest.approx(-load[:3], abs=1e-6)


def test_a_null_space_lapack_fails_to_converge_on_is_found_another_way(monkeypatch):
    """A1 after-probe 3: LAPACK's divide-and-conquer SVD (numpy's) fails to converge on some finite constraint matrices
    (the probe's belt loop with its carriage run out: 62 x 694, entries down to 5e-34), and `holds` read "the kernel
    failed to measure this check". The transpose takes another path and gives the same null space."""
    from aicad.structure import frame as fr

    C = np.array([[1.0, 1.0, 0.0], [0.0, 1.0, 1.0]])
    want = fr._null(C, 3)
    real = np.linalg.svd

    def flaky(a, *args, **kwargs):
        if a.shape == C.shape:
            raise np.linalg.LinAlgError("SVD did not converge")
        return real(a, *args, **kwargs)

    monkeypatch.setattr(fr.np.linalg, "svd", flaky)
    got = fr._null(C, 3)
    assert got.shape == want.shape == (3, 1)
    assert np.abs(C @ got).max() < 1e-12
    assert abs(float(got[:, 0] @ want[:, 0])) == pytest.approx(1.0)


def test_a_free_motion_the_loads_do_no_work_on_is_left_out_of_the_answer():
    """Fuzz B8 (FREE-TWIST): a 60mm HFS5-2020 (aluminium: E 69000, G 26000, A 183, I 7420, J 742) pinned at both ends
    through its supports' ties is free to twist about its axis; 1N at its slot's mouth (10mm off the axis, on an arm)
    along -x, through the axis, does no work on that twist, so none of it is in the answer. The scaled solve left an
    arbitrary share in (orthogonal to it only in its diagonally scaled space): the mouth moved 1.2e-6mm across."""
    f = BeamFrame()
    a, mid, b = (f.node((0, 0, z)) for z in (0, 30, 60))
    for p, q in ((a, mid), (mid, b)):
        f.beams.append(Beam(p, q, 69000.0, 26000.0, 183.0, 7420.0, 7420.0, 742.0, KAPPA * 183, KAPPA * 183, (1, 0, 0)))
    mouth = f.node((10.0, 0, 30))
    g0, g1 = f.node((0, 0, 0)), f.node((0, 0, 60))
    f.ties += [Tie(mid, mouth, arm=True), Tie(g0, a, held=(0, 1, 2)), Tie(g1, b, held=(0, 1, 2))]
    sol = solve(f, {g0: range(6), g1: range(6)}, {mouth: np.array([-1.0, 0, 0, 0, 0, 0])})
    u = np.asarray(sol.u)
    assert np.abs(u[:, 5]).max() <= 1e-9 * np.abs(u[:, 3:]).max()  # no twist about z
    assert abs(u[mouth][1]) <= 1e-9 * abs(u[mouth][0])  # nothing across the load
    expected = 60 ** 3 / (48 * 69000.0 * 7420.0) + 60 / (4 * KAPPA * 26000.0 * 183)
    assert -u[mouth][0] == pytest.approx(expected, rel=1e-9)
