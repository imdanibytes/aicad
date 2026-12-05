"""Fuzz GitHub #75's invariant (W1, relations spec §5.4): a sleeve pressed into its ring's bore by any interference
blocks the build order unless a relation explains it, and a press relation explains it exactly as far as its zone
reaches (the bore's radius ± half the fit's interference on the diameter, else half of 0.1mm, plus 0.05mm): within it the sleeve goes on
"pressed into ring", past it nothing comes off. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import mm, relate
from tests.kernel.test_build_order_relations import Pressed, Ring, Sleeve, _check, _plan

ZONE = 0.1  # mm: a press relation's band past the bore with no fit stated (`overlaps.PRESS` / 2 + `overlaps.BAND`)
EDGE = 0.01  # mm either side of the zone's edge left unasked


@given(st.floats(0.005, 0.45), st.booleans())
def test_a_press_relation_explains_its_band_and_no_more(interference, related):
    assume(abs(interference - ZONE) > EDGE)
    sleeve = round(5.0 + interference, 4)

    class Rig(Pressed):
        def build(self):
            self.ring = Ring()
            self.sleeve = Sleeve(outer=sleeve * mm)
            if related:
                relate(self.sleeve, self.ring, "press")

    r, c = _check(Rig)
    assert c.passed == (related and interference < ZONE), (interference, related, c.message)
    if c.passed:
        plan = _plan(r)
        assert plan.verified and plan.steps[-1].how == "pressed into ring", plan.steps
