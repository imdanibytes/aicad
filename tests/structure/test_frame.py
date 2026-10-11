"""The frame solver (E1 Task 3, spec §3, §9.1): a Timoshenko cantilever's tip within 1% of PL³/3EI + PL/κGA, a
portal's sway, arms, joints pinned about an axis, a mechanism the loads drive, one they do not, one-way contacts, the
forces a tie carries."""
import numpy as np
import pytest

from aicad.structure.frame import Beam, Frame, Tie, Unsolved, beam_local, solve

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
    f = Frame()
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
    f = Frame()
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
    f = Frame()
    nodes = _bar(f, (0, 0, 0), (0, 0, 100))
    side = f.node((0, 0, 115))  # a pulley 15mm above the tip
    f.ties.append(Tie(nodes[-1], side, arm=True))
    sol = solve(f, {nodes[0]: range(6)}, {side: np.array([10.0, 0, 0, 0, 0, 0])})
    assert sol.reactions[nodes[0]][4] == pytest.approx(-10.0 * 115)
    assert sol.tie_forces[0][:3] == pytest.approx([-10.0, 0, 0])  # what the pulley's node takes from the tip: the load back


def test_a_joint_pinned_about_y_under_a_moment_is_a_mechanism():
    f = Frame()
    a = _bar(f, (0, 0, 0), (0, 0, 50))
    b = _bar(f, (0, 0, 50), (0, 0, 100))
    f.ties.append(Tie(a[-1], b[0], held=(0, 1, 2, 3, 5)))  # free about y (dof 4)
    with pytest.raises(Unsolved) as found:
        solve(f, {a[0]: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])})
    mode = found.value.mode
    assert abs(mode[b[-1]][0]) > 0 and abs(mode[a[0]]).max() == pytest.approx(0)
    rigid = Frame()
    a = _bar(rigid, (0, 0, 0), (0, 0, 50))
    b = _bar(rigid, (0, 0, 50), (0, 0, 100))
    rigid.ties.append(Tie(a[-1], b[0]))
    assert solve(rigid, {a[0]: range(6)}, {b[-1]: np.array([1.0, 0, 0, 0, 0, 0])}).u[b[-1]][0] > 0


def test_a_free_motion_the_loads_do_no_work_on_is_left():
    """A rod bearing endwise between two posts slides sideways freely; an end load does no work on that."""
    f = Frame()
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
        f = Frame()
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
