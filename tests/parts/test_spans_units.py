"""W2's span numbers (spec §7, §13), pure: the IET table by diameter and orientation (typical; its row up to 9mm
extrapolated from flat cable), FAA's 610mm cap and 305mm bundle ties, ALLPCB's 300mm moving span, NASA's lead-in
bands, and how many clips a span takes."""
import pytest

from aicad.kits.wiring import clip_rules as clr


@pytest.mark.parametrize("d, horizontal, vertical", [(4.0, 250, 400), (9.0, 250, 400), (9.1, 300, 400),
                                                     (16.0, 350, 450), (16.9, 350, 450), (40.0, 400, 550)])
def test_the_iet_rows(d, horizontal, vertical):
    assert clr.span_limit(d, False)[0] == horizontal and clr.span_limit(d, True)[0] == vertical
    assert clr.IET.kind == "typical" and "extrapolated" in clr.span_limit(4.0, False)[1]


def test_past_the_table_and_a_stated_limit():
    assert clr.span_limit(41.0, False) == (None, "no IET row past 40mm: give span=")
    assert clr.span_limit(9.0, False, 450.0)[0] == 450 and clr.span_limit(9.0, False, 700.0)[0] == 610
    assert clr.SPAN_CAP.value == 610 and clr.BUNDLE_TIES.value == 305 and clr.SPAN_CAP.source.kind == "standard"
    assert clr.MOVING_SPAN.value == 300 and clr.MOVING_SPAN.source.kind == "typical"


def test_a_450mm_span_is_18_times_its_limit_and_takes_one_clip():
    """W2 spec §13: 450mm of 9mm cable horizontal is 1.8 times its 250mm; a 437mm span takes one clip."""
    assert 450 / clr.span_limit(9.0, False)[0] == pytest.approx(1.8)
    assert clr.proposal_count(437, 250) == 1 and clr.proposal_count(450, 250) == 1
    assert clr.proposal_count(250, 250) == 0 and clr.proposal_count(501, 250) == 2


def test_the_lead_in_bands():
    """NASA Table 9-2's lower bounds, borrowed: 25mm under 12.7mm, 51mm to 25.4mm, 76mm above."""
    assert [clr.lead_in(b) for b in (9.0, 12.69, 12.7, 25.39, 25.4, 40.0)] == [25, 25, 51, 51, 76, 76]
