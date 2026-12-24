"""Clips and ties in the catalogue (W2 spec §1): each seeded row's windows as the research gives them, every value with
its source (a sheet that contradicts itself intersected, an unpublished value aicad's own and labelled assumed), the
families' seats, a clip or tie of your own (its plain values labelled given, a field its family needs refused at the
line), and `aicad catalog clip` and `tie`."""
import pytest

from aicad.library.catalogue_search import lookup
from aicad.core.units import mm
from aicad.parts import PartError
from aicad.kits.wiring import CLIPS, TIES, ClipSpec, TieSpec, clip, tie
from aicad.kits.wiring import clip_catalogue as cd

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
    # the head: aicad's own where no drawing gives it; the PBM's sheet gives its own (W2 fix decision, T2 I3)
    assert c.height.typical == (name != "HT_151_00229") and c.seat == "rests"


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
    with pytest.raises(PartError, match=r"Clip 'MB4A': the wiring kit has HT_157_04130, .* \(aicad catalog clip\); a "
                                        r"part of your own is ClipSpec\(name="):
        clip("MB4A")
    with pytest.raises(PartError, match=r"Tie 'T50': the wiring kit has HT_T50R, HT_T18R \(aicad catalog tie\)"):
        tie("T50")


def test_the_catalog_finds_them():
    """`aicad catalog clip` lists the clips, `tie` the ties alone (a "tie mount" is a phrase: whole), `cable` no clip."""
    assert set(CLIPS) <= {getattr(i, "name", None) for i in lookup("clip")}
    assert {getattr(i, "name", None) for i in lookup("tie")} == set(TIES)  # the ties alone, not the printed slot
    assert "TIE_SLOT" in {getattr(i, "name", None) for i in lookup("tie slot")}  # which its own words find
    assert not any(isinstance(i, ClipSpec) for i in lookup("cable"))
    assert {i.name for i in lookup("fir tree") if isinstance(i, ClipSpec)} >= {"HT_157_04130"}
    assert {i.name for i in lookup("tie mount")} == set(CLIPS)
    values = clip("HT_MB4A").values()
    assert values["footprint_along"].value == 28 and values["height"].value == 4.7  # each window's half by name


# --- the W2 fix batch A: the catalogue's values, sourced or labelled, and a row of your own -------------------------

def test_a_p_clips_footprint_is_published_or_labelled():
    """HT's D-clips publish their 25mm length (TDS 211-70001); Richco's N-4/N-6/N-8B publish no length across, so the
    tab across is aicad's own, labelled assumed (never attributed to the distributor's page)."""
    for name in ("HT_4D15", "HT_6D15", "HT_8D15"):
        across = clip(name).footprint[1]
        assert across.value == 25 and across.source is cd.HT_DCLIP and not across.typical
    for name, opening in (("RICHCO_N4", 6.35), ("RICHCO_N6", 9.53), ("RICHCO_N8B", 12.70)):
        across = clip(name).footprint[1]
        assert across.value == pytest.approx(opening + 10) and across.typical
        assert across.source is not cd.OLANDER and across.source.note.startswith("assumed:")


def test_panduits_tie_width_is_labelled_typical():
    """B2.18 says only "miniature to standard ties": the 4.8mm G is Panduit's standard tie from its ABM listings,
    labelled assumed, not riding on B2.18."""
    g = clip("PANDUIT_PBMS_H25").tie_max
    assert g.value == 4.8 and g.typical and g.source is not cd.PANDUIT_B218 and g.source.note.startswith("assumed:")


def test_the_push_button_takes_its_published_head():
    """HT 151-00229's sheet gives the head, 6.6 W x 10.7 L x 10.2 H: aicad's assumed 6mm head does not replace it (the
    cable's axis rides on the head's height: an assumed lower head puts the cable too low)."""
    c = clip("HT_151_00229")
    assert c.height.value == 10.2 and not c.height.typical and c.height.source.kind == "maker"
    assert (c.footprint[0].value, c.footprint[1].value, c.width.value) == (6.6, 10.7, 6.6)  # the tie through its length
    assert "10.2" in c.height.source.where and c.height.source.url.endswith("TDS_151-00229_com.pdf")
    assert clip("HT_157_04130").height.typical  # the others' heads: no drawing read, aicad's own


@pytest.mark.parametrize("family, given, missing", [
    ("push", {"hole": (6.1 * mm, 6.9 * mm), "panel": (0.7 * mm, 3.5 * mm)}, "width"),
    ("push", {"hole": (6.1 * mm, 6.9 * mm), "panel": (0.7 * mm, 3.5 * mm), "width": 12 * mm}, "height"),
    ("edge", {"edge": (1 * mm, 3 * mm)}, "width"),
    ("edge", {"edge": (1 * mm, 3 * mm), "width": 13 * mm}, "height"),
    ("t_slot", {"slot": 6 * mm, "height": 14 * mm, "head": 18 * mm}, "width"),
])
def test_a_row_of_your_own_gives_what_its_drawing_and_axis_need(family, given, missing):
    """W2 fix decision (T2 I4): a family whose drawing and cable axis read width and height refuses a row of your own
    without them, at the ClipSpec line, naming the field (never an AttributeError in Clip, or a cable on the face)."""
    with pytest.raises(PartError, match=rf"ClipSpec MINE: a {family} clip needs {missing}=") as err:
        ClipSpec(name="MINE", family=family, source="my sheet", **given)
    assert "test_clip_catalog.py" in (err.value.source or "")


def test_a_row_of_your_own_gets_aicads_labelled_sizes_where_its_drawing_needs_more():
    """What only aicad's typical sizes give a catalogue row (a push mount's envelope behind its panel, an edge clip's
    edge height, a P-clip's strap and tab across) a row of your own gets the same, labelled assumed."""
    push = ClipSpec(name="MINE", family="push", hole=(6 * mm, 7 * mm), panel=(1 * mm, 3 * mm), width=12 * mm,
                    height=6 * mm, source="my sheet")
    assert push.behind[0].value == pytest.approx(11) and push.behind[1].value == 15 and push.behind[0].typical
    assert push.behind[0].source is cd.AICAD_BEHIND and push.footprint[0].value == 12  # its head: its width across
    edge = ClipSpec(name="MINE", family="edge", edge=(1 * mm, 3 * mm), width=13 * mm, height=10 * mm)
    assert edge.edge_height.value == 9.0 and edge.edge_height.source is cd.AICAD_EDGE
    p = ClipSpec(name="MINE", family="p_clip", opening=8 * mm, fixing=4.3 * mm, width=10 * mm)
    assert p.strap is cd.STRAP and p.footprint[1].value == pytest.approx(18) and p.footprint[1].typical


@pytest.mark.parametrize("temp", [(90, -40), (float("nan"), 60), (True, 60), (-40, float("inf"))])
def test_a_temperature_window_is_two_finite_numbers_lowest_first(temp):
    with pytest.raises(PartError, match=r"ClipSpec MINE: temp is \(lowest, highest\) in °C"):
        ClipSpec(name="MINE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm, tie_max=4 * mm,
                 temp=temp)


def test_a_bore_holds_its_bundle_over_its_face():
    """A one-piece clip's axis is its height less half its widest bundle (aicad's reading): a bundle wider than the
    clip is high would sit below its own face, refused at the line."""
    with pytest.raises(PartError, match=r"ClipSpec MINE: an adhesive_clip holds its bundle in its opening, under its "
                                        r"top: its height \(4mm\) at least its largest bundle \(10mm\)"):
        ClipSpec(name="MINE", family="adhesive_clip", footprint=(10 * mm, 10 * mm), height=4 * mm,
                 bundle=(None, 10 * mm))


def test_a_bores_axis_is_labelled_aicads_reading_on_its_line():
    assert "aicad's reading" in clip("HT_RB5").extra()["seat"] and "aicad's reading" in clip("MISUMI_HFCC5").extra()[
        "seat"] and "aicad's reading" in clip("RICHCO_N6").extra()["seat"]


def test_the_edge_clips_keep_their_published_values():
    """HT 151-01699: 9.5 wide, bundle 4.1-7.0, SS304 (its datasheet); 151-00982 SS304; the temperature windows of
    156-01546, EC1640 and T50REC9SD; AICAD_EDGE's sizes say whose they are (EC1640's: the one row with both)."""
    low = clip("HT_151_01699")
    assert (low.width.value, low.bundle[0].value, low.bundle[1].value) == (9.5, 4.1, 7.0)
    assert low.width.source is cd.HT_01699 and not low.width.typical and low.material == "ss304"
    assert clip("HT_151_00982").material == "ss304"
    assert [[t.value for t in clip(n).temp] for n in ("HT_156_01546", "HT_EC1640", "HT_T50REC9SD")] == \
        [[-40, 105], [-40, 110], [-40, 105]]
    assert clip("HT_EC1640").material == "pa66"
    # fix A's re-review m8: 156-01546's PA66 is its tie's ("its own 3.4mm tie (heat-stabilised PA66)"), not the clip's
    assert clip("HT_156_01546").material == "nylon" and "tie (heat-stabilised PA66)" in cd.HT_01546.where
    assert "largest" not in cd.AICAD_EDGE.where and "EC1640" in cd.AICAD_EDGE.where


def test_unverified_and_assumed_notes_show_on_the_catalogue_line():
    """A value whose source is unverified or assumed says so where `aicad catalog` prints its source."""
    from aicad.actions import catalog_item
    from aicad.profile import active_profile as Profile

    assert "unverified" in catalog_item(tie("HT_T18R"), Profile())["source"]
    assert "assumed: no drawing of these heads" in catalog_item(clip("HT_157_04130"), Profile())["source"]
    pbm = clip("HT_151_00229").tie_max  # fix A's re-review m6: its G from its colour variants' own datasheets
    assert pbm.value == 5.0 and pbm.source is cd.HT_PBM_SHEETS and pbm.source.kind == "maker"
    assert "151-00228" in pbm.source.title and "unverified" not in (pbm.source.note or "")
    assert "151-00228" in catalog_item(clip("HT_151_00229"), Profile())["source"]


def test_a_fir_tree_is_known_by_its_data_not_its_name():
    """A push mount that grips its hole's wall (a fir tree: HT 157-00169 says it fits a blind hole) says so as data:
    the catalogue's fir trees, and a row of your own with grips_wall=True, take a blind hole in a deep wall; a row
    named "fir tree" without it is a mount that snaps behind a panel."""
    from aicad.kits.wiring import clip_rules as clr

    assert {n for n, c in CLIPS.items() if c.grips_wall} == {"HT_157_04130", "HT_156_00235"}
    assert set(clr.FIR_TREES) == {"HT_157_04130", "HT_156_00235"}
    args = {"family": "push", "hole": (6 * mm, 7 * mm), "panel": (1 * mm, 3 * mm), "width": 12 * mm, "height": 6 * mm}
    tree = ClipSpec(name="MINE", grips_wall=True, **args)
    assert "blind" in clr.mount_plan(tree, None, None, "cnc", 40.0).words
    named = ClipSpec(name="MY FIR TREE", **args)
    assert clr.mount_plan(named, None, None, "cnc", 40.0).refused is not None
    assert tree.extra()["grips_wall"].startswith("grips its hole's wall")
    with pytest.raises(PartError, match=r"ClipSpec MINE: grips_wall is for a push mount"):
        ClipSpec(name="MINE", family="edge", edge=(1 * mm, 3 * mm), width=13 * mm, height=10 * mm, grips_wall=True)


def test_the_mount_and_drawing_numbers_name_their_sources():
    """T3 m4: the floor under a tie slot's channel, an edge clip's jaws, a face's print-direction threshold and the
    tapped depth are each a Factor on a labelled source, not a bare literal."""
    from aicad.kits.wiring import clip_rules as clr

    for f in (clr.UNDER_CHANNEL, cd.EDGE_JAWS, clr.UPRIGHT, clr.ON_BED):
        assert f.source.kind == "typical" and f.source.note.startswith("assumed:"), f
    assert (clr.UNDER_CHANNEL.value, cd.EDGE_JAWS.value, clr.UPRIGHT.value, clr.ON_BED.value) == (1.0, 3.0, 0.7, 0.99)
    assert clr.TAP_DEPTH.value == 2.0 and clr.TAP_DEPTH.source is clr.NORD_LOCK
