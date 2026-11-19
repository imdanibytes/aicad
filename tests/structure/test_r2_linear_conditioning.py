"""R2 fix batch A2 (fix-A-rereview.md; the controller's binding decision on I3): the reference's springs are scaled to
the frame's own stiffness where they act, its free motions are told from soft ones by a spectral gap (under a relative
cut, and a clear gap of `FREE_GAP` to the next mode: aicad's), with a coded `ill-conditioned` refusal naming the
softest members where there is no clear gap; the same rule in `solve` and `Linear`. The free motions are held in the
Jacobi-scaled metric while solving (I1: the unscaled hold raised a raw `LinAlgError` on slender frames), refined
against the reference before the drive test (I2: an undriven load leaked 3.48e-5 of itself over the 1e-6 "driven"
threshold), and a load's verdict never depends on its batch (m2)."""
import numpy as np
import pytest

from aicad.errors import AicadError
from aicad.structure.frame import FREE_CUT, FREE_GAP, REF_FORCE, Beam, BeamFrame, IllConditioned, Tie, Unsolved, _Ambiguous, _free_motions, reference, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_conditioning import M2, assert_agree, outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_linear import R_I1, slender, tip_loads
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _frame, _section



def test_the_slender_repro_solves_as_solve_does_with_no_numpy_error():
    """I1: two 1000mm 8x8 rods with a 100x100x20 block between, every spring at RIGID, the last joint free along its
    x, turned off the axes: `Linear` raised `LinAlgError` ("a pivot at rounding"). Load 0 (along the free x) is a
    mechanism in both; the others read alike (`solve` 3271mm across)."""
    f, fixed, tip, R = slender(R_I1, free=(0,), at=2)
    loads = tip_loads(R, tip)
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    assert got[0] == want[0] == "mechanism"
    assert_agree(got, want)
    assert 2000 < float(np.abs(want[1]).max()) < 4000


def test_an_undriven_load_is_not_called_a_mechanism_by_rounding():
    """I2's falsifying example of `test_linear_and_solve_agree_with_a_spring_zeroed`: four joints, the second's
    spring zeroed, loaded across the bar in its plane (no work on the freed motion). `Linear` raised `Unsolved` (its
    reference's free motion took 3.48e-5 of the load against the 1e-6 threshold); `solve` reads 0.3476mm."""
    ks = [(102474594.32959945, 4687725.002022176), (27505294578.387123, 6343941.271766496),
          (764590684.8193946, 192.3126361258485), (26878276.02437832, 33228.56689994113)]
    turn = 1.4970240587640022
    f, fixed, nodes = _frame(ks, turn)
    band = [(0.0,) * 6 if i == 1 else s.k for i, s in enumerate(f.springs)]
    c, s = np.cos(turn), np.sin(turn)
    load = {nodes[-1]: np.array([-30.0 * s, 30.0 * c, 0, 0, 0, 0])}
    got = Linear(f, fixed).solve([load], ks=band).u[0]
    for sp, k in zip(f.springs, band):
        sp.k = tuple(k)
    want = solve(f, fixed, load).u
    assert np.allclose(got, want, rtol=1e-6, atol=1e-9 * np.abs(want).max())
    assert float(np.abs(want[nodes[-1]][:3]).max()) == pytest.approx(0.3476, rel=1e-3)


def test_the_reference_springs_are_at_the_frames_own_stiffness():
    """I3: a spring's non-zero dofs at the frame's stiffness where it acts (per dof kind), its zero dofs zero, its own
    stiffness not used (a spring at 1e15 spread the reference's spectrum: 51 of 400 sound frames called mechanisms)."""
    scale = np.array([5e4, 5e4, 5e4, 2e9, 2e9, 2e9])
    assert list(reference((63e3, 0, 0.5, 2e6, 0, 1e15), scale)) == [5e4, 0.0, 5e4, 2e9, 0.0, 2e9]


def _scaled(eigs, seed=0):
    """A symmetric matrix whose Jacobi-scaled spectrum is near `eigs` (an orthogonal similarity, its diagonal scaled to
    one: the null space kept exactly, the rest moved by a factor of a few), then its dofs given units six decades
    apart (as mm and rad are), which the classification scales away."""
    rng = np.random.default_rng(seed)
    V, _ = np.linalg.qr(rng.standard_normal((len(eigs), len(eigs))))
    K = (V * np.asarray(eigs, float)) @ V.T
    d = np.sqrt(np.diag(K))
    units = np.geomspace(1.0, 1e3, len(eigs))
    return K / d[:, None] / d[None, :] * units[:, None] * units[None, :]


def test_free_motions_are_the_modes_under_the_cut_below_a_clear_gap():
    """Two exact zeros, then a soft mode 1e-9 of the largest and the rest: two free motions (the soft one is over the
    cut); and with a mode at 1e-14, under the cut and 1e5 below the next, three (its gap is to the next mode)."""
    rest = list(np.linspace(0.2, 1.0, 10))
    assert _free_motions(_scaled([0.0, 0.0, 1e-9] + rest)).Q.shape[1] == 2
    assert _free_motions(_scaled([0.0, 0.0, 1e-9 * 1e-5] + [1e-9] + rest)).Q.shape[1] == 3


def test_a_dof_nothing_holds_is_scaled_at_the_largest_not_at_zero():
    """R2 fix D2 (fix-D-rereview I1's renamed carriage): a reduced dof with an exact zero diagonal (an undriven
    carriage's slide along its rods, its own column of the reduced space) was scaled by 1e-150, so the free motions'
    `spread` read 1e-150 here (a reach of rounding of nothing) or, mixed with another free motion, 1e300 (the
    carriage's load along z refused `capped`). As `_hold` takes it: at the largest diagonal."""
    K = np.zeros((6, 6))
    K[1:, 1:] = np.diag([1.0, 2.0, 3.0, 4.0, 5.0])
    free = _free_motions(K)
    assert free.Q.shape[1] == 1 and 0.1 < free.spread < 10, free.spread


def test_with_no_clear_gap_under_the_cut_the_free_motions_are_refused_ill_conditioned():
    """Modes under the cut spread a decade apart from the zeros up: none separated from the next by `FREE_GAP`, so
    aicad can't tell a free motion from a soft one, and says so rather than guess."""
    rest = list(np.linspace(0.2, 1.0, 10))
    spread = [0.0, FREE_CUT * 1e-2, FREE_CUT * 1e-1, FREE_CUT * 0.5, FREE_CUT * 3]
    assert FREE_GAP >= 1e3
    with pytest.raises(_Ambiguous):  # `solve` and `Linear` refuse it as `IllConditioned`, naming the members
        _free_motions(_scaled(spread + rest))


def _ambiguous():
    """A frame R2's reference couldn't classify: a hair (a 0.5mm square rod, 1m) on a block, its last joint free about
    the bar (a free motion at 2.3e-16 of the stiffest), its two bending modes 2.6e-15 and 2.8e-15, the next 1.1e-12
    (393x: no clear gap anywhere under the cut). Measured. R3: the kinematic reference sets the free motion apart (a
    gap of 4e13), and the true stiffness off it is conditioned at 6.9e13."""
    return slender(np.eye(3), rod=(1000.0, 0.5), block=(20.0, 100.0), free=(3,), at=2)


def test_an_ill_conditioned_frame_is_refused_coded_naming_its_softest_members_in_both_solvers():
    """R3 restated (spec §6, the study's C3 item 1; R2 refused it "no gap" on its reference): the kinematic reference
    classifies the hair, and its true stiffness is too soft to read (its condition past aicad's 1e13: the study's
    finite 2.27e8mm across were rounding), so both solvers refuse it `IllConditioned` "too-soft", naming the rod from
    the load's own response, with the fix."""
    f, fixed, tip, R = _ambiguous()
    loads = tip_loads(R, tip)
    with pytest.raises(IllConditioned) as lin:
        Linear(f, fixed).solve(loads, keep=True)
    with pytest.raises(IllConditioned) as sol:
        solve(f, fixed, loads[1])
    for err in (lin.value, sol.value):
        assert isinstance(err, AicadError) and err.code == "ill-conditioned"
        assert err.reason == "too-soft"  # R3: too soft to read (was no gap on R2's reference)
        assert "too soft to read" in err.message
        assert "rod" in err.message  # the softest member, by its tag
        assert "stiffer section" in err.message  # a fix


def test_one_load_driven_in_a_batch_whose_held_solve_fails_keeps_its_verdict(monkeypatch):
    """m2 (fix-A2-rereview m-a: the old test never reached the fallback): a chain whose band end drops its second
    beam (a member band zeroing it), so the tip floats there and the held Cholesky fails; the tip load along z drives
    the root joint's free z on the reference. Alone it is marked with the reference's mode (the whole chain sliding);
    in a batch with a live load (along the chain at the middle node) the batch falls back to the relative cut, which at
    7f2512eb reclassified the driven load too: its mode the tip alone floating. Now its verdict and mode are its own,
    and the live load is read by the fallback."""
    (f, fixed, load), _, zero = M2
    lin = Linear(f, fixed)
    A, kept = lin.members([b for i, b in enumerate(f.beams) if i != zero])
    (tip, _), = load.items()
    middle = f.beams[0].j
    live = {middle: np.array([30.0, 0, 0, 0, 0, 0])}
    alone = lin.solve([load], A=A, kept=kept, keep=True)
    calls = []
    real = getattr(Linear, "_relatives", None)  # (none at 7f2512eb, where this test fails on the mode)
    monkeypatch.setattr(Linear, "_relatives", lambda self, *a: calls.append(a[-1]) or real(self, *a), raising=False)
    batch = lin.solve([load, live], A=A, kept=kept, keep=True)
    assert alone.modes[0] is not None and batch.modes[0] is not None
    assert np.allclose(alone.modes[0], batch.modes[0], rtol=1e-9, atol=1e-9), (alone.modes[0], batch.modes[0])
    whole = np.abs(alone.modes[0][:, 2])
    assert whole[middle] == pytest.approx(whole[tip])  # the whole chain slides, not the tip alone
    assert batch.modes[1] is None and np.isfinite(batch.u[1]).all()
    assert calls == [[1]]  # the fallback, for the live load alone


def test_a_linear_with_no_springs_classifies_as_solve_does():
    """No springs: no reference; `Linear` takes `solve`'s relative cut on the members, load by load."""
    A, Iy, Iz, J = _section(20.0, 40.0)
    f = BeamFrame()
    a, b, c = f.node((0, 0, 0)), f.node((0, 0, 0)), f.node((200.0, 0, 0))
    f.ties.append(Tie(a, b, held=(0, 1, 2, 3, 5)))  # free about y at the root
    f.beams.append(Beam(b, c, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, (0, 1, 0)))
    loads = [{c: np.array([0, 0, 30.0, 0, 0, 0])}, {c: np.array([30.0, 0, 0, 0, 0, 0])}]
    got = outcomes_linear(f, {a: range(6)}, loads)
    assert got[0] == "mechanism" and not isinstance(got[1], str)
    assert_agree(got, outcomes_solve(f, {a: range(6)}, loads))
    with pytest.raises(Unsolved):
        Linear(f, {a: range(6)}).solve(loads)
    assert REF_FORCE == 1e6  # `RIGID` (the tip check's rigid end) is still these constants
