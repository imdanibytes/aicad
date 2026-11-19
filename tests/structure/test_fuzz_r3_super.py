"""R3 Task 2's property (spec §1 "In the frame"): a `Super` is a beam's equal. Random frames (R2's tied and sprung
chains, and its slender rod-block-rod chains with a joint free) with a random subset of their beams turned into
`Super`s of their own 12x12 read exactly as before, in `solve` and in `Linear`: the same verdict per load (a
mechanism, finite, or refused) and the same displacements."""
import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

import aicad.structure.frame as fr
from aicad.errors import AicadError
from aicad.structure.frame import Beam, BeamFrame, Super, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_conditioning import SLENDER, assert_agree, outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_linear import _rot, frames, slender, tip_loads
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _section
from tests.structure.test_r3_super import _beam_K

angles = st.tuples(*(st.floats(0, 6.283) for _ in range(3)))


def _supered(f, which):
    g = BeamFrame(list(f.nodes), [], list(f.ties), list(f.springs))
    for b, beam in enumerate(f.beams):
        if b in which:
            g.supers.append(Super((beam.i, beam.j), _beam_K(f, beam), beam.tag))
        else:
            g.beams.append(beam)
    return g


@given(frames(), st.sets(st.integers(0, 2)))
def test_beams_turned_into_supers_read_as_before_on_random_frames(frame, which):
    f, fixed, load = frame
    g = _supered(f, which & set(range(len(f.beams))))
    # to 1e-6, the random frames' agreement of two solves (`test_fuzz_r3_kinematic`): their springs reach 1e15, and
    # the summation order alone moved the fuzz profile's 2µm reading by 8.6e-7 of itself
    assert_agree(outcomes_solve(g, fixed, [load]), outcomes_solve(f, fixed, [load]), rel=1e-6)
    assert_agree(outcomes_linear(g, fixed, [load]), outcomes_linear(f, fixed, [load]), rel=1e-6)


@given(angles, st.tuples(st.floats(300.0, 2000.0), st.floats(4.0, 15.0)), st.sets(st.integers(0, 5), max_size=2),
       st.integers(0, 2), st.sets(st.integers(0, 2), min_size=1))
def test_beams_turned_into_supers_read_as_before_on_slender_chains(turn, rod, free, at, which):
    f, fixed, tip, R = slender(_rot(*turn), rod, (20.0, 100.0), tuple(sorted(free)), at)
    loads = tip_loads(R, tip)
    g = _supered(f, which)
    # to `SLENDER`, R2's agreement of two solves of a slender frame (its condition to 2e10: the summation order alone
    # moves a reading's small components, the fuzz profile's 1291 x 4mm rods' by 1.1e-6 of the largest); a wrong K is
    # out by its own size
    assert_agree(outcomes_solve(g, fixed, loads), outcomes_solve(f, fixed, loads), rel=SLENDER)
    assert_agree(outcomes_linear(g, fixed, loads), outcomes_linear(f, fixed, loads), rel=SLENDER)


points = st.lists(st.tuples(*(st.floats(-100.0, 100.0) for _ in range(3))), min_size=2, max_size=4)


def _spread(pts) -> bool:
    """Points far enough apart to be distinct places (a millimetre)."""
    P = np.asarray(pts)
    return all(np.linalg.norm(P[a] - P[b]) > 1.0 for a in range(len(P)) for b in range(a))


def _deforming(pts, scales) -> np.ndarray:
    """K = BᵀB over `pts`, B's rows spanning exactly the complement of their rigid motions (each at a stiffness from
    `scales`, cycled): its null space their rigid motions."""
    m = len(pts)
    Q, _ = np.linalg.qr(fr._rigid(pts), mode="complete")
    U = Q[:, 6:]  # the complement of the six rigid motions, orthonormal
    s = np.resize(np.asarray(scales, float), 6 * m - 6)
    B = np.sqrt(s)[:, None] * U.T
    return B.T @ B


@given(points, st.lists(st.floats(1e3, 1e6), min_size=1, max_size=6), st.integers(0, 5), st.randoms())
def test_a_k_with_its_nodes_rigid_motions_as_its_null_space_is_accepted_and_any_other_refused(pts, scales, along,
                                                                                               rnd):
    """The review of Task 2: K = BᵀB with B spanning the complement of its nodes' rigid motions is a `Super` on those
    nodes (six free motions, all rigid); with a rank-1 term along one rigid motion it is refused on construction
    (five); over the same places permuted it is refused when a solver takes the frame (`_rigid_null`)."""
    from hypothesis import assume

    assume(_spread(pts))
    K = _deforming(pts, scales)
    f = BeamFrame([tuple(p) for p in pts])
    f.supers.append(Super(range(len(pts)), K, ("plate",)))
    fr._checked(f)
    N, _ = np.linalg.qr(fr._rigid(pts))
    n = N[:, along]
    with pytest.raises(AicadError):
        Super(range(len(pts)), K + float(np.mean(np.diag(K))) * np.outer(n, n), ("plate",))
    order = list(range(len(pts)))
    while order == sorted(order):
        rnd.shuffle(order)
    g = BeamFrame([tuple(pts[k]) for k in order])
    g.supers.append(Super(range(len(pts)), K, ("plate",)))
    with pytest.raises(AicadError) as err:
        fr._checked(g)
    assert "rigid" in err.value.message, err.value.message


def _chain(turn, sides, lengths):
    """A welded chain of beams (2 to 4), turned anyhow, its root held: `(frame, fixed, tip)`."""
    R = _rot(*turn)
    f = BeamFrame()
    nodes, pos = [f.node((0.0, 0.0, 0.0))], np.zeros(3)
    for k, (side, L) in enumerate(zip(sides, lengths)):
        pos = pos + L * R[:, k % 2]  # a zigzag, so its beams bend and twist each other
        nodes.append(f.node(tuple(pos)))
        A, Iy, Iz, J = _section(side, 1.5 * side)
        f.beams.append(Beam(nodes[-2], nodes[-1], E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(R[:, 2]),
                            tag=(f"beam{k}",)))
    return f, {nodes[0]: range(6)}, nodes[-1]


def _merged(f, run):
    """`f` with beams `run` (consecutive, sharing nodes) summed into one `Super` over their nodes, the rest beams."""
    nodes = [f.beams[run[0]].i] + [f.beams[b].j for b in run]
    K = np.zeros((6 * len(nodes), 6 * len(nodes)))
    for k, b in enumerate(run):
        K[6 * k:6 * k + 12, 6 * k:6 * k + 12] += _beam_K(f, f.beams[b])
    g = BeamFrame(list(f.nodes), [b for k, b in enumerate(f.beams) if k not in run])
    g.supers.append(Super(nodes, K, ("bracket",)))
    return g


chains = st.integers(2, 4).flatmap(lambda k: st.tuples(
    angles, st.lists(st.floats(8.0, 40.0), min_size=k, max_size=k), st.lists(st.floats(50.0, 400.0), min_size=k,
                                                                               max_size=k)))


@given(chains, st.data())
def test_a_super_over_three_or_more_nodes_reads_as_the_beams_it_sums_in_both_solvers(chain, data):
    """Two to four consecutive beams of a welded zigzag summed into one `Super` over three to five nodes: `solve` and
    `Linear` read it as the beams, alike (the review's (b) and (c))."""
    turn, sides, lengths = chain
    f, fixed, tip = _chain(turn, sides, lengths)
    start = data.draw(st.integers(0, len(f.beams) - 2))
    stop = data.draw(st.integers(start + 2, len(f.beams)))
    g = _merged(f, list(range(start, stop)))
    loads = [{tip: np.r_[30.0 * np.eye(3)[k], 0, 0, 0]} for k in range(3)] + [{tip: np.r_[0, 0, 0, 3e3, -2e3, 1e3]}]
    want = outcomes_solve(f, fixed, loads)
    assert_agree(outcomes_solve(g, fixed, loads), want, rel=1e-8)
    assert_agree(outcomes_linear(g, fixed, loads), want, rel=1e-8)


@given(chains, st.data())
def test_a_band_ends_super_k_in_linear_reads_as_a_frame_built_with_it(chain, data):
    """`Linear.solve(..., supers=)`, each `Super`'s K scaled (a band end's coupling), reads as `solve` on a frame built
    with those Ks, energies included (the review's (b))."""
    turn, sides, lengths = chain
    f, fixed, tip = _chain(turn, sides, lengths)
    g = _merged(f, list(range(len(f.beams))))
    scale = data.draw(st.floats(0.05, 20.0))
    load = {tip: np.r_[data.draw(st.floats(-50, 50)), 30.0, data.draw(st.floats(-50, 50)), 0, 0, 0]}
    got = Linear(g, fixed).solve([load], supers=[scale * e.K for e in g.supers])
    h = BeamFrame(list(g.nodes), list(g.beams), supers=[Super(e.nodes, scale * e.K, e.tag) for e in g.supers])
    want = solve(h, fixed, load)
    assert float(np.abs(got.u[0] - want.u).max()) <= 1e-8 * float(np.abs(want.u).max())
    assert np.allclose(got.super_energy[0], want.super_energy, rtol=1e-8)
