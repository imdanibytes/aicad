"""R3 Task 9 step 2: the catalogue entries HTMCNC needs (examples/htmcnc/ASSUMPTIONS.md): the hobby 2028 corner
bracket (its BOM's "Corner Bracket 28x20x28mm", a spec of its own outside BRACKETS: its leg is longer than its profile
is wide, so its hole is not at half the leg) and the Makita's 6mm collet (the 6mm shaft its builder measured with)."""
import dataclasses

import pytest

from aicad import M5, Assembly, build, deg, joint, mm, no_interference, screw_fits
from aicad.kernel.evaluate import port_frame
from aicad.kits.cnc import Bracket, EndMill, Extrusion, Spindle, TNut
from aicad.parts import PartError
from aicad.kits.cnc import frame_data as fd
from aicad.kits.cnc import tool_data as td


def test_the_2028_brackets_envelope_is_its_listings_and_its_unknowns_are_labelled():
    b = fd.BRACKET_2028
    assert (b.leg.value, b.width.value, b.thickness.value, b.hole_d.value) == (28, 20, 4, 5.5)
    assert b.slot.value == 6 and b.screw is M5 and b.holes == 1
    assert b.leg.source is fd.LISTINGS_2028 and b.width.source is fd.LISTINGS_2028
    assert b.thickness.source is fd.BRACKET_2028_TYPICAL and b.hole_d.source is fd.BRACKET_2028_TYPICAL
    for s in (fd.BRACKET_2028_TYPICAL, fd.BRACKET_2028_RATING):  # no listing publishes them: labelled assumed
        assert s.kind == "typical" and s.note.startswith("assumed:"), s
    assert fd.LISTINGS_2028.url.startswith("https://") and "28x28x20" in fd.LISTINGS_2028.where


def test_the_2028_brackets_rating_is_misumis_by_analogy_and_says_so():
    b = fd.BRACKET_2028
    assert b.allowable.value == pytest.approx(fd.HBLFSN5.allowable.value)
    assert b.allowable.source is fd.BRACKET_2028_RATING and "by analogy" in b.extra()["allowable"]


def test_the_2028_brackets_hole_is_on_a_20_series_slot_not_half_its_leg():
    b = fd.BRACKET_2028
    assert b.hole_at.value == pytest.approx(10) and b.hole_at.source is fd.BRACKET_2028_TYPICAL
    assert b.part == "Bracket(spec=frame_data.BRACKET_2028)" and Bracket(spec=b).spec is b


def test_the_brackets_table_is_unchanged():
    """Additive only: the 2028 is a spec of its own; BRACKETS keeps the five Misumi brackets, each hole at half its
    leg (tests/parts/test_r1_frame.py's rule)."""
    assert list(fd.BRACKETS) == ["HBLFSN5", "HBLFSSW5", "HBLTH5", "HBLFSN6", "HBLSP6"]
    with pytest.raises(PartError):
        fd.bracket("BRACKET_2028")


def _inside_corner(profile: str):
    """The 2028 at the origin in an inside corner of two `profile`s along y (tests/parts/test_r1_frame.py's layout):
    one under leg a (its top at z 0, its -x edge at x 0), one behind leg b (its +x face at x 0, its bottom at z 0), a
    T-nut in the slot nearest each leg's corner, an M5x10 through each leg into it."""
    beam = fd.extrusion(profile)
    w, h, n = beam.w, beam.h, round(beam.h.value / beam.grid.value)

    class InsideCorner(Assembly):
        def build(self):
            self.bracket = Bracket(spec=fd.BRACKET_2028)
            self.under = Extrusion(profile, length=100 * mm).at(w / 2, -50 * mm, -h / 2, axis="+y")
            self.behind = Extrusion(profile, length=100 * mm).at(-w / 2, -50 * mm, h / 2, axis="+y")
            self.nut_a, self.nut_b = TNut("HNTT5-5"), TNut("HNTT5-5")
            joint(self.under.slot_ny0, self.nut_a.slot, turn=90 * deg)
            joint(getattr(self.behind, f"slot_x{n - 1}"), self.nut_b.slot, turn=90 * deg)

        def checks(self):
            for holes, profile_part, nut in ((self.bracket.holes_a, self.under, self.nut_a),
                                             (self.bracket.holes_b, self.behind, self.nut_b)):
                yield no_interference(self.bracket, profile_part)
                yield screw_fits(M5, 10 * mm, through=holes, into=nut.thread)

    return InsideCorner()


@pytest.mark.parametrize("profile", [e.name for e in fd.EXTRUSIONS.values() if e.slot.value == 6])
def test_the_2028_brackets_holes_land_on_every_20_series_profiles_slots(profile):
    result = build(_inside_corner(profile))
    assert result.ok, [d.message for d in result.diagnostics]
    assert len(result.checks) == 4 and all(c.passed for c in result.checks), \
        [c.message for c in result.checks if not c.passed]


def test_the_6mm_router_collet_holds_6mm_only_and_cites_makita():
    c = td.collet("router_6mm")
    assert c.system == "router" and c.holds(6 * mm) and not c.holds(6.35 * mm) and not c.holds(5.9 * mm)
    assert c.range_min.source is td.MAKITA_6MM and td.MAKITA_6MM.kind == "maker" and "6mm" in td.MAKITA_6MM.where
    assert c.insert_min.source is td.BOSCH_INSERT and c.nut_d.source is td.NOSE_ASSUMED


def test_the_catalogue_makita_keeps_its_quarter_inch_collet():
    """A catalogue router seats only its own collet: the 6mm one goes in a Makita of your own."""
    assert td.MAKITA_RT0701C.collet == "ROUTER_1_4" and not td.seats(td.MAKITA_RT0701C, td.ROUTER_6MM)
    assert td.seats(dataclasses.replace(td.MAKITA_RT0701C, collet="ROUTER_6MM"), td.ROUTER_6MM)


PIN = td.EndMillSpec("PIN_6X45", 6 * mm, 6 * mm, 25 * mm, 45 * mm, 1)  # a plain 6mm rod, 45 long


def test_a_6mm_pin_in_the_6mm_collet_stands_25mm_out():
    assert td.stickout(PIN, td.ROUTER_6MM).value == pytest.approx(25)  # 45 less Bosch's 20mm least insertion


def test_a_6mm_makita_seats_the_pin_at_its_stickout():
    head = dataclasses.replace(td.MAKITA_RT0701C, collet="ROUTER_6MM")

    class Seated(Assembly):
        def build(self):
            self.spindle = Spindle(spec=head, nose=40 * mm)
            self.cutter = EndMill(spec=PIN, collet="ROUTER_6MM")
            joint(self.spindle.nut, self.cutter.nut)

    result = build(Seated())
    assert result.ok, [d.message for d in result.diagnostics]
    tip = port_frame(result.built.children["cutter"], result.built.part.cutter.tip)
    assert tip.origin[2] == pytest.approx(-40 - 25, abs=1e-6)


def test_the_2028_reads_the_20_series_row_not_the_row_nearest_its_leg():
    """The coordinator's decision 2: a long-leg bracket states its series; series_of reads it, else its leg."""
    from aicad.structure import joint_springs as js

    b = fd.BRACKET_2028
    assert b.series == 20 and js.series_of(b.leg.value) == 30 and js.series_of(b.leg.value, b.series) == 20
    assert js.bracket(b.leg.value, 2, series=b.series).centre[4] == pytest.approx(js.bracket(20.0, 2).centre[4])
    assert js.bracket(20.0).centre == js.bracket(20.0, series=None).centre  # unchanged without a series
