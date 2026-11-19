"""R3 Task 2 (spec §1 "In the frame"): the frame's multi-node element, `Super(nodes, K, tag)`: a symmetric positive
semidefinite stiffness over n frame nodes in world axes, its null space exactly the six rigid motions of its nodes
(Task 3's plate condensed to its patches' nodes is one). It takes part in assembly, the kinematic reference, the
per-pose factorisation (`Linear`, its K given per band end as a spring's stiffness is), the strain-energy shares and
"what it bends" exactly as a beam does."""
import numpy as np
import pytest

import aicad.structure.frame as fr
import aicad.structure.frame_linear as frame_linear
from aicad.errors import AicadError
from aicad.structure.frame import Beam, BeamFrame, IllConditioned, Spring, Super, Tie, kinematic, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _section


def _beam_K(f, b) -> np.ndarray:
    """Beam `b`'s 12x12 stiffness in world axes, over its nodes i then j: a `Super`'s K for it."""
    L, R = fr._axes(f.nodes[b.i], f.nodes[b.j], b.y)
    T = np.kron(np.eye(4), R)
    return T.T @ fr.beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L) @ T


def _frame():
    """A turned three-bar frame off the origin: a post, an arm and a drop, the post's foot held, its last joint a
    spring, so every element kind is loaded."""
    f = BeamFrame()
    o = np.array([300.0, -120.0, 75.0])
    pts = [o, o + (0, 0, 400.0), o + (250.0, 80.0, 400.0), o + (250.0, 80.0, 400.0), o + (250.0, 80.0, 150.0)]
    n = [f.node(p) for p in pts]
    for (a, b), side, tag in (((0, 1), 30.0, ("post",)), ((1, 2), 20.0, ("arm",)), ((3, 4), 15.0, ("drop",))):
        A, Iy, Iz, J = _section(side, 1.5 * side)
        f.beams.append(Beam(n[a], n[b], E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, (1, 0, 0) if a else (0, 1, 0),
                            tag=tag))
    f.springs.append(Spring(n[2], n[3], (2e4, 3e4, 4e4, 5e7, 6e7, 7e7), tag=("joint",)))
    return f, {n[0]: range(6)}, {n[4]: np.array([10.0, -20.0, 30.0, 400.0, -500.0, 600.0])}


def _as_super(f, which, scale=1.0):
    """`f` with beams `which` turned into `Super`s of their own K (times `scale`), tagged as the beams were."""
    g = BeamFrame(list(f.nodes), [], list(f.ties), list(f.springs))
    for b, beam in enumerate(f.beams):
        if b in which:
            g.supers.append(Super((beam.i, beam.j), scale * _beam_K(f, beam), beam.tag))
        else:
            g.beams.append(beam)
    return g


def test_a_beams_own_stiffness_as_a_super_reproduces_the_beam():
    """Each beam in turn (and all three) as a `Super` of its own 12x12: the same displacements to 1e-10 in both
    solvers, its energy the beam's, and the shares summing to the load's work."""
    f, fixed, load = _frame()
    want = solve(f, fixed, load)
    for which in ({0}, {1}, {2}, {0, 1, 2}):
        g = _as_super(f, which)
        for got in (solve(g, fixed, load), Linear(g, fixed).solve([load])):
            u = got.u if isinstance(got, fr.Solution) else got.u[0]
            assert float(np.abs(u - want.u).max()) <= 1e-10 * float(np.abs(want.u).max()), which
            beams = got.beam_energy if isinstance(got, fr.Solution) else got.beam_energy[0]
            supers = got.super_energy if isinstance(got, fr.Solution) else got.super_energy[0]
            assert np.allclose(sorted(supers), sorted(want.beam_energy[sorted(which)]), rtol=1e-9)
            kept = [b for b in range(3) if b not in which]
            assert np.allclose(beams, want.beam_energy[kept], rtol=1e-9)
            springs = got.spring_energy if isinstance(got, fr.Solution) else got.spring_energy[0]
            work = 0.5 * sum(float(v @ u[k]) for k, v in load.items())
            assert float(beams.sum() + springs.sum() + supers.sum()) == pytest.approx(work, rel=1e-9)


def test_a_super_with_a_wrong_null_space_is_refused():
    """At construction its K is square over its nodes, finite, symmetric, positive semidefinite and has exactly six
    free motions (Jacobi-scaled, under `SUPER_NULL` of its largest); on the frame, those six are its nodes' rigid
    motions (|K·rigid|/|K| under `SUPER_RIGID`)."""
    f, fixed, load = _frame()
    K = _beam_K(f, f.beams[0])
    nodes = (f.beams[0].i, f.beams[0].j)
    bad = {
        "a free twist": _beam_K(f, Beam(*nodes, E, G, 100.0, 1e4, 2e4, 0.0, 80.0, 80.0, (0, 1, 0))),
        "a held rigid motion": K + np.eye(12) * 1e-3 * float(np.abs(K).max()),
        "not symmetric": K + np.triu(np.ones((12, 12))) * 1e-3 * float(np.abs(K).max()),
        "negative": -K,
        "the wrong size": K[:6, :6],
        "not finite": np.where(np.eye(12) > 0, np.inf, K),
    }
    for why, k in bad.items():
        with pytest.raises(AicadError) as err:
            Super(nodes, k, ("plate",))
        assert "plate" in err.value.message and "frame node" not in err.value.message, (why, err.value.message)
    # six free motions, but not these nodes' rigid ones: the beam's K over nodes elsewhere
    g = BeamFrame(list(f.nodes), list(f.beams), list(f.ties))
    g.supers.append(Super((nodes[0], 4), K, ("plate",)))
    with pytest.raises(AicadError) as err:
        solve(g, fixed, load)
    assert "rigid" in err.value.message and "plate" in err.value.message, err.value.message
    with pytest.raises(AicadError):
        Super((0, 0), K, ("plate",))  # a node twice


def test_a_super_enters_the_kinematic_reference_as_s_dpd_of_its_nodes():
    """Spec §6: as any element, s·D·P·D over its nodes, P off their rigid motions: the reference's block is
    `_kinematic_rows(points)`'s, whatever its K."""
    f, fixed, load = _frame()
    g = _as_super(f, {1})
    ell = fr._length_scale(g)
    W = fr._kinematic_rows([g.nodes[1], g.nodes[2]], ell)
    idx = np.r_[6:12, 12:18]
    without = kinematic(BeamFrame(g.nodes, g.beams, g.ties, g.springs), ell)
    got = kinematic(g, ell) - without
    assert np.allclose(got[np.ix_(idx, idx)], W.T @ W, rtol=0, atol=1e-12 * float(np.abs(W.T @ W).max()))
    assert float(np.abs(np.delete(np.delete(got, idx, 0), idx, 1)).max()) == 0.0


def _pair(p, q, extra=()):
    """Two nodes at `p` and `q` joined by nothing but a `Super` (a beam's K), and `extra` nodes."""
    f = BeamFrame()
    a, b = f.node(p), f.node(q)
    for x in extra:
        f.node(x)
    A, Iy, Iz, J = _section(20.0, 30.0)
    beam = Beam(a, b, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, (0, 0, 1))
    f.supers.append(Super((a, b), _beam_K(f, beam), ("plate",)))
    return f, a, b


def test_a_super_removes_only_its_nodes_relative_motions():
    """Two nodes otherwise free, joined by a `Super`: the reference keeps exactly their six rigid motions free (it
    neither adds a free motion nor hides one); with one node held, none; with a third node loose beside them, its six
    too. A load on the pair is a mechanism, and with a node held it reads as the beam."""
    p, q = (100.0, 50.0, -20.0), (400.0, 90.0, 60.0)
    f, a, b = _pair(p, q)
    assert Linear(f, {}).free_motions().shape[1] == 6
    Q = Linear(f, {}).free_motions()
    N, _ = np.linalg.qr(fr._rigid([p, q]))
    assert np.allclose(N @ (N.T @ Q), Q, atol=1e-10)  # the free motions are the pair's rigid ones
    assert Linear(f, {a: range(6)}).free_motions().shape[1] == 0
    g, _, _ = _pair(p, q, extra=[(0.0, 0.0, 0.0)])
    assert Linear(g, {a: range(6)}).free_motions().shape[1] == 6
    load = {b: np.array([0.0, 10.0, 0.0, 0.0, 0.0, 0.0])}
    with pytest.raises(fr.Unsolved):
        solve(f, {}, load)
    A, Iy, Iz, J = _section(20.0, 30.0)
    beam = BeamFrame([p, q], [Beam(0, 1, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, (0, 0, 1))])
    assert np.allclose(solve(f, {a: range(6)}, load).u, solve(beam, {0: range(6)}, load).u, rtol=1e-10, atol=0)


def test_a_super_is_named_by_its_tag_in_what_the_load_bends():
    """`_bent` names a `Super` by its tag: a hair's K as a `Super` too soft to read is refused naming it."""
    from tests.structure.test_r3_kinematic import welded

    f, fixed, tip, R = welded(np.eye(3), (1000.0, 0.5))
    g = BeamFrame(list(f.nodes), [f.beams[1]], [], [],
              [Super((b.i, b.j), _beam_K(f, b), ("hair plate",)) for b in (f.beams[0], f.beams[2])])
    load = {tip: np.array([0.0, 30.0, 0.0, 0.0, 0.0, 0.0])}
    for run in (lambda: solve(g, fixed, load), lambda: Linear(g, fixed).solve([load])):
        with pytest.raises(IllConditioned) as err:
            run()
        assert err.value.reason == "too-soft" and err.value.members[0] == "hair plate", err.value.members


def test_a_supers_k_per_band_end_reuses_the_classification_and_reads_as_its_own_frame(monkeypatch):
    """Task 4's stiff and soft couplings: `Linear.solve(..., supers=)` gives each `Super` another K (its null space
    the same, so the reference and its free motions are reused: no new classification), and reads as a frame built
    with that K."""
    f, fixed, load = _frame()
    g = _as_super(f, {0, 2})
    lin = Linear(g, fixed)
    lin.solve([load])
    calls = []
    real = fr._free_motions
    for scale in (0.25, 4.0):
        want = solve(_as_super(f, {0, 2}, scale), fixed, load)
        for _module in (fr, frame_linear):  # solve reads it in frame, Linear in frame_linear
            monkeypatch.setattr(_module, "_free_motions", lambda K: calls.append(1) or real(K))
        got = lin.solve([load], supers=[scale * s.K for s in g.supers])
        for _module in (fr, frame_linear):  # solve reads it in frame, Linear in frame_linear
            monkeypatch.setattr(_module, "_free_motions", real)
        assert float(np.abs(got.u[0] - want.u).max()) <= 1e-10 * float(np.abs(want.u).max())
        assert np.allclose(got.super_energy[0], want.super_energy, rtol=1e-9)
    assert not calls
    with pytest.raises(AicadError):
        lin.solve([load], supers=[g.supers[0].K])  # one K per Super
    with pytest.raises(AicadError):
        lin.solve([load], supers=[g.supers[0].K + 1.0, g.supers[1].K])  # a K holding a rigid motion


def test_a_super_over_three_nodes_reproduces_the_two_beams_it_sums():
    """The post and the arm, which share a node, as one three-node `Super` (their two 12x12s summed over 18 dofs): the
    same displacements, its energy theirs together."""
    f, fixed, load = _frame()
    post, arm = f.beams[0], f.beams[1]
    nodes = (post.i, post.j, arm.j)
    K = np.zeros((18, 18))
    K[:12, :12] += _beam_K(f, post)
    K[6:, 6:] += _beam_K(f, arm)
    g = BeamFrame(list(f.nodes), [f.beams[2]], list(f.ties), list(f.springs), [Super(nodes, K, ("bracket",))])
    want, got = solve(f, fixed, load), solve(g, fixed, load)
    assert float(np.abs(got.u - want.u).max()) <= 1e-10 * float(np.abs(want.u).max())
    assert got.super_energy[0] == pytest.approx(want.beam_energy[0] + want.beam_energy[1], rel=1e-9)
    lin = Linear(g, fixed).solve([load])
    assert float(np.abs(lin.u[0] - want.u).max()) <= 1e-10 * float(np.abs(want.u).max())


def test_a_condensed_plate_is_a_super_as_it_is_and_reads_as_the_plate():
    """Task 3's `condense` K, taken as it is: the 300 x 200 plate on four screw groups held in translation, 100N along
    its normal at a fifth, reads in both solvers what the plate's own solve reads, at both couplings, the soft end
    given to `Linear` as a band end's K."""
    from aicad.structure.plates import condense
    from tests.structure.test_r3_plates import plate_300x200, respond, screwed

    plate, pats = plate_300x200(), screwed()
    stiff, soft = condense(plate, pats, "stiff"), condense(plate, pats, "soft")
    f = BeamFrame([tuple(p) for p in stiff.nodes])
    f.supers.append(Super(range(len(f.nodes)), stiff.K, ("plate",)))
    fixed = {k: (0, 1, 2) for k in range(4)}
    load = {4: np.array([0.0, 0.0, 100.0, 0.0, 0.0, 0.0])}
    lin = Linear(f, fixed)
    for model, ks in ((stiff, None), (soft, [soft.K])):
        want = respond(model, [(k, (0, 1, 2)) for k in range(4)], 6 * 4 + 2, 6 * 4 + 2) * 100
        g = BeamFrame(list(f.nodes), supers=[Super(range(len(f.nodes)), model.K, ("plate",))])
        assert float(solve(g, fixed, load).u[4, 2]) == pytest.approx(want, rel=1e-8)
        got = lin.solve([load], supers=ks)
        assert float(got.u[0][4, 2]) == pytest.approx(want, rel=1e-8)
        assert float(got.super_energy[0, 0]) == pytest.approx(0.5 * 100 * want, rel=1e-8)


def test_members_sharing_alike_are_named_in_name_order_however_rounding_falls():
    """Task 2's follow-up: shares within `TIE` (1e-9, relative) of each other are a tie, ranked by name, so a message
    never turns on rounding (the router stage's two rails share to 5e-12, and a change in their sections' last digits
    swapped them). Clear of the tie, the larger share leads."""
    assert fr.TIE == 1e-9
    names = ["rails[1]", "rails[0]", "plate", "bed"]
    for nudge in (+3e-12, -3e-12):
        shares = np.array([0.2176 * (1 + nudge), 0.2176, 0.0672, 0.0672 * (1 - 1e-10)])
        assert [names[b] for b in fr._ranked(shares, names)] == ["rails[0]", "rails[1]", "bed", "plate"]
    shares = np.array([0.2176 * (1 + 1e-6), 0.2176, 0.0672, 0.01])
    assert [names[b] for b in fr._ranked(shares, names)] == ["rails[1]", "rails[0]", "plate", "bed"]


def test_the_blas_guard_caps_the_threads_and_never_raises_them():
    """The review of Task 2: `_bounded_blas` set BLAS's threads to `BLAS_THREADS`, so under `OPENBLAS_NUM_THREADS=1`
    it raised them to 2. It caps: at most `BLAS_THREADS`, never more than BLAS ran on before, restored after."""
    from threadpoolctl import threadpool_info, threadpool_limits

    def blas():
        return [i["num_threads"] for i in threadpool_info() if i["user_api"] == "blas"]

    assert fr.BLAS_THREADS == max(1, fr._cores() // 2)
    for outer in (1, 2, 4, None):
        with threadpool_limits(outer, user_api="blas") if outer else threadpool_limits(None):
            before = blas()
            with fr._bounded_blas():
                inside = blas()
            assert blas() == before, (outer, before, blas())
        assert all(i <= min(fr.BLAS_THREADS, b) for i, b in zip(inside, before)), (outer, before, inside)


def test_an_all_zero_or_nodeless_super_is_refused_in_aicads_words():
    """The review of Task 2: an all-zero K raised numpy's `LinAlgError` and no nodes a `ValueError`."""
    with pytest.raises(AicadError) as err:
        Super((0, 1), np.zeros((12, 12)), ("plate",))
    assert "all zero" in err.value.message and "plate" in err.value.message, err.value.message
    with pytest.raises(AicadError) as err:
        Super((), np.zeros((0, 0)), ("plate",))
    assert "none given" in err.value.message, err.value.message
