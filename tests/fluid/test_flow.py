"""`fluid.Line` (fluids round two): pressure drops summed along a path. Laminar f = 64/Re, turbulent Swamee-Jain
(about 0.018 to 0.025 for smooth tube at Re 1e4 to 1e5), holes in parallel share the flow, an orifice is the
orifice equation's, a fitting K velocity heads; the line's drop is its elements' sum and rises with the flow;
`flow_at` inverts it; its check names where it drops most."""
import math

import pytest

from aicad import mm
from aicad.kits import fluid
from aicad.kits.fluid.flow import friction_factor


def test_friction_factor():
    assert friction_factor(1000, 0) == pytest.approx(0.064)
    assert 0.017 < friction_factor(1e5, 1e-6) < 0.020  # smooth pipe, Re 1e5: Moody's 0.018
    assert friction_factor(1e5, 0.01) > friction_factor(1e5, 1e-6)  # rough
    lo, hi = friction_factor(1999, 1e-4), friction_factor(4001, 1e-4)
    assert min(lo, hi) - 1e-9 <= friction_factor(3000, 1e-4) <= max(lo, hi) + 1e-9


def test_elements_and_their_sum():
    q = 15 * fluid.lpm
    pipe = fluid.pipe(8 * mm, 1000 * mm)
    dp, v, re = pipe.drop(q.value)
    assert v == pytest.approx(q.value / (math.pi * 16)) and re == pytest.approx(v * 8 / 1.0)
    f = friction_factor(re, 0.0015 / 8)
    assert dp == pytest.approx(f * 1000 / 8 * 1e-3 * v * v / 2 / 1e6)
    orifice = fluid.orifice(5 * mm)
    assert orifice.drop(q.value)[0] == pytest.approx(fluid.orifice_drop(q, math.pi / 4 * 25 * mm * mm).value)
    six, one = fluid.holes(6, 3 * mm, 4 * mm), fluid.holes(1, 3 * mm, 4 * mm)
    assert six.drop(q.value)[0] == pytest.approx(one.drop(q.value / 6)[0])
    line = fluid.Line(pipe, orifice, six, fluid.fitting(1.0, 8 * mm))
    total = sum(e.drop(q.value)[0] for e in line.elements)
    assert line.drop(q).value == pytest.approx(total)
    assert line.drop(20 * fluid.lpm).value > line.drop(q).value
    assert line.flow_at(line.drop(q)).value == pytest.approx(q.value, rel=1e-6)
    assert len(line.rows(q)) == 4 and (line + fluid.Line(orifice)).drop(q).value > total


def test_its_check_names_the_worst_element():
    line = fluid.Line(fluid.pipe(14 * mm, 20 * mm, name="wide"), fluid.orifice(3 * mm, name="the jet"))
    [ok] = line.checks(5 * fluid.lpm, most=5 * fluid.bar)
    [bad] = line.checks(15 * fluid.lpm, most=0.1 * fluid.bar)
    assert ok.ok and not bad.ok and "the jet" in bad.fix


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.pipe(0 * mm, 10 * mm), "more than 0mm"),
    (lambda: fluid.holes(0, 3 * mm, 4 * mm), "a count"),
    (lambda: fluid.orifice(3 * mm, cd=1.2), "at most 1"),
    (lambda: fluid.fitting(-1, 3 * mm), "0 or more"),
    (lambda: fluid.Line(), "at least one element"),
    (lambda: fluid.Line(fluid.pipe(8 * mm, 10 * mm)).drop(3 * mm), "volume a second"),
])
def test_refusals(call, words):
    with pytest.raises(fluid.SealError, match=words):
        call()


def test_a_line_that_resists_nothing_has_no_flow_for_a_drop():
    """#78: it read 1.1 million L/min, where the search stopped."""
    line = fluid.Line(fluid.fitting(0, 10 * mm))
    assert line.drop(10 * fluid.lpm).value == 0 and line.flow_at(0 * fluid.bar).value == 0
    with pytest.raises(fluid.SealError, match="nothing in it resists"):
        line.flow_at(fluid.bar)


@pytest.mark.parametrize("call", [
    lambda line: list(line.checks(-10 * fluid.lpm, most=0.01 * fluid.bar)),
    lambda line: line.drop(-10 * fluid.lpm),
    lambda line: line.rows(-10 * fluid.lpm),
    lambda line: line.flow_at(-1 * fluid.bar),
    lambda line: fluid.orifice_drop(-10 * fluid.lpm, 9 * mm * mm),
    lambda line: fluid.pipe(10 * mm, 100 * mm, roughness=-1 * mm),
])
def test_what_is_a_size_is_never_negative(call):
    """#77: a pipe's flow backwards read as no loss at all, and passed. #134: a negative roughness was a log's fault."""
    with pytest.raises(fluid.SealError, match="0 or more"):
        call(fluid.Line(fluid.pipe(10 * mm, 1000 * mm)))


def test_a_pipe_no_smoother_than_its_radius_is_refused():
    with pytest.raises(fluid.SealError, match="under the bore's radius"):
        fluid.pipe(10 * mm, 100 * mm, roughness=5 * mm)
