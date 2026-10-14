"""Fuzzing W2's proposals on a bench (spec §13.2): every offered proposal passes when applied. A still span of the
spindle's 9mm cable along a base, `run` mm long: over 250mm it fails with an offer (its clips on the base's top,
checked); its printed lines pasted as text (T8 m2), the span rule and every other rule pass."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import build

from tests.mech.test_w2_spans import Run, offered


@given(st.floats(255, 590))
def test_an_offered_proposal_passes_when_applied(run):
    rules = {c.name: c for c in build(type("Run", (Run,), {"run": run})()).checks}
    span = rules["cables_ok(sp): span"]
    assert not span.passed and offered(span.message) >= 1, span.message  # this flat bench always takes an offer
    after = {c.name: c for c in build(type("Pasted", (Run,), {"run": run, "paste": span.message})()).checks}
    assert after["cables_ok(sp): span"].passed, after["cables_ok(sp): span"].message
    assert all(c.passed for c in after.values()), {k: c.message for k, c in after.items() if not c.passed}
