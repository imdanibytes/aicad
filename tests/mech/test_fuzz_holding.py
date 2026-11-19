"""Property-based fuzz of `mech.folds_ok`' reading (`kernel.linkage_checks.outline_size`) and of a stop's way
(`mech.catches_ok`' `_opens`), mechanisms round two.

The oracles:

- a rectangle turned any way, with points scattered inside it, reads its short side as the thickness and its long
  side as the length (rotating calipers), and a turn or a shift of every point changes neither;
- a stop's opening rate turns sign with its normal.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_HOLDING` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_holding.py --hypothesis-profile=fuzz
"""
import math
import os

import numpy as np
import pytest
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import deg
from aicad.kits.mech.kernel.linkage_checks import outline_size
from aicad.kits import mech
from aicad.kits.mech.holding import _opens
from tests.mech.test_linkage import A, B, C, D, Block

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_HOLDING", "500"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@examples(40)
@given(st.floats(5, 400), st.floats(1.05, 6), st.floats(-180, 180), st.floats(-500, 500), st.floats(-500, 500),
       st.lists(st.tuples(st.floats(0, 1), st.floats(0, 1)), max_size=30))
def test_a_turned_rectangle_reads_its_sides(short, ratio, turn, dx, dy, inside):
    long = short * ratio
    t = math.radians(turn)
    pts = [(x, y) for x in (0, long) for y in (0, short)] + [(u * long, v * short) for u, v in inside]
    rot = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
    moved = np.array(pts) @ rot.T + np.array([dx, dy])
    thick, length, _ = outline_size(moved)
    assert thick == pytest.approx(short, rel=1e-6, abs=1e-5)
    assert length == pytest.approx(long, rel=1e-6, abs=1e-5)


@examples(25)
@given(st.floats(0, 360), st.floats(-15, 0))
def test_a_stop_opens_one_way_only(direction, at):
    g, crank, coupler, rocker = Block(), Block(), Block(), Block()
    pins = [mech.LinkPin("a", g, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
            mech.LinkPin("d", coupler, D, rocker, D), mech.LinkPin("b", rocker, B, g, B)]
    n = (math.cos(math.radians(direction)), math.sin(math.radians(direction)))
    lk = mech.Linkage(g, pins, drive="a", range=(at * deg, 40 * deg))
    one = mech.Catch("s", g, (30, 60), crank, at=at * deg, normal=n, parts=[(g, crank)])
    other = mech.Catch("s", g, (30, 60), crank, at=at * deg, normal=(-n[0], -n[1]), parts=[(g, crank)])
    a, b = _opens(lk, one), _opens(lk, other)
    assert a == pytest.approx(-b, abs=1e-9)
