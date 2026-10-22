"""R2 fix batch A2's properties (fix-A-rereview I1, I2, I3 and m2): `Linear` and `solve` agree on slender frames, a
stubby block between long thin rods with every spring at the tip check's `RIGID` and one dof left free (an outer
bound's pinned joint, an undriven slide), where the unscaled hold drove a sound frame's scaled pivot to 1e-13 and
`Linear` raised a raw `LinAlgError` (49 of 600 such chains of 1000 x 8mm rods, 239 of 600 of 2000 x 6mm); on sound
slender frames both read what a dense solve reads; and a load's verdict is its own, never its batch-mates'. Both raise
`Unsolved`, both refuse `ill-conditioned`, or both solve alike: never a raw numpy exception. R2 fix A3: a load whose
drive is within its own reach of rounding is refused (`Undecided`), per load; the solvers' rounding differs, so where
one refuses such a load the other may read it undriven, never a mechanism (`assert_agree`)."""
import numpy as np
from hypothesis import example, given
from hypothesis import strategies as st

from aicad.structure.frame import DRIVEN, FREE_LEAK, REACH_CAP, IllConditioned, Linear, Undecided, Unsolved, solve
from tests.structure.test_fuzz_r2_linear import _chain, _rot, frames, slender, tip_loads

def outcomes_linear(f, fixed, loads, ks=None, A=None, kept=None, modes=False):
    """Per load: "mechanism" (with `modes`, its mode), "refused" (the frame: `IllConditioned`), its own `Undecided`
    (R2 fix A3: a batch names its undecided loads, each then read alone for its own, the rest in a batch without
    them) or its displacements, from one `keep=True` batch."""
    try:
        got = Linear(f, fixed).solve(loads, ks=ks, A=A, kept=kept, keep=True)
    except Undecided as err:
        out = [None] * len(loads)
        for c in err.loads:
            try:
                Linear(f, fixed).solve([loads[c]], ks=ks, A=A, kept=kept, keep=True)
            except Undecided as own:
                out[c] = own
        rest = [c for c in range(len(loads)) if c not in err.loads]
        for c, o in zip(rest, outcomes_linear(f, fixed, [loads[c] for c in rest], ks, A, kept, modes) if rest else []):
            out[c] = o
        assert all(o is not None for o in out), out  # an undecided load is undecided alone too
        return out
    except IllConditioned:
        return ["refused"] * len(loads)
    return [(("mechanism", m) if modes else "mechanism") if m is not None else u for m, u in zip(got.modes, got.u)]


def outcomes_solve(f, fixed, loads):
    out = []
    for load in loads:
        try:
            out.append(solve(f, fixed, load).u)
        except Unsolved:
            out.append("mechanism")
        except Undecided as err:
            out.append(err)
        except IllConditioned:
            out.append("refused")
    return out


def _undecided(e):
    """An `Undecided` refusal is the rule's: its work over `DRIVEN` and within `FREE_LEAK` times its reach, or (R2 fix
    A4, fix-A3-rereview I1) its work under `DRIVEN` and its reach over `REACH_CAP` (`capped`)."""
    assert isinstance(e, Undecided), e
    if e.capped:
        assert e.work <= DRIVEN and e.reach > REACH_CAP, e
    else:
        assert DRIVEN < e.work <= FREE_LEAK * e.bound, e


def assert_agree(got, want, rel=1e-5):
    """Per load the same verdict and readings; R2 fix A3: a load one solver refuses as `Undecided` the other refuses
    too or reads undriven (its rounding put the work under `DRIVEN`), never a mechanism nor a frame refusal."""
    for g, w in zip(got, want):
        if isinstance(g, Undecided) or isinstance(w, Undecided):
            for e in (g, w):
                if isinstance(e, Undecided):
                    _undecided(e)
                else:
                    assert isinstance(e, np.ndarray), (g, w)
            continue
        assert isinstance(g, str) == isinstance(w, str), (g, w)
        if isinstance(w, str):
            assert g == w, (g, w)
        else:
            scale = float(np.abs(w).max())
            assert float(np.abs(g - w).max()) <= rel * scale + 1e-12, (float(np.abs(g - w).max()), scale)


# two solves of a slender frame agree to its conditioning, not to 1e-5: its Jacobi-scaled condition reaches 2e10, so
# rounding reaches about 1e-4 of the largest reading (measured against 50-digit arithmetic: a 3 N·m moment at a 6mm
# rod's tip, 1.4 rad, both solvers within 8.6e-5 of it and the refined dense solve within 1.5e-5; the forces' readings
# within 5e-7); a wrong verdict or a free motion kept is out by far more
SLENDER = 1e-3

angles = st.tuples(*(st.floats(0, 6.283) for _ in range(3)))
rods = st.tuples(st.floats(300.0, 2000.0), st.floats(6.0, 15.0))
blocks = st.tuples(st.floats(10.0, 40.0), st.floats(60.0, 150.0))
free_dofs = st.sets(st.integers(0, 5), max_size=1)


@given(angles, rods, blocks, free_dofs, st.integers(0, 2))
def test_slender_chains_agree_and_never_raise_a_numpy_error(turn, rod, block, free, at):
    """The re-review's I1 family, turned anyhow: never a `LinAlgError`; `Linear` (one batch of four loads) and
    `solve` (each alone) give the same verdict per load and the same displacements."""
    f, fixed, tip, R = slender(_rot(*turn), rod, block, tuple(free), at)
    loads = tip_loads(R, tip)
    assert_agree(outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads), rel=SLENDER)


def _dense(f, fixed, load):
    """An independent solve of a frame of springs and members with no ties: K on the free dofs, Jacobi-scaled, by
    `np.linalg.solve` and two steps of iterative refinement (unscaled, a dense solve of these frames was off by 1.6e-4
    where 40-digit arithmetic and both solvers agreed to 1e-6)."""
    from aicad.structure.frame import _add_springs, _members

    n = len(f.nodes)
    K = _add_springs(_members(f)[0], f.springs)
    held = {6 * node + d for node, dofs in fixed.items() for d in dofs}
    keep = [i for i in range(6 * n) if i not in held]
    F = np.zeros(6 * n)
    for node, v in load.items():
        F[6 * node:6 * node + 6] += v
    Kf, Ff = K[np.ix_(keep, keep)], F[keep]
    d = np.sqrt(np.diag(Kf))
    Ks = Kf / d[:, None] / d[None, :]
    x = np.linalg.solve(Ks, Ff / d) / d
    for _ in range(2):
        x = x + np.linalg.solve(Ks, (Ff - Kf @ x) / d) / d
    u = np.zeros(6 * n)
    u[keep] = x
    return u.reshape(n, 6)


@given(angles, rods, blocks, st.floats(1e-4, 1.0))
def test_sound_slender_frames_read_what_a_dense_solve_reads(turn, rod, block, soft):
    """Near-singular but sound (no free dof; springs from `RIGID` down to 1e-4 of it, 100 N/mm and 1e8 N·mm/rad, a
    band's soft end): never a mechanism or a refusal, and both solvers read the dense solve's displacements."""
    f, fixed, tip, R = slender(_rot(*turn), rod, block, soft=soft)
    loads = tip_loads(R, tip)
    want = [_dense(f, fixed, load) for load in loads]
    assert_agree(outcomes_linear(f, fixed, loads), want, rel=SLENDER)
    assert_agree(outcomes_solve(f, fixed, loads), want, rel=SLENDER)


# fix-A2-rereview m-a: a frame whose band end (its second beam dropped: a member band zeroing it) is not positive
# definite off the reference's free motions, so a live batch-mate sends the batch to the relative cut's fallback; its
# load drives the root joint's free z. At 7f2512eb the fallback reclassified the driven load on the band end too, and
# its mode moved from the whole chain sliding (alone) to its tip alone floating (in the batch)
M2 = (_chain((0.0, 0.0, 0.0), [((), (1e6, 1e6, 0.0, 1e10, 1e10, 1e10)), ((), (1e6,) * 3 + (1e10,) * 3)], 2,
             [0, 0, 30.0, 0, 0, 0]), 1.0, 1)


def assert_alone_as_in_batch(alone, batch):
    """m2: a load's outcome alone is its outcome in a batch: the same verdict, the same readings, and when a
    mechanism the same mode (the free motion it drives)."""
    for g, w in zip(alone, batch):
        if isinstance(g, tuple) or isinstance(w, tuple):
            assert isinstance(g, tuple) and isinstance(w, tuple), (g, w)
            assert np.allclose(g[1], w[1], rtol=1e-9, atol=1e-9), (g[1], w[1])
        else:
            assert_agree([g], [w], rel=1e-9)


@given(frames(), st.floats(0.05, 1.0), st.one_of(st.none(), st.integers(0, 2)))
@example(*M2)
def test_a_loads_verdict_is_its_own_not_its_batch_mates(frame, by, zero):
    """m2: a load solved alone and in a batch with others (one that drives a free motion, if the frame has one) reads
    the same, its mode too: the batch never reclassifies it, at the springs' own band end or at one with a member
    zeroed (`zero`: that beam dropped from `A`), where a live batch-mate's held solve falls back to the relative cut."""
    f, fixed, load = frame
    ks = [tuple(np.asarray(s.k) * by) for s in f.springs]
    A = kept = None
    if zero is not None and zero < len(f.beams):
        A, kept = Linear(f, fixed).members([b for i, b in enumerate(f.beams) if i != zero])
    (node, v), = load.items()
    others = [{node: np.r_[0, 0, 30.0, 0, 0, 0]}, {node: np.r_[30.0, 0, 0, 0, 0, 0]}, {node: np.r_[0, 0, 0, 0, 0, 3e3]}]
    alone = outcomes_linear(f, fixed, [load], ks, A, kept, modes=True)
    batch = outcomes_linear(f, fixed, [load] + others, ks, A, kept, modes=True)
    assert_alone_as_in_batch(alone, batch[:1])
