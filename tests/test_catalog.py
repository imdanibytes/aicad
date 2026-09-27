"""Catalog data, clearance/fit helpers, hardware params, and typed ports."""
import pytest

from aicad import Box, Holes, Part, evaluate, mm
from aicad.catalog import (
    BEARING_608,
    M3,
    M3_HEATSET,
    M4,
    M4_HEATSET,
    M5,
    Bolt,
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


def test_m3_clearance_without_profile():
    assert clearance(M3, "close") == 3.2 * mm
    assert clearance(M3, "normal") == 3.4 * mm
    assert clearance(M3, "loose") == 3.6 * mm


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
