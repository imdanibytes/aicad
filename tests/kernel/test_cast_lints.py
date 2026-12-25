"""The casting process (the vise example): `[cast]` in the profile, `Part.machined()`, the pull direction, and the four
casting lints (`aicad.kits.cast.kernel.cast_lints`) on fixtures with answers by hand: a block 60 x 40 x 20 (x ±30, y ±20, z 0..20)
cast along +z unless stated."""
import pytest

from aicad import Assembly, Box, Cut, Datum, Extrude, Fillet, Holes, M6, Part, Sketch, build, deg, hole, mm
from aicad.kits.formed import Mould
from aicad.errors import AicadError
from aicad.profile import Profile, load_profile

CAST = Profile(process="cast", material="grey_iron")


def codes(part, code, profile=CAST):
    result = build(part, profile)
    return [d for d in result.diagnostics if d.code == code]


class Upright(Part):  # four upright walls: no draft
    def build(self):
        self.block = Box(60 * mm, 40 * mm, 20 * mm)


class Drafted(Part):  # every side drafted 2deg: none
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)


class HalfDegree(Part):  # 0.5deg: under [cast] draft's 1deg
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=0.5 * deg)


class MachinedSides(Upright):  # the upright sides machined after casting: not cast, so no draft wanted
    def build(self):
        super().build()
        self.machined(self.block.left, self.block.right, self.block.front, self.block.back)


class SideCast(Upright):  # pulled along +x: its x faces face the pull, its y and z faces stand along it
    pull_direction = (1, 0, 0)


class Lip(Part):  # a drafted block with an overhanging lip at the top, over a pocket cut in under it from +x
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
        self.under = Box(30 * mm, 20 * mm, 8 * mm).at(25 * mm, 0 * mm, 4 * mm)


class Stacked(Part):  # a drafted block with a smaller block standing on it: nothing hangs over anything
    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
        self.tunnel = Extrude(Sketch.rect(20 * mm, 8 * mm).at(0 * mm, 0 * mm), 8 * mm)


class Rib(Part):  # a drafted plate with a rib 3mm at its foot drafted 1deg a side: 2.48mm at its top, a thin wall
    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        self.rib = Extrude(Sketch.rect(3 * mm, 30 * mm).at(0 * mm, 0 * mm, 10 * mm), 15 * mm, taper=1 * deg)


class Step(Part):  # a drafted boss on a drafted plate: a sharp inside corner all round its foot
    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        self.boss = Extrude(Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 10 * mm), 10 * mm, taper=2 * deg)


class FilletedStep(Step):
    r = 4

    def build(self):
        super().build()
        self.foot = Fillet(self.r * mm, edges_between=(self.boss.side, self.plate.end))


class SmallFillet(FilletedStep):
    r = 1


class Drilled(Drafted):  # a tapped hole down through it: drilled, so never a draft, wall or corner reading
    def build(self):
        super().build()
        self.taps = Holes(hole.tapped(M6)).through(self.block.end)


class SideDrilled(Drafted):  # drilled through a 2deg-drafted side: 2deg off the x axis
    def build(self):
        super().build()
        self.holes = Holes(8 * mm, depth=10 * mm).through(self.block.side["+u"])


class SquareDrilled(Drafted):  # the same hole through a datum square to x: none
    def build(self):
        super().build()
        self.at_ = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.holes = Holes(8 * mm, depth=10 * mm).through(self.at_)


# --- the profile ---------------------------------------------------------------------------------------------------


def test_cast_defaults_and_section(tmp_path):
    cast = CAST.settings("cast")
    assert (cast.min_wall, cast.draft, cast.fillet, cast.allowance, cast.shrinkage) == (
        4 * mm, 1 * deg, 3 * mm, 3 * mm, 0.01)
    f = tmp_path / "project.toml"
    f.write_text('[project]\nprocess = "cast"\n[cast]\nmin_wall = "5mm"\ndraft = "2deg"\nfillet = "4mm"\n'
                 'allowance = "2mm"\nshrinkage = 0.02\npull_direction = [0, 0, -1]\n')
    p = load_profile(f)
    cast = p.settings("cast")
    assert (cast.min_wall, cast.draft, cast.fillet, cast.allowance, cast.shrinkage, cast.pull_direction) == (
        5 * mm, 2 * deg, 4 * mm, 2 * mm, 0.02, (0, 0, -1))


@pytest.mark.parametrize("text", ['draft = "40deg"', 'min_wall = "0mm"', 'fillet = "-1mm"', 'colour = "red"',
                                  'pull_direction = [0, 0, 0]', 'shrinkage = 0.1', 'shrinkage = "1%"',
                                  'shrinkage = true'])
def test_cast_section_refuses_bad_values(tmp_path, text):
    f = tmp_path / "project.toml"
    f.write_text(f'[cast]\n{text}\n')
    with pytest.raises(AicadError) as err:
        load_profile(f)
    assert err.value.code == "bad-profile" and "cast." in str(err.value)


def test_grey_iron_is_a_material_with_stiffness():
    from aicad.materials import density
    from aicad.strength.data import material

    assert density("grey_iron") == 7.20
    assert material("grey_iron").e.value == 103000


# --- machined() ------------------------------------------------------------------------------------------------------


def test_machined_is_refused_outside_build_and_on_a_part():
    with pytest.raises(AicadError) as err:
        Upright().machined()
    assert err.value.code == "bad-allow"

    class OnAPart(Part):
        def build(self):
            self.block = Box(10 * mm, 10 * mm, 10 * mm)
            self.machined(self)

    result = build(OnAPart(), CAST)
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["bad-allow"]


# --- the lints -------------------------------------------------------------------------------------------------------


def test_upright_walls_want_draft():
    [d] = codes(Upright(), "cast-draft")
    assert "(4 faces)" in d.message and d.measured == "0deg" and d.expected == ">= 1deg"


def test_drafted_walls_pass_and_a_shallow_draft_does_not():
    assert codes(Drafted(), "cast-draft") == []
    [d] = codes(HalfDegree(), "cast-draft")
    assert d.measured == "0.5deg"


def test_machined_faces_are_not_cast():
    assert codes(MachinedSides(), "cast-draft") == []


def test_pull_direction_turns_which_faces_stand():
    [d] = codes(SideCast(), "cast-draft")
    assert "(4 faces)" in d.message and "+x" in d.message  # its y and z faces stand along +x


def test_a_slot_needs_a_core_and_an_open_shape_does_not():
    assert codes(Drafted(), "cast-undercut") == []
    assert codes(Stacked(), "cast-undercut") == []

    class Bridge(Part):  # a block on a wall on a foot: slots along x either side of the wall, the block's underside
        # over the foot's top
        def build(self):
            self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
            self.legs = Extrude(Sketch.rect(60 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm), 6 * mm)
            self.foot = Extrude(Sketch.rect(60 * mm, 40 * mm).at(0 * mm, 0 * mm, -10 * mm), 4 * mm, taper=2 * deg)

    found = codes(Bridge(), "cast-undercut")  # the block's underside, the foot's top, the wall's sides: in the slots
    assert len(found) == 3 and all("cannot draw" in d.message for d in found)


def test_thin_cast_wall():
    [d] = codes(Rib(), "cast-thin-wall")  # its drafted sides are not parallel: read by rays, the top's sample row
    assert 2.4 < float(d.measured.removesuffix("mm")) < 3 and d.expected == ">= 4mm"


def test_sharp_and_small_inside_corners():
    [d] = codes(Step(), "cast-inside-corner")
    assert "sharp inside corner" in d.message and "(4 corners)" in d.message
    assert codes(FilletedStep(), "cast-inside-corner") == []
    [d] = codes(SmallFillet(), "cast-inside-corner")
    assert d.measured == "r 1mm"


def test_holes_are_drilled_not_cast():
    for code in ("cast-draft", "cast-thin-wall", "cast-inside-corner", "cast-undercut", "cast-hole-tilt"):
        assert codes(Drilled(), code) == [], code


def test_a_hole_drilled_through_a_drafted_face_is_tilted():
    [d] = codes(SideDrilled(), "cast-hole-tilt")
    assert d.measured == "2deg" and "Datum.frame" in d.message
    assert codes(SquareDrilled(), "cast-hole-tilt") == []
    assert codes(Drilled(), "cast-hole-tilt") == []  # down through the top: square


def test_a_cast_lint_is_allowed_on_its_feature():
    class Allowed(Upright):
        def build(self):
            super().build()
            self.allow("cast-draft", on=self.block, reason="the foundry machines it")

    [d] = codes(Allowed(), "cast-draft")
    assert d.suppressed_reason == "the foundry machines it"


def test_the_drawing_names_what_is_machined():
    from aicad.kits.cast.kernel.fab_cast import drawing_notes

    node = build(MachinedSides(), CAST).built
    [machined, cast], covered = drawing_notes(None, node, None, None, CAST)
    named = machined.removeprefix("MACHINED: ").partition(", each cast 3mm proud")[0]
    assert sorted(named.split(", ")) == ["block.back", "block.front", "block.left", "block.right"]
    assert "1% over size" in cast
    assert covered == set()
    cnc = Profile(process="cnc")
    assert drawing_notes(None, build(MachinedSides(), cnc).built, None, None, cnc) == ([], set())


def test_cast_parts_are_machined_for_the_pack():
    from aicad.process import machined

    assert machined(Upright(), CAST)


# --- the mould's own parting and its loose pieces (`aicad.kits.formed`) -----------------------------------------------------


def test_a_castings_own_parting_decides_each_faces_half():
    class High(Drafted):  # parted at its top: its sides lean back from the half drawn against the pull
        mould = Mould.two_plate("+z", parting=20 * mm)

    assert codes(High(), "cast-undercut") and codes(High(), "cast-draft")

    class Low(Drafted):
        mould = Mould.two_plate("+z", parting=0 * mm)

    assert not codes(Low(), "cast-undercut") and not codes(Low(), "cast-draft")


def test_a_loose_piece_draws_what_the_cope_and_the_drag_cannot():
    class Slotted(Part):
        piece = True

        def build(self):
            self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
            self.at_ = Datum.frame(at=(40 * mm, 0 * mm, 10 * mm), normal=(1, 0, 0))
            self.pocket = Extrude(Sketch.rect(12 * mm, 8 * mm).on(self.at_), 25 * mm, taper=2 * deg, cut=True)
            if self.piece:
                self.mould_slide(self.pocket, toward="+x", name="loose piece")

    class Unsaid(Slotted):
        piece = False

    assert [d.subject for d in codes(Unsaid(), "cast-undercut")] == [("pocket",)]
    assert not codes(Slotted(), "cast-undercut") and not codes(Slotted(), "cast-draft")


def test_a_mould_that_is_none_is_refused_at_its_line():
    class Bad(Drafted):
        mould = "+z"

    [d] = [d for d in build(Bad(), CAST).diagnostics if d.level == "error"]
    assert d.code == "bad-profile" and "Mould.two_plate" in d.message


class Box100(Part):
    """A lid of plain boxes: a 120 x 100 slab 4mm thick, a 20mm block standing on it."""

    def build(self):
        self.slab = Extrude(Sketch.rect(120 * mm, 100 * mm), 4 * mm, taper=2 * deg)
        self.block = Extrude(Sketch.rect(10 * mm, 10 * mm).at(45 * mm, 35 * mm, 4 * mm), 16 * mm, taper=2 * deg)


class Dressed(Part):
    """A block 60 x 40 x 20, its outside edges rounded."""

    def build(self):
        self.block = Extrude(Sketch.rounded_rect(60 * mm, 40 * mm, 5 * mm), 20 * mm, taper=2 * deg)
        self.round = Fillet(2 * mm, edges_of=self.block.end)


def test_a_casting_of_boxes_says_so_once():
    [d] = codes(Box100(), "cast-look")
    assert d.level == "info" and "1 flat slab with no rib" in d.message and "1 sudden section change" in d.message
    assert "4mm to 20mm" in d.message and "outside edges sharp" in d.message


def test_a_dressed_casting_is_left_alone():
    assert codes(Dressed(), "cast-look") == []


def test_a_machined_edge_stays_crisp():
    class Faced(Dressed):
        def build(self):
            self.block = Extrude(Sketch.rounded_rect(60 * mm, 40 * mm, 5 * mm), 20 * mm, taper=2 * deg)
            self.machined(self.block.end)

    assert codes(Faced(), "cast-look") == []


@pytest.mark.parametrize("over, warns", [(0.005, False), (0.05, True)])
def test_a_draft_is_read_to_a_hundredth_of_a_degree(over, warns):  # a freeform wall's surface holds its taper to 0.005
    asked = Profile(process="cast", material="grey_iron", sections={"cast": {"draft": (2 + over) * deg}})
    assert bool(codes(Drafted(), "cast-draft", asked)) is warns


class Hollow(Part):
    """A drafted block with a core's pocket shut inside it, 30 x 20 x 8; `way`: what is made into it from the top."""

    way = None

    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
        self.inside = Datum.frame(at=(0 * mm, 0 * mm, 14 * mm), normal="+z")
        self.pocket = Extrude(Sketch.rect(30 * mm, 20 * mm).on(self.inside), 8 * mm, cut=True)
        if self.way == "drilled":
            self.tap = Holes(hole.tapped(M6), depth=10 * mm).through(self.block.end)
        if self.way == "print":
            self.opening = Extrude(Sketch.circle(5 * mm).on(self.block.end), 10 * mm, cut=True)
            self.cored(self.opening, core="sand core")
        self.cored(self.pocket, core="sand core")


class DrilledHollow(Hollow):
    way = "drilled"


class OpenHollow(Hollow):
    way = "print"


@pytest.mark.parametrize("process, material", [("cast", "grey_iron"), ("mould", "abs")])
def test_a_pocket_shut_inside_is_an_error(process, material):
    """#322: the engine block's jacket was shut off at one end, and passed. A tap drilled into it comes too late for its core."""
    profile = Profile(process=process, material=material)
    [found] = codes(Hollow(), f"{process}-closed-pocket", profile)
    assert found.level == "error" and "pocket 30 x 20 x 8mm" in found.message and "pocket" in found.message.split(":")[0]
    assert len(codes(DrilledHollow(), f"{process}-closed-pocket", profile)) == (process == "cast")  # moulded: a core pin's
    assert not codes(OpenHollow(), f"{process}-closed-pocket", profile)


def test_a_pocket_round_a_part_set_into_the_casting_needs_no_core():  # a tire's plies in its rubber
    class Insert(Part):
        process = "none"

        def build(self):
            self.body = Box(30 * mm, 20 * mm, 8 * mm)

    class SetIn(Assembly):
        def build(self):
            self.cast = Drafted()
            self.insert = Insert().at(0 * mm, 0 * mm, 10 * mm)
            self.embed = Cut(self.cast, by=self.insert)

    result = build(SetIn(), CAST)
    assert {d.code for d in result.diagnostics} & {"cast-closed-pocket", "internal-void"} == {"internal-void"}


def test_a_bored_casting_has_no_shut_pocket():
    class Bored(Drafted):
        def build(self):
            super().build()
            self.bore = Holes(10 * mm).through(self.block.end)
            self.cross = Holes(6 * mm, until="all").through(Datum.frame(at=(0 * mm, -30 * mm, 10 * mm), normal="-y"))

    assert not codes(Bored(), "cast-closed-pocket")


class LuggedWall(Part):
    """A wall that leans in as it rises, drawn by the cope, and a lug on it that hangs from its top or stands at its foot."""

    process = "cast"
    material = "grey_iron"
    along, hangs = 37, True

    def build(self):
        self.at_end = Datum.frame(at=(-150 * mm, 0 * mm, 0 * mm), normal="+x")
        section = [(y * mm, z * mm) for y, z in ((-20, 0), (20, 0), (18.5, 60), (-18.5, 60))]
        self.body = Extrude(Sketch.polygon(points=section).on(self.at_end), 300 * mm)
        self.lug_end = Datum.frame(at=(self.along * mm, 28 * mm, (60 if self.hangs else 0) * mm), normal="-z" if self.hangs else "+z")
        self.lug = Extrude(Sketch.circle(12 * mm).on(self.lug_end), 26 * mm, taper=1.5 * deg)
        self.machined(self.body.start, self.body.end)


@pytest.mark.parametrize("along", [-100, 0, 37, 111.3])
def test_a_wall_under_a_lug_is_an_undercut_wherever_the_lug_hangs(along):
    # nine points of a 300mm wall miss the 24mm the lug shades (#344)
    found = [d for d in codes(type("Hung", (LuggedWall,), {"along": along})(), "cast-undercut") if ".body.side" in d.message]
    assert len(found) == 1
    x, y, z = found[0].location
    assert abs(x - along) < 12 and y > 18.5 and z < 60 - 26  # on the wall, under the lug
    assert codes(type("Stood", (LuggedWall,), {"along": along, "hangs": False})(), "cast-undercut") == []
