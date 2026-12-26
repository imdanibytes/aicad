"""Thin round walls that buckle: on a regular grid, factored whole, a piece of one between its mirrors, and what its dents
take off, against the textbook's perfect tube and NASA SP-8007's factors."""
import math

import pytest

from aicad import Assembly, Datum, N, Part, Revolve, Sim, Sketch, build, deg, given, limit, mm
from aicad.kits import solid
from aicad.kits.solid.knockdown import RIBBED, RoundWall


R, T, LONG = 100.0, 2.0, 120.0  # mm: the middle of the wall, its thickness and length
E = 200000.0
PERFECT = 2 * math.pi * E * T ** 2 / math.sqrt(3 * (1 - 0.3 ** 2))  # N, a perfect long tube's (Timoshenko)
PLAIN = 1 - 0.901 * (1 - math.exp(-math.sqrt(R / T) / 16))


class Tube(Part):
    """`turn` degrees of a tube, `long` of it."""

    material, process = "steel", "cnc"
    turn, long, thick = 360.0, LONG, T

    def build(self):
        self.axial = Datum.axial()
        a, b = R - self.thick / 2, R + self.thick / 2
        self.wall = Revolve(Sketch.polygon(points=[(a * mm, 0 * mm), (b * mm, 0 * mm), (b * mm, self.long * mm), (a * mm, self.long * mm)])
                            .on(self.axial), angle=self.turn * deg)
        self.port("foot", self.wall.side[0])
        self.port("head", self.wall.side[2])
        self.port("outside", self.wall.side[1])
        if self.turn < 360:
            self.port("start", self.wall.start)
            self.port("end", self.wall.end)


class Pressed(Assembly):
    """The whole tube, its foot held and its head free to move only along it."""

    Tube, share, extra = Tube, 1.0, {}

    def build(self):
        self.tube = self.Tube()

    def sims(self):
        yield Sim("pressed", given(self.tube.head, force=(0 * N, 0 * N, -PERFECT * self.share * N)))

    def held(self):
        return {"held": [self.tube.foot], "slides": [self.tube.head]}

    def checks(self):
        yield solid.buckling(self.tube, name="buckles", **self.held(), **self.extra)


class Quartered(Pressed):
    """An eighth of it: a quarter turn of its upper half."""

    Tube, share = type("Eighth", (Tube,), {"turn": 90.0, "long": LONG / 2}), 0.25

    def held(self):
        return {"mirrors": [self.tube.start, self.tube.end, self.tube.foot], "slides": [self.tube.head]}


def buckles(rig):
    [check] = [c for c in build(rig, level="heavy").checks if c.name.startswith("buckles in")]
    return check


def test_a_thin_tube_is_held_to_what_one_with_its_dents_is_sure_of():
    check = buckles(Quartered())
    assert check.measured == pytest.approx(PLAIN, rel=0.08), check.message
    assert "NASA SP-8007" in check.message and "2mm thick" in check.message


def test_a_piece_between_its_mirrors_buckles_as_the_whole_does():
    whole, piece = buckles(Pressed()), buckles(Quartered())
    assert piece.measured == pytest.approx(whole.measured, rel=0.05), (whole.message, piece.message)


def test_a_design_may_say_what_its_walls_were_tested_to_carry():
    check = buckles(type("Tested", (Quartered,), {"extra": {"knockdown": 0.9}})())
    assert check.measured == pytest.approx(0.9, rel=0.08) and "as the design says" in check.message


class Column(Quartered):
    """A quarter of a tube so long that it bends away before its wall dents; its sections stay round."""

    Tube = type("Long", (Tube,), {"turn": 90.0, "long": 3000.0, "thick": 4.0})
    share = 1e6 / PERFECT / 4


def test_a_slender_tube_bends_away_and_nothing_is_taken_off():
    a, b = R - 2, R + 2
    euler = math.pi ** 2 * E * math.pi / 4 * (b ** 4 - a ** 4) / 6000.0 ** 2  # all 6m of it, its ends free to tilt
    check = buckles(Column())
    assert "NASA" not in check.message, check.message
    assert check.measured == pytest.approx(euler / 1e6, rel=0.04)


class Cone(Part):
    material, process = "steel", "cnc"

    def build(self):
        self.axial = Datum.axial()
        self.wall = Revolve(Sketch.polygon(points=[(100 * mm, 0 * mm), (103 * mm, 0 * mm), (63 * mm, 100 * mm), (60 * mm, 100 * mm)])
                            .on(self.axial), angle=90 * deg)
        self.port("foot", self.wall.side[0])
        self.port("head", self.wall.side[2])
        self.port("start", self.wall.start)
        self.port("end", self.wall.end)


def test_a_limit_does_not_pass_on_a_curved_wall_no_published_factor_covers():
    class Pushed(Quartered):
        Tube, share = Cone, 0.01

        def held(self):
            return {"held": [self.tube.foot], "mirrors": [self.tube.start, self.tube.end]}

        def build(self):
            super().build()
            limit(self, "buckling_factor", at_least=1)

    judged = [c for c in build(Pushed(), level="heavy").checks if "buckling_factor" in c.name and c.code]
    assert [c.code for c in judged] == ["not-shown"], judged
    assert "no round cylinder" in judged[0].message and "knockdown=" in judged[0].message


@pytest.mark.parametrize("held, words", [
    (lambda rig: {"mirrors": [rig.tube.outside]}, "square to x, y or z"),
    (lambda rig: {"mirrors": [rig.tube.start]}, "a way that nothing holds them"),
    (lambda rig: {"held": [rig.tube.foot], "knockdown": 40}, "share of a perfect wall's load")])
def test_what_a_mirror_or_a_knockdown_cannot_be_is_said(held, words):
    result = build(type("Wrong", (Quartered,), {"held": held})(), level="heavy")
    assert words in " ".join([*(c.message for c in result.checks), *(d.message for d in result.diagnostics)])


@pytest.mark.parametrize("r, t, share", [(100, 1, 0.581), (500, 1, 0.322), (1000, 1, 0.224), (10, 1, 0.838)])
def test_the_published_factor_of_a_plain_wall(r, t, share):  # SP-8007 Rev 2, equations 9 and 10
    assert RoundWall(r, t, t).lowest == pytest.approx(share, abs=0.002)


def test_ribs_count_as_the_plain_wall_as_stiff_and_no_more_than_the_published_for_ribs():
    assert RoundWall(1000, 10, 2).pressed == pytest.approx(RoundWall(100, 1, 1).pressed)
    assert RoundWall(1000, 100, 2).pressed == RIBBED


def test_what_the_load_does_to_a_wall_weighs_its_factor():
    assert RoundWall(100, 1, 1, along=0, round=1).lowest == pytest.approx(0.5625)
    assert RoundWall(100, 1, 1, along=0, twist=1).lowest == pytest.approx(0.67)
    share = RoundWall(100, 1, 1).lowest
    both = RoundWall(100, 1, 1, along=0.5, round=0.5).lowest
    assert 1 / both == pytest.approx(0.5 / 0.5625 + 0.5 / share)
    assert RoundWall(100, 1, 1, along=1.5, round=-0.5).lowest == pytest.approx(1 / (1.5 / share - 0.5))
