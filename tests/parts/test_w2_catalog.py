"""Clips and ties in the catalogue (W2 spec §1): each seeded row's windows as the research gives them, every value with
its source (a sheet that contradicts itself intersected, an unpublished value aicad's own and labelled assumed), the
families' seats, a clip or tie of your own (its plain values labelled given, a field its family needs refused at the
line), and `aicad catalog clip` and `tie`."""
import pytest

from aicad.catalog import lookup
from aicad.core.units import mm
from aicad.parts import CLIPS, TIES, ClipSpec, PartError, TieSpec, clip, clip_data as cd, tie

PUSH = [  # (row, hole min, hole max, panel min, panel max): the research's table (HT TDS; Panduit B2.18)
    ("HT_157_04130", 6.1, 6.9, 0.7, 3.5), ("HT_150_15493", 5.7, 6.3, 1.0, 3.0), ("HT_156_00235", 8.0, 8.5, 1.5, 4.0),
    ("HT_151_00229", 6.25, 6.55, 3.0, 3.0), ("PANDUIT_PBMS_H25", 6.4, 6.4, None, 3.2)]


@pytest.mark.parametrize("name, h0, h1, p0, p1", PUSH)
def test_the_push_mounts_windows(name, h0, h1, p0, p1):
    c = clip(name)
    assert c.family == "push" and (c.hole[0].value, c.hole[1].value) == (h0, h1)
    assert (None if c.panel[0] is None else c.panel[0].value, c.panel[1].value) == (p0, p1)
    assert c.hole[1].source.kind in ("maker", "public") and not c.hole[1].typical
    assert c.behind[0].value == pytest.approx(h1 + 4) and c.behind[1].value == 15  # aicad's own, assumed
    assert c.behind[0].typical and c.behind[0].source.note.startswith("assumed:")
    assert c.height.typical and c.seat == "rests"  # the head: aicad's own (no drawing read)


def test_a_sheet_that_contradicts_itself_is_intersected():
    """HT 150-15493 gives 1.0-3.5 in its fields and 0.6-3.0 in its text: 1.0-3.0, citing both (spec §1)."""
    c = clip("HT_150_15493")
    assert (c.panel[0].value, c.panel[1].value) == (1.0, 3.0)
    assert "intersection" in c.panel[1].source.where and "0.6-3.0" in c.panel[1].source.where
    assert clip("PANDUIT_PBMS_H25").panel[0] is None  # no lower limit published: unknown, never 0


BASES = [  # (row, family, W, L, H, G, fixing): HT MB catalogue, MB3A and MB4A3 pages; HT TDS for the screw bases
    ("HT_MB3A", "adhesive_base", 19, 19, 3.8, 4.1, 3.1), ("HT_MB4A", "adhesive_base", 28, 28, 4.7, 5.4, 4.0),
    ("HT_MB5A", "adhesive_base", 37.7, 37.7, 7.1, 8.9, None), ("HT_MB3APT_A", "adhesive_base", 19, 19, 3.8, 4.4, 3.1),
    ("HT_MB2", "screw_base", 12.5, 20.5, 3.3, None, 5.0), ("HT_MB4", "screw_base", 28, 28, 6.5, None, 4.2),
    ("HT_MB5", "screw_base", 38, 38, 8.0, None, 4.7)]


@pytest.mark.parametrize("name, family, w, l, h, g, fixing", BASES)
def test_the_bases(name, family, w, l, h, g, fixing):
    c = clip(name)
    assert c.family == family and (c.footprint[0].value, c.footprint[1].value, c.height.value) == (w, l, h)
    assert (c.tie_max is None and g is None) or c.tie_max.value == g
    assert (c.fixing is None and fixing is None) or c.fixing.value == fixing
    assert c.width.value == w and c.seat == "rests"  # along the cable: its footprint's first side
    assert c.screw == ("M4" if family == "screw_base" else None)


def test_the_adhesives_own_window_is_kept_apart_from_the_products():
    """MB5A: the product -40 to +85 °C, its adhesive -18 to +66 °C (HT's MB5A page; the fact-check's item 1)."""
    c = clip("HT_MB5A")
    assert [t.value for t in c.temp] == [-40, 85] and [t.value for t in c.adhesive_temp] == [-18, 66]
    assert c.adhesive_temp[0].source is cd.HT_MB5A_PAGE and clip("HT_MB3APT_A").adhesive == "acrylate"


@pytest.mark.parametrize("name, most, axis", [("HT_RB5", 5, 3.5), ("HT_RB8", 8, 7.5), ("HT_RB14", 14, 9),
                                              ("HT_RB20", 20, 15)])
def test_the_one_piece_clips_hold_their_bundle_in_their_opening(name, most, axis):
    c = clip(name)
    assert c.family == "adhesive_clip" and c.bundle[1].value == most and c.reopenable and c.seat == "bore"
    assert c.axis_fixed == pytest.approx(axis)  # its height less half its widest bundle (aicad's reading)


def test_the_p_clips():
    assert [clip(n).fixing.value for n in ("HT_4D15", "HT_6D15", "HT_8D15")] == [4.0, 6.0, 8.0]
    n6 = clip("RICHCO_N6")
    assert (n6.opening.value, n6.fixing.value, n6.strap.value) == (9.53, 4.37, 1.6)
    assert n6.axis_fixed == pytest.approx(1.6 + 9.53 / 2) and n6.opening.source.kind == "public"
    d = clip("HT_4D15")
    assert d.strap.typical and d.strap.source.note.startswith("assumed:")  # HT publishes no strap


def test_the_edge_and_t_slot_clips():
    assert [(clip(n).edge[0].value, clip(n).edge[1].value) for n in
            ("HT_151_00982", "HT_151_01699", "HT_156_01546", "HT_T50REC9SD", "HT_EC1640")] == \
        [(1.0, 3.0), (1.5, 2.0), (0.5, 2.5), (1.0, 3.0), (1.6, 4.0)]
    assert clip("HT_151_01699").edge_height.value == 9.0 and clip("HT_151_01699").edge_height.typical
    assert (clip("MISUMI_HFCN5").slot.value, clip("MISUMI_HFCN6").slot.value) == (6, 8)
    assert clip("MISUMI_HFCN5").seat == "rests" and clip("MISUMI_HFCC6").seat == "bore"
    assert clip("MISUMI_HFCC6").axis_fixed == 12.5


def test_the_ties():
    t50, t18 = tie("HT_T50R"), tie("HT_T18R")
    assert (t50.width.value, t50.thickness.value, t50.loop.value) == (4.6, 1.2, 225)
    assert (t50.bundle[0].value, t50.bundle[1].value) == (1.5, 50)
    assert (t18.width.value, t18.loop.value, t18.bundle) == (2.5, 80, None)
    assert "unverified" in t18.width.source.note and t18.thickness.source is cd.NOPSCAD


def test_every_family_has_a_row():
    assert {c.family for c in CLIPS.values()} == set(cd.FAMILIES)


def test_a_clip_and_a_tie_of_your_own():
    """Spec §1's example: its plain values labelled given; a field its family needs refused at the line, naming it."""
    mine = ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm,
                    tie_max=4.8 * mm, width=20 * mm, source="its datasheet")
    assert mine.height.source.title == "its datasheet" and mine.height.typical and mine.footprint[0].typical
    assert mine.temp is None and mine.seat == "rests"  # a field only one rule needs: that rule says "not checked"
    with pytest.raises(PartError, match=r"ClipSpec MY_BASE: a adhesive_base clip needs tie_max= \(tie_max=5.4\*mm\): "
                                        r"its widest tie \(G\)"):
        ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm)
    with pytest.raises(PartError, match=r"family is one of push, adhesive_base, .*, got 'glue'"):
        ClipSpec(name="X", family="glue")
    with pytest.raises(PartError, match=r"hole is \(min, max\), lengths over 0, min no more than max"):
        ClipSpec(name="X", family="push", hole=(7 * mm, 6 * mm), panel=(None, 3 * mm))
    t = TieSpec("MY_TIE", 3.6 * mm, 1.2 * mm, (1.5 * mm, 35 * mm), 180, source="its datasheet")
    assert t.loop.value == 180 and t.loop.source.title == "its datasheet" and t.bundle[1].typical


def test_unknown_names_list_the_rows_and_the_form():
    with pytest.raises(PartError, match=r"Clip 'MB4A': aicad.parts has HT_157_04130, .* \(aicad catalog clip\); a "
                                        r"part of your own is ClipSpec\(name="):
        clip("MB4A")
    with pytest.raises(PartError, match=r"Tie 'T50': aicad.parts has HT_T50R, HT_T18R \(aicad catalog tie\)"):
        tie("T50")


def test_the_catalog_finds_them():
    """`aicad catalog clip` lists the clips, `tie` the ties alone (a "tie mount" is a phrase: whole), `cable` no clip."""
    assert set(CLIPS) <= {getattr(i, "name", None) for i in lookup("clip")}
    assert {getattr(i, "name", None) for i in lookup("tie")} == {*TIES, "TIE_SLOT"}  # by name, the printed slot
    assert not any(isinstance(i, ClipSpec) for i in lookup("cable"))
    assert {i.name for i in lookup("fir tree") if isinstance(i, ClipSpec)} >= {"HT_157_04130"}
    assert {i.name for i in lookup("tie mount")} == set(CLIPS)
    values = clip("HT_MB4A").values()
    assert values["footprint_along"].value == 28 and values["height"].value == 4.7  # each window's half by name
