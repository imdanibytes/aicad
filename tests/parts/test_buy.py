"""W2 fix batch C (T7 I1, m5): what a clip's mount buys, each item by its kind, a screw with its length.

A screw's length is under its head (ISO 4762): the clip's base at its hole, which no maker publishes (at most the
clip's height), plus the thread its mount takes. Where the hole goes through (a nut behind a sheet, a tapped wall) the
base is taken at its full height and the stock length that engages all of the thread is named (it may stand that much
proud); where something stops it (a blind tapped hole's bottom, a T-nut's slot floor, an insert's hole) it is "length
to suit", the range past the base given."""
import dataclasses

import pytest

from aicad.catalog import M3, M3_HEATSET
from aicad.kits.wiring import TIES, clip
from aicad.kits.wiring import clip_rules as clr

# 4.7mm high, an M3; its base at the hole left unpublished (hardware-fits spec §6 gives the catalogue row a typical
# one, whose rule C lengths tests/test_buying.py covers): these are the rules for a base no one gives
MB4A = dataclasses.replace(clip("HT_MB4A"), base=None)


def _bought(spec, *args, **kw) -> dict:
    plan = clr.mount_plan(spec, *args, **kw)
    assert plan.refused is None, plan.refused
    assert set(plan.kinds) == {item for item, _ in plan.buy}  # every item bought has its kind
    return {item: (kind, n, why) for kind, item, n, why in clr.bought(spec, plan)}


def test_a_t_nut_is_bought_as_a_t_nut():
    """T7 I1: HNTT5-3 holds no "nut" in its name and printed as screws; its kind comes with it. The screw stops at
    the slot's floor, 6mm under the mouth: length to suit."""
    got = _bought(MB4A, "screw", TIES["HT_T50R"], "none", 10.0, slot=6.0)
    assert got["HNTT5-3"][:2] == ("t-nut", 1)
    kind, n, why = got["M3, length to suit (HT_MB4A's base + 3 to 6mm)"]
    assert kind == "screw" and n == 1 and "HNTT5-3" in why and "slot's floor" in why and "unpublished" in why, why


def test_a_screw_through_a_sheet_and_its_nut_has_a_length():
    """T7 m5: 2mm sheet + an M3 nut's 2.4mm (ISO 4032) past a base of at most 4.7mm: 9.1mm, the stock M3x10."""
    got = _bought(MB4A, "screw", None, "cnc", 2.0)
    assert got["M3 nut"][:2] == ("nut", 1)
    kind, n, why = got["M3x10"]
    assert kind == "screw" and "4.7mm height" in why and f"{M3.nut_h.value:g}mm nut" in why, why
    assert "5.6mm" in why  # a thinner base leaves its tip up to 10 - 4.4 past the nut


def test_a_screw_in_a_tapped_wall_it_goes_through_has_a_length():
    """4mm of 6061 tapped through: all 4mm engaged past a base of at most 4.7mm, 8.7mm: M3x10."""
    kind, _, why = _bought(MB4A, "screw", None, "cnc", 4.0)["M3x10"]
    assert kind == "screw" and "tapped" in why, why


def test_a_screw_in_a_blind_tapped_hole_is_length_to_suit():
    """10mm of 6061, tapped 6mm (2·d): at least 1·d engaged, no deeper than the thread: its base unknown, no one
    length is right."""
    got = _bought(MB4A, "screw", None, "cnc", 10.0)
    kind, _, why = got["M3, length to suit (HT_MB4A's base + 3 to 6mm)"]
    assert kind == "screw" and "6mm deep" in why and "1·d" in why, why
    assert len(got) == 1  # a tapped hole buys the screw alone


def test_a_screw_in_a_heat_set_insert_is_length_to_suit():
    """An M3 heat-set insert in a 10mm print: its hole 6.7mm deep (5.7 + 1), the screw at least 4.7 into it (its
    length less 1mm, aicad's judgment) and no deeper than its hole."""
    got = _bought(MB4A, "screw", None, "fdm", 10.0)
    assert got["M3_HEATSET"][:2] == ("insert", 1)
    lo, hi = M3_HEATSET.depth.value - 1, M3_HEATSET.depth.value + 1
    assert f"M3, length to suit (HT_MB4A's base + {lo:g} to {hi:g}mm)" in got


def test_a_p_clips_tab_is_unpublished_so_its_screw_is_length_to_suit():
    """A P-clip gives no height: even through a sheet, its tab's thickness is not known; the least past it given."""
    got = _bought(clip("RICHCO_N6"), None, None, "cnc", 2.0)
    assert got["M4 nut"][:2] == ("nut", 1)
    [(item, (kind, _, why))] = [(i, v) for i, v in got.items() if v[0] == "screw"]
    assert item == "M4, length to suit (RICHCO_N6's tab + 5.2mm or more)" and "unpublished" in why, (item, why)


def test_an_adhesive_or_push_mount_buys_nothing():
    assert clr.bought(clip("HT_MB3A"), clr.mount_plan(clip("HT_MB3A"), "adhesive", None, "fdm", 4.0)) == ()
    push = clip("HT_157_04130")
    assert clr.bought(push, clr.mount_plan(push, None, None, "fdm", 3.0, allowance=0.2)) == ()


@pytest.mark.parametrize("wall", [2.0, 4.0, 10.0])
def test_a_named_length_is_never_short(wall):
    """A named stock length less the clip's whole height still engages all the thread past it."""
    plan = clr.mount_plan(MB4A, "screw", None, "cnc", wall)
    lo, hi, _ = plan.thread
    for kind, item, _, _ in clr.bought(MB4A, plan):
        if kind == "screw" and "x" in item:
            assert hi is None and float(item.split("x")[1]) - MB4A.height.value >= lo - 1e-9, (item, plan.thread)
