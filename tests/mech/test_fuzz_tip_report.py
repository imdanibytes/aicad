"""R2 Task 7's property: the ranked terms' parts (2E/F, each term's strain energy over the load) add up to the tip's
motion along the load, whatever the springs and members (Clapeyron: the ranking is additive in ISO's sense)."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.kernel.stiffness_loops import PoseSpring
from aicad.kits.structure.kernel.stiffness_report import contributions
from aicad.strength.frame_linear import Linear
from tests.structure.test_fuzz_springs import _frame

pairs = st.lists(st.tuples(st.floats(1e5, 1e11), st.floats(1e2, 1e7)), min_size=1, max_size=4)


@given(pairs, st.floats(0, 6.283), st.floats(1.0, 50.0))
def test_the_terms_parts_add_up_to_the_tips_motion(ks, turn, f):
    frame, fixed, nodes = _frame(ks, turn)
    springs = [PoseSpring(s.i, s.j, s.frame, None, f"joint {k}") for k, s in enumerate(frame.springs)]
    beam_term = {b: f"beam {b}" for b in range(len(frame.beams))}
    sol = Linear(frame, fixed).solve([{nodes[-1]: np.array([0, 0, f, 0, 0, 0])}])
    parts = contributions(sol, 0, f, beam_term, springs)
    assert abs(sum(parts.values()) / sol.u[0][nodes[-1]][2] - 1) < 1e-5
