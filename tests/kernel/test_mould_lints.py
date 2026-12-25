"""The moulding process (the tire example): `[mould]` in the profile, `Mould` (two-plate and segmented), `Part.cored()`,
and the four moulding lints (`aicad.kits.mould.kernel.mould_lints`) on fixtures with answers by hand: a block 60 x 40 x 20 (x ±30,
y ±20, z 0..20) in a two-plate mould along +z, and a ring round z (r 80 to 100, z ±10, its outer corners chamfered)
in a segmented mould."""
import math

import numpy as np
import pytest

from aicad import Box, Datum, Extrude, Fillet, Loft, Part, Revolve, Shell, Sketch, build, deg, mm
from aicad.kits.formed import Mould
from aicad.kits.mould.kernel.mould_lints import _whole_turn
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
    mould = MOULD.settings("mould")
    assert (mould.min_wall, mould.draft, mould.fillet, mould.pull_direction) == (
        1 * mm, 0.5 * deg, 0.5 * mm, (0, 0, 1))
    f = tmp_path / "project.toml"
    f.write_text('[project]\nprocess = "mould"\n[mould]\nmin_wall = "2mm"\ndraft = "1deg"\nfillet = "1mm"\n'
                 'pull_direction = [0, 0, -1]\n')
    p = load_profile(f)
    mould = p.settings("mould")
    assert (p.process, mould.min_wall, mould.draft, mould.fillet, mould.pull_direction) == (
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
    from aicad.materials import density

    for name in ("tread_compound", "sidewall_compound", "apex_compound", "liner_compound", "skim_compound",
                 "polyester", "pa66"):
        assert 1.0 < density(name) < 1.5, name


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


# The mouse (2026-10-26): moulding read on freeform faces, an injection moulding's rules in `[mould]`.

def plastic(draft=1.0, wall=1.1, fillet=1.0):
    return Profile(process="mould", material="abs",
                   sections={"mould": {"draft": draft * deg, "min_wall": wall * mm, "fillet": fillet * mm}})


class Leaning(Part):
    """A loft between two oval outlines (each two splines meeting tangent at the ends of the long axis), the top one
    smaller: its freeform sides lean in by atan((big - small) / h) at the ends of the long axis, less along the
    short one (0.7 of it)."""
    big, small, h = 20.0, 18.0, 20.0

    def build(self):
        def outline(r):
            upper = [(r * math.cos(t) * mm, 0.7 * r * math.sin(t) * mm) for t in (math.pi / 4, math.pi / 2, 3 * math.pi / 4)]
            lower = [(-u, -v) for u, v in upper]
            return (Sketch.path(start=(r * mm, 0 * mm))
                    .spline_through([*upper, (-r * mm, 0 * mm)], start_tangent=(0, 1), end_tangent=(0, -1), key="a")
                    .spline_through([*lower, (r * mm, 0 * mm)], start_tangent=(0, -1), end_tangent=(0, 1), key="b")
                    .close())

        self.top = Datum.frame(at=(0 * mm, 0 * mm, self.h * mm), normal="+z")
        self.body = Loft([outline(self.big), outline(self.small).on(self.top)])


def test_a_freeform_side_reads_its_lean():
    part = Leaning()
    lean = math.degrees(math.atan((part.big - part.small) / part.h))  # at the ends of the long axis
    found = codes(part, "mould-draft", plastic(draft=20.0))
    assert len(found) == 1 and "(2 faces)" in found[0].message
    measured = float(found[0].measured.removesuffix("deg"))
    # the least over the samples: no steeper than the long axis' lean, and well over 0 (it leans everywhere)
    assert 0.5 * lean * 0.7 < measured <= lean + 0.05
    assert not codes(part, "mould-draft", plastic(draft=0.5 * lean * 0.7))


def _spline_outline(r):
    upper = [(r * math.cos(t) * mm, 0.7 * r * math.sin(t) * mm) for t in (math.pi / 4, math.pi / 2, 3 * math.pi / 4)]
    return (Sketch.path(start=(r * mm, -1 * mm)).line_to((r * mm, 1 * mm), key="end")
            .spline_through([*upper, (-r * mm, 0 * mm), (r * mm, -1 * mm)], key="round").close())


def test_a_tapered_spline_outline_drafts_its_spline_side():
    """OCCT's DraftAngle cannot tilt a spline's side (OCCT-161); the drill housing (2026-10-27) builds the tapered
    prism another way (`sweeps._drafted_sweep` for an outline with corners, as this one), and the draft lint reads
    every side at the taper: clean under it, flagged over it."""
    class Tapered(Part):
        def build(self):
            self.plate = Extrude(_spline_outline(20), 3 * mm, taper=1.5 * deg)

    result = build(Tapered(), plastic(draft=1.0))
    assert not [d for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.code == "mould-draft"]
    [over] = codes(Tapered(), "mould-draft", plastic(draft=2.0))
    assert float(over.measured.removesuffix("deg")) == pytest.approx(1.5, abs=0.05)


class Slitted(Part):
    """A shelled dome with a drafted slit down through its top: the slit's walls lean 1.5deg, and a ray down from one
    runs a hundredth of a mm from the wall's own edge on the inner face (inside OCCT's tolerance there)."""

    def build(self):
        from tests.kernel.test_shell_smooth import STATIONS, _section

        sections = []
        for i, (x, hw, h) in enumerate(STATIONS):
            station = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="+x")
            setattr(self, f"st{i}", station)
            sections.append(_section(hw, h).on(station))
        self.body = Loft(sections)
        self.nose = Fillet(6 * mm, edges_between=(self.body.start, self.body.side["top"]))
        self.tail = Fillet(6 * mm, edges_between=(self.body.end, self.body.side["top"]))
        self.shell = Shell(self.body.side["bottom"], 2 * mm)
        self.slit = Extrude(Sketch.slot(40 * mm, 1.2 * mm).at(50 * mm, 0 * mm, 45 * mm), 46 * mm, cut=True,
                            taper=-1.5 * deg)


def test_a_drafted_slit_through_a_freeform_shell_is_no_undercut():
    """Only the slit's walls are asked about: the fixture's tail, rounded down to its floor, leaves a lip of a few
    hundredths of a mm at the rim that a ray down meets, a true (if tiny) undercut of the fixture's own."""
    found = codes(Slitted(), "mould-undercut", plastic())
    assert not [d for d in found if "slitted.slit" in d.message], [d.message[:200] for d in found]


def test_a_plastic_moulding_cites_plastic_sources_and_rubber_rubbers():
    """The drill housing (2026-10-27): an ABS part's findings cite the plastic injection moulding's sources, a rubber
    part's the elastomer's (`mould_rules.cited`)."""
    [plastic_draft] = codes(Upright(), "mould-draft", plastic())
    assert "Plastic Injection Molding" in plastic_draft.message and "Silicone" not in plastic_draft.message
    [rubber_draft] = codes(Upright(), "mould-draft")
    assert "Liquid Silicone Rubber" in rubber_draft.message


def test_a_bore_s_faces_close_a_turn_only_where_they_cover_it():
    """#140: two faces over the same 200deg summed past a full turn and read as a bore."""
    z = np.array([0.0, 0.0, 1.0])

    def arc(lo, hi, middle, turn):
        m = math.radians(middle)
        return lo, hi, np.array([math.cos(m), math.sin(m), 0.0]), math.radians(turn)

    assert not _whole_turn([arc(0, 10, 0, 200), arc(0, 10, 0, 200)], z)
    assert not _whole_turn([arc(0, 10, 0, 180), arc(10, 20, 180, 180)], z)  # two halves, one above the other
    assert _whole_turn([arc(0, 10, 0, 180), arc(0, 10, 180, 180)], z)
    assert _whole_turn([arc(0, 10, 30, 200), arc(5, 20, 210, 200)], z)  # overlapping at 5 to 10


@pytest.mark.parametrize("lobe, least", [(2.4, None), (3.12, 0.03), (4.0, 0.0)])
def test_the_least_draft_of_a_lobed_side_is_found_wherever_it_is(lobe, least):
    """#329: a five-lobed loft is one face, whose lobes stand straight between a 3 x 3 grid's samples; at 4mm they lean
    out over their base, so the side passes through no draft from bottom to top."""
    class Knob(Part):
        def build(self):
            self.level = Datum.offset(self.origin, 18 * mm)
            self.body = Loft([Sketch.fourier(16 * mm, cos={5: 2.5 * mm}),
                              Sketch.fourier(15.37 * mm, cos={5: lobe * mm}).on(self.level)])

    found = codes(Knob(), "mould-draft")
    if least is None:
        assert not found
        return
    [d] = found
    assert float(d.measured.removesuffix("deg")) == pytest.approx(least, abs=0.05)
    assert math.hypot(*d.location[:2]) > 14 and 0 < d.location[2] < 18  # out on the side, where it is read


def test_a_ball_parts_at_its_equator_without_a_word():
    """A round face has no draft on the line it parts along, which drags on nothing."""
    class Ball(Part):
        def build(self):
            self.axial = Datum.axial("+z")
            self.body = Revolve(Sketch.path(start=(0 * mm, -20 * mm)).arc_to((0 * mm, 20 * mm), center=(0 * mm, 0 * mm),
                                                                             ccw=True).close().on(self.axial))

    assert not codes(Ball(), "mould-draft")


def test_a_wall_brought_to_a_sharp_edge_is_a_thin_wall():
    """#330: a collar's rim cut to a slope that ends in an edge, with no face of its own there."""
    def rim(inner):
        class Collar(Part):
            def build(self):
                self.axial = Datum.axial("+z")
                self.body = Revolve(Sketch.path(start=(14.2 * mm, 0 * mm)).line_to((22 * mm, 0 * mm))
                                    .line_to((20.8 * mm, 50 * mm)).line_to((14.8 * mm, inner * mm)).close()
                                    .on(self.axial))

        return codes(Collar(), "mould-thin-wall")

    [d] = rim(35)
    assert d.measured == "0mm" and "a sharp edge" in d.message and d.location[2] == pytest.approx(50)
    assert not rim(50)
