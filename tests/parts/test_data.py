"""aicad.parts' data (D1 Task 1, spec §1, §9 criterion 1): every bought-in dimension sourced or labelled typical,
the spec's pinned numbers, the lookups' refusals (bad-part, naming what exists). Pure: no geometry here."""
import pytest

from aicad import M3, M4, M5, mm
from aicad.cards import Sourced, nema_motor
from aicad.kits.mech.catalogue import data
from aicad.parts import data as tools
from aicad.parts.bought import PartError


def test_nema_17_is_the_drawings():
    """Spec §9.1: 42.3, 31, Ø22 x 2, a 5 x 24 shaft with a 15 x 4.5 flat, M3 4.5 deep."""
    m = data.nema(17)
    assert (m.flange, m.bolts, m.pilot, m.pilot_h, m.shaft, m.shaft_length, m.flat_length, m.flat, m.tapped) == (
        42.3 * mm, 31 * mm, 22 * mm, 2 * mm, 5 * mm, 24 * mm, 15 * mm, 4.5 * mm, 4.5 * mm)
    assert m.screw is M3 and m.length == 40 * mm and m.flange_hole is None
    assert [length.value for length in m.lengths] == [20, 34, 40, 48, 60]
    assert m.flange is nema_motor.FLANGE_17 and m.shaft_length is nema_motor.SHAFT_L_17  # one source of truth
    assert [(u.value, v.value) for u, v in m.pattern()] == [(-15.5, -15.5), (15.5, -15.5), (15.5, 15.5),
                                                           (-15.5, 15.5)]
    assert m.part == "Nema(17, length=40*mm)" and m.name == "NEMA17"


def test_nema_14_and_23():
    m14, m23 = data.nema(14), data.nema(23)
    assert (m14.flange, m14.bolts, m14.tapped, m14.pilot, m14.length) == (35.3 * mm, 26 * mm, 3 * mm, 22 * mm, 36 * mm)
    assert (m23.flange, m23.bolts, m23.flange_hole, m23.pilot, m23.pilot_h, m23.shaft, m23.shaft_length,
            m23.flat) == (56.4 * mm, 47.14 * mm, 5 * mm, 38.1 * mm, 1.6 * mm, 6.35 * mm, 20.6 * mm, 5.8 * mm)
    assert m23.tapped is None and m23.screw is M4 and m23.length == 55 * mm  # R1: Novanta's Ø5.0 clears no M5
    assert data.nema(17, length=48 * mm).length == 48 * mm


def test_typical_lengths_and_the_connector_say_so():
    lengths = {length.value: length.typical for length in data.nema(17).lengths}
    assert lengths == {20: True, 34: False, 40: False, 48: False, 60: True}
    assert all(c.typical for c in data.nema(17).connector)


@pytest.mark.parametrize("call, words", [
    (lambda: data.nema(11), "NEMA 14, 17 and 23"),
    (lambda: data.nema(17, length=38 * mm), "20, 34, 40, 48, 60mm"),
    (lambda: data.linear_bearing("LM9UU"), "LM8UU, LM10UU, LM12UU, LM8LUU, LM10LUU, LM12LUU"),
    (lambda: data.ball_bearing("609"), "623, 624, 625, 626, 688, 608"),
    (lambda: data.coupler(5 * mm, 8 * mm, kind="disc"), "helical, slit, oldham, jaw"),  # R1: Misumi's kinds
    (lambda: data.rod(7 * mm), "3, 4, 5, 6, 8, 10, 12, 13, 15, 16, 20, 25, 30, 35, 40, 50mm"),
    (lambda: tools.hex_key(7), "1.5, 2, 2.5, 3, 4, 5, 6, 8"),
    (lambda: data.rail("MGN20"), "MGN9, MGN12, MGN15, HGR15, HGR20"),  # R1: MGN15 and HGR are aicad's
])
def test_an_unknown_size_is_bad_part_naming_the_sizes(call, words):
    with pytest.raises(PartError) as exc:
        call()
    assert exc.value.code == "bad-part" and words in exc.value.message, exc.value.message


def test_lm8uu():
    """Spec §9.1: 8 x 15 x 24, groove pitch 17.5."""
    b = data.LM8UU
    assert (b.bore, b.od, b.length, b.groove_pitch, b.groove_w, b.groove_d) == (
        8 * mm, 15 * mm, 24 * mm, 17.5 * mm, 1.1 * mm, 14.3 * mm)
    assert [round(g.value, 6) for g in b.grooves()] == [3.25, 20.75]
    assert data.linear_bearing("LM8UU") is b and not b.typical
    assert "MYT" in b.source_text and "https://in.c.misumi-ec.com" in b.source_text


def test_the_608_shoulders():
    """Spec §9.1: the 608 shoulder minimum of 10.0 (NSK, open); the housing's at most 20.0."""
    b = data.ball_bearing("608")
    assert (b.bore, b.od, b.width) == (8 * mm, 22 * mm, 7 * mm)
    assert (b.shaft_shoulder, b.housing_shoulder) == (10 * mm, 20 * mm)
    assert (b.shaft_shoulder_shielded, b.housing_shoulder_shielded, b.shaft_shoulder_max) == (
        10.5 * mm, 19 * mm, 12.2 * mm)
    f = data.ball_bearing("F608")
    assert (f.flange_d, f.flange_w) == (25 * mm, 1.5 * mm)
    from aicad import Bearing, fit
    assert isinstance(b, Bearing) and b.kind == "bearing" and fit(b, "press") == 21.9 * mm


def test_din_911_keys():
    """Spec §9.1: DIN 911 2.5mm key: 56/18."""
    k = tools.hex_key(2.5)
    assert (k.s, k.e, k.l1, k.l2) == (2.5 * mm, 2.82 * mm, 56 * mm, 18 * mm)
    assert tools.key_for(M3) is k and tools.key_for(M4).s == 3 * mm and tools.key_for(M5).s == 4 * mm
    assert "Böllhoff" in k.source_text and not k.typical
    assert tools.screwdriver("PH1").shaft_d == 4 * mm and tools.screwdriver("PH1").handle_d == 18 * mm
    assert tools.screwdriver("PH1").typical and tools.HAND_D == 20 * mm


def test_a_flat_head_takes_iso_10642s_key():
    """The vise's finding: an M6 countersunk head takes a 4mm key (ISO 10642), not the M6 cap screw's 5mm."""
    from aicad import M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT

    assert [tools.key_for(b).s for b in (M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT)] == [2 * mm, 2.5 * mm, 3 * mm, 4 * mm]
    assert tools.key_for(data.M6).s == 5 * mm


def test_vendor_values_are_typical_never_standard():
    for item in (data.T8, data.COUPLER_5X8, data.KFL08, data.KP08, data.TR8X8):
        assert item.typical, item
        assert all(not isinstance(v, Sourced) or v.source.kind == "typical" for v in item.values().values()), item
    assert data.T8.pattern()[0][0].value == pytest.approx(5.656854, abs=1e-6)  # 4 holes on a 16mm circle at 45deg
    assert data.KFL08.hole_pitch.tolerance == (36 * mm, 37 * mm)


def test_lead_screws():
    s = data.lead_screw("Tr8x2")
    assert (s.d, s.pitch, s.starts, s.lead) == (8 * mm, 2 * mm, 1, 2 * mm) and s.thread.designation == "Tr8x2"
    t = data.lead_screw("Tr8x8(P2)")
    assert (t.pitch, t.starts, t.lead) == (2 * mm, 4, 8 * mm) and t.typical
    assert data.lead_screw("Tr10x2").lead == 2 * mm and not data.lead_screw("Tr10x2").typical


def test_every_item_is_sourced():
    for item in (*tools.ITEMS, *data.ITEMS):
        values = item.values()
        assert values, item
        for name, value in values.items():
            assert isinstance(value, Sourced), (item, name)
            assert value.source.url or value.source.kind == "typical", (item, name)


def test_a_shielded_688_is_5mm_wide():
    """Fix round 1: NSK's 688 is 4 open and 5 shielded, F688's flange 1 and 1.1; the 608 and the rest are the same."""
    z = data.ball_bearing("688ZZ")
    assert (z.name, z.width, z.bore, z.od) == ("688ZZ", 5 * mm, 8 * mm, 16 * mm)
    assert (z.shaft_shoulder_shielded, z.housing_shoulder_shielded) == (10.2 * mm, 14.2 * mm) and z.flange_d is None
    fz = data.ball_bearing("F688-2RS")
    assert (fz.width, fz.flange_d, fz.flange_w) == (5 * mm, 18 * mm, 1.1 * mm)
    assert data.ball_bearing("688").width == 4 * mm and data.ball_bearing("688Z") is z
    assert data.ball_bearing("608ZZ") is data.ball_bearing("608") and data.ball_bearing("608ZZ").width == 7 * mm


def test_the_lead_screw_designation_is_not_called_a_standard_beyond_iso_2904():
    assert data.lead_screw("Tr10x2").source_text.startswith("ISO 2904")
    assert "standard" not in [v.source.kind for v in data.lead_screw("Tr8x3").values().values()]
    assert all(v.typical for v in data.lead_screw("Tr8x8(P2)").values().values())


def test_couplers_have_honest_sources_and_the_6_35_bores_take_m4():
    from aicad import M4
    assert data.COUPLER_5X8.set_screw is M3 and data.COUPLER_5X5.set_screw is M3
    assert data.COUPLER_6_35X8.set_screw is M4
    for c in (data.COUPLER_5X5, data.COUPLER_6_35X8):
        assert "5x8mm aluminium" not in c.source_text and "same envelope" in c.source_text and c.typical, c.source_text


def test_the_lm_grooves_say_how_they_were_derived():
    assert "3.25" in data.LM8UU.source_text and "2.7" in data.LM8UU.source_text


def test_rails_keep_only_the_checked_end_distances():
    assert not hasattr(data.MGN9, "end") and (data.MGN9.end_min, data.MGN9.end_max) == (5 * mm, 15 * mm)


def test_nema_returns_its_constants_and_key_for_refuses_a_non_bolt():
    assert data.nema(17) is data.NEMA17 and data.NEMA17.import_name == "NEMA17"
    assert data.nema(17, length=48 * mm).import_name is None
    with pytest.raises(PartError) as exc:
        tools.key_for("M3")
    assert exc.value.code == "bad-part" and "Bolt" in exc.value.message


def test_the_kp08_29_is_explained():
    """The research says 29 wide; the field is the housing's height above its base (axis 15, a symmetric housing)."""
    assert data.KP08.height == 29 * mm and "research" in data.KP08.source_text and "29" in data.KP08.source_text
