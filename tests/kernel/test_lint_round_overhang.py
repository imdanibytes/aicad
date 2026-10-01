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
from aicad.core.units import Length, deg, mm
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


def test_a_small_ball_underside_is_not_flagged():
    assert [d for d in overhangs(Ball(r=2 * mm)) if "ball.ball" in d.message] == []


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
    meets the (flagged) flat underside."""

    r: Length = 2 * mm

    def build(self):
        self.post = Box(20 * mm, 20 * mm, 20 * mm)
        self.deck = Box(60 * mm, 40 * mm, 10 * mm).on(self.post.top)
        self.round = Fillet(self.r, edges_between=(self.deck.front, self.deck.bottom))


def test_a_narrow_round_on_an_overhang_is_not_flagged_and_a_wide_one_is():
    narrow = overhangs(RoundedDeck(r=2 * mm))
    assert narrow and not [d for d in narrow if "round.face" in d.message]  # only the flat underside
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
