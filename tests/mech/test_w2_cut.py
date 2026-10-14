"""W2 fix batch C: the slack line, the cut's terms and the marks along it (W2 spec §5, §6, §9; W1 spec §7).

- The slack line prices only the spans it measures: a span that can't turn at a sampled pose has no length, so no
  slack figure either (T4 I1). A moving span's slack is 5% of its worst, said in it (T4 m7); the still spans' sag
  comes from `cable_rules.sag` (T4 m4).
- The turn line's D/2 is printed as the radius is, to the 0.01mm it has (T4 m3: 27.5 + 2.8 is not R30.25).
- The cut is its terms: every one of them is a cut-list column, and the columns add up to the cut (T4 I2).
- The clamp and clip marks come from one walk along the cut cable, its lanes counted where they lie (T7 m3)."""
import pytest

from aicad import build
from tests.mech.test_w1_chain_rules import Sided, _rules
from tests.mech.test_w2_clip import TwoClips


def _by_rule(result) -> dict:
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


@pytest.fixture(scope="module")
def sided():
    return _by_rule(build(Sided()))


def test_a_span_that_cant_turn_gets_no_slack_figure(sided):
    """T4 I1: the slack line gave 6.9mm on span 0 and, in the same line, said span 0 was not measured."""
    slack = sided["cside:slack"].message
    assert "its span 0 (carriage.j0 to base.s): not measured (it can't turn at -o pos=" in slack, slack
    assert "mm on its span 0" not in slack, slack
    assert slack.startswith("slack 5% on its terminal and moving spans: none measured;"), slack


def test_the_turn_lines_half_diameter_is_the_radiuss_own(sided):
    """T4 m3: a 5.5mm cable's D/2 is 2.75mm, beside R30.25 (5·5.5 + 2.75), not 2.8."""
    turn = sided["cside:turn"].message
    assert "R30.25 (k_moving 5·5.5mm, " in turn and ") + D/2 2.75mm (" in turn, turn


def test_a_moving_spans_slack_is_said_in_it():
    """T4 m7: a span the slide moves its ends apart takes 5% of its worst, stowed in it ("on its span 0 ... (its
    ends move apart)"); here it is the cable's one span, so 5% of its free."""
    from aicad.kernel.cable_checks import _mm

    rules, _ = _rules(cables=(), side="CF9_4X05")
    length = rules["cside:length"]
    assert length.passed, length.message
    free = next(i for i in length.inputs if i.name == "free").value.value
    slack = rules["cside:slack"].message
    assert f"slack 5% on its terminal and moving spans: {_mm(0.05 * free)} on its span 0 (carriage.j0 to base.side) " \
           f"(its ends move apart)" in slack, slack


def test_the_still_spans_sag_is_read_from_the_formula(monkeypatch):
    """T4 m4: "sag 0 of 12.7mm" is `cable_rules.sag` of the span with no extra length, not a literal."""
    from aicad.parts import cable_rules as cr

    seen = []

    def sag(length, extra):
        seen.append((length, extra))
        return 3.25

    monkeypatch.setattr(cr, "sag", sag)
    slack = _by_rule(build(TwoClips()))["cable:slack"].message
    assert "1 still span between supports taut, its sag 3.25 of 12.7mm (FAA AC 43.13-1B)" in slack, slack
    assert seen and all(extra == 0 for _, extra in seen) and any(length == pytest.approx(52) for length, _ in seen)
