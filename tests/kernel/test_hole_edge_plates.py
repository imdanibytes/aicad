"""The `hole-edge` lint on a plate's cut holes (`kernel.hole_edge.plate_holes`, the loads-from-the-model spec's
section D, chair findings 6): a round hole through a plate that no `Holes` feature lists (cut by a `Tool`, as the
chair's pivot tabs' pin holes are) is an info where its centre lies under 1.2·d0 from the plate's outline (EN 1993-1-8
Table 3.3); a Holes feature's hole is read by its own rule, once; a blind hole, a thick block's bore, a bought part's
hole are not read; an allow on the Cut silences it. Each against the distance written out."""
import pytest

from aicad import Assembly, Box, Cut, Cylinder, Holes, Length, Part, Tool, build, mm
from aicad.profile import Profile


class Plate(Part):
    """A 40 x 30 plate `t` thick, its bottom at z 0 (its edges at x +-20, y +-15)."""

    process = "cnc"
    material = "steel"
    t: Length = 5 * mm

    def build(self):
        self.body = Box(40 * mm, 30 * mm, self.t)


class Room(Tool):
    """A pin's Ø`d` room at (`x`, `y`) from z -10 for `depth`."""

    x: Length = 0 * mm
    y: Length = 0 * mm
    d: Length = 8.4 * mm
    depth: Length = 40 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, self.depth).at(self.x, self.y, -10 * mm)


class Tabbed(Assembly):
    x: Length = 0 * mm
    y: Length = 0 * mm
    t: Length = 5 * mm
    depth: Length = 40 * mm

    def build(self):
        self.plate = Plate(t=self.t)
        self.room = Room(x=self.x, y=self.y, depth=self.depth)
        self.hole = Cut(self.plate, by=self.room)


def _found(asm, profile=None):
    return [d for d in build(asm, profile or Profile()).diagnostics if d.code == "hole-edge"]


def test_a_tool_cut_hole_near_the_edge_is_an_info_at_its_centres_distance():
    # Ø8.4 at x 13: its centre 20 - 13 = 7mm from the edge, under 1.2 x 8.4 = 10.08mm; 7 - 4.2 = 2.8mm of material
    found = _found(Tabbed(x=13 * mm))
    assert [(d.level, d.measured, d.expected) for d in found] == [("info", "7.00mm", ">= 10.08mm")], \
        [d.message for d in found]
    assert "2.80mm of material" in found[0].message and "EN 1993-1-8 Table 3.3" in found[0].message
    assert "Holes feature" in found[0].message and found[0].path == "tabbed.plate"


def test_at_or_past_1_2_d0_it_reads_nothing():
    assert _found(Tabbed(x=9.8 * mm)) == []  # 10.2mm in
    assert _found(Tabbed()) == []  # the middle: 15mm to the long edges


def test_the_least_distance_round_it_is_read():
    # at (0, 7): 15 - 7 = 8mm to the long edge, 20mm to the ends
    assert [d.measured for d in _found(Tabbed(y=7 * mm))] == ["8.00mm"]


def test_a_blind_hole_is_not_a_plates():
    # the room stops 2mm into the 5mm plate (from z -10, 12mm long): no hole through it
    assert _found(Tabbed(x=13 * mm, depth=12 * mm)) == []


def test_a_thick_blocks_bore_is_not_a_plates():
    # 20mm thick against Ø8.4: more than 2·d0 (16.8mm)
    assert _found(Tabbed(x=13 * mm, t=20 * mm)) == []
    assert len(_found(Tabbed(x=13 * mm, t=16 * mm))) == 1  # under it: read


def test_a_bought_parts_cut_hole_is_not_read():
    class Bought(Tabbed):
        def build(self):
            super().build()
            self.plate.process = "none"

    assert _found(Bought(x=13 * mm)) == []


def test_a_holes_features_hole_is_read_once_by_its_own_rule():
    class Drilled(Plate):
        def build(self):
            super().build()
            self.holes = Holes(8.4 * mm, at=[(13 * mm, 0 * mm)]).through(self.body.top)

    assert _found(Drilled()) == []  # a plain diameter: no fastener's edge distance, and not read again as a plate's

    class Clear(Plate):
        def build(self):
            super().build()
            from aicad import M8, hole

            self.holes = Holes(hole.clearance(M8), at=[(13 * mm, 0 * mm)]).through(self.body.top)

    found = _found(Clear())
    assert len(found) == 1 and "self.holes" in found[0].message, [d.message for d in found]


def test_an_allow_on_the_cut_silences_it():
    class Allowed(Tabbed):
        def build(self):
            super().build()
            self.allow("hole-edge", on=self.hole, reason="welded foot")

    found = _found(Allowed(x=13 * mm))
    assert found and all(d.suppressed_reason == "welded foot" for d in found)


@pytest.mark.parametrize("process", ["fdm", "sls", "cast", "cut"])  # "cut": a laser-cut plate, a welded tab
def test_the_other_made_processes_read_it(process):
    class Made(Tabbed):
        def build(self):
            super().build()
            self.plate.process = process

    assert len(_found(Made(x=13 * mm))) == 1
