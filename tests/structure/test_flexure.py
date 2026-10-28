"""The planar compliant-mechanism solve (`aicad.structure.flexure`, the flex kit's): a cantilever leaf against beam
theory at small deflection and the elastica at large; a parallel-leaf guide's stiffness and its jaw's translation;
the drive's reaction sign, a stop's force, and the refusals."""
import math

import numpy as np
import pytest

from aicad.structure import flexure as fx

E, B = 1500.0, 10.0


def cantilever(length=50.0, t=1.0):
    leaf = fx.Leaf("l", "g", "tip", (0, 0), (length, 0), t, B, E)
    model = fx.Model((fx.Body("g", (0, 0), True), fx.Body("tip", (length, 0))), (leaf,),
                     fx.Push("tip", (length, 0), (0, 1)))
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
    model = fx.Model((fx.Body("g", (10, 0), True), fx.Body("jaw", (10, length))), leaves,
                     fx.Push("jaw", (10, length), (1, 0)))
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
    model = fx.Model((fx.Body("g", (0, 0), True), fx.Body("mid", (26, 0)), fx.Body("tip", (52, 0))), leaves,
                     fx.Push("tip", (52, 0), (0, 1)))
    free = fx.solve(model, 1.0)
    held = fx.solve(model, 1.0, stops=(fx.Stop("mid", (26, 0), (0, 1), 0.0),))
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
    bad = fx.Model(model.bodies, model.leaves, fx.Push("g", (0, 0), (0, 1)))
    with pytest.raises(fx.SolveError, match="ground"):
        fx.solve(bad, 1.0)


def test_a_body_held_by_nothing_is_a_singular_stiffness():
    model, _ = cantilever()
    loose = fx.Model((*model.bodies, fx.Body("loose", (100, 0))), model.leaves, model.push)
    with pytest.raises(fx.SolveError):
        fx.solve(loose, 1.0)


def test_a_state_moves_points_with_their_body():
    model, _ = cantilever()
    s = fx.solve(model, 10.0)
    tip = model.body("tip")
    assert s.point(tip, (50, 0))[1] == pytest.approx(10.0, abs=1e-9)
    tx, ty, th = s.transform(tip)
    assert math.isclose(th, s.poses["tip"][2])
