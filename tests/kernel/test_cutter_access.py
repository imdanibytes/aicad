"""What a cutter or a drill can do to a part that is a valid solid, read on small parts with answers by hand: a face
cut from several sides (#300), a wall or a bar too slender to cut (#298), a part larger than the machine (#318), a drill that skates off a leaning face or has
no room behind it (#299)."""
import math
from dataclasses import replace

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Revolve, Sketch, build, mm
from aicad.errors import AicadError
from aicad.profile import Profile, load_profile

CNC = Profile(process="cnc", material="aluminium_6061")
TURN = Profile(process="turn", material="steel")


def found(part, code, profile=CNC, **attrs):
    result = build(type(part.__name__, (part,), attrs)(), profile)
    assert result.built is not None, result.diagnostics  # a part that isn't made has nothing found on it either
    return [d for d in result.diagnostics if d.code == code]


def levels(*args, **attrs):
    return [d.level for d in found(*args, **attrs)]


# --- a face shared between setups (#300) ------------------------------------------------------------------------------


class Ball(Part):
    def build(self):
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.path(start=(0 * mm, -20 * mm)).arc_to((0 * mm, 20 * mm), center=(0 * mm, 0 * mm))
                            .close().on(self.axis))


class Knob(Ball):  # the ball on a stem a vice holds
    def build(self):
        super().build()
        self.stem = Cylinder(10 * mm, 60 * mm).at(0 * mm, 0 * mm, -60 * mm)


class Socket(Part):  # a ball's hollow in a block, `up` of its centre above the top: past half, its rim overhangs
    up = 5

    def build(self):
        self.block = Box(80 * mm, 80 * mm, 60 * mm)
        self.at_mouth = Datum.axial("+z")
        z, r = 60 + self.up, 20
        x = math.sqrt(r * r - self.up ** 2)
        path = Sketch.path(start=(0 * mm, (z - r) * mm)).arc_to((x * mm, 60 * mm), center=(0 * mm, z * mm))
        self.hollow = Revolve(path.line_to((0 * mm, 60 * mm)).close().on(self.at_mouth), cut=True)


def test_a_ball_on_a_stem_is_cut_from_its_sides():
    assert levels(Knob, "cnc-undercut") == []


def test_a_bare_ball_has_nothing_to_be_held_by_again():
    [d] = found(Ball, "cnc-undercut")
    assert d.level == "error" and "no flat or round face to be held by" in d.message


def test_a_hollow_past_half_a_ball_is_still_an_undercut():
    assert levels(Socket, "cnc-undercut") == []
    [d] = found(Socket, "cnc-undercut", up=-5)
    assert d.level == "error" and "meet the part" in d.message


# --- slender walls and bars (#298) ------------------------------------------------------------------------------------


class Fin(Part):
    tall, thick = 80, 1

    def build(self):
        self.base = Box(60 * mm, 40 * mm, 10 * mm)
        self.fin = Box(60 * mm, self.thick * mm, self.tall * mm).on(self.base.top)


@pytest.mark.parametrize("tall, thick, level", [(20, 2, []), (24, 2, ["warning"]), (32, 2, ["error"]),
                                               (80, 1, ["error"])])
def test_a_free_walls_height_over_its_thickness(tall, thick, level):  # 10, 12, 16 and 80 to 1
    assert levels(Fin, "cnc-tall-wall", tall=tall, thick=thick) == level


class Tray(Part):  # a 2mm floor with a wall all round, both sides: nothing of it stands free
    def build(self):
        self.block = Box(100 * mm, 100 * mm, 22 * mm)
        self.above = Extrude(Sketch.rect(80 * mm, 80 * mm).on(self.block.top), 10 * mm, cut=True)
        self.below = Extrude(Sketch.rect(80 * mm, 80 * mm).on(self.block.bottom), 10 * mm, cut=True)


class Bracket(Part):  # a leg 5 thick and 100 tall that lies on its back while its front is cut
    def build(self):
        self.foot = Box(100 * mm, 40 * mm, 5 * mm)
        self.leg = Box(5 * mm, 40 * mm, 100 * mm).at(-47.5 * mm, 0 * mm, 5 * mm)


def test_a_held_floor_and_a_leg_with_a_flat_back_do_not_stand_free():
    assert levels(Tray, "cnc-tall-wall") == [] and levels(Bracket, "cnc-tall-wall") == []


class Bar(Part):
    d, length = 3, 9

    def build(self):
        self.body = Cylinder(self.d / 2 * mm, self.length * mm)


class Stepped(Bar):  # its middle turned down: the slender stretch is between the ends
    neck = 100

    def build(self):
        self.left = Cylinder(10 * mm, 20 * mm)
        self.neck_ = Cylinder(4 * mm, self.neck * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.right = Cylinder(10 * mm, 20 * mm).at(0 * mm, 0 * mm, (20 + self.neck) * mm)


@pytest.mark.parametrize("d, length, level", [(3, 9, []), (3, 30, []), (3, 45, ["warning"]), (3, 300, ["error"]),
                                              (8, 500, [])])  # the last is an Ø8 bar cut to length
def test_a_turned_bars_length_over_its_diameter(d, length, level):
    assert levels(Bar, "turn-slender", TURN, d=d, length=length) == level


def test_the_slender_stretch_is_read_not_the_whole_part():
    [d] = found(Stepped, "turn-slender", TURN)  # 100 of Ø8, in 140 of Ø20: 12.5
    assert d.level == "warning" and d.measured == "12.5 x its diameter", d.message
    assert levels(Stepped, "turn-slender", TURN, neck=60) == []


# --- a part larger than the machine (#318) ----------------------------------------------------------------------------


class Block(Part):
    size = (100, 100, 20)

    def build(self):
        self.body = Box(*(s * mm for s in self.size))


STEEL = Profile(process="cnc", material="steel")


@pytest.mark.parametrize("size, profile, level", [
    ((9000, 3000, 20), CNC, ["warning"]), ((200, 1500, 2000), CNC, []), ((1500, 800, 500), CNC, []),
    ((2000, 1500, 300), CNC, ["warning"]),  # each side is within one of the two boxes, the block in neither
    ((1500, 800, 20), STEEL, ["warning"]), ((20, 800, 1200), STEEL, [])])
def test_a_milled_parts_size_against_the_mills(size, profile, level):
    assert levels(Block, "cnc-size", profile, size=size) == level


@pytest.mark.parametrize("d, length, level", [(431, 990, []), (440, 100, ["warning"]), (100, 995, ["warning"])])
def test_a_turned_parts_size_against_the_lathes(d, length, level):
    assert levels(Bar, "turn-size", TURN, d=d, length=length) == level


class Aside(Part):  # a rod drawn where it goes, along y, and its turn axis not said
    long = 120

    def build(self):
        self.foot = Datum.frame(at=(300 * mm, 0 * mm, 200 * mm), normal="+y")
        self.body = Extrude(Sketch.circle(4 * mm).on(self.foot), self.long * mm)


def test_a_part_drawn_off_its_turn_axis_is_not_as_wide_as_it_is_far_from_it():
    assert levels(Aside, "turn-size", TURN) == []
    [d] = found(Aside, "turn-size", TURN, long=995)
    assert d.measured == "Ø8 x 995mm"  # read about its own line (#328)


def test_the_shops_own_machines_are_read(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[cnc]\ntravel = ["300mm", "200mm", "100mm"]\n[turn]\nswing = "50mm"\nlength = "80mm"\n')
    own = load_profile(toml)
    milled, turned = (replace(own, process=p, material="aluminium_6061") for p in ("cnc", "turn"))
    [d] = found(Block, "cnc-size", milled, size=(310, 50, 20))
    assert "[cnc] travel" in d.message and "Hubs, CNC milling" not in d.message
    assert levels(Block, "cnc-size", milled, size=(100, 200, 300)) == []
    assert levels(Bar, "turn-size", turned, d=40, length=90) == ["warning"]
    toml.write_text('[cnc]\ntravel = ["300mm", "200mm"]\n')
    with pytest.raises(AicadError, match="expected 3 lengths, got 2"):
        load_profile(toml)


class Bed(Part):  # a long casting, one pad of it milled
    process, material = "cast", "grey_iron"
    long = 3000

    def build(self):
        self.body = Box(self.long * mm, 200 * mm, 100 * mm)
        self.pad = Box(300 * mm, 200 * mm, 10 * mm).on(self.body.top)
        self.machined(self.pad.top)


class MilledBed(Bed):
    def build(self):
        super().build()
        self.machined(self.body.bottom)


def test_a_castings_milled_faces_are_what_the_mill_travels_over():
    cast = Profile(process="cast", material="grey_iron")
    assert levels(Bed, "cnc-size", cast) == [] and levels(MilledBed, "cnc-size", cast) == ["warning"]


# --- where a drill starts (#299) --------------------------------------------------------------------------------------


class Slanted(Part):
    lean = 30

    def build(self):
        self.body = Box(80 * mm, 40 * mm, 30 * mm)
        a = math.radians(self.lean)
        self.top_at = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal=(math.sin(a), 0, math.cos(a)))
        self.hole = Holes(6 * mm, depth=20 * mm).through(self.top_at)


@pytest.mark.parametrize("lean, level", [(0, []), (8, []), (12, ["error"]), (65, ["error"])])
def test_a_drill_skates_on_a_leaning_face(lean, level):
    assert levels(Slanted, "cnc-hole-entry", lean=lean) == level


class Shoulder(Part):  # a flat 12mm wide between two 45deg slopes, a hole `off` its middle
    off = 0

    def build(self):
        self.end = Datum.frame(at=(-30 * mm, 0 * mm, 0 * mm), normal="+x")
        points = [(-26, 0), (26, 0), (26, 10), (6, 30), (-6, 30), (-26, 10)]
        self.body = Extrude(Sketch.polygon(points=[(x * mm, y * mm) for x, y in points]).on(self.end), 60 * mm)
        self.top = Datum.frame(at=(0 * mm, self.off * mm, 30 * mm), normal="+z")
        self.hole = Holes(8 * mm, depth=12 * mm).through(self.top)


@pytest.mark.parametrize("off, level", [(0, []), (3, []), (12, ["error"])])
def test_a_drill_starts_in_the_face_most_of_it_meets(off, level):
    """3mm off, the bore's side runs 1mm over the flat's edge: its tip still starts on the flat."""
    assert levels(Shoulder, "cnc-hole-entry", off=off) == level


class Feed(Part):  # drilled down from a 45deg face into a cross drilling; past that, solid metal to the bottom
    def build(self):
        self.end = Datum.frame(at=(-30 * mm, 0 * mm, 0 * mm), normal="+x")
        points = [(-40, 0), (40, 0), (40, 10), (-40, 90)]
        self.body = Extrude(Sketch.polygon(points=[(y * mm, z * mm) for y, z in points]).on(self.end), 60 * mm)
        self.side = Datum.frame(at=(-30 * mm, 0 * mm, 25 * mm), normal="-x")
        self.cross = Holes(8 * mm).through(self.side)
        self.mouth = Datum.frame(at=(0 * mm, 0 * mm, 50 * mm), normal="+z")
        self.hole = Holes(6 * mm, depth=25 * mm).through(self.mouth)


def test_a_drilling_that_ends_in_another_is_read_from_its_mouth_only():
    """It has no bottom, so it is no blind hole; the square face its axis meets past the cross drilling is no end."""
    [d] = found(Feed, "cnc-hole-entry")
    assert float(d.measured.removesuffix("deg")) == pytest.approx(45, abs=1), d.message


class CrossHole(Part):
    off = 0

    def build(self):
        self.end = Datum.frame(at=(-50 * mm, 0 * mm, 0 * mm), normal="+x")
        self.bar = Extrude(Sketch.circle(15 * mm).on(self.end), 100 * mm)
        self.side = Datum.frame(at=(0 * mm, self.off * mm, 15 * mm), normal="+z")
        self.hole = Holes(6 * mm).through(self.side)


def test_a_cross_hole_is_square_through_the_middle_only():
    assert levels(CrossHole, "cnc-hole-entry") == []
    [d] = found(CrossHole, "cnc-hole-entry", off=9)  # asin(9/15) = 36.9deg at its middle
    assert float(d.measured.removesuffix("deg")) == pytest.approx(36.9, abs=3), d.message


class Channel(Part):
    gap, depth = 60, 12

    def build(self):
        self.body = Box((self.gap + 40) * mm, 40 * mm, 60 * mm)
        self.channel = Extrude(Sketch.rect(self.gap * mm, 60 * mm).on(self.body.top), 50 * mm, cut=True)
        self.inner = Datum.frame(at=(-self.gap / 2 * mm, 0 * mm, 35 * mm), normal="+x")
        self.hole = Holes(6 * mm, **({"depth": self.depth * mm} if self.depth else {})).through(self.inner)


def test_a_drill_needs_room_behind_the_hole():  # the shortest standard Ø6 drill is 66mm long (DIN 1897)
    [d] = found(Channel, "cnc-hole-entry")
    assert d.level == "error" and d.measured == "60.0mm" and d.expected == ">= 66mm", d.message
    assert levels(Channel, "cnc-hole-entry", gap=70) == []


class Closed(Part):  # a hole that starts 15mm down inside a block, under a lid the drill never opens
    def build(self):
        self.body = Box(60 * mm, 40 * mm, 60 * mm)
        self.inside = Datum.frame(at=(0 * mm, 0 * mm, 45 * mm), normal="+z")
        self.hole = Holes(6 * mm, depth=20 * mm).through(self.inside)


def test_a_hole_that_never_opens_is_refused():
    [d] = found(Closed, "cnc-hole-entry")
    assert "never opens to the outside" in d.message, d.message


class Plugged(Part):  # a drilling across a gallery to a riser, its mouth tapped for a plug down into the gallery's side
    tapped = True

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 60 * mm)
        self.gallery_at = Datum.frame(at=(-40 * mm, -12 * mm, 26 * mm), normal="-x")
        self.gallery = Holes(11 * mm, until="all").through(self.gallery_at)
        self.side = Datum.frame(at=(0 * mm, -30 * mm, 30 * mm), normal="-y")
        self.cross = Holes(8 * mm, depth=40 * mm, until="all").through(self.side)
        if self.tapped:
            self.tap = Holes(9 * mm, depth=16 * mm).through(self.side)


def test_a_drilling_starts_where_the_wider_hole_at_its_mouth_does():
    assert levels(Plugged, "cnc-hole-entry", tapped=False) == []
    assert levels(Plugged, "cnc-hole-entry") == []  # what the tap leaves of its start is the gallery's far side


def test_a_hole_that_comes_out_is_drilled_from_its_better_end():
    assert levels(Channel, "cnc-hole-entry", depth=None) == []
