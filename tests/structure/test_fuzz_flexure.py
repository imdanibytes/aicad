"""Fuzz of the flex kit's invariants: a cantilever leaf's drive force is odd in the travel, grows with it, and reads
beam theory when small; a parallel-leaf guide keeps its jaw square at any travel; a mirror-symmetric mechanism driven
along its axis moves its two sides as mirror images; and the kit builds one valid solid at any pose within the
drive's travel. Expected values come from the mechanisms' own sizes. `ci` and `fuzz` profiles (`tests/conftest.py`):
`--hypothesis-profile=fuzz` for the long run."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of
from aicad.kits.flex import flexure as fx
from tests.kernel.test_flexures import part

E, B = 1500.0, 8.0
SOLVES = max(10, settings.default.max_examples // 2)
SLOW = max(4, settings.default.max_examples // 4)  # each example builds a part


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(20.0, 80.0), st.floats(0.6, 2.0), st.floats(0.05, 0.6))
def test_a_cantilevers_force_is_odd_grows_and_starts_at_beam_theory(length, t, share):
    leaf = fx.Leaf("l", "g", "tip", (0, 0), (length, 0), t, B, E)
    model = fx.FlexModel((fx.RigidBody("g", (0, 0), True), fx.RigidBody("tip", (length, 0))), (leaf,),
                     fx.FlexPush("tip", (length, 0), (0, 1)))
    d = share * length
    up, down = fx.solve(model, d), fx.solve(model, -d)
    assert down.force == pytest.approx(-up.force, rel=1e-6)
    half = fx.solve(model, d / 2)
    assert 0 < half.force < up.force
    small = fx.solve(model, 1e-3 * length)
    assert small.force == pytest.approx(3 * E * leaf.inertia / length ** 3 * 1e-3 * length, rel=1e-3)


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(25.0, 70.0), st.floats(8.0, 40.0), st.floats(0.6, 1.5), st.floats(-0.2, 0.2))
def test_a_parallel_guide_keeps_its_jaw_square(length, gap, t, share):
    leaves = tuple(fx.Leaf(f"l{k}", "g", "jaw", (x, 0), (x, length), t, B, E) for k, x in enumerate((0.0, gap)))
    model = fx.FlexModel((fx.RigidBody("g", (gap / 2, 0), True), fx.RigidBody("jaw", (gap / 2, length))), leaves,
                     fx.FlexPush("jaw", (gap / 2, length), (1, 0)))
    s = fx.solve(model, share * length)
    # a single leaf's tip would turn 1.5·δ/L; the parallelogram holds the jaw to a tenth of that (only the leaves'
    # stretch and their unequal foreshortening under the axial couple turn it)
    assert abs(s.poses["jaw"][2]) <= 0.1 * 1.5 * abs(share) + 1e-9
    assert s.poses["jaw"][1] <= 1e-9  # drawn back along the leaves, never pushed out


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(20.0, 50.0), st.floats(15.0, 40.0), st.floats(-3.0, 3.0))
def test_a_symmetric_mechanism_moves_as_its_mirror(length, half, travel):
    """A shuttle on the axis joined by a slanted leaf to each of two arms, each arm on a leaf to the ground."""
    bodies = (fx.RigidBody("g", (0, 0), True), fx.RigidBody("s", (0, 10)), fx.RigidBody("r", (half, length)),
              fx.RigidBody("l", (-half, length)))
    leaves = []
    for side, n in ((1, "r"), (-1, "l")):
        leaves.append(fx.Leaf(f"post_{n}", "g", n, (side * half, 0), (side * half, length), 1.0, B, E))
        leaves.append(fx.Leaf(f"tie_{n}", "s", n, (side * 3, 10), (side * (half - 3), length - 4), 1.0, B, E))
    model = fx.FlexModel(bodies, tuple(leaves), fx.FlexPush("s", (0, 10), (0, -1)))
    s = fx.solve(model, travel)
    rx, ry, rt = s.poses["r"]
    lx, ly, lt = s.poses["l"]
    assert lx == pytest.approx(-rx, abs=1e-7) and ly == pytest.approx(ry, abs=1e-7)
    assert lt == pytest.approx(-rt, abs=1e-9)
    assert abs(s.poses["s"][0]) < 1e-7 and abs(s.poses["s"][2]) < 1e-9


@settings(max_examples=SLOW, deadline=None)
@given(st.floats(30.0, 60.0), st.floats(12.0, 30.0), st.floats(-1.0, 1.0))
def test_the_kit_builds_one_solid_in_any_pose(length, gap, share):
    p = part(length=length, gap=gap, travel=2.0)
    p.travel = 2.0 * share * mm
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1


# --- round two: a load, a crank, hard stops, notch hinges --------------------------------------------------------


def _tip(drive, contacts=(), length=50.0, t=1.0):
    leaf = fx.Leaf("l", "g", "tip", (0, 0), (length, 0), t, B, E)
    return fx.FlexModel((fx.RigidBody("g", (0, 0), True), fx.RigidBody("tip", (length, 0))), (leaf,), drive, contacts=contacts)


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(25.0, 70.0), st.floats(0.6, 1.6), st.floats(-0.4, 0.4))
def test_a_load_reaches_the_travel_a_push_needs_its_force_for(length, t, share):
    d = share * length
    f = fx.solve(_tip(fx.FlexPush("tip", (length, 0), (0, 1)), length=length, t=t), d).force
    s = fx.solve(_tip(fx.FlexLoad("tip", (length, 0), (0, 1)), length=length, t=t), f)
    assert s.moved == pytest.approx(d, rel=1e-5, abs=1e-7)


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(0.3, 6.0), st.floats(0.0, 2.0))
def test_a_hard_stop_never_lets_its_point_past_its_gap_nor_pulls(gap, load):
    stop = fx.HardContact("s", "tip", (50.0, 0), (0, 1), gap)
    s = fx.solve(_tip(fx.FlexLoad("tip", (50.0, 0), (0, 1)), (stop,)), load)
    assert s.moved <= gap + 1e-7 and s.contacts["s"] >= 0.0
    free = fx.solve(_tip(fx.FlexLoad("tip", (50.0, 0), (0, 1))), load).moved
    if free < gap - 1e-6:  # it would not reach the stop: the stop stays open and takes nothing
        assert s.contacts["s"] == 0.0 and s.moved == pytest.approx(free, rel=1e-6, abs=1e-9)
    else:
        assert s.moved == pytest.approx(gap, abs=1e-7)


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(5.0, 15.0), st.floats(0.05, 0.35))
def test_a_cranks_torque_is_the_energys_slope(radius, turn):
    model = _tip(fx.Crank("tip", (50.0 - radius, 0), (50.0, 0), (1, 0)))
    s = fx.solve(model, turn)
    h = 1e-4
    up, down = fx.solve(model, turn + h, start=s), fx.solve(model, turn - h, start=s)
    assert s.force == pytest.approx((up.energy - down.energy) / (2 * h), rel=1e-3)


@settings(max_examples=SOLVES, deadline=None)
@given(st.floats(0.3, 1.5), st.floats(1.6, 8.0))
def test_a_circular_notchs_stiffness_is_its_closed_form(t, r):
    import math

    from aicad.kits.flex import flex_rules as rules

    prof = lambda s: t + 2 * r * (1 - math.sqrt(max(0.0, 1 - (2 * s - 1) ** 2)))
    notch = fx.varying_leaf("n", "g", "arm", (-r, 0), (r, 0), prof, B, E)
    model = fx.FlexModel((fx.RigidBody("g", (-r, 0), True), fx.RigidBody("arm", (60.0, 0))), (notch,),
                     fx.FlexPush("arm", (60.0, 0), (0, 1)))
    s = fx.solve(model, 0.01)
    assert s.force * 60.0 / s.poses["arm"][2] == pytest.approx(1 / rules.notch_compliance(E, B, t, r), rel=1e-2)


@settings(max_examples=SLOW, deadline=None)
@given(st.sampled_from(["circular", "elliptical"]), st.floats(-1.0, 1.0))
def test_a_notch_hinge_builds_one_solid_in_any_pose(kind, share):
    from tests.kernel.test_flexures import posed

    p = posed(kind, 2.5 * share * mm)
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
