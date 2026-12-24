"""W1's numbers W2 changes (spec §6), pure: where the slack goes, the sag it would make, the free spans' radius.

- Slack: 5% between two still clips sags 41mm on 300mm, and 1.4mm already sags FAA's 12.7mm, so a still span between
  supports is cut taut; the terminal and moving spans keep the 5%; the clips' straights take none.
- The radius: a free span's arcs at k·d + D/2 (the maker's radius to the cable's inner surface): R49.5 for the
  spindle's CF10_4G15C (R45 at k·d), R38.5, R30.25 and R42 for the router's Z, X and Y cables and its leads, R22 for
  the plotter's servo cable."""
import pytest

from aicad.kits.wiring import CABLES
from aicad.kits.wiring import rules as cr


def test_the_sag_of_slack_between_two_still_clips():
    """W2 spec §6, §13: √(3·L·ΔL/8): 1.4mm on 300mm sags 12.7mm (FAA's limit); 5% (15mm) sags 41mm."""
    assert cr.sag(300, 1.4) == pytest.approx(12.55, abs=0.01) and cr.sag(300, 1.434) == pytest.approx(12.7, abs=0.01)
    assert cr.sag(300, 0.05 * 300) == pytest.approx(41.08, abs=0.01)
    assert cr.SAG_MAX.value == 12.7 and cr.SAG_MAX.source.kind == "standard"


def test_the_cut_takes_no_slack_on_still_spans_nor_clips():
    cut, exact = cr.cut(free=200, slack=0.05, chain=360, clamps=0, ends=21, loops=0, clips=56, taut=300)
    assert exact == pytest.approx(200 * 1.05 + 300 + 360 + 56 + 21) and cut == 950
    assert cr.cut(500, 0.05, 0, 0, 0, 0) == cr.cut(500, 0.05, 0, 0, 0, 0, clips=0, taut=0)  # W1's cut unchanged


@pytest.mark.parametrize("name, moving, radius", [
    ("CF10_4G15C", True, 49.5), ("CF10_4G15C", False, 49.5), ("CF10_4X05C", False, 38.5), ("CF9_4X05", False, 30.25),
    ("LEAD_23HS22", False, 42.0), ("CF9_3X014", True, 22.0)])
def test_free_spans_turn_at_kd_plus_half_d(name, moving, radius):
    spec = CABLES[name]
    k = (spec.k_moving if moving else spec.k_fixed).value
    assert cr.free_radius(k, spec.od.value) == pytest.approx(radius)
    assert spec.radius(moving) == pytest.approx(radius - spec.od.value / 2)  # a chain still pairs igus's k·d
    assert cr.AICAD_INNER.kind == "typical" and cr.NEXANS_INNER.kind == "maker"
