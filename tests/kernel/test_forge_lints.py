"""The forging process: `[forge]` in the profile and the forging lints (`aicad.kits.forge.kernel.forge_lints`) on
fixtures with answers by hand: a block 60 x 40 x 20 forged between two dies drawn apart along z."""
import pytest

from aicad import Box, Datum, Extrude, Fillet, Holes, Part, Sketch, build, deg, mm
from aicad.kits.formed import Mould
from aicad.profile import Profile

FORGE = Profile(process="forge", material="steel")


def codes(part, code, profile=FORGE):
    result = build(part, profile)
    assert result.built is not None, [d.message for d in result.diagnostics]
    return [d for d in result.diagnostics if d.code == code]


class Drafted(Part):
    """Every side drafted 5deg, wider at its foot: the lower die is flat and the parting line runs round the foot."""

    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=5 * deg)


class Rounded(Drafted):
    def build(self):
        super().build()
        self.round = Fillet(3 * mm, edges_of=self.block.end)


class Upright(Part):
    def build(self):
        self.block = Box(60 * mm, 40 * mm, 20 * mm)


class Milled(Upright):
    def build(self):
        super().build()
        self.machined(self.block.left, self.block.right, self.block.front, self.block.back, self.block.top)


class Ribbed(Part):
    """A rib 4mm wide at its foot on a drafted plate, `high` over it."""

    high = 25

    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm, taper=5 * deg)
        self.rib = Extrude(Sketch.rect(6 * mm, 30 * mm).at(0 * mm, 0 * mm, 10 * mm), self.high * mm, taper=3 * deg)


class Low(Ribbed):
    high = 6


class Bored(Rounded):
    """A cross hole no die forms, as a cut; and the same drilled, as `Holes`."""

    def build(self):
        super().build()
        self.cross_at = Datum.frame(at=(40 * mm, 0 * mm, 10 * mm), normal="+x")
        self.cross = Extrude(Sketch.circle(4 * mm).on(self.cross_at), 80 * mm, cut=True)


class Drilled(Rounded):
    def build(self):
        super().build()
        self.holes = Holes(6.6 * mm).through(self.block.end)


def test_a_drafted_and_rounded_forging_has_no_finding():
    found = [d for d in build(Rounded(), FORGE).diagnostics if d.code.startswith("forge-")]
    # its four upright corners are sharp: one die forms the two sides of each
    assert {d.code for d in found} <= {"forge-outside-corner"}


def test_draft():
    [d] = codes(Upright(), "forge-draft")
    assert d.measured.startswith("0") and "[forge] draft 3deg" in d.message
    assert codes(Drafted(), "forge-draft") == [] and codes(Milled(), "forge-draft") == []


def test_outside_corners_but_the_parting_line():
    found = codes(Drafted(), "forge-outside-corner")
    assert found and all("a sharp outside corner" in d.message for d in found)
    # the foot faces the lower die and the sides the upper one: the edge between them is the parting line
    assert not any("block.bottom" in d.message for d in found)
    assert codes(Milled(), "forge-outside-corner") == []


def test_inside_corner():
    assert codes(Ribbed(), "forge-inside-corner")
    assert codes(Drafted(), "forge-inside-corner") == []


def test_rib():
    [d] = codes(Ribbed(), "forge-rib")
    assert "25mm high" in d.message and d.expected == "<= 4 x"
    assert codes(Low(), "forge-rib") == []


def test_what_no_die_forms():
    found = codes(Bored(), "forge-undercut")
    assert found and "cross" in found[0].message
    assert codes(Drilled(), "forge-undercut") == []  # drilled after


def test_dies_part_where_the_mould_says():
    class Split(Part):
        mould = Mould.two_plate((0, 0, 1), parting=10 * mm)

        def build(self):
            self.low = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=5 * deg)

    # below the parting the sides lean the wrong way for the lower die
    assert codes(Split(), "forge-undercut")


@pytest.mark.parametrize("part", [Milled, Drilled])
def test_the_blank_is_what_the_forge_delivers(part):
    from aicad.kits.formed.kernel.fab_blanks import blank_of
    from aicad.kernel.faces import volume

    node = build(part(), FORGE).built
    shape, grown, filled, skipped = blank_of(node, FORGE)
    finished = volume(node.local_body.shape)
    if part is Milled:  # four sides and the top 2mm proud
        assert (grown, filled, skipped) == (5, 0, []) and volume(shape) == pytest.approx(64 * 44 * 22, rel=1e-6)
    else:
        assert (filled, skipped) == (1, []) and volume(shape) == pytest.approx(finished + 3.14159 * 3.3**2 * 20, rel=0.02)
