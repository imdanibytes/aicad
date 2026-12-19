"""R3 Task 9 step 2's properties: the 6mm router collet holds a 6mm shank only, and a 6mm rod in it stands its
length less what it holds (Bosch's 20mm least insertion, or the insertion given); the 2028 bracket's hole stays on a
20-series slot's centre, inside its leg and clear of the other leg, whatever its profile."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm
from aicad.kits.cnc import frame_data as fd
from aicad.kits.cnc import tool_data as td


@given(st.floats(0.0, 20.0), st.floats(0.0, 1.0))
def test_a_6mm_rod_stands_its_length_less_its_insertion(out, share):
    holder = td.ROUTER_6MM
    lo = holder.insert_min.value
    insert = lo + share * 20.0
    rod = td.EndMillSpec("ROD", 6 * mm, 6 * mm, (out + 1) * mm, (insert + out + 1) * mm, 1)
    assert td.stickout(rod, holder).value == pytest.approx(insert + out + 1 - lo)
    assert td.stickout(rod, holder, insert * mm).value == pytest.approx(out + 1)


@given(st.floats(0.1, 20.0))
def test_only_a_6mm_shank_is_held(d):
    assert td.ROUTER_6MM.holds(d * mm) == (abs(d - 6.0) < 1e-9)


@given(st.sampled_from([e for e in fd.EXTRUSIONS.values() if e.slot.value == 6]))
def test_the_2028s_hole_is_on_its_profiles_first_slot_inside_its_leg(profile):
    b = fd.BRACKET_2028
    at, r = b.hole_at.value, b.hole_d.value / 2
    assert at == pytest.approx(profile.grid.value / 2)  # the slot nearest the corner: half the series out
    assert b.thickness.value < at - r and at + r < b.leg.value  # through its leg, clear of the other one
    assert b.screw.head_d.value / 2 < b.leg.value - at  # the head bears on the leg
