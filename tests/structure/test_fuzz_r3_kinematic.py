"""R3 Task 1's properties (spec §6, §10.1 "The kinematic reference"): on random frames the kinematic reference's
softest real mode stays over 1e3·`FREE_CUT` (only geometry could bring it to the cut: a modelling error), its free
motions are the same at any length scale ℓ (null(D·P·D) = the element's own null space for any positive D), and
`solve` and `Linear` decide every load alike (one rule in both solvers), down to 2mm rods, a metre or two long, with
up to two free dofs anywhere."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

import aicad.structure.frame as fr
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_conditioning import assert_agree, outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_linear import _rot, frames, slender, tip_loads

angles = st.tuples(*(st.floats(0, 6.283) for _ in range(3)))
rods = st.tuples(st.floats(300.0, 2000.0), st.floats(2.0, 15.0))
blocks = st.tuples(st.floats(10.0, 40.0), st.floats(60.0, 150.0))
free_dofs = st.sets(st.integers(0, 5), max_size=2)
# two solves of a frame as soft as aicad reads (`TOO_SOFT`: ε·1e13, about 2e-3 of the largest reading each) agree to
# twice that
READ = 2 * fr.ROUNDED * fr.TOO_SOFT


def _reference_spectrum(f, fixed, ell=None):
    """`(free count, the softest real mode over the largest)` of `f`'s kinematic reference (`Linear`'s, reduced),
    at its own ℓ or `ell`."""
    lin = Linear(f, fixed)
    if ell is not None:
        lin.ell = ell
        lin.A_kin = lin._kinematic(fr._kinematic_beams(f, ell))
    K = lin._reference(None)
    free = fr._free_motions(K).Q.shape[1]
    d = fr._jacobi(K)
    w = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
    return free, float(w[free] / w[-1]) if free < len(w) else np.inf


@given(angles, st.tuples(st.floats(300.0, 2000.0), st.floats(0.5, 15.0)), blocks, free_dofs, st.integers(0, 2))
def test_the_references_softest_real_mode_stays_far_over_the_cut_on_slender_chains(turn, rod, block, free, at):
    """The study's C decision 1: a 0.5mm rod a metre long beside a 150mm block, R2's reference put real modes at
    1e-15; on the kinematic one the softest real mode is the geometry's alone (the study: 1.4e-3 and up on these
    chains), over 1e3·`FREE_CUT`, and the free motions are the dofs left free."""
    f, fixed, tip, R = slender(_rot(*turn), rod, block, tuple(sorted(free)), at)
    count, soft = _reference_spectrum(f, fixed)
    assert soft >= 1e3 * fr.FREE_CUT, soft
    assert count == len(free), (count, free)


@given(frames(), st.floats(0.1, 1e4))
def test_the_references_free_motions_are_the_same_at_any_length_scale(frame, ell):
    """ℓ scales rotations to lengths; it changes the reference's conditioning, never its null space: the same free
    motions at the frame's ℓ and at any other from 0.1mm to 10m, and its softest real mode over 1e3·`FREE_CUT` at the
    frame's own."""
    f, fixed, load = frame
    own = _reference_spectrum(f, fixed)  # never `_Ambiguous`: no clear gap on a kinematic reference
    assert own[1] >= 1e3 * fr.FREE_CUT, own
    try:
        other = _reference_spectrum(f, fixed, ell)
    except fr._Ambiguous:  # an extreme ℓ can spread the reference past the gap test: never a different count
        return
    assert other[0] == own[0], (own, other)


@given(angles, rods, blocks, free_dofs, st.integers(0, 2), st.integers(0, 2), st.floats(-9.0, 0.0))
def test_solve_and_linear_decide_every_load_alike_on_slender_chains(turn, rod, block, free, at, which, tilt):
    """Turned chains of rods down to 2mm (R2's agreement property stopped at 6mm: thinner ones fell in its grey
    band), up to two dofs free at one joint, 30N at the tip along an axis tilted toward another by 1e-9 to all of it,
    and the four tip loads: per load the same verdict (a mechanism, finite, or both refuse) and readings alike to
    `READ`, what aicad reads a stiffness to (the fuzz profile: 864 x 2mm rods free to turn at the block read a moment's
    52 rad alike and its tip's 0.12mm 0.06mm apart, 1.1e-3 of the largest reading)."""
    f, fixed, tip, R = slender(_rot(*turn), rod, block, tuple(sorted(free)), at)
    th = 10.0 ** tilt
    v = np.cos(th) * R[:, which] + np.sin(th) * R[:, (which + 1) % 3]
    loads = [{tip: np.r_[30 * v, 0, 0, 0]}] + tip_loads(R, tip)
    assert_agree(outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads), rel=READ)


@given(frames(), st.floats(0.05, 1.0))
def test_solve_and_linear_decide_every_load_alike_on_random_frames(frame, by):
    """Random tied and sprung chains at their springs' own stiffness and softened (a band's other end): the same
    verdict and readings in both solvers, refusals included."""
    f, fixed, load = frame
    for s in f.springs:
        s.k = tuple(np.asarray(s.k) * by)
    assert_agree(outcomes_linear(f, fixed, [load]), outcomes_solve(f, fixed, [load]), rel=1e-6)


@given(angles, rods, blocks, st.integers(0, 2), st.floats(-9.0, 0.0))
def test_a_welded_chain_has_no_free_motion_and_reads_alike_in_both_solvers(turn, rod, block, which, tilt):
    """The review of R3 Task 1: springless frames on the kinematic reference too. Welded rod-block-rod chains (no
    springs, no free dof), rods down to 2mm, turned anyhow: no free motion, and every load finite in both solvers and
    alike to `READ` (E1's relative cut called a welded 1.2mm wire's loads across mechanisms)."""
    from tests.structure.test_r3_kinematic import welded

    f, fixed, tip, R = welded(_rot(*turn), rod, block)
    assert Linear(f, fixed).free_motions().shape[1] == 0
    th = 10.0 ** tilt
    v = np.cos(th) * R[:, which] + np.sin(th) * R[:, (which + 1) % 3]
    loads = [{tip: np.r_[30 * v, 0, 0, 0]}] + tip_loads(R, tip)
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    assert all(isinstance(u, np.ndarray) for u in got), got
    assert_agree(got, want, rel=READ)


def _beside(ball: bool):
    """The fuzz profile's two false mechanisms: a 100mm 20x40 beam held at the ground, a second beside it at its end,
    free (a zero spring, nothing tied) or on a ball joint (its three turns free), and a 1 N·mm moment on the held
    beam's end. The free motions move none of the loaded node, yet their computed ones carried 1.5r·ε and 2.3r·ε
    of rounding there, and one solver called the moment a drive."""
    from aicad.structure.frame import Beam, BeamFrame, Spring, Tie
    from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _section

    R = _rot(1.0, 1.0, 0.0) if not ball else _rot(0.0, 0.0, 1.0)
    x, y = R[:, 0], R[:, 1]
    rows = tuple(map(tuple, R.T))
    A, Iy, Iz, J = _section(20.0, 40.0)
    f = BeamFrame()
    nodes = [f.node((0, 0, 0)), f.node((0, 0, 0)), f.node(100 * x), f.node(100 * x), f.node(200 * x)]
    f.ties.append(Tie(nodes[0], nodes[1], rows))
    if ball:
        f.ties.append(Tie(nodes[2], nodes[3], rows, (0, 1, 2)))
    f.springs += [Spring(nodes[0], nodes[1], (0.0,) * 6, rows), Spring(nodes[2], nodes[3], (0.0,) * 6, rows)]
    for a, b in ((1, 2), (3, 4)):
        f.beams.append(Beam(nodes[a], nodes[b], E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(y)))
    return f, {nodes[0]: range(6)}, {nodes[2]: np.array([0.0, 0, 0, 0, 1.0, 0])}


def test_a_load_on_a_held_beam_never_drives_a_free_one_beside_it():
    """`_Free.bound`'s r·ε term (`ENTRY`): both repros read finite, alike, in both solvers."""
    for ball in (False, True):
        f, fixed, load = _beside(ball)
        got, want = outcomes_linear(f, fixed, [load]), outcomes_solve(f, fixed, [load])
        assert isinstance(got[0], np.ndarray) and isinstance(want[0], np.ndarray), (ball, got, want)
        assert_agree(got, want, rel=1e-6)
