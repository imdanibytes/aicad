"""Fuzzing W2's proposals on a bench (spec §13.2): every offered proposal passes when applied. A still span of the
spindle's 9mm cable along a base, `run` mm long: over 250mm it fails with an offer (its clips on the base's top,
checked); its printed lines pasted as text (T8 m2), the span rule and every other rule pass. Two cables side by side
(W2 fix E2): any subset of their lines pasted never makes two things collide."""
from hypothesis import example, given
from hypothesis import strategies as st

from aicad import build

from tests.mech.test_w2_spans import MixedRun, Run, SideRun, _pasted_any_subset_is_clean, offered


@given(st.floats(255, 590))
def test_an_offered_proposal_passes_when_applied(run):
    rules = {c.name: c for c in build(type("Run", (Run,), {"run": run})()).checks}
    span = rules["cables_ok(sp): span"]
    assert not span.passed and offered(span.message) >= 1, span.message  # this flat bench always takes an offer
    after = {c.name: c for c in build(type("Pasted", (Run,), {"run": run, "paste": span.message})()).checks}
    assert after["cables_ok(sp): span"].passed, after["cables_ok(sp): span"].message
    assert all(c.passed for c in after.values()), {k: c.message for k, c in after.items() if not c.passed}


@given(st.sampled_from([8.0, 10.0, 12.0, 16.0, 20.0, 25.0, 30.0, 40.0, 60.0]), st.booleans(), st.booleans(),
       st.booleans())
@example(12.0, True, False, False)  # fix E's re-review: p's offer pasted alone made q's clear fail
@example(20.0, True, False, False)  # both offered: the second shifted along its span off the first
@example(12.0, False, True, False)  # a wall 10mm beside the cable
@example(12.0, True, False, True)  # fix E2's re-review I1: q's place whose spans meet p's offer, passed over
def test_any_subset_of_side_by_side_offers_pastes_clean(gap, two, wall, mixed):
    """W2 fix E2: two cables side by side `gap` mm apart (or one), a wall beside one or not, both 5.5mm on a 12mm plate
    or (`mixed`, W2 fix E3) a 7mm and a 5.5mm at different heights on a 6mm one: every subset of the span lines'
    printed fixes, pasted as printed, builds, and nothing fails but the span of a cable whose fix was left out (a
    clip's clear, a cable's clear: no two things collide); a line offering nothing says why and names a fix."""
    _pasted_any_subset_is_clean(MixedRun if mixed else SideRun, gap=gap, two=two, wall=wall)
