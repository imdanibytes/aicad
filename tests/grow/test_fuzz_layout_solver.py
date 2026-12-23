"""The layout does not depend on the solver's route (#314). Another processor rounds otherwise, so the solver meets the
same programme's ties in another order: here its rows and columns are handed over shuffled, which reaches the same
least volume by another route on any one machine. The members and their forces must come out the same, solved over
every candidate at once and by member adding."""
import numpy as np
import pytest
import scipy.sparse as sp
from hypothesis import given
from hypothesis import strategies as st

from aicad.grow import layout as grow_layout
from tests.grow.test_fuzz_layout_symmetry import IRON, RULE, bearing_cap, briefs


def shuffled(solve, seed):
    """`solve` (scipy's linprog) handed its rows and columns in a random order, its answer put back in the caller's."""
    rng = np.random.default_rng(seed)

    def linprog(c, *, A_eq, b_eq, bounds, A_ub=None, b_ub=None, **kw):
        cols, rows = rng.permutation(len(c)), rng.permutation(len(b_eq))
        if A_ub is not None:
            under = rng.permutation(len(b_ub))
            kw.update(A_ub=sp.csr_matrix(A_ub)[under][:, cols], b_ub=np.asarray(b_ub)[under])
        res = solve(np.asarray(c)[cols], A_eq=sp.csr_matrix(A_eq)[rows][:, cols], b_eq=np.asarray(b_eq)[rows],
                    bounds=[bounds[k] for k in cols], **kw)
        if res.x is not None:
            back, up = np.argsort(cols), np.argsort(rows)
            res.x = res.x[back]
            res.lower.marginals = res.lower.marginals[back]
            res.eqlin.marginals = res.eqlin.marginals[up]
        return res

    return linprog


def assert_the_same_by_any_route(brief, rules, spacing, seeds, direct_limit):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(grow_layout, "DIRECT_LIMIT", direct_limit)
        solve = grow_layout.linprog
        try:
            out = grow_layout.layout(brief, rules, spacing=spacing)
        except ValueError:
            return
        largest = max(abs(f) for m in out.members for f in m.forces)
        for seed in seeds:
            patch.setattr(grow_layout, "linprog", shuffled(solve, seed))
            other = grow_layout.layout(brief, rules, spacing=spacing)
            assert [(m.a, m.b) for m in other.members] == [(m.a, m.b) for m in out.members]
            for m, n in zip(out.members, other.members):
                assert n.forces == pytest.approx(m.forces, abs=1e-6 * largest)
                assert n.width == pytest.approx(m.width, rel=1e-6)


@pytest.mark.parametrize("direct_limit", [0, 4000])
@given(briefs(), st.integers(0, 2**32 - 1))
def test_the_members_do_not_depend_on_the_solver_s_route(direct_limit, drawn, seed):
    brief, spacing = drawn
    assert_the_same_by_any_route(brief, RULE, spacing, [seed], direct_limit)


@pytest.mark.parametrize("sign, bolts, registers", [(1.0, "uv", ("u", "u")), (-1.0, "uv", ("u", "u")),
                                                    (1.0, "v", ("u+", "u-"))])
def test_a_bearing_cap_does_not_depend_on_the_solver_s_route(sign, bolts, registers):
    assert_the_same_by_any_route(bearing_cap(sign, bolts, registers), IRON, None, range(3), 4000)
