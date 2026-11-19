"""R3 Task 1 (spec §6; the feasibility study's C, `r3_feasibility/solver/kin.py`): the mechanism test classifies free
motions on a kinematic reference, every member at s·D·P·D (P off its own rigid motions, rotations times one global
length ℓ, the median beam length) and every spring's non-zero dofs at s and s·ℓ², so each load's reach of rounding is
at rounding and a load is driven or not with no grey band between (`Undecided` retired). The finite solve's own
conditioning becomes the limit: a frame too soft to read is refused `ill-conditioned` ("too-soft"), naming the members
its load bends on the true stiffness. Each verdict here is held to a 50-digit check of the same reduced stiffness
(mpmath, its float entries taken exact, as the study's `c_accuracy.py`)."""
import shutil
from functools import lru_cache
from pathlib import Path

import mpmath as mp
import numpy as np
import pytest

import aicad.structure.frame as fr
import aicad.structure.frame_linear as frame_linear
from aicad.structure.frame import Beam, BeamFrame, IllConditioned, Unsolved, kinematic, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_conditioning import SLENDER, assert_agree, outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_linear import R_I1, _rot, slender, tip_loads
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _section

# R2's hidden drive (fix-A3-rereview I1, `test_r2_drive_gaps._hidden`): 30N at the tip of a turned chain of two
# 1666 x 5.15mm rods free along them at the root, turned by HIDDEN from across them toward them, square to R2's
# computed free motion (at 9d6d5c4d), 1.37e-5 of itself on the exact one
HIDDEN = -3.1415789100398777
HIDDEN_TURN = (4.325510808177217, 2.443593306860709, 0.8488113410558097)


def _F(f, load) -> np.ndarray:
    F = np.zeros(6 * len(f.nodes))
    for node, v in load.items():
        F[6 * node:6 * node + 6] += v
    return F


@lru_cache(maxsize=None)
def _free_exact(key, nfree):
    """The `nfree` free motions at 50 digits (orthonormal columns in displacement, an mp matrix) of a kinematic
    reference given by its bytes: its softest eigenvectors, Jacobi-scaled (its gap, 1e13 and over, fixes them to
    rounding over it, 1e-29 at 50 digits: the true frame's free motions, which the true stiffness's own float entries
    fix only to ε over its softest real mode, 5e-5 on the turned chain)."""
    raw, n = key
    mp.mp.dps = 50
    K = np.frombuffer(raw, float).reshape(n, n)
    d = np.sqrt(np.abs(np.diag(K)))
    w, V = mp.eigsy(mp.matrix((K / d[:, None] / d[None, :]).tolist()))
    Q = mp.matrix(n, nfree)
    for i in range(nfree):
        for k in range(n):
            Q[k, i] = V[k, i] / mp.mpf(float(d[k]))
    return mp.qr(Q)[0] if nfree else Q


def _exact(f, fixed, load, nfree):
    """`(u (n, 6), work)`: `load`'s 50-digit reading on the true stiffness of `f` (Linear's reduced K at the springs'
    own stiffness, its float entries exact), off its `nfree` free motions (`_free_exact`, from the kinematic
    reference at 50 digits) as the solvers take it (Kx = F, Qᵀx = 0, by its saddle-point system), and the load's work
    on those free motions over its size, per unit of the free motion at the loaded nodes as `_Free.verdict` takes it
    (0 with none)."""
    lin = Linear(f, fixed)
    K = lin.A + (lin.H.T * lin._kvec(None)) @ lin.H
    F = _F(f, load)
    Fr = lin.Z.T @ F
    n = len(Fr)
    Q = _free_exact((lin._reference(None).tobytes(), n), nfree)
    mp.mp.dps = 50
    M = mp.matrix(n + nfree, n + nfree)
    for i in range(n):
        for j in range(n):
            M[i, j] = mp.mpf(float(K[i, j]))
        for c in range(nfree):
            M[i, n + c] = M[n + c, i] = Q[i, c]
    rhs = mp.matrix([mp.mpf(float(v)) for v in Fr] + [mp.mpf(0)] * nfree)
    x = mp.lu_solve(M, rhs)
    work = mp.mpf(0)
    if nfree:
        work = mp.sqrt(mp.fsum(mp.fsum(Q[k, c] * mp.mpf(float(Fr[k])) for k in range(n)) ** 2
                               for c in range(nfree)))
        at = lin.Z[fr._loaded(F, len(f.nodes))] @ np.array([[float(Q[k, c]) for c in range(nfree)] for k in range(n)])
        work = work / mp.mpf(float(np.linalg.norm(at, 2)))  # per unit of the free motion at the loaded nodes
    u = lin.Z @ np.array([float(x[k]) for k in range(n)])
    return u.reshape(len(f.nodes), 6), float(work) / float(np.linalg.norm(F))


def exact(f, fixed, load, nfree):
    """`load`'s 50-digit reading (n, 6) on `f` with `nfree` free motions (`_exact`)."""
    return _exact(f, fixed, load, nfree)[0]


def _hidden():
    f, fixed, tip, R = slender(_rot(*HIDDEN_TURN), (1665.786008232898, 5.1521259348543555), (20.0, 100.0), (0,), 0)
    v = np.cos(HIDDEN) * R[:, 1] + np.sin(HIDDEN) * R[:, 0]
    return f, fixed, [{tip: np.r_[30 * v, 0, 0, 0]}]


def _tilted(rod, at, drive):
    f, fixed, tip, R = slender(np.eye(3), rod=rod, free=(0,), at=at)
    return f, fixed, [{tip: np.r_[30 * np.sin(drive), 30 * np.cos(drive), 0, 0, 0, 0]}]


def _loads(R, rod, block, free, at):
    f, fixed, tip, Rm = slender(R, rod=rod, block=block, free=free, at=at)
    return f, fixed, tip_loads(Rm, tip)


# (name, frame and loads, free motions, R2's outcome, the readings' tolerance against 50 digits): every case R2
# refused or that sits near the drive limit, from the study's `c_cases.py`; 1e-4 of the largest reading, and for the
# wires (κ 2.1e12 and 4.3e12 off their free motion) a backward-stable solve's ε·κ, 4.5e-4 and 9.4e-4, under 1e-3
HARD = [
    ("1000 x 8 rods, last joint free along x (R2 fix A1's I1)", lambda: _loads(R_I1, (1000.0, 8.0), (20.0, 100.0),
                                                                                (0,), 2), 1, "decided", 1e-4),
    ("1000 x 2 rods, root free along x", lambda: _loads(np.eye(3), (1000.0, 2.0), (20.0, 100.0), (0,), 0), 1,
     "Undecided (capped) across", 1e-4),
    ("1000 x 1.2 wires, root free along x", lambda: _loads(np.eye(3), (1000.0, 1.2), (20.0, 100.0), (0,), 0), 1,
     "ill-conditioned", 1e-3),
    ("1000 x 1.0 wires, root free along x", lambda: _loads(np.eye(3), (1000.0, 1.0), (20.0, 100.0), (0,), 0), 1,
     "ill-conditioned", 1e-3),
    ("turned chain 1805 x 6.5, free about x", lambda: _loads(_rot(5.859079748638109, 2.5781963064388562,
                                                                  1.3522793502612653),
                                                             (1804.6705280613473, 6.512323307646627),
                                                             (20.409114452176368, 132.47411976686396), (3,), 2), 1,
     "Undecided (grey) on loads 1, 2", 1e-4),
    ("hidden drive, 1666 x 5.15 rods", _hidden, 1, "Undecided (capped)", 1e-4),
    *[(f"slender slide {rod[0]:g} x {rod[1]:g} at joint {at}, driven {drive:g}",
       lambda rod=rod, at=at, drive=drive: _tilted(rod, at, drive), 1, "Undecided (grey) or mechanism", 1e-4)
      for rod, at, drive in [((1000.0, 2.0), 0, 3e-3), ((1000.0, 3.0), 0, 3e-4), ((2000.0, 3.0), 0, 1e-5),
                             ((2000.0, 3.0), 2, 1e-5), ((1000.0, 6.0), 0, 1e-5), ((2000.0, 6.0), 2, 3e-4)]],
]


@pytest.mark.parametrize("name, build, nfree, r2, tol", HARD, ids=[h[0] for h in HARD])
def test_the_hard_cases_are_decided_as_a_50_digit_check_decides_them(name, build, nfree, r2, tol):
    """Every load is a mechanism exactly where it does over `DRIVEN` of itself of work on the exact free motions (the
    study's C1: per unit of the free motion at the tip, 1e-5 and up here, 1e-11 and under the rest), in both solvers,
    and
    every finite reading lies within `tol` of the 50-digit one (the study's c_accuracy: 1e-9 to 6.5e-5; κ to 4.3e12)."""
    f, fixed, loads = build()
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    for c, load in enumerate(loads):
        truth, work = _exact(f, fixed, load, nfree)
        assert work > 5 * fr.DRIVEN or work < 1e-5 * fr.DRIVEN, work  # clear of the limit, either side
        for u in (got[c], want[c]):
            if work > fr.DRIVEN:
                assert isinstance(u, str) and u == "mechanism", (name, c, u)
            else:
                assert isinstance(u, np.ndarray), (name, c, u)
                assert float(np.abs(u - truth).max()) <= tol * float(np.abs(truth).max()), (name, c)


def test_the_hidden_drive_r2_refused_does_its_work_on_the_exact_free_motion():
    """fix-A3-rereview I1's load, square to R2's computed free motion: 1.37e-5 of itself on the exact one, a drive
    rounding hid there (R2 refused it, capped); on the kinematic reference both solvers find it."""
    f, fixed, loads = _hidden()
    assert 1e-5 < _exact(f, fixed, loads[0], 1)[1] < 2e-5  # 1.55e-5 per unit of the free motion at the tip


@pytest.mark.parametrize("rod", [(1800.0, 2.0), (2000.0, 2.6)])
def test_long_thin_rods_are_not_mechanisms(rod):
    """The spec's "1.8 to 2m by 2 to 2.6mm" rods, turned, no free joint: R2 refused the 1800 x 2 `ill-conditioned`
    (its softest real modes at 6.5e-14 and 7.8e-14, under the cut). No free motion now; every load reads finite in both
    solvers, alike, each force's reading within 2e-4 of 50 digits (the study: 3e-5 to 8.5e-5; κ 3.5e12) and the
    moment's within 2e-2 (9.6e-3: the moment's reading is the worst conditioned)."""
    f, fixed, tip, R = slender(_rot(0.3, 0.7, 1.1), rod=rod, block=(20.0, 100.0), free=(), at=0)
    loads = tip_loads(R, tip)
    assert Linear(f, fixed).free_motions().shape[1] == 0
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    assert_agree(got, want, rel=SLENDER)
    for c, load in enumerate(loads):
        truth = exact(f, fixed, load, 0)
        assert float(np.abs(got[c] - truth).max()) <= (2e-2 if c == 3 else 2e-4) * float(np.abs(truth).max())


@pytest.mark.parametrize("free, at", [((3,), 2), ((0,), 0)])
def test_a_wire_too_soft_to_read_is_refused_naming_it_in_both_solvers(free, at):
    """1000 x 0.5mm hairs, free about x at the last joint (R2's `ill-conditioned`: no gap) or along x at the root
    (the study: its held Cholesky failed and the relative cut called every load a false mechanism). The kinematic
    reference sets its free motion apart (a gap of 4e13), but the true stiffness off it has a condition of 6.9e13,
    over aicad's 1e13: refused "too-soft", naming the rods from the true response under the load, and the fix."""
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 0.5), block=(20.0, 100.0), free=free, at=at)
    loads = tip_loads(R, tip)
    with pytest.raises(IllConditioned) as lin:
        Linear(f, fixed).solve(loads[1:3], keep=True)
    with pytest.raises(IllConditioned) as sol:
        solve(f, fixed, loads[1])
    for err in (lin.value, sol.value):
        assert err.code == "ill-conditioned" and err.reason == "too-soft" and err.source, err.message
        assert err.members[0] == "rod" and err.condition > fr.TOO_SOFT, (err.members, err.condition)
        assert "too soft to read (ill-conditioned)" in err.message and "the load bends rod" in err.message
        assert "stiffen them (a stiffer section) or shorten them, or hold the part" in err.message, err.message
        assert "frame node" not in err.message and "can't tell a free motion" not in err.message


def test_the_too_soft_refusal_names_the_test_that_refused_it():
    """The review of R3 Task 1: the message said "over aicad's 1e+13" whichever test refused, a failed pivot test
    with its estimate under the limit too. Each trigger in its own words, the limits as aicad writes them."""
    by = {why: IllConditioned(["rod"], reason="too-soft", condition=c, why=why).message
          for why, c in (("factor", np.inf), ("pivot", 2.0e11), ("condition", 3.35e13))}
    assert "its factor failed: not positive definite at rounding" in by["factor"], by["factor"]
    assert "a pivot of its factor at rounding, under aicad's 1e-12 of the largest" in by["pivot"], by["pivot"]
    assert "its estimated condition 3.4e+13, over aicad's limit of 1e13" in by["condition"], by["condition"]
    assert all("+13" not in m.replace("3.4e+13", "") for m in by.values())
    assert "limit of" not in by["pivot"] and "limit of" not in by["factor"]
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 0.5), block=(20.0, 100.0), free=(3,), at=2)
    with pytest.raises(IllConditioned) as err:
        solve(f, fixed, tip_loads(R, tip)[1])
    assert err.value.why == "condition" and "over aicad's limit of 1e13" in err.value.message, err.value.message


def test_a_wire_still_readable_reads_finite():
    """1000 x 1.0mm wires (κ 4.3e12, under aicad's 1e13) read finite: kilometres at 30N across, honest, within 1e-4
    of 50 digits (the study: 3.4e-5); their verdict check fails them on any target."""
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 1.0), block=(20.0, 100.0), free=(0,), at=0)
    u = Linear(f, fixed).solve([tip_loads(R, tip)[1]]).u[0]
    assert float(np.abs(u).max()) == pytest.approx(1.422e7, rel=1e-3)


def welded(R, rod, block=(20.0, 100.0)):
    """`slender`'s chain welded: rod, block and rod sharing their nodes, no springs and so no free dof, along R's
    first column from a fixed node. `(frame, fixed, tip, R)`."""
    R = np.asarray(R, float)
    x, y = R[:, 0], R[:, 1]
    f = BeamFrame()
    nodes, pos = [f.node((0, 0, 0))], 0.0
    for i, (L, side) in enumerate((rod, block, rod)):
        pos += L
        nodes.append(f.node(tuple(pos * x)))
        A, Iy, Iz, J = _section(side, side)
        f.beams.append(Beam(nodes[-2], nodes[-1], E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(y),
                            tag=(("rod", "block", "rod")[i],)))
    return f, {nodes[0]: range(6)}, nodes[-1], R


# (rods, turn, the forces' tolerance against 50 digits): the review of R3 Task 1's springless repros, read finite; the
# wires to `HARD`'s 1e-3 (ε·κ, measured 2.1e-5 to 2e-4), the rods to `test_long_thin_rods_are_not_mechanisms`' 2e-4
# (8.3e-5)
WELDED = [((1000.0, 1.2), np.eye(3), 1e-3), ((1000.0, 1.0), np.eye(3), 1e-3), ((1000.0, 0.7), np.eye(3), 1e-3),
          ((1800.0, 2.0), _rot(0.3, 0.7, 1.1), 2e-4)]


@pytest.mark.parametrize("rod, R, tol", WELDED, ids=[f"{w[0][0]:g} x {w[0][1]:g}" for w in WELDED])
def test_a_welded_chain_with_no_free_dof_reads_finite_in_both_solvers(rod, R, tol):
    """The review of R3 Task 1 (spec §6: every element on the kinematic reference, springs or none): a welded
    rod-block-rod cantilever has no free motion, yet with no springs both solvers took E1's relative cut on the true
    stiffness and called the loads across it (1 and 2) mechanisms, down from 1000 x 1.2 wires to the turned 1800 x 2
    rods, while the same chain with one null spring beside it read 3.5e6mm on the 1800 x 2. Now no free motion and
    every load finite, alike in both solvers (to 2.3e-13 of the largest reading), its forces' readings within `tol`
    of 50 digits and the moment's within 1e-3 (measured 3.2e-7 to 1.1e-4)."""
    f, fixed, tip, Rm = welded(R, rod)
    loads = tip_loads(Rm, tip)
    assert Linear(f, fixed).free_motions().shape[1] == 0
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    assert_agree(got, want, rel=SLENDER)
    for c, load in enumerate(loads):
        truth = exact(f, fixed, load, 0)
        assert float(np.abs(got[c] - truth).max()) <= (1e-3 if c == 3 else tol) * float(np.abs(truth).max()), c


def test_a_welded_hair_too_soft_to_read_is_refused_as_its_sprung_twin_is():
    """1000 x 0.5mm hairs welded (no springs): with E1's relative cut its loads across read mechanisms and the rest
    finite; on the kinematic reference it is refused "too-soft" in both solvers, naming the rods, as the same chain
    on springs is (its estimated condition 2.3e13)."""
    f, fixed, tip, R = welded(np.eye(3), (1000.0, 0.5))
    loads = tip_loads(R, tip)
    with pytest.raises(IllConditioned) as lin:
        Linear(f, fixed).solve(loads, keep=True)
    with pytest.raises(IllConditioned) as sol:
        solve(f, fixed, loads[1])
    for err in (lin.value, sol.value):
        assert err.reason == "too-soft" and err.members[0] == "rod", (err.reason, err.members)


def test_a_band_end_without_one_of_the_frames_beams_names_its_real_members():
    """The review of R3 Task 1: a band end on other beams than the frame's (`Linear.members`, one beam fewer) refused
    "too-soft" named its members from tagless stand-ins ("the member between frame nodes 2 and 3"); now from the
    frame's beam on the same nodes. The welded hair with a brace doubling its block, the band end without the brace
    (the same free motions: none)."""
    f, fixed, tip, R = welded(np.eye(3), (1000.0, 0.5))
    block = f.beams[1]
    f.beams.append(Beam(block.i, block.j, E, G, block.A, block.Iy, block.Iz, block.J, block.Ay, block.Az, block.y,
                        tag=("brace",)))
    lin = Linear(f, fixed)
    A, kept = lin.members(f.beams[:3])
    with pytest.raises(IllConditioned) as err:
        lin.solve(tip_loads(R, tip)[1:2], A=A, kept=kept)
    assert err.value.reason == "too-soft" and err.value.members[0] == "rod", err.value.members
    assert "frame node" not in err.value.message, err.value.message


def _bar(L=500.0, side=20.0, J=None):
    f = BeamFrame()
    a, b = f.node((0, 0, 0)), f.node((L, 0, 0))
    A, Iy, Iz, Jo = _section(side, side)
    f.beams.append(Beam(a, b, E, G, A, Iy, Iz, Jo if J is None else J, KAPPA * A, KAPPA * A, (0, 1, 0)))
    return f


def test_a_beams_kinematic_stiffness_holds_exactly_its_own_deformations():
    """s·D·P·D for a turned beam: its null space exactly the six rigid motions (|K·N|/|K| at rounding, rank 6),
    symmetric, with a beam's own free twist (J = 0) freed on the reference too, so the reference never holds what
    the member does not."""
    pts = [(0.0, 0.0, 0.0), (300.0, -120.0, 75.0)]
    W = fr._kinematic_rows(pts, 250.0)
    K = W.T @ W
    N = fr._rigid(pts)
    assert float(np.abs(K @ N).max()) <= 1e-12 * float(np.abs(K).max())
    assert np.linalg.matrix_rank(K, tol=1e-10 * float(np.abs(K).max())) == 6 and np.allclose(K, K.T)
    f = _bar(J=0.0)
    assert np.linalg.matrix_rank(kinematic(f), tol=1e-10) == 5
    assert np.linalg.matrix_rank(kinematic(_bar()), tol=1e-10) == 6


def test_the_length_scale_is_the_median_beam_or_the_node_cloud():
    """ℓ (`_length_scale`): the median beam length (one global length: per-beam lengths made a real frame's reference
    itself ill-conditioned, the study's C3 item 7); with no beam, the node cloud's size."""
    f = _bar(500.0)
    f.nodes.append((500.0, 0.0, 100.0))
    f.beams.append(Beam(1, 2, E, G, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, (0, 1, 0)))
    f.nodes.append((500.0, 0.0, 400.0))
    f.beams.append(Beam(2, 3, E, G, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, (0, 1, 0)))
    assert fr._length_scale(f) == pytest.approx(300.0)
    assert fr._length_scale(BeamFrame([(0, 0, 0), (30, 40, 0)])) == pytest.approx(50.0)
    assert fr._length_scale(BeamFrame([(1, 1, 1)])) == 1.0


ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    """The router's two `tip_ok` checks, every reference classification (free count, the free run's top, the next
    mode, over the largest) and every drive verdict on free motions (the verdict, its work and reach per unit of the
    free motion at the loaded nodes, over the load) recorded."""
    from aicad import build_file

    refs, drives = [], []
    real_free, real_verdict = fr._free_motions, fr._Free.verdict

    def free_motions(K):
        d = fr._jacobi(K)
        rel = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
        rel = rel / rel[-1]
        got = real_free(K)
        b = got.Q.shape[1]
        refs.append((b, max(float(rel[b - 1]), fr.ROUNDED) if b else 0.0, float(rel[b])))
        return got

    def verdict(self, Fr, size, at=None):
        got = real_verdict(self, Fr, size, at)
        if self.Q.shape[1]:
            s = self.scale(Fr, size, at)
            drives.append((got == "driven", self.work(Fr) / (size * s), self.bound(Fr) / size))
        return got

    mp_ = pytest.MonkeyPatch()
    for _module in (fr, frame_linear):  # solve reads it in frame, Linear in frame_linear
        mp_.setattr(_module, "_free_motions", free_motions)
    mp_.setattr(fr._Free, "verdict", verdict)
    try:
        root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("k") / "router", ignore=IGNORE))
        got = build_file("parts/router.py", root=root, only=["tip_ok"])
    finally:
        mp_.undo()
    return [c for c in got.checks if c.name.startswith("tip_ok")], np.array(refs), np.array(drives)


def test_the_routers_loop_is_classified_as_before(router):
    """Measured on master (07c99c7) before the kinematic reference: 18 classifications, 0 or 1 free motion each; 36
    driven loads (work at least 0.011 of themselves per unit of the free motion at the tip) and 18 undriven (at most
    4.0e-10); both checks straddle. Now the same counts and verdicts, with the margins grown: its softest real mode
    over 1e3·`FREE_CUT` and its gaps over 1e3·`FREE_GAP` (the study's C2: 2.8e-8, 9e7), every load's reach under 1e-8
    of itself (R2's up to 4.4e-8)."""
    checks, refs, drives = router
    assert [(c.name, c.status, c.warns) for c in checks] == [("tip_ok wood", "pass", "stiffness-straddles"),
                                                            ("tip_ok aluminium", "pass", "stiffness-straddles")]
    assert len(refs) == 18 and set(refs[:, 0].astype(int)) == {0, 1}
    assert refs[:, 2].min() >= 1e3 * fr.FREE_CUT
    free = refs[refs[:, 0] > 0]
    assert (free[:, 2] / free[:, 1]).min() >= 1e3 * fr.FREE_GAP
    driven, undriven = drives[drives[:, 0] > 0], drives[drives[:, 0] == 0]
    assert len(driven) == 36 and len(undriven) == 18
    assert driven[:, 1].min() >= 0.01 and undriven[:, 1].max() <= 1e-3 * fr.DRIVEN
    assert drives[:, 2].max() <= 1e-8
