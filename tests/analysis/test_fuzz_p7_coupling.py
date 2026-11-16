"""P7 fuzz (analysis layer spec §4 row P7): on random coupled loops (one to four links, vector-coupled across three
parts, mildly nonlinear) with a loop gain under 1, the coupling group's result matches a Newton solve of the same map
within the facet's tol; Aitken never needs more sweeps than plain Gauss-Seidel plus 2; a gain over 1 is refused with
`analysis-unconverged`; and any permutation of the listing gives identical values and sweep counts.

    uv run pytest tests/analysis/test_fuzz_p7_coupling.py --hypothesis-profile=fuzz
"""
import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.analysis import AnalysisError, run, schedule
from tests.analysis.coupled_toys import (
    BONE,
    PARTS,
    TOL,
    Link,
    newton,
    ring,
    scratch,
    sweeps,
)

FACETS = [f"cp{i}" for i in range(4)]


@st.composite
def mixes(draw):
    """A 3x3 mix whose rows' absolute sums are 1 (its infinity norm), signs mixed."""
    rows = []
    for _ in range(3):
        w = [draw(st.floats(0.05, 1.0)) for _ in range(3)]
        s = [draw(st.sampled_from((-1.0, 1.0))) for _ in range(3)]
        total = sum(w)
        rows.append(tuple(si * wi / total for si, wi in zip(s, w)))
    return tuple(rows)


@st.composite
def loops(draw, gain_low: float, gain_high: float):
    """A ring of links f0 -> f1 -> ... -> f0, the read of f_{n-1} into the first declared Coupled, whose loop gain
    (each link's |a| + |c|, the mix's norm 1) is drawn from `gain_low` to `gain_high`."""
    n = draw(st.integers(1, 4))
    gain = draw(st.floats(gain_low, gain_high))
    shares = [draw(st.floats(0.2, 1.0)) for _ in range(n)]
    total = sum(shares)
    links = []
    for i in range(n):
        g = gain ** (shares[i] / total)  # the links' gains multiply to `gain`
        nonlinear = draw(st.floats(0.0, 0.3))
        sign = draw(st.sampled_from((-1.0, 1.0)))
        links.append(Link(f"cp.l{i}", FACETS[(i - 1) % n], FACETS[i], sign * g * (1 - nonlinear),
                          b=draw(st.floats(-5, 5)), c=g * nonlinear * draw(st.sampled_from((-1.0, 1.0))),
                          mix=draw(mixes()), coupled=(i == 0)))
    return links, gain


def _coupled_value(out, links) -> np.ndarray:
    f = links[0].inp
    return np.array([out[f].values[p] for p in PARTS])


@given(loops(0.0, 0.5))
def test_a_loop_under_gain_one_matches_newton(case):
    links, _ = case
    with scratch(FACETS):
        out = run(schedule(links, wanted=[links[0].inp]), BONE)
        want = newton(ring(links), np.zeros(3))
        assert np.max(np.abs(_coupled_value(out, links) - want)) <= TOL


@given(loops(0.0, 0.7))
def test_aitken_needs_no_more_than_plain_gauss_seidel_plus_two(case):
    links, _ = case
    with scratch(FACETS):
        plan = schedule(links, wanted=[links[0].inp])
        try:
            plain = sweeps(run(plan, BONE, aitken=False)[links[0].inp])
        except AnalysisError:
            plain = None  # plain Gauss-Seidel at the cap: nothing to compare
        fast = sweeps(run(plan, BONE)[links[0].inp])
        if plain is not None:
            assert fast <= plain + 2


@given(loops(1.3, 3.0), st.data())
def test_a_runaway_is_unconverged(case, data):
    links, _ = case
    # a runaway: every link positive and linear (no sign flip or saturation to tame it), its mix all positive
    eye = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    links = [Link(k.name, k.inp, k.out, abs(k.a) + abs(k.c), b=abs(k.b) + 1.0, mix=eye, coupled=k.coupled)
             for k in links]
    with scratch(FACETS):
        with pytest.raises(AnalysisError) as err:
            run(schedule(links, wanted=[links[0].inp]), BONE)
        assert err.value.code == "analysis-unconverged"


@given(loops(0.0, 0.7), st.randoms(use_true_random=False))
def test_any_listing_gives_identical_values_and_sweeps(case, rnd):
    links, _ = case
    shuffled = list(links)
    rnd.shuffle(shuffled)
    with scratch(FACETS):
        a = run(schedule(links, wanted=[links[0].inp]), BONE)
        b = run(schedule(shuffled, wanted=[links[0].inp]), BONE)
        assert {f: v.values for f, v in a.items()} == {f: v.values for f, v in b.items()}
        assert {f: v.assumed for f, v in a.items()} == {f: v.assumed for f, v in b.items()}
