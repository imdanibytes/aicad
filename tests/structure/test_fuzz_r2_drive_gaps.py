"""R2 fix batch A4's properties (fix-A3-rereview I1, m3): a drive is judged per free motion, whatever the number of
nodes the motion moves, and a finite reading always rests on a load whose own reach is under `REACH_CAP` (R3: on the
kinematic reference, at rounding: `REACH_CAP` retired)."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

import aicad.structure.frame as fr
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_conditioning import outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_linear import _rot, slender
from tests.structure.test_r2_drive_gaps import _arm, _kinds
from tests.structure.test_fuzz_r2_drive_per_load import verdicts


@given(st.integers(2, 150), st.floats(float(np.log10(3e-6)), 0.0), st.floats(0, 6.283))
def test_a_drive_of_3x_driven_per_unit_of_its_slide_is_a_mechanism_at_any_node_count(nodes, tilt, about):
    """A stiff arm in 2 to 150 pieces on a free slide, 30N turned toward the slide by 3x `DRIVEN` up to all of it (the
    rest square to it, turned anyhow about it): a mechanism in both solvers, however many nodes the slide moves (at
    9d6d5c4d a slide of n nodes took the load's work over √n of them: 150 pieces hid up to 12x `DRIVEN`)."""
    f, fixed, tip = _arm(nodes)
    th = 10.0 ** tilt
    square = np.array([0.0, np.cos(about), np.sin(about)])
    load = {tip: np.r_[30 * (np.sin(th) * np.array([1.0, 0, 0]) + np.cos(th) * square), 0, 0, 0]}
    assert _kinds(verdicts(f, fixed, load)) == ["mechanism", "mechanism"]


@given(st.integers(2, 150), st.floats(0, 6.283))
def test_a_load_square_to_the_slide_reads_finite_at_any_node_count(nodes, about):
    f, fixed, tip = _arm(nodes)
    load = {tip: np.r_[0.0, 30 * np.cos(about), 30 * np.sin(about), 0, 0, 0]}
    assert _kinds(verdicts(f, fixed, load)) == ["finite", "finite"]


angles = st.tuples(*(st.floats(0, 6.283) for _ in range(3)))


@given(angles, st.tuples(st.floats(300.0, 2000.0), st.floats(2.0, 15.0)), st.sets(st.integers(0, 5), max_size=2),
       st.integers(0, 2), st.integers(0, 2), st.floats(-9.0, 0.0))
def test_a_finite_reading_rests_on_a_reach_under_the_cap(turn, rod, free, at, which, tilt):
    """Turned slender chains, a joint free in up to two dofs, 30N at the tip along one of the chain's axes tilted
    toward another by 1e-9 to all of it: wherever either solver reads it finite, the load's reach is under R2's
    `REACH_CAP` of it (else it was refused, capped: fix-A3-rereview I1's hidden drives read metres). R3 restated
    (spec §6): `REACH_CAP` retired; on the kinematic reference the reach is under a hundredth of `DRIVEN` (the study:
    at most 1.4e-9), so rounding can neither make a drive nor hide one."""
    f, fixed, tip, R = slender(_rot(*turn), rod, (20.0, 100.0), tuple(sorted(free)), at)
    th = 10.0 ** tilt
    v = np.cos(th) * R[:, which] + np.sin(th) * R[:, (which + 1) % 3]
    load = {tip: np.r_[30 * v, 0, 0, 0]}
    lin = Linear(f, fixed)
    try:
        free_ = lin._classified(None)
    except fr.IllConditioned:
        return
    F = np.zeros(6 * len(f.nodes))
    F[6 * tip:6 * tip + 6] = load[tip]
    reach = free_.bound(lin.Z.T @ F) / 30.0
    for got in (outcomes_linear(f, fixed, [load])[0], outcomes_solve(f, fixed, [load])[0]):
        if isinstance(got, np.ndarray):
            assert reach <= 1e-2 * fr.DRIVEN, reach
