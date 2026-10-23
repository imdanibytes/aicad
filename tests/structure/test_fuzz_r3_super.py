"""R3 Task 2's property (spec §1 "In the frame"): a `Super` is a beam's equal. Random frames (R2's tied and sprung
chains, and its slender rod-block-rod chains with a joint free) with a random subset of their beams turned into
`Super`s of their own 12x12 read exactly as before, in `solve` and in `Linear`: the same verdict per load (a
mechanism, finite, or refused) and the same displacements."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.structure.frame import Frame, Super
from tests.structure.test_fuzz_r2_conditioning import SLENDER, assert_agree, outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_linear import _rot, frames, slender, tip_loads
from tests.structure.test_r3_super import _beam_K

angles = st.tuples(*(st.floats(0, 6.283) for _ in range(3)))


def _supered(f, which):
    g = Frame(list(f.nodes), [], list(f.ties), list(f.springs))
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
