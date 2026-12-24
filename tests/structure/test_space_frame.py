"""A space frame of round tubes (`aicad.kits.weld.space_frame`, the bicycle's finding 4): a cantilever tube against
PL³/3EI, a two-member L-frame against its hand solution, the fibres' stresses, and the forces read in from an end."""
import math

import numpy as np
import pytest

from aicad.kits.weld.space_frame import SpaceFrame, TubeSection, dofs_of, stress_range

E, G = 190000.0, 190000.0 / 2.58
D, T = 28.575, 0.889  # 1-1/8 x .035in
S = TubeSection(D, T)


def test_a_tubes_section():
    """A = pi/4 (D² - d²) = pi/4 (816.53 - 718.34) = 77.12mm²; I = pi/64 (D⁴ - d⁴) = 7342mm⁴ (by the same formula),
    J = 2I, the shear area A/2."""
    d = D - 2 * T
    assert S.area == pytest.approx(math.pi / 4 * (D ** 2 - d ** 2)) and S.area == pytest.approx(77.32, abs=0.05)
    assert S.inertia == pytest.approx(math.pi / 64 * (D ** 4 - d ** 4)) and S.polar == 2 * S.inertia
    assert S.shear_area == S.area / 2


def _cantilever(length=500.0, load=(0, 0, -100, 0, 0, 0)):
    sf = SpaceFrame()
    a, b = sf.node((0, 0, 0)), sf.node((length, 0, 0))
    sf.tube(a, b, od=D, wall=T, e=E, g=G, name="arm", y=(0, 1, 0))
    return sf, a, b, sf.solve({a: "all"}, {b: load})


def test_a_cantilever_tube_bends_as_pl3_over_3ei():
    """P 100N at L 500mm: PL³/3EI = 100 x 1.25e8 / (3 x 190000 x I), plus the shear's PL / (G A/2) (Timoshenko,
    the thin tube's shear area); the slope PL²/2EI; the root's moment PL = 50N·m, its top fibre in tension at
    M r / I."""
    _sf, a, b, sol = _cantilever()
    bending = 100 * 500 ** 3 / (3 * E * S.inertia)
    shear = 100 * 500 / (G * S.shear_area)
    assert sol.u[b][2] == pytest.approx(-(bending + shear), rel=1e-9)
    assert shear / bending < 0.01  # a slender tube: the shear's share is small
    assert sol.u[b][4] == pytest.approx(100 * 500 ** 2 / (2 * E * S.inertia), rel=1e-9)
    n, vy, _vz, t, my, mz = sol.forces(0, 0)
    assert (n, vy, t, mz) == pytest.approx((0, 0, 0, 0), abs=1e-6) and my == pytest.approx(50000)
    sigma, tau = sol.stresses(0, 0)
    assert sigma.max() == pytest.approx(50000 * D / 2 / S.inertia) and tau == pytest.approx(0, abs=1e-9)
    assert sigma[9] == pytest.approx(sigma.max())  # at 90deg from local y: the top (local z, world +z)
    assert sol.von_mises(0, 1) == pytest.approx(0, abs=1e-6)  # the free end carries nothing
    # 100mm in from the root the moment is P (L - 100)
    assert sol.forces_at(0, 0, 100)[4] == pytest.approx(40000)
    assert sol.von_mises(0, 0, 100) == pytest.approx(40000 * D / 2 / S.inertia)
    assert sol.reactions[a][:3] == pytest.approx((0, 0, 100))


def test_torsion_and_the_stress_range():
    """A torque 20N·m on the tip: tau = T r / J everywhere; von Mises sqrt(3) tau; against the unloaded state the
    range is the same, against the torque reversed twice it."""
    _, _, _, sol = _cantilever(load=(0, 0, 0, 20000, 0, 0))
    tau = 20000 * D / 2 / S.polar
    assert sol.stresses(0, 0)[1] == pytest.approx(tau) and sol.von_mises(0, 0) == pytest.approx(math.sqrt(3) * tau)
    _, _, _, back = _cantilever(load=(0, 0, 0, -20000, 0, 0))
    assert stress_range(sol, None, 0, 0) == pytest.approx(math.sqrt(3) * tau)
    assert stress_range(sol, back, 0, 0) == pytest.approx(2 * math.sqrt(3) * tau)


def test_a_two_member_l_frame():
    """A column h = 400mm up from a fixed foot, a beam L = 300mm along x from its top, P = 200N down at the beam's
    tip. The beam: PL³/3EI + PL/(G A_s); the column carries P axially (Ph/EA) and the moment PL along all its height,
    which turns its top by PLh/EI and drops the tip by that times L: the tip falls PL³/3EI + PL/(GA_s) + PL²h/EI +
    Ph/EA. The column's top also sways sideways by PLh²/2EI, taking the beam with it."""
    h, L, P = 400.0, 300.0, 200.0
    sf = SpaceFrame()
    foot, top, tip = sf.node((0, 0, 0)), sf.node((0, 0, h)), sf.node((L, 0, h))
    sf.tube(foot, top, od=D, wall=T, e=E, g=G, name="column", y=(0, 1, 0))
    sf.tube(top, tip, od=D, wall=T, e=E, g=G, name="beam", y=(0, 1, 0))
    sol = sf.solve({foot: "all"}, {tip: (0, 0, -P, 0, 0, 0)})
    ei, ea, gas = E * S.inertia, E * S.area, G * S.shear_area
    fall = P * L ** 3 / (3 * ei) + P * L / gas + P * L ** 2 * h / ei + P * h / ea
    assert sol.u[tip][2] == pytest.approx(-fall, rel=1e-9)
    assert abs(sol.u[top][0]) == pytest.approx(P * L * h ** 2 / (2 * ei), rel=1e-9)
    assert sol.u[tip][0] == pytest.approx(sol.u[top][0], rel=1e-9)  # the beam carries no axial force
    # the column: compression P, the moment PL at both ends
    for end in (0, 1):
        n, *_, my, mz = sol.forces(0, end)
        assert n == pytest.approx(-P) and math.hypot(my, mz) == pytest.approx(P * L)
    # the foot holds the load and its moment about the foot, r x F = (L, 0, h) x (0, 0, -P) = (0, PL, 0)
    assert sol.reactions[foot] == pytest.approx((0, 0, P, 0, -P * L, 0), abs=1e-6)


def test_a_rigid_arm_carries_a_load_from_off_the_axis():
    """A load 50mm beside the tip, on an arm: the tube takes the force and its moment, a torque F x 50."""
    sf = SpaceFrame()
    a, b, c = sf.node((0, 0, 0)), sf.node((500, 0, 0)), sf.node((500, 50, 0))
    sf.tube(a, b, od=D, wall=T, e=E, g=G)
    sf.arm(b, c)
    sol = sf.solve({a: "all"}, {c: (0, 0, -100, 0, 0, 0)})
    assert abs(sol.forces(0, 0)[3]) == pytest.approx(100 * 50)


@pytest.mark.parametrize("spec, dofs", [("all", (0, 1, 2, 3, 4, 5)), ("xyz", (0, 1, 2)), ("yz", (1, 2)),
                                        ("x rz", (0, 5)), (("rx", 2), (2, 3))])
def test_held_dofs(spec, dofs):
    assert dofs_of(spec) == dofs


def test_a_bad_dof_is_refused():
    with pytest.raises(ValueError, match="x, y, z, rx, ry, rz"):
        dofs_of("q")


def test_stresses_go_round_the_tube():
    sigma, _ = S.stresses((0, 0, 0, 0, 0, 1000.0))
    # M_z: y fibres; at theta 0 (local +y) compression
    assert sigma[0] == pytest.approx(-1000 * D / 2 / S.inertia) and np.argmax(sigma) == 18
