"""R2 fix batch A (Task 1's Critical, Task 6's Critical and Important 1): `Linear` classifies free motions on the
reference, as `solve` does (spec §1: "the free motions are found once on a reference frame (every spring at a stiff
reference), and each band is solved on their complement by Cholesky"), never trusting a Cholesky that did not throw.
A spring at zero in rows turned off the world axes left its singular pivot at about +1e-16: a driven mechanism came
back as a 4e12mm deflection, an undriven one kept up to 14µm of its free motion. One driven load no longer stands for
every load of a batch."""
import numpy as np
import pytest

from aicad.errors import AicadError
from aicad.structure.frame import Unsolved, _spd_solve, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_springs import _frame

P = 30.0
ZERO = (0.0,) * 6


def test_a_zero_spring_in_turned_rows_is_a_mechanism_the_load_drives():
    """The Task 1 review's smallest repro: one beam on a joint turned 1.626 rad about z, its spring zeroed, 30N along z
    at the tip. Before the fix `Linear` returned uz = 3.99e12mm."""
    f, fixed, nodes = _frame([(62.6e9, 64.7e3)], 1.626)
    load = {nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}
    with pytest.raises(Unsolved):
        Linear(f, fixed).solve([load], ks=[ZERO])
    f.springs[0].k = ZERO  # the control: `solve` on the same frame
    with pytest.raises(Unsolved):
        solve(f, fixed, load)


def test_an_undriven_free_motion_leaves_none_of_itself_in_the_answer():
    """The same frame loaded along its bar: the free motion (z and about the bar's y at the joint) takes no work, so
    none of it is in the solution (E1's fuzz B8 symptom: up to 14µm before the fix), and the bar stretches PL/EA."""
    f, fixed, nodes = _frame([(62.6e9, 64.7e3)], 1.626)
    c, s = np.cos(1.626), np.sin(1.626)
    got = Linear(f, fixed).solve([{nodes[-1]: np.array([P * c, P * s, 0, 0, 0, 0.0])}], ks=[ZERO])
    assert np.abs(got.u[0][:, 2]).max() < 1e-9
    assert np.abs(got.u[0][:, 3:5]).max() < 1e-12
    A = 20.0 * 40.0
    assert float(got.u[0][nodes[-1]][:3] @ np.array([c, s, 0])) == pytest.approx(P * 100.0 / (69000.0 * A), rel=1e-6)


def test_one_driven_load_leaves_the_others_solved():
    """`keep=True`: a driven load is marked (its mode), the others solved as `solve` solves them (Task 6 Important 1:
    one driven load marked all three directions free)."""
    f, fixed, nodes = _frame([(62.6e9, 64.7e3), (3e9, 2e4)], 0.7)
    c, s = np.cos(0.7), np.sin(0.7)
    loads = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}, {nodes[-1]: np.array([P * c, P * s, 0, 0, 0, 0.0])},
             {nodes[-1]: np.array([-P * s, P * c, 0, 0, 0, 0.0])}]
    lin = Linear(f, fixed)
    ks = [ZERO, f.springs[1].k]
    with pytest.raises(Unsolved):
        lin.solve(loads, ks=ks)
    got = lin.solve(loads, ks=ks, keep=True)
    assert got.modes[0] is not None and got.modes[1] is None and got.modes[2] is None
    assert np.isnan(got.u[0]).all() and np.isnan(got.work[0])
    # a sound batch: no modes
    assert all(m is None for m in lin.solve(loads, keep=True).modes)
    f.springs[0].k = ZERO
    for i in (1, 2):
        want = solve(f, fixed, loads[i]).u
        assert np.allclose(got.u[i], want, rtol=1e-6, atol=1e-9 * np.abs(want).max())


def test_the_reference_is_classified_once_per_zero_pattern_and_placement(monkeypatch):
    """The band ends that share a zero pattern share the reference's classification (one eigenvalue problem), so a
    band end costs one Cholesky; another zero pattern classifies again; a pose placed again finds its own, and a new
    placement classifies again."""
    import aicad.structure.frame as fr
    import aicad.structure.frame_linear as frame_linear

    f, fixed, nodes = _frame([(62.6e9, 64.7e3), (3e9, 2e4)], 0.7)
    lin = Linear(f, fixed)
    calls = []
    real = fr._free_motions
    for _module in (fr, frame_linear):  # solve reads it in frame, Linear in frame_linear
        monkeypatch.setattr(_module, "_free_motions", lambda K: calls.append(1) or real(K))
    load = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}]
    lin.solve(load)
    lin.solve(load, ks=[tuple(np.asarray(s.k) / 3) for s in f.springs])
    lin.solve(load, ks=[tuple(np.asarray(s.k) / 2) for s in f.springs])
    assert calls == [1]
    free = [ZERO, f.springs[1].k]
    for _ in range(2):
        with pytest.raises(Unsolved):
            lin.solve(load, ks=free)
    assert calls == [1, 1]
    lin.place(f.springs)  # placed again where they stood: classified already
    lin.solve(load)
    assert calls == [1, 1]
    moved = [type(s)(s.i, s.j, s.k, ((0.0, 1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), s.tag) for s in f.springs]
    lin.place(moved)  # a new placement (a pose): classified again
    lin.solve(load)
    assert calls == [1, 1, 1]


def test_a_cholesky_whose_pivot_is_rounding_is_not_positive_definite():
    """Defence in depth: a symmetric matrix singular in exact arithmetic whose Cholesky does not throw (its last pivot
    rounding's, positive) raises `LinAlgError`, as a negative pivot does."""
    rng = np.random.default_rng(3)
    passed = 0
    for _ in range(50):
        B = rng.standard_normal((6, 5))
        K = B @ B.T  # rank 5
        d = np.sqrt(np.diag(K))
        try:
            np.linalg.cholesky(K / d[:, None] / d[None, :])  # the scaled matrix `_spd_solve` factors
        except np.linalg.LinAlgError:
            continue
        passed += 1
        with pytest.raises(np.linalg.LinAlgError):
            _spd_solve(K, np.ones(6))
    assert passed > 10  # measured: about half of them (their last pivot 1e-16 to 9e-16)


def test_a_band_ends_stiffnesses_are_checked_as_a_springs_are():
    """`ks` (a band's end) is six finite values a spring, none negative (Task 1 Minor 2: a negative one went quietly
    to the fallback)."""
    f, fixed, nodes = _frame([(62.6e9, 64.7e3)], 0.3)
    lin = Linear(f, fixed)
    load = [{nodes[-1]: np.array([0, 0, P, 0, 0, 0.0])}]
    for bad in ([(0, 0, -1.0, 0, 1e9, 0)], [(0, 0, np.nan, 0, 1e9, 0)], [(1.0, 2.0)], []):
        with pytest.raises(AicadError, match="six finite values"):
            lin.solve(load, ks=bad)
