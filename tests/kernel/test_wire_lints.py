"""The wire-EDM process: `[wire]` in the profile and the wire lints (`aicad.kits.cut.kernel.wire_lints`) on fixtures with
answers by hand: a plate 30 x 20 x 4 and what is cut in it; the wire is 0.25mm, its kerf 0.3mm."""
import pytest

from aicad import Box, Cylinder, Extrude, Fillet, Holes, Part, Sketch, build, mm
from aicad.profile import Profile

WIRE = Profile(process="wire", material="stainless_316")


def codes(part, code=None, profile=WIRE):
    result = build(part, profile)
    assert result.built is not None, [d.message for d in result.diagnostics]
    return [d for d in result.diagnostics if (d.code == code if code else d.code.startswith("wire-") and d.level != "info")]


class Plate(Part):
    def build(self):
        self.plate = Box(30 * mm, 20 * mm, 4 * mm)


class Windowed(Plate):
    """A closed window `size` across, its corners sharp."""

    size = 6

    def build(self):
        super().build()
        self.window = Extrude(Sketch.rect(12 * mm, self.size * mm).on(self.plate.top), 4 * mm, cut=True)


class Thin(Windowed):
    size = 0.8


class Pocketed(Plate):
    def build(self):
        super().build()
        self.pocket = Extrude(Sketch.rect(12 * mm, 6 * mm).on(self.plate.top), 2 * mm, cut=True)


class Slotted(Plate):
    """A slot 0.2mm wide, open at the plate's edge."""

    def build(self):
        super().build()
        self.slot = Extrude(Sketch.rect(20 * mm, 0.2 * mm).at(10 * mm, 0 * mm, 4 * mm), 4 * mm, cut=True)


class Drilled(Plate):
    def build(self):
        super().build()
        self.holes = Holes(1.7 * mm).through(self.plate.top)


class Domed(Plate):
    """Its top edges rounded: the four corners between the rounds curve both ways."""

    def build(self):
        super().build()
        self.corner = Fillet(4 * mm, edges_between=(self.plate.right, self.plate.back))
        self.round = Fillet(2 * mm, edges_of=self.plate.top)


class TurnedWithASlot(Part):
    """A turned bar, its slot wire cut after."""

    process = "turn"

    def build(self):
        self.bar = Cylinder(10 * mm, 20 * mm)
        self.slot = Extrude(Sketch.rect(4 * mm, 30 * mm).at(0 * mm, 0 * mm, 20 * mm), 8 * mm, cut=True)
        self.machined(self.slot, by="wire")


def test_a_plate_and_a_through_hole_are_cut():
    assert codes(Plate()) == [] and codes(Drilled()) == []
    [d] = codes(Drilled(), "wire-stock")
    assert "1 closed inside profile," in d.message


def test_a_blind_pocket_is_not():
    [d] = codes(Pocketed(), "wire-path")
    assert "pocket" in d.message and d.level == "error"
    assert codes(Windowed(), "wire-path") == []


def test_a_face_curved_both_ways_has_no_straight_line():
    assert codes(Domed(), "wire-path")


def test_the_wire_leaves_a_radius():
    found = codes(Windowed(), "wire-corner")
    assert found and all("r 0.15mm" in d.message for d in found)

    class Eased(Windowed):
        def build(self):
            super().build()
            for i, (a, b) in enumerate((("+u", "+v"), ("+v", "-u"), ("-u", "-v"), ("-v", "+u"))):
                setattr(self, f"ease_{i}", Fillet(0.15 * mm, edges_between=(self.window.side[a], self.window.side[b])))

    assert codes(Eased(), "wire-corner") == []


@pytest.mark.parametrize("part, measured", [(Slotted, 0.2), (Thin, 0.8)])
def test_the_wire_and_its_start_hole_need_room(part, measured):
    found = codes(part(), "wire-narrow")
    assert found and min(float(d.measured.removesuffix("mm")) for d in found) == pytest.approx(measured, abs=2e-3)
    assert codes(Windowed(), "wire-narrow") == []


def test_a_step_reads_its_own_faces():
    assert codes(TurnedWithASlot(), "wire-path") == []
    corner = codes(TurnedWithASlot(), "wire-corner")
    assert corner and all("slot" in d.message for d in corner)
    [stock] = codes(TurnedWithASlot(), "wire-stock")
    assert "no closed inside profile" in stock.message


def test_the_pack_has_its_profile(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.cut.kernel.fab_wire import pack

    result = build(Drilled(), WIRE)
    text, listed, gaps = pack(result.built, bom_build(result, WIRE), tmp_path, WIRE)
    assert listed and gaps == [] and "kerf 0.3mm" in text
    assert [p.suffix for p in (tmp_path / "wire").iterdir()] == [".dxf"]
