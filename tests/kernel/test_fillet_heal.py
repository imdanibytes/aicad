"""Fillets that heal (W4, spec `2026-12-03-fillets-that-heal-design.md`): a fillet whose edges OCCT cannot round
(a root ring ending 0.4mm short of a flange's side, #78) rounds them by rolling the ball over the faces beside
them, with a `fillet-rolled` note; an edge still sharp is named (`fillet-sharp`) and the rest round; a Draft finds a
merged neutral face (#60.2); a fillet between cored or machined faces is cored or machined (#47.2). Fixtures: a
flange 60 x 40 x 10 (x ±30, y ±20, z 0..10) with a block 20 wide standing on it, 0.4mm short of its sides."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Box, Cylinder, Draft, Extrude, Part, Sketch, build, deg, mm
from aicad.core.features import Fillet
from aicad.errors import AicadError
from aicad.kernel.faces import FaceKey, faces_of, solids_of, volume_props
from aicad.profile import Profile

from OCP.BRepCheck import BRepCheck_Analyzer


def lip(r=5.0, short=0.4, width=20.0, heal=True, edges="between"):
    class Lip(Part):
        def build(self):
            self.flange = Box(60 * mm, 40 * mm, 10 * mm)
            self.block = Box(width * mm, (40 - 2 * short) * mm, 30 * mm).on(self.flange.top)
            if edges == "between":
                self.root = Fillet(r * mm, edges_between=(self.block.side, self.flange.top), heal=heal)
            else:
                self.root = Fillet(r * mm, edges_of=self.flange.top, heal=heal)
    return Lip()


def notes(result, code):
    return [d for d in result.diagnostics if d.code == code]


def rounded_faces(result, feature):
    body = result.built.body
    return [[str(t) for t in body.table.faces.get(FaceKey(f), ())] for f in faces_of(body.shape)
            if any(getattr(t, "feature", None) is feature for t in body.table.faces.get(FaceKey(f), ()))]


def test_a_root_ring_short_of_the_flange_side_rolls():
    part = lip()
    result = build(part)
    assert result.ok
    [note] = notes(result, "fillet-rolled")
    assert note.level == "info" and "2 inside edges" in note.message and "heal=False" in note.message
    tags = rounded_faces(result, part.root)
    assert len(tags) == 4  # the four sides' roots, the two rolled ones among them, named like any fillet's
    assert all("lip.root.faces" in t for t in tags)
    assert any("lip.root.face[lip.block.front, lip.flange.top]" in t for t in tags)


def test_heal_false_fails_as_before():
    result = build(lip(heal=False))
    assert not result.ok
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["feature-failed"]


def test_an_edge_it_cannot_roll_is_named_and_the_rest_round():
    result = build(lip(r=3.0, edges="of"))
    assert result.ok
    [sharp] = notes(result, "fillet-sharp")
    assert sharp.level == "warning" and "2 edges sharp" in sharp.message and "convex" in sharp.message
    assert "0.39mm rounds them" in sharp.message
    assert len(notes(result, "fillet-rolled")) == 1


def test_a_fillet_too_big_for_its_edges_still_fails_whole():
    class Big(Part):
        def build(self):
            self.cube = Box(5 * mm, 5 * mm, 5 * mm)
            self.round = Fillet(4 * mm, edges_of=self.cube.top)

    result = build(Big())
    [err] = [d for d in result.diagnostics if d.level == "error"]
    assert err.code == "feature-failed" and "2.48mm works on all 4" in err.message


def test_heal_is_a_bool():
    class Bad(Part):
        def build(self):
            self.cube = Box(5 * mm, 5 * mm, 5 * mm)
            self.round = Fillet(1 * mm, edges_of=self.cube.top, heal="yes")

    with pytest.raises(AicadError) as err:
        Bad().build()
    assert err.value.code == "bad-feature-args"


# --- Draft on a merged neutral (#60.2) ----------------------------------------------------------------------------

class Base(Part):
    def build(self):
        self.base = Box(60 * mm, 40 * mm, 10 * mm)


class OnItsOwnFloor(Base):  # the block's bottom, its neutral, merged into the base's top
    def build(self):
        super().build()
        self.a = Box(20 * mm, 20 * mm, 15 * mm).on(self.base.top, offset=(-10 * mm, 0 * mm))
        self.d = Draft([self.a.front, self.a.back], 2 * deg, neutral=self.a.bottom)


class FlushSides(Base):  # the block's sides flush with the base's: each merged with the base's below the neutral
    def build(self):
        super().build()
        self.a = Box(20 * mm, 40 * mm, 15 * mm).on(self.base.top, offset=(-10 * mm, 0 * mm))
        self.d = Draft([self.a.left, self.a.right], 2 * deg, neutral=self.a.bottom)


class FlushEnd(Base):  # the block's left flush with the base's left: one face across the neutral, split there
    def build(self):
        super().build()
        self.a = Box(20 * mm, 40 * mm, 15 * mm).on(self.base.top, offset=(-20 * mm, 0 * mm))
        self.d = Draft([self.a.left, self.a.right], 2 * deg, neutral=self.base.top)


@pytest.mark.parametrize("part", [OnItsOwnFloor, FlushSides, FlushEnd])
def test_a_draft_finds_a_merged_neutral(part):
    result = build(part())
    assert result.ok, str(result)


def test_a_face_across_the_neutral_tilts_only_above_it():
    shape = build(FlushEnd()).built.body.shape
    # the base and the block, less the two block sides' 15mm above z=10 tilted 2deg in (the base's left below stays)
    drafted = 2 * 40 * 15 ** 2 / 2 * math.tan(math.radians(2))
    assert volume_props(shape).Mass() == pytest.approx(60 * 40 * 10 + 20 * 40 * 15 - drafted, rel=1e-4)


# --- fillets between cored or machined faces (#47.2) --------------------------------------------------------------

CAST = Profile(process="cast", material="grey_iron")


def block(mark, sides=("left", "right", "front", "back")):
    class Block(Part):
        def build(self):
            self.block = Box(60 * mm, 40 * mm, 20 * mm)
            self.corner = Fillet(4 * mm, edges_between=(self.block.left, self.block.front))
            getattr(self, mark)(*(getattr(self.block, s) for s in sides))
    return Block()


@pytest.mark.parametrize("mark", ["machined", "cored"])
def test_a_fillet_between_two_marked_faces_is_marked(mark):
    assert [d for d in build(block(mark), CAST).diagnostics if d.code == "cast-draft"] == []


@pytest.mark.parametrize("mark", ["machined", "cored"])
def test_a_fillet_beside_an_unmarked_face_is_not(mark):
    found = [d for d in build(block(mark, ("left", "right", "back")), CAST).diagnostics if d.code == "cast-draft"]
    assert sorted(d.message.split(":")[0] for d in found) == [  # the front, and the fillet from it to the left
        "block.block.front", "block.corner.face[block.block.front, block.block.left] (+1)"]


# --- fuzz ---------------------------------------------------------------------------------------------------------

@settings(deadline=None)
@given(r=st.floats(2.0, 6.0), short=st.floats(0.1, 1.0), width=st.floats(12.0, 30.0))
def test_a_rolled_root_is_one_valid_solid_that_adds_material(r, short, width):
    rounded = build(lip(r, short, width))
    assert rounded.ok, str(rounded)
    shape = rounded.built.body.shape
    assert len(solids_of(shape)) == 1 and BRepCheck_Analyzer(shape).IsValid()
    added = volume_props(shape).Mass() - (60 * 40 * 10 + width * (40 - 2 * short) * 30)
    # a concave fillet adds (1 - pi/4) r^2 per mm of edge, the four roots' lengths at most, less where they meet
    most = (1 - math.pi / 4) * r * r * (2 * width + 2 * (40 - 2 * short))
    assert 0 < added <= most * 1.01


class Barrels(Part):
    """Two overlapping barrels standing in a pocket, the valleys between them rounded and then their foot."""

    valley, foot = 3, 3

    def build(self):
        self.block = Box(120 * mm, 80 * mm, 50 * mm)
        self.jacket = Extrude(Sketch.rect(100 * mm, 60 * mm).on(self.block.top), 40 * mm, cut=True)
        self.one, self.two = (Cylinder(18 * mm, 40 * mm).at(x * mm, 0 * mm, 10 * mm) for x in (-16, 16))
        self.valleys = Fillet(self.valley * mm, edges_between=(self.one.side, self.two.side))
        self.floor = Fillet(self.foot * mm, edges_of=self.jacket.end)


@pytest.mark.parametrize("r", [1, 3, 5])
def test_barrels_that_meet_are_rounded_at_their_foot_at_the_radius_of_their_valleys(r):
    # OCCT lost the ball, which just fills the valleys, and the foot was left sharp (OCCT-1220, #8)
    volumes = []
    for foot in (r, 1.001 * r):  # a hair larger always rounded
        result = build(type("Barrels", (Barrels,), {"valley": r, "foot": foot})(), checks=False)
        assert result.diagnostics == []
        volumes.append(volume_props(result.built.body.shape).Mass())
    assert volumes[0] == pytest.approx(volumes[1], rel=2e-5)
