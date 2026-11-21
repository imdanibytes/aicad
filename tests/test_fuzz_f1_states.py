"""Fuzzing F1's guided way out (`kernel.states`, Task 8) on `test_f1_states`' slide: the uprights at random gaps g1,
g2 (0.5 to 40mm) past the rail's ends (x 0 and 200), the carriage at a random x within the rail.

- with both uprights on, the carriage never comes off (each gap is shorter than its length plus `CLEAR`, the travel
  past the rail's end it needs), and the failure names both uprights, each along its own side;
- with either upright off first, it always comes off along that side, clear of the rail;
- the travel at which an upright blocks it is within `STEP` of the closed form: the rail end's distance from the
  carriage's leading face plus the gap."""
import re

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, build, joint, mm
from aicad.checks import Reach
from aicad.kernel import states as S
from aicad.kits.mech import Carriage, Rail, carriage
from tests.test_f1_states import Bed, Upright

RAIL = 200.0
HALF = carriage("MGN12H").length.value / 2


def _slide(g1: float, g2: float, x: float):
    class Gapped(Assembly):
        def build(self):
            self.bed = Bed()
            self.rail = Rail("MGN12", RAIL * mm)
            self.car = Carriage("MGN12H")
            joint(self.rail.top, self.car.rail, offset=((x - RAIL / 2) * mm, 0 * mm, 0 * mm))
            self.right = type("R", (Upright,), {"x": RAIL + g2 + 5.0})()
            self.left = type("L", (Upright,), {"x": -g1 - 5.0})()

    return build(Gapped(), checks=False)


def _verify(r, order):
    node = r.built
    decl = Reach(targets=(), desk=False, name="t", without=tuple(getattr(node.part, k) for k in order))
    return S.verify(node, decl, r.profile, fixes=False)


gap = st.floats(0.5, 40.0, allow_nan=False)
place = st.floats(HALF + 1.0, RAIL - HALF - 1.0, allow_nan=False)


@settings(deadline=None)
@given(gap, gap, place)
def test_both_uprights_on_it_never_comes_off_and_each_side_is_named_at_its_closed_form(g1, g2, x):
    r = _slide(g1, g2, x)
    v = _verify(r, ["car"])
    assert not v.ok and v.result.code == "no-straight-escape", v.result and v.result.message
    msg = v.result.message
    hit = {m[0]: (m[1], float(m[2])) for m in re.findall(r"([+-]x) past (\w+) after ([\d.]+)mm", msg)}
    assert set(hit) == {"+x", "-x"}, msg
    assert hit["+x"][0] == "right" and hit["-x"][0] == "left", msg
    # the leading face's distance to the rail's end, plus the gap; the sweep steps STEP past first contact
    want_plus, want_minus = (RAIL - (x + HALF)) + g2, (x - HALF) + g1
    assert want_plus - 0.1 <= hit["+x"][1] <= want_plus + S.STEP + 0.1, (msg, want_plus)
    assert want_minus - 0.1 <= hit["-x"][1] <= want_minus + S.STEP + 0.1, (msg, want_minus)


@settings(deadline=None)
@given(gap, gap, place, st.sampled_from(["right", "left"]))
def test_with_one_upright_off_it_slides_off_that_side_clear_of_the_rail(g1, g2, x, first):
    r = _slide(g1, g2, x)
    v = _verify(r, [first, "car"])
    assert v.ok, v.result.message
    words = S.words(r.built, v.offs)
    way = "+x" if first == "right" else "-x"
    car = words.split("car off", 1)[1]
    assert f"along {way}" in car and "clear of rail" in car, words
    # it travelled until its box was past the rail's end, plus CLEAR
    need = (RAIL - (x - HALF)) if way == "+x" else (x + HALF)
    assert abs(v.offs[-1].travel - (need + S.CLEAR)) < 1e-6, (v.offs[-1].travel, need)
