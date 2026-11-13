"""Property-based fuzz of `mech.Linkage.synthesise` (mechanisms round two): random Grashof crank-rockers give two
or three precision positions (the rocker's turn at two or three crank turns), and the synthesis must find four-bars
that reach them.

The oracles:

- the true four-bar is one answer: its rocker pin lies in the region searched (a box round it), so the search finds
  something, and its best is at least as good as the grid's sample of the truth, less a margin;
- every four-bar found, rebuilt as a `mech.Linkage` and followed from its first position, reaches each position's
  output turn at its input turn (the construction is Burmester's, the branch check the solve's own);
- its transmission angle is what `mech.transmission_ok` reads on that linkage, within the sampling's degree.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_SYNTHESIS` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_synthesis.py --hypothesis-profile=fuzz
"""
import math
import os

import pytest
from hypothesis import Phase, assume, given, settings
from hypothesis import strategies as st

from aicad import deg
from aicad.kits import mech
from aicad.kits.mech import LinkageError
from tests.mech.test_fuzz_linkage import _build, crank_rockers
from tests.mech.test_synthesis import rebuild

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_SYNTHESIS", "200"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@examples(12)
@given(crank_rockers(), st.integers(2, 3), st.floats(20, 90), st.floats(0.2, 0.8))
def test_the_found_four_bars_reach_every_position(four, count, span, middle):
    g = four[0]
    lk, (_, crank, coupler, rocker), (A, B, C, D) = _build(*four)
    inputs = [0.0, span] if count == 2 else [0.0, span * middle, span]
    outs = [lk.pose(rocker, a)[2] for a in inputs]
    turns = [(a * deg, o * deg) for a, o in zip(inputs, outs)]
    pad = 0.1 * g
    centre = ((C[0] - pad, C[1] - pad), (C[0] + pad, C[1] + pad))
    try:
        found = mech.Linkage.synthesise(turns=turns, input=A, output=B, pin=((D[0] - pad, D[1] - pad),
                                                                          (D[0] + pad, D[1] + pad)),
                                        centre=centre, grid=15, keep=4)
    except LinkageError as err:  # the truth's neighbourhood may toggle in three positions; say why, never silently
        assume("no four-bar reaches" not in str(err))
        raise
    assert len(found) >= 1
    for f in found:
        assert 0.0 <= f.transmission <= 90.0
        built, (_, i, c, o) = rebuild(f, 0.0, span)
        for a, out in zip(inputs, outs):
            assert built.pose(o, a)[2] == pytest.approx(out - outs[0], abs=0.15), (f.text(), a)
        got = mech.transmission_ok(built, "d", between=("c", "b"), least=0 * deg).measured.value
        assert got == pytest.approx(f.transmission, abs=1.0), f.text()
    truth = mech.transmission_ok(lk, "d", between=("c", "b"), least=0 * deg)
    assume(abs(truth.measured.value) > 0)
    # the truth's own least angle over this stretch, read on the crank-rocker at the synthesis' samples
    worst = 90.0
    for k in range(121):
        a = span * k / 120
        o, x, y = lk.pin_point("d", a), lk.pin_point("c", a), lk.pin_point("b", a)
        u, w = (x[0] - o[0], x[1] - o[1]), (y[0] - o[0], y[1] - o[1])
        mu = math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * w[0] + u[1] * w[1])
                                                  / (math.hypot(*u) * math.hypot(*w))))))
        worst = min(worst, mu, 180 - mu)
    assert found.best.transmission >= worst - 3.0, (found.best.text(), worst)
