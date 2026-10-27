"""The moulding process (the tire example): `[mould]` in the profile, `Mould` (two-plate and segmented), `Part.cored()`,
and the four moulding lints (`aicad.kernel.mould_lints`) on fixtures with answers by hand: a block 60 x 40 x 20 (x ±30,
y ±20, z 0..20) in a two-plate mould along +z, and a ring round z (r 80 to 100, z ±10, its outer corners chamfered)
in a segmented mould."""
import math

import pytest

from aicad import Box, Extrude, Mould, Part, Revolve, Sketch, Datum, build, deg, mm
from aicad.errors import AicadError
from aicad.profile import Profile, load_profile

MOULD = Profile(process="mould", material="tread_compound")


def codes(part, code, profile=MOULD):
    result = build(part, profile)
    return [d for d in result.diagnostics if d.code == code]


class Upright(Part):  # four upright walls: no draft
    def build(self):
        self.block = Box(60 * mm, 40 * mm, 20 * mm)


class Drafted(Part):  # every side drafted 2deg: none
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)


class Shallow(Part):  # 0.3deg: under [mould] draft's 0.5deg
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=0.3 * deg)


class Sideways(Upright):  # a two-plate mould drawn along +x: its x faces face the pull, its y and z faces stand
    mould = Mould.two_plate(pull="+x")


class Rib(Part):  # a drafted plate with a rib 0.8mm at its foot, drafted 1deg a side
    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        self.rib = Extrude(Sketch.rect(0.8 * mm, 30 * mm).at(0 * mm, 0 * mm, 10 * mm), 5 * mm, taper=1 * deg)


class Step(Part):  # a drafted boss on a drafted plate: a sharp inside corner all round its foot
    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        self.boss = Extrude(Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 10 * mm), 10 * mm, taper=2 * deg)


class Lip(Part):  # a drafted block with a pocket cut in under its top from +x: its roof hangs over its floor
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
        self.under = Extrude(Sketch.rect(30 * mm, 20 * mm).at(25 * mm, 0 * mm, 14 * mm), 8 * mm, cut=True)


class Ring(Part):
    """A ring round z, r 80 to 100 and z ±10, its outer corners chamfered 8 x 6 (from r 92): the bottom, top and
    inside within the split (r 92), the chamfers and the outer face beyond it."""

    mould = Mould.segmented(axis="+z", split=92 * mm, segments=None)

    def build(self):
        self.axial = Datum.axial("+z")
        pts = [(80, -10), (92, -10), (100, -4), (100, 4), (92, 10), (80, 10)]
        self.body = Revolve(Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts]).on(self.axial))


class CoredRing(Ring):  # its inside formed by a core (a bladder)
    def build(self):
        super().build()
        self.cored(self.body.side[5], core="bladder")


class SlottedRing(CoredRing):
    """A slot through the ring's outer face along z at angle 0, 4mm wide at its floor (r 95), its walls leaning
    `lean` deg out from the radial each way; in a mould of 12 segments (centred at 15deg, 45deg ...), so the slot is
    15deg off its segment's centre line."""

    mould = Mould.segmented(axis="+z", split=92 * mm, segments=12)
    lean = 18.0

    def build(self):
        super().build()
        a, top = 2.0, 106.0
        b = a + (top - 95) * math.tan(math.radians(self.lean))
        pts = [(95, -a), (top, -b), (top, b), (95, a)]
        self.slot = Extrude(Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts]).at(0 * mm, 0 * mm, 11 * mm),
                            22 * mm, cut=True)


# --- the profile and the Mould ------------------------------------------------------------------------------------


def test_mould_defaults_and_section(tmp_path):
    assert (MOULD.mould_min_wall, MOULD.mould_draft, MOULD.mould_fillet, MOULD.mould_pull) == (
        1 * mm, 0.5 * deg, 0.5 * mm, (0, 0, 1))
    f = tmp_path / "project.toml"
    f.write_text('[project]\nprocess = "mould"\n[mould]\nmin_wall = "2mm"\ndraft = "1deg"\nfillet = "1mm"\n'
                 'pull_direction = [0, 0, -1]\n')
    p = load_profile(f)
    assert (p.process, p.mould_min_wall, p.mould_draft, p.mould_fillet, p.mould_pull) == (
        "mould", 2 * mm, 1 * deg, 1 * mm, (0, 0, -1))


@pytest.mark.parametrize("text", ['draft = "40deg"', 'min_wall = "0mm"', 'fillet = "-1mm"', 'colour = "red"',
                                  'pull_direction = [0, 0, 0]'])
def test_mould_section_refuses_bad_values(tmp_path, text):
    f = tmp_path / "project.toml"
    f.write_text(f'[mould]\n{text}\n')
    with pytest.raises(AicadError) as err:
        load_profile(f)
    assert err.value.code == "bad-profile" and "mould." in str(err.value)


def test_rubber_compounds_and_cords_are_materials():
    from aicad.process import MATERIALS

    for name in ("tread_compound", "sidewall_compound", "apex_compound", "liner_compound", "skim_compound",
                 "polyester", "pa66"):
        assert 1.0 < MATERIALS[name] < 1.5, name


def test_two_plate_pieces():
    m = Mould.two_plate(pull="+z")
    assert m.piece((0, 0, 0), (0, 0, 1)) == (((0, 0, 1),), "the half drawn along the pull")
    assert m.piece((0, 0, 0), (0, 0, -1))[0] == ((0, 0, -1),)
    assert len(m.piece((0, 0, 0), (1, 0, 0))[0]) == 2  # upright: either half
    assert "two-plate" in m.describe() and "+z" in m.describe()


def test_segmented_pieces():
    m = Mould.segmented(axis="+z", split=90 * mm, segments=4)  # segments centred at 45, 135, 225 and 315deg
    ways, name = m.piece((100, 1, 0), (1, 0, 0))
    assert name == "a tread segment"
    assert ways[0] == pytest.approx((math.cos(math.pi / 4), math.sin(math.pi / 4), 0))
    ways, _ = m.piece((100, -1, 0), (1, 0, 0))
    assert ways[0] == pytest.approx((math.cos(-math.pi / 4), math.sin(-math.pi / 4), 0))
    assert Mould.segmented(split=90 * mm, segments=None).piece((0, 100, 5), (0, 1, 0))[0][0] == pytest.approx(
        (0, 1, 0))
    assert m.piece((50, 0, 5), (0, 0, 1)) == (((0, 0, 1),), "the side plate drawn along the axis")
    assert m.piece((50, 0, -5), (0, 0, -1))[1] == "the side plate drawn against the axis"
    assert "4 segments beyond r 90mm" in m.describe()


@pytest.mark.parametrize("kw", [dict(split=0 * mm), dict(split=90 * mm, segments=1), dict(split=90 * mm, segments=2.5),
                                dict(split=90 * mm, start=3 * mm)])
def test_segmented_refuses_bad_arguments(kw):
    with pytest.raises(AicadError):
        Mould.segmented(**kw)


def test_a_mould_that_is_not_one_is_refused():
    class Bad(Upright):
        mould = "segmented"

    result = build(Bad(), MOULD)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-profile" and "Mould.segmented" in errors[0].message


# --- cored() -------------------------------------------------------------------------------------------------------


def test_cored_is_refused_outside_build_and_on_a_part():
    with pytest.raises(AicadError) as err:
        Upright().cored()
    assert err.value.code == "bad-allow"

    class OnAPart(Part):
        def build(self):
            self.block = Box(10 * mm, 10 * mm, 10 * mm)
            self.cored(self)

    result = build(OnAPart(), MOULD)
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["bad-allow"]


# --- the lints, two-plate ------------------------------------------------------------------------------------------


def test_upright_walls_want_draft():
    [d] = codes(Upright(), "mould-draft")
    assert "(4 faces)" in d.message and d.measured == "0deg" and d.expected == ">= 0.5deg"
    assert "two-plate mould drawn along +z" in d.message


def test_drafted_walls_pass_and_a_shallow_draft_does_not():
    assert codes(Drafted(), "mould-draft") == []
    [d] = codes(Shallow(), "mould-draft")
    assert d.measured == "0.3deg"


def test_the_part_s_mould_turns_which_faces_stand():
    [d] = codes(Sideways(), "mould-draft")
    assert "(4 faces)" in d.message and "+x" in d.message


def test_a_pocket_under_the_top_is_an_undercut():
    assert codes(Drafted(), "mould-undercut") == []
    found = codes(Lip(), "mould-undercut")
    assert found and all("cannot draw" in d.message for d in found)


def test_thin_moulded_wall():
    [d] = codes(Rib(), "mould-thin-wall")
    assert 0.6 < float(d.measured.removesuffix("mm")) < 0.8 and d.expected == ">= 1mm"


def test_sharp_inside_corners():
    [d] = codes(Step(), "mould-inside-corner")
    assert "sharp inside corner" in d.message and "(4 corners)" in d.message


def test_a_mould_lint_is_allowed_on_its_feature():
    class Allowed(Upright):
        def build(self):
            super().build()
            self.allow("mould-draft", on=self.block, reason="the rubber strips off")

    [d] = codes(Allowed(), "mould-draft")
    assert d.suppressed_reason == "the rubber strips off"


def test_an_inside_corner_is_allowed_on_either_feature_that_forms_it():
    class Allowed(Step):  # the corners are the boss's foot on the plate: an allow on the boss covers them
        def build(self):
            super().build()
            self.allow("mould-inside-corner", on=self.boss, reason="left square")

    [d] = codes(Allowed(), "mould-inside-corner")
    assert d.suppressed_reason == "left square"


# --- the lints, segmented ------------------------------------------------------------------------------------------


def test_a_ring_s_inside_wants_draft_until_a_core_forms_it():
    [d] = codes(Ring(), "mould-draft")  # the inside stands along the side plates' way out
    assert d.measured == "0deg" and "side plate" in d.message and "segmented mould" in d.message
    assert codes(CoredRing(), "mould-draft") == []
    assert codes(CoredRing(), "mould-undercut") == []


def test_a_slot_s_walls_are_read_against_its_segment_s_centre_line():
    assert codes(SlottedRing(), "mould-draft") == []  # 18deg of lean, 15deg off the centre line: 3deg
    shallow = type("Shallow", (SlottedRing,), {"lean": 15.3})()  # 0.3deg
    [d] = codes(shallow, "mould-draft")
    assert float(d.measured.removesuffix("deg")) == pytest.approx(0.3, abs=0.05)
    back = type("Back", (SlottedRing,), {"lean": 10.0})()  # one wall leans back 5deg from its segment's way out
    [d] = codes(back, "mould-draft")
    assert float(d.measured.removesuffix("deg")) == pytest.approx(-5.0, abs=0.05)
    assert codes(back, "mould-undercut")


def test_a_child_named_mould_is_no_concern_outside_the_mould_process():
    class Casting(Part):  # a printed jig whose feature is named `mould`
        def build(self):
            self.mould = Extrude(Sketch.rect(10 * mm, 10 * mm), 5 * mm)

    assert build(Casting(), Profile()).ok


def test_a_mould_of_no_known_kind_is_refused():
    with pytest.raises(AicadError):
        Mould("two-plate")


def test_a_round_bar_across_the_pull_reads_no_draft_on_its_side():
    """Its side parts at its silhouette, as a casting's does: no draft is read for it, wherever its seam falls."""
    for pull in ("+x", "+y"):
        class Rod(Part):
            mould = Mould.two_plate(pull=pull)

            def build(self):
                self.rod = Extrude(Sketch.circle(10 * mm), 40 * mm, taper=3 * deg)

        found = codes(Rod(), "mould-draft")
        assert not any("rod.side" in d.message for d in found), (pull, [d.message[:80] for d in found])


def test_a_clearance_pocket_an_assembly_cuts_is_moulded():
    from aicad import Assembly, Cut, Tool

    class Pocket(Tool):
        def build(self):
            self.body = Extrude(Sketch.rect(10 * mm, 10 * mm), 5 * mm)

    class Jig(Assembly):
        def build(self):
            self.block = Upright().at(0 * mm, 0 * mm, 0 * mm)
            self.pocket = Pocket().at(0 * mm, 0 * mm, 17 * mm)
            self.cut = Cut(self.block, by=[self.pocket])

    found = codes(Jig(), "mould-draft")
    assert any("cut_by" in d.message for d in found), [d.message[:80] for d in found]
