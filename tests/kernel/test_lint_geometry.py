"""M2d final review, geometry: cuts on one target apply in recording order
(A1), a cut that leaves a closed void inside its target warns
`internal-void` (A2, friction 44), the no-effect message names the earlier
cut that already removed the region (A-m1), and the encapsulation refusal
of another assembly's meeting names the region by its path (A-m3).

Oracles are box arithmetic written in each docstring: a 100 x 100 x 20mm
slab (x, y -50..50, z 0..20)."""
import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad.core.boolean import Cut, Tool, meeting
from aicad.kernel.faces import bounds, volume_props

SLAB = 100 * 100 * 20


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


class Slab(Part):
    def build(self):
        self.box = Box(100 * mm, 100 * mm, 20 * mm)


class Sheet(Tool):
    """120 x 120 x 10mm: placed at z, removes everything of the slab above z."""

    def build(self):
        self.box = Box(120 * mm, 120 * mm, 10 * mm)


class Peg(Part):
    def build(self):
        self.box = Box(5 * mm, 5 * mm, 5 * mm)


# --- A1: cuts on one target in recording order ------------------------------------------------------------


class PegOnLaterCut(Assembly):
    """The reviewer's p2: c1 removes z >= 15, then c2 would remove z >= 18,
    which c1 already took; a peg placed on c2's face used to pull c2 ahead
    of c1, so c2 cut first and the peg floated at z = 18 over the slab's
    real top at 15. In recording order c2 removes nothing: refused."""

    def build(self):
        self.slab = Slab()
        self.big = Sheet().at(0 * mm, 0 * mm, 15 * mm)
        self.small = Sheet().at(0 * mm, 0 * mm, 18 * mm)
        self.c1 = Cut(self.slab, by=self.big)
        self.c2 = Cut(self.slab, by=self.small)
        self.peg = Peg().on(self.c2.cut_by("small"))


def test_a_placement_on_a_later_cut_does_not_pull_it_ahead_of_an_earlier_cut():
    result = build(PegOnLaterCut())
    assert not result.ok
    (err,) = [d for d in result.diagnostics if d.level == "error"]
    assert err.code == "no-effect"
    # A-m1: the tool overlapped the slab only where c1 had already cut
    assert err.message == ("peg_on_later_cut.c2 removes nothing from peg_on_later_cut.slab: "
                           "peg_on_later_cut.small overlaps it only where earlier cuts (peg_on_later_cut.c1) "
                           "already removed material"), err.message


class Pocket(Tool):
    """A 20 x 20 x 10mm pocket cutter centred on its origin's plane (z -5..5)."""

    def build(self):
        self.box = Box(20 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -5 * mm)


def test_a_tool_placed_on_an_earlier_cut_and_cut_after_it_stays_acyclic():
    class Chain(Assembly):
        def build(self):
            self.slab = Slab()
            self.big = Sheet().at(0 * mm, 0 * mm, 15 * mm)
            self.c1 = Cut(self.slab, by=self.big)
            self.cutter = Pocket().on(self.c1.cut_by("big"))
            self.c2 = Cut(self.slab, by=self.cutter)

    result = build(Chain())
    assert result.ok, str(result)
    slab = result.built.children["slab"].body.shape
    assert volume_props(slab).Mass() == pytest.approx(100 * 100 * 15 - 20 * 20 * 5, rel=1e-7)
    assert bounds(slab)[5] == pytest.approx(15, abs=1e-6)


def test_a_cycle_closed_by_the_recording_order_says_which_cut_to_record_first():
    """Round 2: a pocket cut by `cutter` (c0), then c1 lowering the top, then the cutter placed on c1's face: c0
    needs the cutter, the cutter needs c1, and c1 comes after c0 in recording order."""

    class Backwards(Assembly):
        def build(self):
            self.slab = Slab()
            self.cutter = Pocket()
            self.big = Sheet().at(0 * mm, 0 * mm, 15 * mm)
            self.c0 = Cut(self.slab, by=self.cutter)
            self.c1 = Cut(self.slab, by=self.big)
            self.cutter.on(self.c1.cut_by("big"))

    result = build(Backwards())
    (err,) = [d for d in result.diagnostics if d.level == "error"]
    assert err.code == "joint-cycle"
    assert err.message.startswith("placement cycle: "), err.message
    assert err.message.endswith("; cuts on one target apply in recording order: record backwards.c1 before "
                                "backwards.c0"), err.message


# --- A2: internal-void ---------------------------------------------------------------------------------


class Screw(Tool):
    """3 x 3 x 10mm."""

    def build(self):
        self.box = Box(3 * mm, 3 * mm, 10 * mm)


class Hidden(Assembly):
    """The reviewer's p6: the screw at z 5..15, wholly inside the 0..20 slab:
    a 3 x 3 x 10 = 90mm³ void no face reaches. `allowed` accepts it on the cut."""

    allowed = False

    def build(self):
        self.slab = Slab()
        self.screw = Screw().at(0 * mm, 0 * mm, 5 * mm)
        self.c = Cut(self.slab, by=self.screw)
        if self.allowed:
            self.allow("internal-void", reason="a sealed magnet cavity", on=self.c)


def test_a_tool_wholly_inside_its_target_warns_internal_void():
    result = build(Hidden())
    assert result.ok, str(result)
    (d,) = of(result, "internal-void")
    assert d.level == "warning" and d.path == "hidden.c"
    assert d.measured.value == pytest.approx(90, rel=1e-6)
    assert d.location == pytest.approx((0, 0, 10), abs=1e-6)
    assert "closed void of 90mm³ inside hidden.slab" in d.message and "hidden.screw" in d.message


def test_internal_void_is_allowed_on_the_cut():
    class Allowed(Hidden):
        allowed = True

    result = build(Allowed())
    (d,) = of(result, "internal-void")
    assert d.suppressed_reason == "a sealed magnet cavity"
    assert not of(result, "unused-allow")


def test_internal_void_is_allowed_on_the_part_the_cut_cuts():
    # round 2: like load-unstated's ends (B4), the cut's target covers it from the assembly
    class OnSlab(Hidden):
        def build(self):
            super().build()
            self.allow("internal-void", reason="a sealed magnet cavity", on=self.slab)

    result = build(OnSlab())
    (d,) = of(result, "internal-void")
    assert d.suppressed_reason == "a sealed magnet cavity"
    assert not of(result, "unused-allow")


def test_a_multi_tool_cut_names_only_the_tool_inside():
    """Round 2: one cut by a screw wholly inside (x 18.5..21.5, z 5..15) and a through drill at x = 0: only the
    screw is named, with a verb that agrees."""

    class Drill(Tool):
        def build(self):
            self.box = Box(3 * mm, 3 * mm, 30 * mm)

    class Mixed(Assembly):
        def build(self):
            self.slab = Slab()
            self.screw = Screw().at(20 * mm, 0 * mm, 5 * mm)
            self.drill = Drill().at(0 * mm, 0 * mm, -5 * mm)
            self.c = Cut(self.slab, by=[self.screw, self.drill])

    (d,) = of(build(Mixed()), "internal-void")
    assert ": mixed.screw lies wholly inside it, so nothing reaches the space it removed" in d.message, d.message
    assert "mixed.drill" not in d.message


@pytest.mark.parametrize("z, height, what", [(-5, 30, "a through hole"), (12, 10, "a pocket from the top")])
def test_a_through_hole_or_a_pocket_does_not_warn_internal_void(z, height, what):
    class Drill(Tool):
        def build(self):
            self.box = Box(3 * mm, 3 * mm, height * mm)

    class Open(Assembly):
        def build(self):
            self.slab = Slab()
            self.drill = Drill().at(0 * mm, 0 * mm, z * mm)
            self.c = Cut(self.slab, by=self.drill)

    result = build(Open())
    assert result.ok, str(result)
    assert not of(result, "internal-void"), what


def test_a_second_cut_that_opens_the_void_clears_it():
    """The screw's void, then a 3 x 3 drill from the top down to z = 12 that
    reaches it: the slab is back to one shell."""

    class Drill(Tool):
        def build(self):
            self.box = Box(3 * mm, 3 * mm, 10 * mm)

    class Opened(Assembly):
        def build(self):
            self.slab = Slab()
            self.screw = Screw().at(0 * mm, 0 * mm, 5 * mm)
            self.drill = Drill().at(0 * mm, 0 * mm, 12 * mm)
            self.c = Cut(self.slab, by=self.screw)
            self.d = Cut(self.slab, by=self.drill)

    result = build(Opened())
    assert result.ok, str(result)
    assert not of(result, "internal-void")


# --- A-m3: the encapsulation refusal names the region by its path ---------------------------------------


def test_cutting_by_a_sub_assemblys_meeting_names_the_region_path():
    class Sub(Assembly):
        def build(self):
            self.slab = Slab()
            self.other = Slab().at(90 * mm, 0 * mm, 0 * mm)
            self.m = meeting(self.slab, self.other)

    class Top(Assembly):
        def build(self):
            self.sub = Sub()
            self.peg = Peg()
            self.c = Cut(self.peg, by=self.sub.m)

    result = build(Top())
    (err,) = [d for d in result.diagnostics if d.level == "error"]
    assert err.code == "encapsulation"
    assert err.message == ("Cut takes regions of top's own meetings; top.sub.m is a region of top.sub's meeting: "
                           "put the Cut in sub's build()"), err.message
