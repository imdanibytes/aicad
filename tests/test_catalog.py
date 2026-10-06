"""Catalog data, clearance/fit helpers, hardware params, and typed ports."""
import json

import pytest

from aicad import Box, Holes, Part, build, evaluate, mm
from aicad.catalog import (
    BEARING_608,
    M2_5,
    M2_5_HEATSET,
    M3,
    M3_HEATSET,
    M4,
    M4_HEATSET,
    M5,
    M6,
    UNC1_4_20,
    UNC3_8_16,
    UNC6_32,
    Bolt,
    CatalogError,
    Insert,
    clearance,
    fit,
    insert_hole,
    lookup,
)
from aicad.core.graph import ModelError
from aicad.core.part import ParamError, mate
from aicad.core.units import UnitError
from aicad.kernel.faces import bounds
from aicad.profile import Profile


def test_m3_clearance_outside_build_uses_the_default_profile():
    allowance = Profile().fits["clearance"]
    assert clearance(M3, "close") == 3.2 * mm + allowance
    assert clearance(M3, "normal") == 3.4 * mm + allowance
    assert clearance(M3, "loose") == 3.6 * mm + allowance
    assert clearance(M3) == clearance(M3, profile=Profile())


def test_fit_outside_build_uses_the_default_profile():
    assert fit(BEARING_608, "clearance") == fit(BEARING_608, "clearance", Profile())


def test_build_makes_its_profile_the_catalog_default():
    profile = Profile(fits={"clearance": 0.5 * mm, "close": 0.2 * mm, "press": -0.2 * mm})
    result = build(Bracket(), profile)
    assert result.ok, result
    (wall,) = result.built.faces(result.built.part.mount.wall)
    lo = bounds(wall.face)
    assert lo[3] - lo[0] == pytest.approx(3.4 + 0.5)
    # ...only for the run: outside build() the default is back.
    assert clearance(M3) == 3.4 * mm + Profile().fits["clearance"]


def test_the_active_profile_covers_checks_too():
    seen = []

    class Probe(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            seen.append(("build", fit(BEARING_608, "close")))

        def checks(self):
            seen.append(("checks", fit(BEARING_608, "close")))
            return ()

    profile = Profile(fits={"clearance": 0.5 * mm, "close": 0.2 * mm, "press": -0.2 * mm})
    build(Probe(), profile)
    assert seen == [("build", 22.2 * mm), ("checks", 22.2 * mm)]


def test_m3_clearance_with_profile_adds_the_printing_allowance():
    profile = Profile()
    assert clearance(M3, "close", profile) == 3.2 * mm + profile.fits["clearance"]
    assert clearance(M3, "normal", profile) == 3.4 * mm + profile.fits["clearance"]
    assert clearance(M3, "loose", profile) == 3.6 * mm + profile.fits["clearance"]


def test_insert_hole_defaults_to_the_catalog_value_unchanged():
    diameter, depth = insert_hole(M3_HEATSET)
    assert diameter == 4.0 * mm
    assert depth == 5.7 * mm


def test_insert_hole_adds_an_explicit_allowance():
    diameter, depth = insert_hole(M4_HEATSET, allowance=0.2 * mm)
    assert diameter == 5.6 * mm + 0.2 * mm
    assert depth == 8.1 * mm


def test_insert_hole_allowance_must_be_a_length():
    with pytest.raises(UnitError):
        insert_hole(M3_HEATSET, allowance=0.2)


def test_bearing_press_and_clearance_fit():
    profile = Profile()
    assert fit(BEARING_608, "press") == 22 * mm + Profile().fits["press"]
    assert fit(BEARING_608, "clearance", profile) == 22 * mm + profile.fits["clearance"]
    assert fit(BEARING_608, "close", profile) == 22 * mm + profile.fits["close"]


def test_lookup_matches_name_and_kind_case_insensitively():
    assert M3 in lookup("m3")
    assert M4 not in lookup("m3")
    assert M3_HEATSET in lookup("m3 heat")
    assert BEARING_608 in lookup("bearing")
    assert BEARING_608 in lookup("BEARING_608")


class Bracket(Part):
    bolt: Bolt = M3

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.mount = Holes(clearance(self.bolt)).through(self.base.top)


def test_hardware_param_has_a_default():
    assert Bracket().bolt is M3
    assert Bracket().params()["bolt"] is M3


def test_hardware_param_can_be_overridden():
    assert Bracket(bolt=M4).bolt is M4


def test_hardware_param_wrong_kind_raises_param_error():
    with pytest.raises(ParamError, match=r"Bracket\.bolt: expected a Bolt like M3, got BEARING_608"):
        Bracket(bolt=BEARING_608)


def test_holes_with_clearance_builds_and_matches_wall_diameter():
    b = Bracket().record()
    built = evaluate(b)
    (wall,) = built.faces(b.mount.wall)
    lo = bounds(wall.face)
    diameter = lo[3] - lo[0]
    assert diameter == pytest.approx(clearance(M3).value)


class Labeled(Part):
    label: str = "x"
    count: int = 3
    bolt: Bolt = M3

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)


def test_plain_annotations_are_not_captured_as_params():
    part = Labeled()
    assert "label" not in part.params()
    assert "count" not in part.params()
    assert part.label == "x"
    assert part.count == 3


def test_plain_annotations_still_work_as_ordinary_class_attributes():
    part = Labeled(bolt=M4)
    assert part.label == "x"
    assert part.count == 3
    assert part.bolt is M4
    assert part.params() == {"bolt": M4}


def test_hardware_param_exports_from_top_level():
    from aicad import M3 as top_m3

    assert top_m3 is M3


class Plate(Part):
    bolt: Bolt = M3

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("mount", self.base.top, hardware=self.bolt)


def test_mismatched_hardware_on_mate_is_a_port_mismatch_error():
    class Assy(Part):
        def build(self):
            self.left = Plate(bolt=M3)
            self.board = Plate(bolt=M4)
            self.port("left_mount", self.left.mount)
            self.port("board_hole", self.board.mount)
            mate(self.left.mount, self.board.mount)

    with pytest.raises(ModelError) as exc:
        Assy().record()
    assert exc.value.code == "port-mismatch"
    assert str(exc.value) == "assy: assy.left.mount (M3) mated to assy.board.mount (M4)"


class Boss(Part):
    """A plate with an M3 heat-set insert port."""

    insert: object = M3_HEATSET

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("mount", self.base.top, hardware=type(self).insert)


def test_a_bolt_mates_with_the_insert_that_takes_it():
    class Assy(Part):
        def build(self):
            self.boss = Boss()
            self.lid = Plate(bolt=M3)
            mate(self.boss.mount, self.lid.mount)

    assert len(Assy().record().mates) == 1


def test_a_bolt_that_does_not_fit_the_insert_is_a_port_mismatch_naming_both():
    class Assy(Part):
        def build(self):
            self.boss = Boss()
            self.lid = Plate(bolt=M4)
            mate(self.boss.mount, self.lid.mount)

    with pytest.raises(ModelError) as exc:
        Assy().record()
    assert exc.value.code == "port-mismatch"
    assert str(exc.value) == "assy: assy.boss.mount (M3_HEATSET, for M3) mated to assy.lid.mount (M4)"


def test_two_inserts_for_different_bolts_mismatch():
    class M4Boss(Boss):
        insert = M4_HEATSET

    class Assy(Part):
        def build(self):
            self.a, self.b = Boss(), M4Boss()
            mate(self.a.mount, self.b.mount)

    with pytest.raises(ModelError, match=r"\(M3_HEATSET, for M3\) mated to .* \(M4_HEATSET, for M4\)"):
        Assy().record()


def test_matching_hardware_mates_fine():
    class Assy(Part):
        def build(self):
            self.left = Plate(bolt=M3)
            self.right = Plate(bolt=M3)
            mate(self.left.mount, self.right.mount)

    assy = Assy().record()
    assert len(assy.mates) == 1


def test_forwarded_port_carries_the_forwarded_hardware():
    class Wrapper(Part):
        def build(self):
            self.plate = Plate(bolt=M4)
            self.port("mount", self.plate.mount)

    wrapper = Wrapper().record()
    assert wrapper.ports["mount"].hardware is M4


class Bare(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("mount", self.base.top)


def test_mate_is_allowed_when_only_one_port_declares_hardware():
    class Assy(Part):
        def build(self):
            self.left = Plate(bolt=M3)
            self.right = Bare()
            mate(self.left.mount, self.right.mount)

    assy = Assy().record()
    assert len(assy.mates) == 1


def test_forwarded_port_hardware_can_be_overridden():
    class Wrapper(Part):
        def build(self):
            self.plate = Plate(bolt=M4)
            self.port("mount", self.plate.mount, hardware=M5)

    wrapper = Wrapper().record()
    assert wrapper.ports["mount"].hardware is M5


@pytest.mark.parametrize("query, expected", [
    ("nut", [M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16]),
    ("screw", [M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16]),
    ("bolt", [M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16]),
    ("6-32", [UNC6_32]),
    ("#6-32", [UNC6_32]),
    ("UNC6_32", [UNC6_32]),
    ("1/4-20", [UNC1_4_20]),
    ("UNC1_4_20", [UNC1_4_20]),
    ("3/8-16", [UNC3_8_16]),
    ("m4 nut", [M4]),
    ("insert", [M2_5_HEATSET, M3_HEATSET, M4_HEATSET]),
    ("heat-set", [M2_5_HEATSET, M3_HEATSET, M4_HEATSET]),
    ("m2.5", [M2_5, M2_5_HEATSET]),
    ("M2_5", [M2_5, M2_5_HEATSET]),
    ("bearing", [BEARING_608]),
])
def test_lookup_finds_items_by_their_aliases(query, expected):
    assert lookup(query) == expected


def test_catalog_items_have_a_compact_repr():
    assert repr(M3) == "Bolt(M3)"
    assert repr(M3_HEATSET) == "Insert(M3_HEATSET)"
    assert repr(BEARING_608) == "Bearing(BEARING_608)"
    assert repr([M3]) == "[Bolt(M3)]"


# --- M2.5, and a bolt of your own (M2d Task 6, round 1 revisions) ------------------------------------


def test_m2_5_is_in_the_catalog():
    import aicad

    assert (M2_5.d, M2_5.head_d, M2_5.head_h, M2_5.nut_af, M2_5.nut_h) == (
        2.5 * mm, 4.5 * mm, 2.5 * mm, 5.0 * mm, 2.0 * mm)  # ISO 4762, ISO 4032
    allowance = Profile().fits["clearance"]
    assert clearance(M2_5, "close") == 2.7 * mm + allowance  # ISO 273
    assert clearance(M2_5) == 2.9 * mm + allowance
    assert clearance(M2_5, "loose") == 3.1 * mm + allowance
    assert M2_5_HEATSET.bolt is M2_5 and insert_hole(M2_5_HEATSET) == (3.5 * mm, 4.0 * mm)
    assert aicad.M2_5 is M2_5 and aicad.M2_5_HEATSET is M2_5_HEATSET


def test_the_6_32_wall_plate_screw_is_in_the_catalog(capsys):
    # M2e Task 6: #6-32 UNC, the oval-head screw of US wall plates (aicad.cards.nema_wd6), ISO-style clearances
    import aicad
    from aicad.cli import main
    from aicad.core.units import inch

    assert UNC6_32.name == "6-32" and aicad.UNC6_32 is UNC6_32
    assert (UNC6_32.d, UNC6_32.head_d, UNC6_32.head_h) == (0.138 * inch, 0.279 * inch, 0.083 * inch)  # ASME B18.6.3
    assert (UNC6_32.nut_af, UNC6_32.nut_h) == (0.3125 * inch, 7 / 64 * inch)
    allowance = Profile().fits["clearance"]
    assert clearance(UNC6_32, "close") == 3.7 * mm + allowance  # ISO 273's M3.5, the metric size nearest #6
    assert clearance(UNC6_32) == 3.9 * mm + allowance
    assert clearance(UNC6_32, "loose") == 4.2 * mm + allowance
    for query in ("6-32", "#6-32", "UNC6_32", "unc6_32"):  # its name, the gauge mark, its import name
        assert main(["catalog", query]) == 0
        assert capsys.readouterr().out.splitlines()[0].startswith(
            "bolt 6-32 (from aicad import UNC6_32)  d=3.5052mm head_d=7.0866mm"), query
    assert main(["catalog", "6-32", "--json"]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["name"] == "6-32" and item["import"] == "UNC6_32"
    assert main(["catalog", "M3", "--json"]) == 0
    assert "import" not in json.loads(capsys.readouterr().out)["items"][0]  # a name that is its import name


def test_the_camera_screws_are_in_the_catalog(capsys):
    # M2e Task 7: 1/4-20 and 3/8-16 UNC, ISO 1222's camera screws (aicad.cards.iso_1222): ASME B18.3 socket heads,
    # ASME B18.2.2 nuts, ASME B18.2.8's close/normal/loose clearances
    import aicad
    from aicad.cli import main
    from aicad.core.units import inch

    assert (UNC1_4_20.name, UNC3_8_16.name) == ("1/4-20", "3/8-16")
    assert aicad.UNC1_4_20 is UNC1_4_20 and aicad.UNC3_8_16 is UNC3_8_16
    assert (UNC1_4_20.d, UNC1_4_20.head_d, UNC1_4_20.head_h) == (0.25 * inch, 0.375 * inch, 0.25 * inch)
    assert (UNC1_4_20.nut_af, UNC1_4_20.nut_h) == (7 / 16 * inch, 7 / 32 * inch)
    assert (UNC3_8_16.d, UNC3_8_16.head_d, UNC3_8_16.head_h) == (0.375 * inch, 0.5625 * inch, 0.375 * inch)
    assert (UNC3_8_16.nut_af, UNC3_8_16.nut_h) == (9 / 16 * inch, 21 / 64 * inch)
    allowance = Profile().fits["clearance"]
    assert [clearance(UNC1_4_20, f) for f in ("close", "normal", "loose")] == [
        0.266 * inch + allowance, 0.281 * inch + allowance, 0.297 * inch + allowance]
    assert [clearance(UNC3_8_16, f) for f in ("close", "normal", "loose")] == [
        0.391 * inch + allowance, 0.406 * inch + allowance, 0.422 * inch + allowance]
    for query, line in (("1/4-20", "bolt 1/4-20 (from aicad import UNC1_4_20)  d=6.35mm"),
                        ("UNC3_8_16", "bolt 3/8-16 (from aicad import UNC3_8_16)  d=9.525mm")):
        assert main(["catalog", query]) == 0
        assert capsys.readouterr().out.splitlines()[0].startswith(line), query


def test_clearance_takes_a_custom_bolts_own_clearances():
    m2 = Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2 * mm, nut_af=4 * mm, nut_h=1.6 * mm,
              clearances={"close": 2.2 * mm, "normal": 2.4 * mm, "loose": 2.6 * mm})
    assert clearance(m2, "close", Profile()) == 2.2 * mm + Profile().fits["clearance"]
    assert Insert(name="M2_HEATSET", bolt=m2, hole_d=3.2 * mm, depth=4 * mm).bolt is m2


def test_clearance_takes_a_custom_bolt_of_a_catalog_size():
    # a low-head M3: the holes are the catalog M3's
    low = Bolt(name="M3_LOW", d=3 * mm, head_d=5.5 * mm, head_h=1.65 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm)
    assert clearance(low, "normal") == clearance(M3, "normal")


def test_clearance_of_an_unknown_size_says_how_to_give_it():
    odd = Bolt(name="M7", d=7 * mm, head_d=11 * mm, head_h=7 * mm, nut_af=11 * mm, nut_h=5.5 * mm)
    with pytest.raises(CatalogError, match=r"no ISO 273 data for M7.*clearances=\{"):
        clearance(odd)


def test_a_custom_bolts_clearances_are_checked():
    with pytest.raises(CatalogError, match="clearances"):
        Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2 * mm, nut_af=4 * mm, nut_h=1.6 * mm,
             clearances={"snug": 2.2 * mm})
