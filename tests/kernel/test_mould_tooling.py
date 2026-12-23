"""Mould tooling (plan item 8): `Parting` (flat and stepped), faces read by their place against the parting surface,
slides, lifters and core pins, `mould-sink` and `mould-rib`, `[mould]`'s shrinkage, sink and shutoff, and the mould's
pieces cut by the fab pack (`aicad.kits.mould.kernel.fab_mould`), on fixtures with answers by hand: a block 60 x 40 x 20 (x ±30,
y ±20, z 0..20) drafted 2deg in a two-plate mould along +z, and plates 60 x 40 x 2 (z 0..2) with a rib or a boss."""
import math

import pytest
from OCP.Standard import Standard_Failure

from aicad import Box, Datum, Extrude, Holes, Part, Shell, Sketch, build, deg, mm
from aicad.kits.formed import Mould, Parting
from aicad.kits.mould import Rib
from aicad.errors import AicadError
from aicad.kits.mould.kernel import fab_mould
from aicad.kits.formed.mould import lifter_stroke, lifter_way
from aicad.profile import Profile, load_profile

ABS = Profile(process="mould", material="abs", sections={"mould": {"draft": 1 * deg}})


def codes(part, code, profile=ABS):
    return [d for d in build(part, profile).diagnostics if d.code == code]


# --- the parting surface, pure Python ---

NOTCH = [(25 * mm, -6 * mm), (40 * mm, -6 * mm), (40 * mm, 6 * mm), (25 * mm, 6 * mm)]


def test_a_stepped_surface_is_its_step_s_height_on_the_region_and_the_base_s_off_it():
    p = Parting.stepped(0 * mm, steps=[Parting.step(NOTCH, at=8 * mm)])
    assert p.height(30, 0) == 8 and p.height(25, 6) == 8  # inside, and on its boundary
    assert p.height(0, 0) == 0 and p.height(30, 7) == 0
    assert p.describe() == "the plane 0mm along the pull, stepped to 8mm over 1 region"
    assert Parting.plane(at=12 * mm).height(5, 5) == 12


@pytest.mark.parametrize("points, why", [
    ([(0 * mm, 0 * mm), (1 * mm, 1 * mm)], "at least three"),
    ([(0 * mm, 0 * mm), (1 * mm, 1 * mm), (2 * mm, 2 * mm)], "no area"),
    ([(0 * mm, 0 * mm), (10 * mm, 10 * mm), (10 * mm, 0 * mm), (0 * mm, 6 * mm)], "cross themselves"),
])
def test_a_step_s_region_must_be_a_simple_polygon(points, why):
    with pytest.raises(AicadError, match=why):
        Parting.step(points, at=1 * mm)


def test_steps_may_not_overlap_but_may_touch():
    a = Parting.step([(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 10 * mm), (0 * mm, 10 * mm)], at=2 * mm)
    b = Parting.step([(5 * mm, 5 * mm), (15 * mm, 5 * mm), (15 * mm, 15 * mm), (5 * mm, 15 * mm)], at=4 * mm)
    c = Parting.step([(10 * mm, 0 * mm), (20 * mm, 0 * mm), (20 * mm, 10 * mm), (10 * mm, 10 * mm)], at=4 * mm)
    d = Parting.step([(0 * mm, 5 * mm), (10 * mm, 5 * mm), (10 * mm, 15 * mm), (0 * mm, 15 * mm)], at=4 * mm)
    for other in (b, d):  # d shares two of a's sides' spans: every vertex on the other's boundary
        with pytest.raises(AicadError, match="overlap"):
            Parting.stepped(0 * mm, steps=[a, other])
    assert len(Parting.stepped(0 * mm, steps=[a, c]).steps) == 2


def test_a_two_plate_mould_takes_a_height_or_a_parting_and_a_stepped_one_needs_an_axis_pull():
    m = Mould.two_plate("-y", parting=5 * mm)
    assert m.parting == Parting(5.0, (), m.parting.source)
    assert m.parting_height((1, -7, 3)) == (7, 5)  # its height along -y
    assert Mould.two_plate("+z").parting_height((0, 0, 1)) is None
    stepped = Parting.stepped(0 * mm, steps=[Parting.step(NOTCH, at=8 * mm)])
    assert Mould.two_plate("+z", parting=stepped).parting_height((30, 0, 2)) == (2, 8)
    with pytest.raises(AicadError, match="needs a pull along one of the part's axes"):
        Mould.two_plate((1, 1, 0), parting=stepped)
    with pytest.raises(AicadError, match="must be a height along the pull"):
        Mould.two_plate("+z", parting="middle")


def test_a_lifter_moves_square_to_the_pull_and_its_stroke_is_the_depth_over_tan_angle():
    m = Mould.two_plate("+z")
    assert lifter_way(m, (1.0, 0.0, 0.5), 8.0) == pytest.approx((1.0, 0.0, 0.0))
    assert lifter_stroke(1.2, 8.0) == pytest.approx(1.2 / math.tan(math.radians(8)))


# --- the profile ---

def test_mould_reads_shrinkage_sink_and_shutoff(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text('[project]\nprocess = "mould"\nmaterial = "abs"\n'
                    '[mould]\nshrinkage = 0.005\nsink = 0.5\nshutoff = "5deg"\n')
    p = load_profile(path)
    mould = p.settings("mould")
    assert (mould.shrinkage, mould.sink, mould.shutoff.to(deg)) == (0.005, 0.5, 5.0)
    assert (Profile().settings("mould").shrinkage, Profile().settings("mould").sink) == (0.025, 0.6)
    path.write_text('[project]\nprocess = "mould"\n[mould]\nsink = 3\n')
    with pytest.raises(AicadError, match="mould.sink"):
        load_profile(path)


# --- faces read by their place against the parting surface ---

class Low(Part):  # parted at its foot: every side drafts toward the half drawn along the pull
    mould = Mould.two_plate("+z", parting=0 * mm)

    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)


class High(Low):  # parted at its top: the sides lie in the half drawn against the pull and lean back from it
    mould = Mould.two_plate("+z", parting=20 * mm)


class Mid(Low):
    mould = Mould.two_plate("+z", parting=10 * mm)


class Open(Low):  # shelled open at its foot: the inside is the other half's core reaching up
    def build(self):
        super().build()
        self.hollow = Shell(self.block.start, 2 * mm)


def test_the_parting_surface_s_height_decides_each_face_s_half():
    assert not codes(Low(), "mould-draft") and not codes(Low(), "mould-undercut")
    for part in (High(), Mid()):
        draft = codes(part, "mould-draft")
        assert len(draft) == 1 and draft[0].measured == "-2deg" and "against the pull" in draft[0].message
        assert len(codes(part, "mould-undercut")) == 1
    assert not codes(Open(), "mould-draft") and not codes(Open(), "mould-undercut")


class Stepped(Open):  # a notch in the +x rim, 8mm up, the parting surface stepped up with it
    mould = Mould.two_plate("+z", parting=Parting.stepped(0 * mm, steps=[Parting.step(NOTCH, at=8 * mm)]))

    def build(self):
        super().build()
        self.notch = Extrude(Sketch.rect(10 * mm, 12 * mm).at(30 * mm, 0 * mm, 8 * mm), 9 * mm, cut=True)


def test_a_notch_under_a_step_is_drawn_and_its_upright_sides_read():
    assert not codes(Stepped(), "mould-undercut")
    draft = codes(Stepped(), "mould-draft")
    assert len(draft) == 1 and ".notch.side" in draft[0].message and draft[0].measured == "0deg"


# --- slides, lifters and core pins ---

class Cross(Part):  # a 5mm hole 8mm into the +x face of a box, across the pull
    mould = Mould.two_plate("+z", parting=0 * mm)

    def build(self):
        self.block = Box(60 * mm, 40 * mm, 20 * mm)
        self.hole = Holes(5 * mm, depth=8 * mm).through(self.block.right)


class Slid(Cross):
    def build(self):
        super().build()
        self.mould_slide(self.hole, toward="+x")


def test_a_pin_across_the_pull_needs_a_slide_and_a_holes_pin_is_straight():
    under = codes(Cross(), "mould-undercut")
    assert len(under) == 1 and "neither half draws its pin" in under[0].message
    assert not codes(Slid(), "mould-undercut")
    pins = codes(Slid(), "mould-core-pin")
    assert len(pins) == 1 and "its pin straight" in pins[0].message


class Bored(Part):  # a drafted 2mm bore 10mm into a block from the top: 5 x its diameter, over 2 x under 5mm
    depth = 10.0

    def build(self):
        self.block = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm, taper=2 * deg)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")  # a cut runs against it
        self.bore = Extrude(Sketch.circle(1 * mm).on(self.top), self.depth * mm, cut=True, taper=2 * deg)


class ShortBore(Bored):
    depth = 3.0


def test_a_cored_hole_is_read_for_its_depth_over_its_diameter():
    pins = codes(Bored(), "mould-core-pin")
    assert len(pins) == 1 and "10mm deep" in pins[0].message and "2 x a blind cored hole under 5mm" in pins[0].message
    assert not codes(ShortBore(), "mould-core-pin")


class Catch(Open):  # a bump 2 x 10 x 2 inside the +x wall: it locks the core
    def build(self):
        super().build()
        self.bump = Box(2 * mm, 10 * mm, 2 * mm).at(27 * mm, 0 * mm, 8 * mm)


class Lifted(Catch):
    def build(self):
        super().build()
        self.mould_lifter(self.bump, toward="-x", angle=10 * deg)


def test_a_lifter_frees_an_inside_bump():
    assert any(".bump." in d.message for d in codes(Catch(), "mould-undercut"))
    assert not codes(Lifted(), "mould-undercut")
    draft = codes(Lifted(), "mould-draft")
    assert any("the lifter 'lifter'" in d.message for d in draft)


@pytest.mark.parametrize("angle", [1, 25])
def test_a_lifter_s_angle_is_from_2_to_20deg(angle):
    class Bad(Catch):
        def build(self):
            super().build()
            self.mould_lifter(self.bump, toward="-x", angle=angle * deg)

    errors = [d for d in build(Bad(), ABS).diagnostics if d.level == "error"]
    assert errors and "from 2deg to 20deg" in errors[0].message


# --- sink and ribs ---

class Ribbed(Part):  # a rib 2mm thick on a 2mm plate: 1 x the wall
    t, h, rib = 2.0, 10.0, False

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 2 * mm)
        if self.rib:
            self.ribs = Rib(Sketch.stroke([(-20 * mm, 0 * mm), (20 * mm, 0 * mm)], self.t * mm).at(0 * mm, 0 * mm, 2 * mm),
                            self.h * mm, taper=0.5 * deg)
        else:
            self.ribs = Extrude(Sketch.rect(self.t * mm, 30 * mm).at(0 * mm, 0 * mm, 2 * mm), self.h * mm)


class Thin(Ribbed):  # 1mm: 0.5 x, under 0.6
    t = 1.0


class Bossed(Part):  # a solid boss 8mm across on a 2mm plate
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 2 * mm)
        self.boss = Extrude(Sketch.circle(4 * mm).at(0 * mm, 0 * mm, 2 * mm), 8 * mm)


class TallRib(Ribbed):  # a Rib 1.2mm thick, 8mm tall: 4 x the wall, over 3
    t, h, rib = 1.2, 8.0, True


class GoodRib(TallRib):  # 5mm tall: 2.5 x
    h = 5.0


class SkinnyRib(TallRib):  # 0.6mm: 0.3 x, under 0.4
    t, h = 0.6, 4.0


def test_a_thick_rib_or_boss_sinks_the_face_opposite():
    sink = codes(Ribbed(), "mould-sink")
    assert len(sink) == 1 and "2mm thick" in sink[0].message and sink[0].measured == "1 x wall"
    assert not codes(Thin(), "mould-sink")
    boss = codes(Bossed(), "mould-sink")
    assert len(boss) == 1 and "8mm thick" in boss[0].message and boss[0].measured == "4 x wall"


def test_a_rib_is_read_for_its_height_and_thinness():
    tall = codes(TallRib(), "mould-rib")
    assert len(tall) == 1 and "8mm tall, 4 x the 2mm wall" in tall[0].message
    assert not codes(GoodRib(), "mould-rib")
    skinny = codes(SkinnyRib(), "mould-rib")
    assert len(skinny) == 1 and "under 0.4 x: its tip may not fill" in skinny[0].message


def test_the_new_lints_are_allowable_on_their_feature():
    class Allowed(Bossed):
        def build(self):
            super().build()
            self.allow("mould-sink", on=self.boss, reason="the face opposite is the inside of a cover")

    found = codes(Allowed(), "mould-sink")
    assert len(found) == 1 and found[0].suppressed_reason == "the face opposite is the inside of a cover"


# --- the mould's pieces ---

def _filled(part, profile=ABS):
    tool = fab_mould.pieces(build(part, profile).built, profile)
    assert not tool.failed and all(p.shape is not None for p in tool.pieces)
    total = sum(p.volume for p in tool.pieces) + fab_mould._volume(tool.part)
    return tool, total, fab_mould._volume(tool.block)


@pytest.mark.parametrize("cls, names", [
    (Open, ["half-along", "half-against"]),
    (Stepped, ["half-along", "half-against"]),
    (Slid, ["half-along", "half-against", "slide-slide"]),
    (Lifted, ["half-along", "half-against", "lifter-lifter"]),
])
def test_the_pieces_and_the_part_fill_the_block(cls, names):
    tool, total, block = _filled(cls())
    assert [p.name for p in tool.pieces] == names
    assert total == pytest.approx(block, rel=1e-3)
    assert tool.parting is not None


def test_the_part_is_cut_over_size_by_the_shrinkage():
    part = Low()
    small = fab_mould._volume(fab_mould.pieces(build(part, ABS).built, ABS).part)
    grown = Profile(process="mould", material="abs", sections={"mould": {"draft": 1 * deg, "shrinkage": 0.01}})
    big = fab_mould._volume(fab_mould.pieces(build(part, grown).built, grown).part)
    assert big / small == pytest.approx((1.01 / (1 + ABS.settings("mould").shrinkage)) ** 3, rel=1e-4)


class TwoWays(Part):  # a hole in each end, each drawn out by a slide left at the default name
    mould = Mould.two_plate("+z", parting=0 * mm)

    def build(self):
        self.block = Box(60 * mm, 40 * mm, 20 * mm)
        self.east = Holes(5 * mm, depth=8 * mm).through(self.block.right)
        self.west = Holes(5 * mm, depth=8 * mm).through(self.block.left)
        self.mould_slide(self.east, toward="+x")
        self.mould_slide(self.west, toward="-x")


def test_two_slides_drawn_different_ways_are_two_pieces():
    assert not codes(TwoWays(), "mould-undercut")
    tool, total, block = _filled(TwoWays())
    slides = [p for p in tool.pieces if p.name.startswith("slide")]
    assert [(p.name, p.way) for p in slides] == [("slide-slide", (1.0, 0.0, 0.0)), ("slide-slide-2", (-1.0, 0.0, 0.0))]
    assert total == pytest.approx(block, rel=1e-3)


def test_a_face_that_cannot_be_swept_fails_the_pieces_cut_by_its_shadow(monkeypatch):
    """#135: the face was left out of the shadow without a word, so the half was cut to trap the part."""
    built = build(Low(), ABS).built
    assert all(p.shape is not None for p in fab_mould.pieces(built, ABS).pieces)
    monkeypatch.setattr(fab_mould, "BRepPrimAPI_MakePrism", _no_prism)
    assert fab_mould.shadow(built.local_body.shape, (0, 0, 1), 50.0) is None
    monkeypatch.undo()
    monkeypatch.setattr(fab_mould, "shadow", lambda *a, **k: None)
    failed = [p.name for p in fab_mould.pieces(built, ABS).pieces if p.shape is None]
    assert failed == ["half-along", "half-against"]


def _no_prism(*_):
    raise Standard_Failure("sweep")


def test_a_blade_on_a_deep_hub_is_no_rib_on_its_wall():
    """#261: a thick hub beside a thin blade read as a rib standing on the blade; no wall runs on past the hub's side,
    so there is no show face to sink. The same blade running on under a boss still sinks."""

    class Bladed(Part):
        def build(self):
            self.hub = Extrude(Sketch.circle(15 * mm), 30 * mm, taper=1 * deg)
            self.blade = Extrude(Sketch.rect(60 * mm, 2.5 * mm).at(40 * mm, 0 * mm, 0 * mm), 20 * mm, taper=0.5 * deg)

    assert codes(Bladed(), "mould-sink") == []
    assert codes(Bossed(), "mould-sink")
