"""The overhang lint on round holes and curved faces (friction 21): a curved
face is sampled across its surface, not read at one mid-UV normal, and a
round top or underside whose downward-facing part is at most `[fdm]
max_round_top` across (5mm by default) is not flagged, while a wider one
is, saying how wide it is and what to do.

Oracles are written here from the fixtures' own numbers (the hole's
diameter, the ball's radius), never from the lint's helpers."""
import math
import time

import pytest

from aicad.checks import max_overhang
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Fillet, Holes, Revolve
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Angle, Length, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.lint import lint
from aicad.kernel.measure import run_checks
from aicad.profile import Profile

WALL_H = 40.0  # mm: the walls below stand on z = 0, 40mm tall, centred on x and y


def fdm(**fields) -> Profile:
    return Profile(process="fdm", **fields)


def overhangs(part, **fields):
    return [d for d in lint(evaluate(part), fdm(**fields)) if d.code == "potential-overhang"]


class HoledWall(Part):
    """A 4mm upright wall with one round hole through it, along y: its top
    is a round roof."""

    d: Length = 12 * mm

    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.hole = Holes(self.d).through(self.wall.front)

    def checks(self):
        yield max_overhang()


@pytest.mark.parametrize("d", [12.0, 20.0])
def test_a_large_round_hole_in_an_upright_wall_is_flagged(d):
    diags = overhangs(HoledWall(d=d * mm))
    assert len(diags) == 1, [x.message for x in diags]
    (x,) = diags
    assert x.level == "warning" and x.path == "holed_wall"
    assert x.measured.value == pytest.approx(90.0, abs=1e-3) and x.measured.dim == "angle"
    assert str(x.expected) == "<= 45deg"
    assert f"round top {d:g}mm across; use a teardrop or pointed top" in x.message
    assert "hole.wall" in x.message
    # located at the top of the hole (its roof), not its centroid on the axis
    assert x.location == pytest.approx((0.0, x.location[1], WALL_H / 2 + d / 2), abs=1e-3)
    assert -2.0 - 1e-6 <= x.location[1] <= 2.0 + 1e-6


@pytest.mark.parametrize("d", [3.0, 4.8])
def test_a_small_round_hole_in_an_upright_wall_is_not_flagged(d):
    assert overhangs(HoledWall(d=d * mm)) == []


def test_the_round_top_limit_is_a_project_setting():
    assert overhangs(HoledWall(d=12 * mm), max_round_top=15 * mm) == []
    assert overhangs(HoledWall(d=4.8 * mm), max_round_top=4 * mm) != []


def test_a_vertical_hole_has_no_round_top_until_the_print_direction_lies_across_it():
    class Drilled(Part):
        def build(self):
            self.block = Box(40 * mm, 40 * mm, 20 * mm)
            self.hole = Holes(12 * mm).through(self.block.top)

    assert overhangs(Drilled()) == []  # along z: the hole's wall is vertical
    (x,) = overhangs(Drilled(), print_direction=(0, 1, 0))  # along y: its +y side is a roof
    assert "round top 12mm across" in x.message
    assert x.location[1] == pytest.approx(6.0, abs=1e-3)


class SplitHole(Part):
    """A 9mm hole whose roof and floor are cut through by a 1mm slit, so its
    wall is two faces, each 4mm across: they are one round top 9mm across."""

    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.hole = Holes(9 * mm).through(self.wall.front)
        self.slit = Extrude(Sketch.rect(1 * mm, 20 * mm).on(self.wall.front), 4 * mm, cut=True)


def test_a_hole_split_into_several_faces_is_measured_whole():
    part = SplitHole()
    built = evaluate(part)
    assert len(list(built.faces(part.hole.wall))) == 2  # the fixture does split the hole's wall
    diags = [d for d in lint(built, fdm()) if d.code == "potential-overhang" and "hole.wall" in d.message]
    assert len(diags) == 2, [d.message for d in diags]
    # the roof's steepest point left is at the slit's edge, 0.5mm off the axis
    steepest = math.degrees(math.acos(0.5 / 4.5))
    for x in diags:
        assert "round top 9mm across" in x.message
        assert x.measured.value == pytest.approx(steepest, abs=1e-3)


def pointed(width: float, height: float):
    """An opening with a 45deg pointed top (the fdm guide's `pointed()`)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w * mm, -h * mm)).line_to((w * mm, -h * mm)).line_to((w * mm, h * mm))
            .line_to((0 * mm, (h + w) * mm)).line_to((-w * mm, h * mm)).close())


def teardrop(d: float):
    """A round opening `d` across with a 45deg point on top: the circle's
    arc from one 45deg tangent point round the bottom to the other, then
    the two tangent lines to the point."""
    r = d / 2
    s = r / math.sqrt(2)
    return (Sketch.path(start=(s * mm, s * mm)).arc_to((-s * mm, s * mm), center=(0 * mm, 0 * mm), ccw=False)
            .line_to((0 * mm, r * math.sqrt(2) * mm)).close())


class Pointed(Part):
    """A 20 x 10mm opening with a 45deg pointed top."""

    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.opening = Extrude(pointed(20, 10).on(self.wall.front), 4 * mm, cut=True)


class Teardrop(Part):
    """A 30mm round opening with a 45deg pointed top."""

    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.opening = Extrude(teardrop(30).on(self.wall.front), 4 * mm, cut=True)


def test_a_pointed_top_is_not_flagged():
    assert overhangs(Pointed()) == []


def test_a_30mm_teardrop_is_not_flagged():
    assert overhangs(Teardrop()) == []


def test_a_teardrop_under_a_stricter_limit_is_flagged_point_and_arc():
    # Its point's sides and its arc's ends are 45deg from vertical: past a
    # 40deg limit, so the point must be steeper (the fdm guide's advice).
    diags = overhangs(Teardrop(), max_overhang=40 * deg)
    assert len(diags) == 3
    assert all(d.measured.value == pytest.approx(45.0, abs=1e-3) for d in diags)
    (arc,) = [d for d in diags if "round" in d.message]
    assert "round top 30mm across" in arc.message


class Ball(Part):
    """A ball of radius `r` on a 2mm post: its underside is round and
    convex."""

    r: Length = 10 * mm

    def build(self):
        self.post = Cylinder(1 * mm, 10 * mm)
        r = self.r
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 9 * mm), normal="-y")
        half = Sketch.path(start=(0 * mm, 0 * mm)).arc_to((0 * mm, 2 * r), center=(0 * mm, r), ccw=False).close()
        self.ball = Revolve(half.on(self.plane), axis="v")


def test_a_ball_underside_is_flagged():
    diags = overhangs(Ball())
    assert diags
    (x,) = [d for d in diags if "ball.ball" in d.message]
    assert "round underside 20mm across; use a chamfer or cone under it" in x.message
    # its steepest point is where it meets the 1mm post: the normal there is
    # asin(1/10) off straight down
    assert x.measured.value == pytest.approx(90.0 - math.degrees(math.asin(1 / 10)), abs=1e-3)


def test_a_small_ball_on_a_post_is_flagged():
    # 4mm across, but its lowest line (where it meets the post, 1mm off the
    # axis) hangs above the plate (harden-2 fix round 2): judged like a planar underside
    (x,) = [d for d in overhangs(Ball(r=2 * mm)) if "ball.ball" in d.message]
    assert "round underside 4mm across off the plate; use a chamfer or cone under it" in x.message
    assert x.measured.value == pytest.approx(90.0 - math.degrees(math.asin(1 / 2)), abs=1e-3)


class BallOnThePlate(Part):
    """A ball resting on the plate: only its lowest point is held up."""

    r: Length = 10 * mm

    def build(self):
        self.plane = Datum.frame(normal="-y")
        r = self.r
        half = Sketch.path(start=(0 * mm, 0 * mm)).arc_to((0 * mm, 2 * r), center=(0 * mm, r), ccw=False).close()
        self.ball = Revolve(half.on(self.plane), axis="v")


def test_a_ball_resting_on_the_plate_still_overhangs_above_it():
    (x,) = overhangs(BallOnThePlate())
    assert "round underside 20mm across" in x.message
    assert x.measured.value == pytest.approx(90.0, abs=1e-3)
    assert x.location[2] == pytest.approx(0.0, abs=1e-3)


class FilletedFoot(Part):
    """A block on the plate whose bottom edges are rounded (radius `r`):
    the rounds rise from the plate."""

    r: Length = 2 * mm

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 20 * mm)
        self.round = Fillet(self.r, edges_between=(self.block.front, self.block.bottom))


def test_a_rounded_bottom_edge_passes_when_narrow_and_is_flagged_when_wide():
    assert overhangs(FilletedFoot(r=2 * mm)) == []
    (x,) = overhangs(FilletedFoot(r=8 * mm))
    assert "round underside 8mm across; use a chamfer or cone under it" in x.message


class Dome(Part):
    """A block with a 20mm spherical cavity: its upper half is a concave dome."""

    def build(self):
        self.block = Box(40 * mm, 40 * mm, 40 * mm)
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="-y")
        half = (Sketch.path(start=(0 * mm, 0 * mm)).arc_to((0 * mm, 20 * mm), center=(0 * mm, 10 * mm), ccw=False)
                .close())
        self.cavity = Revolve(half.on(self.plane), axis="v", cut=True)


def test_a_dome_underside_is_flagged():
    (x,) = overhangs(Dome())
    assert "round top 20mm across" in x.message
    assert x.measured.value == pytest.approx(90.0, abs=1e-3)
    assert x.location == pytest.approx((0.0, 0.0, 30.0), abs=1e-3)


class RoundedDeck(Part):
    """A deck overhanging a post, its front-bottom edge rounded with radius
    `r`: the round's lower part is steeper than 45deg, up to 90deg where it
    meets the (flagged) flat underside, with nothing below it."""

    r: Length = 2 * mm

    def build(self):
        self.post = Box(20 * mm, 20 * mm, 20 * mm)
        self.deck = Box(60 * mm, 40 * mm, 10 * mm).on(self.post.top)
        self.round = Fillet(self.r, edges_between=(self.deck.front, self.deck.bottom))


def test_a_round_on_an_overhang_is_flagged_narrow_or_wide():
    # its lowest line meets the deck's flat underside, above the plate
    (narrow,) = [d for d in overhangs(RoundedDeck(r=2 * mm)) if "round.face" in d.message]
    assert "round underside 2mm across off the plate" in narrow.message
    wide = [d for d in overhangs(RoundedDeck(r=7 * mm)) if "round.face" in d.message]
    assert len(wide) == 1
    assert "round underside 7mm across" in wide[0].message
    assert wide[0].measured.value == pytest.approx(90.0, abs=1e-3)


def test_the_max_overhang_check_agrees_with_the_lint():
    def result(d):
        (r,) = [r for r in run_checks(evaluate(HoledWall(d=d * mm)), Profile()) if r.name == "max_overhang"]
        return r

    small, large = result(4.8), result(12.0)
    assert small.status == "pass" and small.measured.value == pytest.approx(0.0)
    assert large.status == "fail" and large.measured.value == pytest.approx(90.0, abs=1e-3)


def test_the_max_overhang_check_passes_a_teardrop_at_the_limit():
    class Checked(Teardrop):
        def checks(self):
            yield max_overhang()

    (r,) = [r for r in run_checks(evaluate(Checked()), Profile()) if r.name == "max_overhang"]
    assert r.status == "pass" and r.measured.value == pytest.approx(45.0)


class HoleRow(Part):
    """Two rows of twenty 8mm holes: forty round tops."""

    def build(self):
        self.wall = Box(210 * mm, 4 * mm, WALL_H * mm)
        at = [((i - 9.5) * 10 * mm, v * mm) for i in range(20) for v in (-8, 8)]
        self.holes = Holes(8 * mm, at=at).through(self.wall.front)


def test_forty_round_tops_lint_in_bounded_time():
    built = evaluate(HoleRow())
    start = time.perf_counter()
    diags = [d for d in lint(built, fdm()) if d.code == "potential-overhang"]
    elapsed = time.perf_counter() - start
    assert len(diags) == 40 and all("round top 8mm across" in d.message for d in diags)
    assert elapsed < 5.0, elapsed


def test_max_round_top_reads_from_the_fdm_section(tmp_path):
    from aicad.errors import AicadError
    from aicad.profile import load_profile

    path = tmp_path / "project.toml"
    path.write_text('[fdm]\nmax_round_top = "8mm"\n')
    assert load_profile(path).max_round_top == 8 * mm
    assert Profile().max_round_top == 5 * mm
    path.write_text('[fdm]\nmax_round_top = "8deg"\n')
    with pytest.raises(AicadError, match="fdm.max_round_top: expected a length like 8mm"):
        load_profile(path)


# --- fix round 1: cones, hanging convex rounds, freeform faces, speed ----------------------


def turned_plane(turn: float, at=(0.0, 0.0, 0.0)):
    """A vertical sketch plane through `at`, its normal turned `turn` degrees
    about z from -y: a revolve on it turns about the vertical line through
    `at` with its seam turned too (the part rotated about the print axis)."""
    a = math.radians(turn)
    return Datum.frame(at=tuple(c * mm for c in at), normal=(-math.sin(a), -math.cos(a), 0.0))


class DrillPointRoof(Part):
    """A blind hole `d` across drilled up from the bed into a block, ending in
    a drill point with a `tip` included angle: its roof is a cone whose sides
    are tip/2 from vertical (59deg for a 118deg drill)."""

    d: Length = 16 * mm
    tip: Angle = 118 * deg
    turn: Angle = 0 * deg

    def build(self):
        self.block = Box(40 * mm, 40 * mm, 30 * mm)
        r, depth = self.d.value / 2, 12.0
        apex = depth + r / math.tan(math.radians(self.tip.value / 2))
        profile = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((r * mm, 0 * mm)).line_to((r * mm, depth * mm))
                   .line_to((0 * mm, apex * mm)).close())
        self.plane = turned_plane(self.turn.value)
        self.hole = Revolve(profile.on(self.plane), axis="v", cut=True)


class ConeOnPost(Part):
    """A cone `d` across, point down, on a 2mm post: its underside is a
    convex cone whose sides are tip/2 from vertical."""

    d: Length = 16 * mm
    tip: Angle = 118 * deg
    turn: Angle = 0 * deg

    def build(self):
        self.post = Cylinder(1 * mm, 10 * mm)
        r = self.d.value / 2
        rim = 9.0 + r / math.tan(math.radians(self.tip.value / 2))
        profile = (Sketch.path(start=(0 * mm, 9 * mm)).line_to((r * mm, rim * mm)).line_to((r * mm, (rim + 2) * mm))
                   .line_to((0 * mm, (rim + 2) * mm)).close())
        self.plane = turned_plane(self.turn.value)
        self.cone = Revolve(profile.on(self.plane), axis="v")


@pytest.mark.parametrize("turn", [0.0, 17.0, 45.0, 73.0])
@pytest.mark.parametrize("d", [10.0, 16.0])
@pytest.mark.parametrize("fixture,face", [(DrillPointRoof, "hole.side"), (ConeOnPost, "cone.side")])
def test_a_steep_cone_is_flagged_by_its_angle_at_any_turn_about_the_print_axis(fixture, face, d, turn):
    diags = [x for x in overhangs(fixture(d=d * mm, turn=turn * deg)) if face in x.message]
    assert len(diags) == 1, [x.message for x in overhangs(fixture(d=d * mm, turn=turn * deg))]
    (x,) = diags
    assert x.measured.value == pytest.approx(59.0, abs=1e-3)  # the drill's 118deg tip: sides 59deg from vertical
    assert "round" not in x.message  # a cone is a straight-line overhang, never a round top


@pytest.mark.parametrize("fixture", [DrillPointRoof, ConeOnPost])
def test_a_cone_within_the_limit_is_not_flagged(fixture):
    assert overhangs(fixture(d=16 * mm, tip=60 * deg, turn=17 * deg)) == []  # sides 30deg from vertical


class Peg(Part):
    """A round peg `d` across sticking 30mm out of an upright wall."""

    d: Length = 4.8 * mm

    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.peg = Extrude(Sketch.circle(self.d / 2).on(self.wall.front), 30 * mm)


class Rod(Part):
    """A 4mm rod bridging the 80mm between two posts, 20mm up."""

    def build(self):
        self.plane = Datum.frame(at=(-45 * mm, 0 * mm, 20 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(2 * mm).on(self.plane), 90 * mm)
        self.posts = Extrude(Sketch.rect(10 * mm, 10 * mm).at_each([(-45 * mm, 0 * mm), (45 * mm, 0 * mm)]), 30 * mm)


class HangingRing(Part):
    """A ring of 4mm round section, 30mm across, lying flat 20mm up and
    held by one post through its rim."""

    def build(self):
        self.post = Extrude(Sketch.rect(6 * mm, 6 * mm).at(15 * mm, 0 * mm), 30 * mm)
        self.plane = Datum.frame(at=(15 * mm, 0 * mm, 20 * mm), normal="-y")
        self.ring = Revolve(Sketch.circle(2 * mm).on(self.plane), axis="v", offset=-15 * mm)


@pytest.mark.parametrize("fixture,face,across", [(Peg, "peg.side", 4.8), (Rod, "rod.side", 4.0),
                                                 (HangingRing, "ring.side", 4.0)])
def test_a_narrow_round_underside_off_the_plate_is_flagged(fixture, face, across):
    diags = [x for x in overhangs(fixture()) if face in x.message]
    assert len(diags) >= 1, [x.message for x in overhangs(fixture())]
    for x in diags:
        assert x.measured.value == pytest.approx(90.0, abs=1e-3)
        assert f"round underside {across:g}mm across off the plate; use a chamfer or cone under it" in x.message
    assert any(x.location[2] == pytest.approx(18.0 if fixture is not Peg else WALL_H / 2 - 2.4, abs=1e-3)
               for x in diags)  # on the round's lowest line


def test_a_round_underside_on_the_plate_follows_the_size_rule():
    # FilletedFoot's round lies on the plate along its lowest line
    assert overhangs(FilletedFoot(r=4.9 * mm)) == []
    (x,) = overhangs(FilletedFoot(r=5.1 * mm))
    assert "round underside 5.1mm across; use a chamfer or cone under it" in x.message
    assert "off the plate" not in x.message


def test_a_small_ball_on_the_plate_passes():
    # its lowest point is on the plate: a 4mm round underside resting on it
    assert overhangs(BallOnThePlate(r=2 * mm)) == []


def arc_opening():
    """A 16mm round arc from 60deg (a steep, 4mm-wide downward part) round
    the bottom to 170deg (a shallow 10deg one), closed by a vertical side
    and a 45deg roof: one cylindrical face with two separate downward parts."""
    r = 8.0
    a, b = (r * math.cos(math.radians(60)), r * math.sin(math.radians(60))), \
        (r * math.cos(math.radians(170)), r * math.sin(math.radians(170)))
    top = a[1] + (a[0] - b[0])
    return (Sketch.path(start=(a[0] * mm, a[1] * mm))
            .arc_to((b[0] * mm, b[1] * mm), center=(0 * mm, 0 * mm), ccw=False)
            .line_to((b[0] * mm, top * mm)).close())


class ArcOpening(Part):
    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.opening = Extrude(arc_opening().on(self.wall.front), 4 * mm, cut=True)

    def checks(self):
        yield max_overhang()


def test_lint_and_check_measure_a_face_with_two_downward_parts_alike():
    # Only the steep part (60deg, 4mm across) is the round; the shallow
    # part (10deg) is not, so neither the lint nor the check flags the arc,
    # and the check's steepest face is the 45deg roof.
    built = evaluate(ArcOpening())
    assert [d for d in lint(built, fdm()) if d.code == "potential-overhang"] == []
    (r,) = [r for r in run_checks(built, Profile()) if r.name == "max_overhang"]
    assert r.status == "pass" and r.measured.value == pytest.approx(45.0, abs=1e-6)
    # at a 70deg round-top limit of 3mm, both flag the arc at 60deg
    strict = fdm(max_round_top=3 * mm)
    (x,) = [d for d in lint(built, strict) if d.code == "potential-overhang"]
    assert "round top 4mm across" in x.message and x.measured.value == pytest.approx(60.0, abs=1e-6)
    (r,) = [r for r in run_checks(built, strict) if r.name == "max_overhang"]
    assert r.status == "fail" and r.measured.value == pytest.approx(60.0, abs=1e-6)


def nurbs(shape):
    """`shape` with every face converted to a BSpline surface: freeform."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert

    return BRepBuilderAPI_NurbsConvert(shape, True).Shape()


def freeform_overhangs(part, **fields):
    from aicad.kernel.lint import overhangs as raw

    profile = fdm(**fields)
    shape = nurbs(evaluate(part).local_body.shape)
    return list(raw(shape, profile.print_direction, profile.max_overhang.value, profile.max_round_top.value))


def test_a_freeform_flat_bottom_on_the_plate_is_not_an_overhang():
    class Block(Part):
        def build(self):
            self.block = Box(30 * mm, 20 * mm, 10 * mm)

    assert freeform_overhangs(Block()) == []


def test_a_freeform_round_hole_is_measured_like_a_round_one():
    (x,) = freeform_overhangs(HoledWall(d=12 * mm))
    assert x.width == pytest.approx(12.0, abs=0.05) and x.concave
    assert x.angle == pytest.approx(90.0, abs=1e-2)
    assert freeform_overhangs(HoledWall(d=3 * mm)) == []


@pytest.mark.parametrize("turn", [0.0, 17.0, 45.0, 73.0])
def test_a_freeform_cone_is_judged_on_its_flattest_curvature(turn):
    # Its curvature across grows toward the point: read at its smallest,
    # the round is the cone's whole width, so it is flagged.
    found = [x for x in freeform_overhangs(DrillPointRoof(d=16 * mm, turn=turn * deg)) if x.angle > 50]
    assert found and all(x.angle == pytest.approx(59.0, abs=1e-2) for x in found)


class HoleGrid(Part):
    """441 vertical 4mm holes through a plate."""

    def build(self):
        self.block = Box(220 * mm, 220 * mm, 10 * mm)
        at = [((i - 10) * 10 * mm, (j - 10) * 10 * mm) for i in range(21) for j in range(21)]
        self.holes = Holes(4 * mm, at=at).through(self.block.top)


class HoleWall(Part):
    """420 horizontal 8mm holes through an upright wall."""

    def build(self):
        self.wall = Box(430 * mm, 4 * mm, 110 * mm)
        at = [((i - 20.5) * 10 * mm, (j - 4.5) * 10 * mm) for i in range(42) for j in range(10)]
        self.holes = Holes(8 * mm, at=at).through(self.wall.front)


def _lint_time(built) -> tuple[float, list]:
    best, diags = math.inf, []
    for _ in range(3):
        start = time.perf_counter()
        diags = [d for d in lint(built, fdm()) if d.code == "potential-overhang"]
        best = min(best, time.perf_counter() - start)
    return best, diags


def test_many_holes_lint_fast():
    # Targets: 441 vertical holes in 100ms, 420 horizontal ones in 300ms
    # (about 1.3s and 3.8s before the analytic paths); bounds have a wide margin.
    elapsed, diags = _lint_time(evaluate(HoleGrid()))
    assert diags == [] and elapsed < 0.5, elapsed
    elapsed, diags = _lint_time(evaluate(HoleWall()))
    assert len(diags) == 420 and elapsed < 1.5, elapsed


# --- fix round 2: the plate rule, the torus's tube, a sphere's width, tilted faces ----------
#
# A convex round underside no wider than `max_round_top` is exempt only when
# its lowest line lies on the build plate; one hanging above it is judged like
# a planar underside. Fixtures are turned about the print axis (the evaluated
# body rotated about z) and the print direction tilted slightly: a verdict
# must not flip.


def rotated(shape, turn: float):
    """`shape` turned `turn` degrees about the world z axis."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def tilted(tilt: float, toward: float = 0.0):
    """+z tilted `tilt` degrees toward the horizontal direction `toward`
    degrees about z from +x."""
    t, a = math.radians(tilt), math.radians(toward)
    return (math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t))


def rounds(shape, direction=(0.0, 0.0, 1.0), max_round=5.0):
    """The rounds the raw reading flags: (width, concave, on_plate, angle)."""
    from aicad.kernel.lint import overhangs as raw

    return [x for x in raw(shape, direction, 45.0, max_round) if x.width is not None]


def verdict(found) -> list:
    return sorted((round(x.width, 2), x.concave, x.on_plate) for x in found)


def body(part):
    return evaluate(part).local_body.shape


class Cove(Part):
    """A 10mm post under a 40mm deck, the inside corner between them rounded
    with radius `r`: a concave torus about the print axis, steepest (90deg)
    where it meets the deck."""

    r: Length = 2 * mm

    def build(self):
        self.post = Cylinder(5 * mm, 20 * mm)
        self.deck = Box(40 * mm, 40 * mm, 5 * mm).on(self.post.top)
        self.cove = Fillet(self.r, edges_between=(self.post.side, self.deck.bottom))


class Disc(Part):
    """A 30mm disc on the plate, its bottom edge rounded with radius `r`: a
    convex torus about the print axis whose lowest circle lies on the plate."""

    r: Length = 2 * mm

    def build(self):
        self.disc = Cylinder(15 * mm, 10 * mm)
        self.round = Fillet(self.r, edges_between=(self.disc.side, self.disc.bottom))


class RingOnThePlate(Part):
    """A ring of 4mm round section, 30mm across, lying on the plate."""

    def build(self):
        self.plane = Datum.frame(at=(15 * mm, 0 * mm, 2 * mm), normal="-y")
        self.ring = Revolve(Sketch.circle(2 * mm).on(self.plane), axis="v", offset=-15 * mm)


def rounded_box(r: float):
    """A 30 x 30 x 20mm box on the plate with every edge rounded `r`: its
    corners are eighths of a sphere (OCCT's corner blend for equal radii)."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    box = BRepPrimAPI_MakeBox(gp_Pnt(-15, -15, 0), 30, 30, 20).Shape()
    fillet = BRepFilletAPI_MakeFillet(box)
    edges = TopExp_Explorer(box, TopAbs_EDGE)
    while edges.More():
        fillet.Add(r, TopoDS.Edge(edges.Current()))
        edges.Next()
    return fillet.Shape()


# (shape, its expected flagged rounds as (width, concave, on_plate)), widths
# from the fixtures' numbers: a torus across its tube (a quarter-turn round
# its radius, a whole tube's underside its diameter), a sphere through its
# centre (a ball its diameter, a box corner its radius).
TORI = {
    "hanging ring": (lambda: body(HangingRing()), [(4.0, False, False)]),
    "cove r2": (lambda: body(Cove(r=2 * mm)), []),
    "cove r6": (lambda: body(Cove(r=6 * mm)), [(6.0, True, None)]),
    "disc r2": (lambda: body(Disc(r=2 * mm)), []),
    "disc r6": (lambda: body(Disc(r=6 * mm)), [(6.0, False, True)]),
    "ring on the plate": (lambda: body(RingOnThePlate()), []),
}
SPHERES = {
    "ball r2 on a post": (lambda: body(Ball(r=2 * mm)), [(4.0, False, False)]),
    "ball r10 on a post": (lambda: body(Ball(r=10 * mm)), [(20.0, False, False)]),
    "ball r2 on the plate": (lambda: body(BallOnThePlate(r=2 * mm)), []),
    "dome": (lambda: body(Dome()), [(20.0, True, None)]),
    "rounded box r4": (lambda: rounded_box(4.0), []),
}


@pytest.mark.parametrize("name", list(TORI) + list(SPHERES))
def test_a_round_reads_the_same_at_every_turn_about_the_print_axis(name):
    # Finding 1 (re-review): a torus's tube centre was taken at p's height on
    # the axis, so about the print axis concave vs convex was float noise.
    make, expected = {**TORI, **SPHERES}[name]
    shape = make()
    angles = set()
    for turn in range(0, 360, 5):
        found = rounds(rotated(shape, turn))
        assert sorted(set(verdict(found))) == expected, (turn, verdict(found))
        angles |= {round(x.angle, 3) for x in found}
    assert len(angles) <= 1, angles  # a ball on a post at its steepest, where it meets the post; else 90deg


# Tilted 1deg, a line or circle lying on the plate lifts off it (the rounded
# box's bottom edges, the ring on the plate: see the tests below); a round
# that faces straight down at one point keeps it on the plate, or off it.
@pytest.mark.parametrize("name,tilt", [(n, t) for n in list(TORI) + list(SPHERES) for t in (0.01, 1.0)
                                       if t < 0.1 or n not in ("rounded box r4", "ring on the plate")])
def test_a_round_reads_the_same_tilted_slightly(name, tilt):
    make, expected = {**TORI, **SPHERES}[name]
    shape = make()
    for turn in (0, 25, 90):
        for toward in (0.0, 45.0, 200.0):
            found = rounds(rotated(shape, turn), tilted(tilt, toward))
            got = sorted({(x.concave, x.on_plate) for x in found})
            assert got == [(c, p) for _w, c, p in expected], (turn, toward, verdict(found))
            for x in found:  # the width read across the tilted round moves with the tilt, no more
                assert x.width == pytest.approx(expected[0][0], rel=0.02), (turn, toward, verdict(found))


def test_a_rounded_box_corner_reads_its_radius_like_the_edges_beside_it():
    # Finding 4: the corner's eighth of a sphere read r*sqrt(2) (its hull's
    # diameter seen from above), so it warned while its edges (r) passed.
    assert rounds(rounded_box(4.0)) == []
    found = rounds(rounded_box(4.0), max_round=3.9)
    assert len(found) == 8  # four bottom edges, four bottom corners
    assert all(x.width == pytest.approx(4.0, abs=1e-3) and x.concave is False and x.on_plate for x in found)


@pytest.mark.parametrize("turn", range(0, 360, 15))
def test_a_ring_lying_on_the_plate_tilted_lifts_off_it(turn):
    # Tilted 1deg, it touches the plate at one point; it faces straight down
    # there and at a point on the inner side of its tube, 2 x 15mm x sin(1deg)
    # (0.52mm) up: its lowest line is both, so it hangs, whichever the climb finds.
    shape = rotated(body(RingOnThePlate()), turn)
    for toward in (0.0, 45.0, 200.0):
        found = rounds(shape, tilted(1.0, toward))
        assert found and all(x.on_plate is False and x.width == pytest.approx(4.0, rel=0.02) for x in found)
        assert rounds(shape, tilted(0.01, toward)) == []  # 0.005mm up: still on the plate


class Bead(Part):
    """A 4mm round bead along an upright wall, 20mm up, its axis `out` from
    the wall's front face: 0 half-embedded, 1.9mm just into it (it must
    overlap to fuse), reaching 3.9mm out from the wall."""

    out: Length = 0 * mm

    def build(self):
        self.wall = Box(60 * mm, 4 * mm, WALL_H * mm)
        self.plane = Datum.frame(at=(-25 * mm, -2 * mm - self.out, 20 * mm), normal="+x")
        self.bead = Extrude(Sketch.circle(2 * mm).on(self.plane), 50 * mm)


@pytest.mark.parametrize("out,across", [(0.0, 2.0), (1.9, 3.9)])
def test_a_bead_along_a_wall_is_flagged_embedded_or_touching(out, across):
    # Finding 3: a probe landing ON the wall counted as support, so a bead
    # half in the wall passed while the same bead touching it warned. Its
    # lowest line hangs above the plate either way.
    diags = [x for x in overhangs(Bead(out=out * mm)) if "bead" in x.message]
    assert diags, [x.message for x in overhangs(Bead(out=out * mm))]
    for x in diags:
        assert x.measured.value == pytest.approx(90.0, abs=1e-3)
        assert f"round underside {across:g}mm across off the plate" in x.message
        assert x.location[2] == pytest.approx(18.0, abs=1e-3)


class Wedge(Part):
    """A block on the plate whose front underside rises from the plate at
    `rise` from horizontal: a planar face touching the plate along one edge."""

    rise: Angle = 20 * deg

    def build(self):
        run = 10.0 / math.tan(math.radians(self.rise.value))
        side = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((20 * mm, 0 * mm)).line_to(((20 + run) * mm, 10 * mm))
                .line_to(((20 + run) * mm, 20 * mm)).line_to((0 * mm, 20 * mm)).close())
        self.plane = Datum.frame(normal="-y")
        self.block = Extrude(side.on(self.plane), 20 * mm)


def test_a_tilted_face_rising_from_the_plate_is_judged():
    # Finding 7: a planar face was skipped when its lowest point was on the
    # plate, so a 70deg underside rising from it passed; only a face lying on
    # the plate is skipped now.
    (x,) = overhangs(Wedge(rise=20 * deg))
    assert x.measured.value == pytest.approx(70.0, abs=1e-6)
    assert overhangs(Wedge(rise=45 * deg)) == []  # at the limit
    assert overhangs(Wedge(rise=60 * deg)) == []
