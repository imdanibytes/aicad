"""The layout does not depend on the solver's route (#314). Another processor rounds otherwise, so the solver meets the
same programme's ties in another order: here its rows and columns are handed over shuffled, which reaches the same
least volume by another route on any one machine. The members and their forces must come out the same, solved over
every candidate at once and by member adding."""
import numpy as np
import pytest
import scipy.sparse as sp
from hypothesis import given
from hypothesis import strategies as st

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D
from aicad.kits.grown.kernel import layout as grow_layout
from tests.grow.test_fuzz_layout_symmetry import IRON, RULE, bearing_cap, briefs

EVEN = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=200.0, compression=200.0,
                 modulus=200_000.0)   # as strong both ways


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


def test_a_mirror_that_turns_the_loads_round_is_no_tie():
    """A plate symmetric about its middle line, loaded square to it: a mirror turns the loads round, so with a material
    as strong both ways the mirrored layout with every pull a push weighs the same. One of the two is the answer."""
    brief = Brief2D(space=(((0.0, -18.0), (70.0, -18.0), (70.0, 18.0), (0.0, 18.0)),), keep=(),
                    avoid=(((39.0, -5.0), (49.0, -5.0), (49.0, 5.0), (39.0, 5.0)),),
                    cases=tuple((((u, 0.0), (0.0, -1000.0)),) for u in (70.0, 49.0)),
                    supports=(((0.0, -14.4), "uv"), ((0.0, 14.4), "uv")), thickness=8.0, margin=2.0)
    assert_the_same_by_any_route(brief, EVEN, 8.75, range(1, 3), 4000)


@pytest.mark.parametrize("sign, bolts, registers", [(1.0, "uv", ("u", "u")), (-1.0, "uv", ("u", "u")),
                                                    (1.0, "v", ("u+", "u-"))])
def test_a_bearing_cap_does_not_depend_on_the_solver_s_route(sign, bolts, registers):
    assert_the_same_by_any_route(bearing_cap(sign, bolts, registers), IRON, None, range(3), 4000)


def test_member_adding_ends_where_the_solver_rounds_its_duals(monkeypatch):
    """A member of the working set a hair over the limit is the solver's rounding: with nothing to add for it, member
    adding would solve the same programme again and again."""
    monkeypatch.setattr(grow_layout, "DIRECT_LIMIT", 0)
    solve, solves, noise = grow_layout.linprog, [], 0.0
    rng = np.random.default_rng(0)

    def linprog(*args, **kw):
        res = solve(*args, **kw)
        solves[-1] += 1
        if res.x is not None:
            res.eqlin.marginals = res.eqlin.marginals + noise * rng.standard_normal(len(res.eqlin.marginals))
        return res

    monkeypatch.setattr(grow_layout, "linprog", linprog)
    members = []
    for noise in (0.0, 1e-8):
        solves.append(0)
        out = grow_layout.layout(bearing_cap(1.0, "uv", ("u", "u")), IRON)
        members.append([(m.a, m.b) for m in out.members])
    assert members[1] == members[0]
    assert solves[1] <= 2 * solves[0], solves
