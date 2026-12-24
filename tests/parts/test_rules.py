"""The numbers cables_ok checks against (W1 spec §6, §7, §10): a cable's slot, the layout across a chain, the fill,
the cut length and IPC/WHMA-A-620's band, loop resistance, the band off the neutral line, the guaranteed life; each
against the research's worked examples. Pure."""
import math

import pytest

from aicad.kits.wiring import rules as cr


def test_a_slot_is_d_plus_a_tenth_at_least_1mm():
    assert (cr.slot(4.0), cr.slot(7.0), cr.slot(9.0), cr.slot(15.0)) == pytest.approx((5.0, 8.0, 10.0, 16.5))


def test_the_routers_x_chain():
    """Spec §8: a spindle cable and Z's motor cable: 9 + 7 ≤ 1.2·15 needs a separator; 18mm of slots; an 08.20 passes
    for a separator up to 2mm, an 08.30 up to 12mm; the heavier at the wall."""
    lay = cr.layout([("z", 7.0, 68, 1), ("spindle", 9.0, 144, 2)], 20, 15)
    assert lay.text() == "| spindle | sep | z |" and lay.slots == (10.0, 8.0) and lay.count == 1
    assert 20 - sum(lay.slots) == pytest.approx(2) and 30 - sum(lay.slots) == pytest.approx(12)
    assert lay.offsets == pytest.approx((-5.0, 6.0))  # each against its wall


def test_the_researchs_gantry_chain():
    """Spec §10: two CF10 4x0,5, a CF9 INI and a CF10 4G1,5: 32mm of slots, a separator between every pair, 27% of an
    08.40's 600mm²."""
    lay = cr.layout([("a", 7.0, 68, 1), ("b", 7.0, 68, 2), ("ini", 5.0, 31, 3), ("sp", 9.0, 144, 4)], 40, 15)
    assert sum(lay.slots) == pytest.approx(32) and lay.count == 3 and lay.names[0] == "sp"
    assert sum(math.pi * d * d / 4 for d in lay.ods) == pytest.approx(160.2, abs=0.1)
    assert cr.fill(lay.ods, 40, 15) == pytest.approx(0.267, abs=1e-3)


def test_the_generic_chain_with_two_6mm_leads():
    """Spec §10: 14mm of slots in its 15mm, and 6 + 6 ≤ 1.2·10 demands a separator: a 1mm bound."""
    lay = cr.layout([("a", 6.0, None, 1), ("b", 6.0, None, 2)], 15, 10)
    assert sum(lay.slots) == pytest.approx(14) and lay.count == 1 and 15 - sum(lay.slots) == pytest.approx(1)


def test_the_layout_is_symmetric_with_the_heaviest_at_the_walls():
    lay = cr.layout([(n, d, g, n) for n, d, g in (("a", 5, 30), ("b", 9, 140), ("c", 7, 68), ("d", 6, 50),
                                                  ("e", 4, 15))], 50, 15)
    assert lay.names[0] == "b" and lay.names[-1] == "c"  # the two heaviest, one at each wall
    assert lay.names[1] == "d" and lay.names[-2] == "a"
    # e, the lightest and odd one out, centred in the gap the wall groups leave: slots b 10, d 7 | a 6, c 8
    assert lay.names[2] == "e" and lay.offsets[2] == pytest.approx((-25 + 10 + 7 + 25 - 8 - 6) / 2)


def test_a_lone_cable_lies_on_the_centre_line():
    """Decision 23: an odd one out is centred in the spare width; one cable alone is the chain's centre line."""
    assert cr.layout([("a", 7, 68, "a")], 30, 15).offsets == (0.0,)
    three = cr.layout([("a", 9, 140, "a"), ("b", 7, 68, "b"), ("c", 5, 31, "c")], 50, 15, separator=2)
    assert three.names == ("a", "c", "b") and three.offsets[0] == pytest.approx(-25 + 10 / 2)  # slot(9) = 10
    assert three.offsets[2] == pytest.approx(25 - 8 / 2)
    assert three.offsets[1] == pytest.approx((-25 + 10 + 2 + 25 - 8 - 2) / 2)  # between the two separators


def test_the_researchs_cut():
    """Spec §7, §10: 550 x 1.05 + 500 + 21 = 1098.5, cut 1100mm, +51/-0."""
    L_cut, exact = cr.cut(550, 0.05, 500, 0, 10 + 11, 0)
    assert (L_cut, exact) == pytest.approx((1100, 1098.5)) and cr.band(L_cut) == 51


@pytest.mark.parametrize("length, plus", [(300, 25), (305, 25), (306, 51), (1500, 51), (1524, 51), (3000, 102),
                                          (7000, 152), (10000, 500)])
def test_the_a620_bands(length, plus):
    assert cr.band(length) == pytest.approx(plus)


def test_loop_resistance_and_the_band_off_the_neutral_line():
    """Spec §10: a 2m run in 0.5mm² adds 0.156Ω, 17% of a 0.9Ω winding; ±15mm for 5.5mm in series 08."""
    ohm = cr.loop_resistance(0.5, 2000)
    assert ohm == pytest.approx(0.156) and round(100 * ohm / 0.9) == 17
    assert cr.loop_resistance(0.34, 2000) == pytest.approx(0.228)  # W3 Task 2 added 0.34mm² (LAPP T11, 57 ohm/km)
    assert cr.loop_resistance(0.2, 2000) is None and cr.loop_resistance(4.0, 2000) is None  # still absent
    assert cr.in_chain_band(15, 5.5) == pytest.approx(14.92, abs=0.01)


def test_life_by_bend_factor():
    steps = ((6.8, 5_000_000), (7.8, 7_500_000), (8.8, 10_000_000))  # CF5's
    assert (cr.life(steps, 6.0), cr.life(steps, 6.8), cr.life(steps, 8.0), cr.life(steps, 9.6)) == \
        (None, 5_000_000, 7_500_000, 10_000_000)
    assert cr.life(steps[::-1], 9.6) == 10_000_000  # W1 fixes (task 5 minor): the highest step, in any order


def test_the_cut_rounds_up_to_a_sourced_step():
    """W1 fixes (task 5 minor): the 10mm step is a Factor on its source (Inventor's 'Adjusted Length Round Up', the
    research's ceil₁₀), labelled assumed, not a bare number."""
    assert cr.ROUND.value == 10 and cr.ROUND.source.kind == "typical" and cr.ROUND.source.note.startswith("assumed:")
    assert (cr.round_up(1098.5), cr.round_up(1100.0), cr.round_up(1100.01)) == (1100, 1100, 1110)


def test_aicads_own_numbers_are_labelled_assumed():
    """W1 fix batch 4 (final review m2): the sampler's 1mm step, its swing bound and its refinement's floor change
    every cut (half a step per motion is added), so each is a Factor on aicad's own Source, noted "assumed:" as the
    seat, contact and separator floor are, each note beginning so."""
    from aicad.kits.wiring import path as cable_path

    for factor, value in ((cable_path.STEP, 1.0), (cable_path.SWING_BOUND, 0.5), (cable_path.FINE, 0.01)):
        assert factor.value == value and factor.source is cable_path.AICAD_SAMPLING
    for source in (cable_path.AICAD_SAMPLING, cr.AICAD_SEAT, cr.AICAD_CONTACT, cr.AICAD_SEPARATOR):
        assert source.kind == "typical" and source.title.startswith("aicad's own") and \
            source.note.startswith("assumed:"), source


def test_the_researchs_gantry_chain_needs_an_08_40_at_r48():
    """Spec §10: its 32mm of slots and three separators overflow an 08_20 and an 08_30; its spindle cable (9mm at 5·d)
    needs R45, so R48."""
    from aicad.kits.wiring.cable_catalogue import cable

    lay = cr.layout([("a", 7.0, 68, 1), ("b", 7.0, 68, 2), ("ini", 5.0, 31, 3), ("sp", 9.0, 144, 4)], 40, 15)
    assert sum(lay.slots) > 30 and lay.count == 3 and sum(lay.slots) < 40
    assert cable("CF10_4G15C").radius(True) == pytest.approx(45)
