"""The planar compliant-mechanism solve (`aicad.kits.flex.flexure`, the flex kit's): a cantilever leaf against beam
theory at small deflection and the elastica at large; a parallel-leaf guide's stiffness and its jaw's translation;
the drive's reaction sign, a stop's force, and the refusals."""
import math

import numpy as np
import pytest

from aicad.kits.flex import flexure as fx

E, B = 1500.0, 10.0


def cantilever(length=50.0, t=1.0):
    leaf = fx.Leaf("l", "g", "tip", (0, 0), (length, 0), t, B, E)
    model = fx.FlexModel((fx.RigidBody("g", (0, 0), True), fx.RigidBody("tip", (length, 0))), (leaf,),
                     fx.FlexPush("tip", (length, 0), (0, 1)))
    return model, E * leaf.inertia


def test_a_small_tip_deflection_reads_beam_theory():
    model, ei = cantilever()
    s = fx.solve(model, 0.05)
    assert s.force == pytest.approx(3 * ei / 50 ** 3 * 0.05, rel=1e-3)
    # the root's stress, M·c/I with M = F·L
    assert s.leaves["l"].stress == pytest.approx(s.force * 50 * 0.5 / (B / 12), rel=2e-2)
    assert s.leaves["l"].at == 0.0


@pytest.mark.parametrize("alpha, ratio", [(1.0, 0.3017), (2.0, 0.4935)])  # Bisshopp and Drucker's elastica
def test_a_large_tip_deflection_reads_the_elastica(alpha, ratio):
    model, ei = cantilever()
    s = fx.solve(model, ratio * 50)
    assert s.force * 50 ** 2 / ei == pytest.approx(alpha, rel=2e-3)


def test_a_parallel_guide_moves_its_jaw_square_at_24EI_over_L_cubed():
    length, t = 40.0, 0.8
    leaves = tuple(fx.Leaf(f"l{k}", "g", "jaw", (x, 0), (x, length), t, B, E) for k, x in enumerate((0.0, 20.0)))
    model = fx.FlexModel((fx.RigidBody("g", (10, 0), True), fx.RigidBody("jaw", (10, length))), leaves,
                     fx.FlexPush("jaw", (10, length), (1, 0)))
    s = fx.solve(model, 0.02)
    ei = E * B * t ** 3 / 12
    assert s.force == pytest.approx(24 * ei / length ** 3 * 0.02, rel=2e-3)
    big = fx.solve(model, 6.0)
    assert abs(big.poses["jaw"][2]) < 1e-3  # the parallelogram keeps it square: a turn under 0.06deg
    assert big.poses["jaw"][1] < 0  # and draws it back along the leaves, as an arc does


def test_the_drive_force_is_the_actuators_push_along_its_direction():
    model, _ = cantilever()
    assert fx.solve(model, 2.0).force > 0
    assert fx.solve(model, -2.0).force == pytest.approx(-fx.solve(model, 2.0).force, rel=1e-9)


def test_a_stop_holds_its_body_and_takes_a_force():
    leaves = (fx.Leaf("a", "g", "mid", (0, 0), (25, 0), 1.0, B, E),
              fx.Leaf("b", "mid", "tip", (27, 0), (52, 0), 1.0, B, E))
    model = fx.FlexModel((fx.RigidBody("g", (0, 0), True), fx.RigidBody("mid", (26, 0)), fx.RigidBody("tip", (52, 0))), leaves,
                     fx.FlexPush("tip", (52, 0), (0, 1)))
    free = fx.solve(model, 1.0)
    held = fx.solve(model, 1.0, stops=(fx.HeldStop("mid", (26, 0), (0, 1), 0.0),))
    assert held.point(model.body("mid"), (26, 0))[1] == pytest.approx(0.0, abs=1e-9)
    assert held.force > free.force > 0  # held at its middle, the leaf is stiffer at the tip
    assert held.stop_forces[0] < 0  # the stop pulls the middle back against the drive


def test_fibres_are_the_axial_stress_plus_or_minus_the_bending():
    model, _ = cantilever()
    ls = fx.solve(model, 5.0).leaves["l"]
    left, right = ls.fibres[0]
    assert left == pytest.approx(-right, abs=0.05 * abs(left))  # a tip load: nearly pure bending at the root
    assert max(abs(left), abs(right)) == pytest.approx(ls.stress, rel=1e-2)
    assert np.all(np.abs(ls.fibres[-1]) < 0.05 * ls.stress)  # no moment at the free tip


def test_a_drive_on_the_ground_is_refused():
    model, _ = cantilever()
    bad = fx.FlexModel(model.bodies, model.leaves, fx.FlexPush("g", (0, 0), (0, 1)))
    with pytest.raises(fx.SolveError, match="ground"):
        fx.solve(bad, 1.0)


def test_a_body_held_by_nothing_is_a_singular_stiffness():
    model, _ = cantilever()
    loose = fx.FlexModel((*model.bodies, fx.RigidBody("loose", (100, 0))), model.leaves, model.push)
    with pytest.raises(fx.SolveError):
        fx.solve(loose, 1.0)


def test_a_state_moves_points_with_their_body():
    model, _ = cantilever()
    s = fx.solve(model, 10.0)
    tip = model.body("tip")
    assert s.point(tip, (50, 0))[1] == pytest.approx(10.0, abs=1e-9)
    tx, ty, th = s.transform(tip)
    assert math.isclose(th, s.poses["tip"][2])


# --- round two: a crank, a load, guides, hard stops, varying sections ----------------------------------------------

L, R = 50.0, 10.0


def _cantilever_with(drive, **kw):
    leaf = fx.Leaf("l", "g", "tip", (0, 0), (L, 0), 1.0, B, E)
    return fx.FlexModel((fx.RigidBody("g", (0, 0), True), fx.RigidBody("tip", (L, 0))), (leaf,), drive, **kw), E * leaf.inertia


@pytest.mark.parametrize("slot", [(1, 0), None])
def test_a_cranks_torque_is_the_energys_derivative_along_its_turn(slot):
    model, ei = _cantilever_with(fx.Crank("tip", (L - R, 0), (L, 0), slot))
    small = fx.solve(model, 1e-3)
    assert small.force == pytest.approx(3 * ei * R ** 2 / L ** 3 * 1e-3, rel=5e-3)  # F·R, F = 3EI/L³·Rφ
    h = 1e-4
    for turn in (0.15, 0.3):
        s = fx.solve(model, turn)
        up, down = fx.solve(model, turn + h, start=s), fx.solve(model, turn - h, start=s)
        assert s.force == pytest.approx((up.energy - down.energy) / (2 * h), rel=1e-4)
        assert s.force > 0 and s.moved is None


def test_a_scotch_yokes_pin_rides_its_slot_and_a_pinned_crank_holds_its_point():
    yoke, _ = _cantilever_with(fx.Crank("tip", (L - R, 0), (L, 0), (1, 0)))
    s = fx.solve(yoke, 0.3)
    tip = yoke.body("tip")
    pin = yoke.push.pin_at(0.3)[0]
    a, b = s.point(tip, (L, 0)), s.point(tip, (L + 1, 0))  # the slot's line, turned with the tip
    cross = (b[0] - a[0]) * (pin[1] - a[1]) - (b[1] - a[1]) * (pin[0] - a[0])
    assert cross == pytest.approx(0.0, abs=1e-9)
    pinned, _ = _cantilever_with(fx.Crank("tip", (L - R, 0), (L, 0), None))
    s = fx.solve(pinned, 0.3)
    assert s.point(pinned.body("tip"), (L, 0)) == pytest.approx(pinned.push.pin_at(0.3)[0], abs=1e-9)


@pytest.mark.parametrize("travel", [0.05, 10.0, 20.0])
def test_a_load_reaches_the_travel_a_push_needs_that_force_for(travel):
    push, _ = _cantilever_with(fx.FlexPush("tip", (L, 0), (0, 1)))
    load, _ = _cantilever_with(fx.FlexLoad("tip", (L, 0), (0, 1)))
    f = fx.solve(push, travel).force
    s = fx.solve(load, f)
    assert s.moved == pytest.approx(travel, rel=1e-6) and s.force == f
    assert fx.solve(load, -f).moved == pytest.approx(-travel, rel=1e-6)


def test_a_hard_stop_limits_a_loads_travel_and_takes_the_rest():
    stop = fx.HardContact("floor", "tip", (L, 0), (0, 1), 2.0)
    load, _ = _cantilever_with(fx.FlexLoad("tip", (L, 0), (0, 1)), contacts=(stop,))
    push, _ = _cantilever_with(fx.FlexPush("tip", (L, 0), (0, 1)))
    s = fx.solve(load, 1.0)
    assert s.moved == pytest.approx(2.0, abs=1e-9) and s.gaps["floor"] == 0.0
    assert s.contacts["floor"] == pytest.approx(1.0 - fx.solve(push, 2.0).force, rel=1e-6)
    light = fx.solve(load, 0.03)  # under the force that closes it: open, no force
    assert light.contacts["floor"] == 0.0 and light.gaps["floor"] == pytest.approx(2.0 - light.moved)
    back = fx.solve(load, 0.03, start=s)  # unloaded from closed, it opens again
    assert back.contacts["floor"] == 0.0 and back.moved == pytest.approx(light.moved, rel=1e-6)


def test_a_stop_on_another_body_closes_against_it_under_a_push():
    leaves = (fx.Leaf("a", "g", "mid", (0, 0), (25, 0), 1.0, B, E),
              fx.Leaf("b", "mid", "tip", (27, 0), (52, 0), 1.0, B, E),
              fx.Leaf("c", "g", "post", (0, 8), (40, 8), 2.0, B, E))
    bodies = (fx.RigidBody("g", (0, 0), True), fx.RigidBody("mid", (26, 0)), fx.RigidBody("tip", (52, 0)), fx.RigidBody("post", (40, 8)))
    stop = fx.HardContact("touch", "mid", (26, 0), (0, 1), 0.5, against="post")
    model = fx.FlexModel(bodies, leaves, fx.FlexPush("tip", (52, 0), (0, 1)), contacts=(stop,))
    free = fx.solve(fx.FlexModel(bodies, leaves, model.push), 3.0)
    s = fx.solve(model, 3.0)
    rel = s.point(model.body("mid"), (26, 0))[1] - s.point(model.body("post"), (26, 0))[1]
    assert rel == pytest.approx(0.5, abs=1e-9) and s.contacts["touch"] > 0
    assert s.force > free.force
    assert fx.solve(model, 0.2).contacts["touch"] == 0.0  # not yet reached


def test_a_guide_holds_its_pin_on_the_slot():
    model, _ = _cantilever_with(fx.FlexPush("tip", (L, 0), (0, 1)), guides=(fx.SlotGuide("tip", (L, 0), (0, 1)),))
    s = fx.solve(model, 15.0)
    tip = model.body("tip")
    a, b = s.point(tip, (L, 0)), s.point(tip, (L, 1))
    cross = (b[0] - a[0]) * (0 - a[1]) - (b[1] - a[1]) * (L - a[0])
    assert cross == pytest.approx(0.0, abs=1e-9) and s.guide_forces[0] > 0
    free, _ = _cantilever_with(fx.FlexPush("tip", (L, 0), (0, 1)))
    assert s.force > fx.solve(free, 15.0).force  # held from swinging in, the leaf stretches


def test_a_varying_leaf_of_one_thickness_is_the_uniform_leaf():
    uniform, _ = _cantilever_with(fx.FlexPush("tip", (L, 0), (0, 1)))
    same = fx.varying_leaf("l", "g", "tip", (0, 0), (L, 0), lambda s: 1.0, B, E)
    model = fx.FlexModel(uniform.bodies, (same,), uniform.push)
    assert fx.solve(model, 12.0).force == pytest.approx(fx.solve(uniform, 12.0).force, rel=1e-12)


def test_a_tapered_cantilevers_tip_reads_the_integral():
    """δ/F = ∫(L − x)²/EI(x) dx for a tip load, the thickness linear from 1.4 at the ends to 0.8 in the middle."""
    prof = lambda s: 1.4 + (0.8 - 1.4) * (1 - abs(2 * s - 1))
    leaf = fx.varying_leaf("l", "g", "tip", (0, 0), (L, 0), prof, B, E)
    model = fx.FlexModel((fx.RigidBody("g", (0, 0), True), fx.RigidBody("tip", (L, 0))), (leaf,), fx.FlexPush("tip", (L, 0), (0, 1)))
    xs = np.linspace(0, L, 20001)
    integrand = (L - xs) ** 2 / (E * B * np.array([prof(x / L) for x in xs]) ** 3 / 12)
    compliance = float(np.sum((integrand[1:] + integrand[:-1]) / 2 * np.diff(xs)))
    s = fx.solve(model, 0.01)
    assert s.force == pytest.approx(0.01 / compliance, rel=5e-3)  # 12 elements, each of one section: 0.23%
    assert leaf.t == pytest.approx(0.8) and leaf.thick[6] == pytest.approx(0.8) and leaf.thick[0] == 1.4
    big = fx.solve(model, 8.0).leaves["l"]
    # the stress read at each node's own section: M/t² is largest at the thin middle (FL/2 over 0.64), not at the root
    # (FL over 1.96)
    assert big.at == 0.5 and max(abs(big.fibres[6])) == pytest.approx(big.stress, rel=2e-2)


@pytest.mark.parametrize("t, r", [(0.9, 5.0), (0.5, 4.0), (1.0, 2.0)])
def test_a_circular_notchs_stiffness_reads_paros_and_weisbord(t, r):
    """A notch hinge from the ground to an arm, pushed at a 60mm lever: the arm's turn under the moment is the closed
    form's (the Euler-Bernoulli integral over the notch) within 0.5%, and Paros and Weisbord's thin-hinge form within
    7% for t/r up to 0.5 (it is a t ≪ r approximation)."""
    from aicad.kits.flex import flex_rules as rules

    prof = lambda s: t + 2 * r * (1 - math.sqrt(max(0.0, 1 - (2 * s - 1) ** 2)))
    notch = fx.varying_leaf("n", "g", "arm", (-r, 0), (r, 0), prof, B, E)
    lever = 60.0
    model = fx.FlexModel((fx.RigidBody("g", (-r, 0), True), fx.RigidBody("arm", (lever, 0))), (notch,),
                     fx.FlexPush("arm", (lever, 0), (0, 1)))
    s = fx.solve(model, 0.01)
    k = s.force * lever / s.poses["arm"][2]  # the moment at the neck over the turn
    assert k == pytest.approx(1 / rules.notch_compliance(E, B, t, r), rel=5e-3)
    if t / r <= 0.5:
        assert k == pytest.approx(rules.notch_stiffness_thin(E, B, t, r), rel=0.07)
