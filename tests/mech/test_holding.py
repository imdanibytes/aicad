"""`mech.catches_ok` (a linkage's catches seat, sweep clear and hold their way), `mech.folds_ok` (how flat it folds) and
`mech.transmission_ok` on a built four-bar, and their refusals."""
import math

import pytest

from aicad import Angle, Assembly, Box, Length, Part, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import LinkageError
from tests.mech.test_linkage import A, B, C, D, Block, link

LOW = -20.0
BASE = math.degrees(math.atan2(C[1] - A[1], C[0] - A[0]))  # the input bar's own direction


class Pad(Part):
    """A 10 x 6 x 5mm block centred at (x, y), turned `turn`, from z 6 (the input bar's layer)."""

    x: Length = 0 * mm
    y: Length = 0 * mm
    turn: Angle = 0 * deg

    def build(self):
        self.block = Box(10 * mm, 6 * mm, 5 * mm).at(self.x, self.y, 6 * mm, turn=self.turn)


def pad_at(angle: float, gap: float):
    """A pad on the input bar's clockwise side, `gap` off it when the crank is at `angle`, 50mm out from a."""
    t = math.radians(BASE + angle)
    d = (math.cos(t), math.sin(t))
    n = (d[1], -d[0])  # clockwise of the bar
    off = 6 + gap + 3
    return Pad(x=(50 * d[0] + off * n[0]) * mm, y=(50 * d[1] + off * n[1]) * mm, turn=(BASE + angle) * deg), (
        50 * d[0] + (6 + gap) * n[0], 50 * d[1] + (6 + gap) * n[1]), (-n[0], -n[1])


class Stopped(Assembly):
    """The test four-bar held at its low end by a pad on the ground, 0.2mm off the input bar there."""

    gap = 0.2
    flip = False
    stop_at = LOW

    def build(self):
        self.ground = link(A, B, 0)
        self.input = link(A, C, 6)
        self.coupler = link(C, D, 12)
        self.output = link(B, D, 6)
        self.pad, at, normal = pad_at(self.stop_at, self.gap)
        if self.flip:
            normal = (-normal[0], -normal[1])
        catch = mech.Catch("low stop", self.ground, at, self.input, at=self.stop_at * deg, normal=normal,
                           parts=[(self.pad, self.input)])
        self.lk = mech.Linkage(self.ground, [
            mech.LinkPin("a", self.ground, A, self.input, A), mech.LinkPin("c", self.input, C, self.coupler, C),
            mech.LinkPin("d", self.coupler, D, self.output, D), mech.LinkPin("b", self.output, B, self.ground, B)],
            drive="a", range=(LOW * deg, 40 * deg), name="crank", carried={self.ground: [self.pad]},
            catches=[catch])
        self.lk.place()

    def checks(self):
        yield mech.turns_ok(self, self.lk)
        yield from mech.catches_ok(self, self.lk)
        yield mech.folds_ok(self, self.lk, at=40 * deg, thickness=500 * mm)
        yield mech.transmission_ok(self.lk, "d", between=("c", "b"), least=20 * deg)


def _checks(result):
    return {c.name: c for c in result.checks}


def test_a_stop_seats_sweeps_clear_and_holds_its_way():
    got = _checks(build(Stopped()))
    assert all(c.passed for c in got.values()), {n: c.message for n, c in got.items() if not c.passed}
    names = set(got)
    assert "low stop (stop at crank -20deg): seats" in names
    assert "low stop (stop at crank -20deg): clear from -17 to 40deg" in names
    held = got["low stop (stop at crank -20deg): holds"]
    assert "opens" in str(held.measured)


class Apart(Stopped):
    gap = 2.0


class Flipped(Stopped):
    flip = True


class Midway(Stopped):
    stop_at = 10.0


def test_a_stop_that_does_not_reach_fails_to_seat():
    got = _checks(build(Apart()))
    seat = got["low stop (stop at crank -20deg): seats"]
    assert not seat.passed, seat.message


def test_a_stop_that_holds_the_wrong_way_fails():
    got = _checks(build(Flipped()))
    held = got["low stop (stop at crank -20deg): holds"]
    assert not held.passed and "flip normal" in held.message, held.message


def test_a_stop_in_the_middle_of_the_range_is_swept_both_sides_and_fails_to_hold():
    got = _checks(build(Midway()))
    assert not got["low stop (stop at crank 10deg): holds"].passed
    # the pad stands in the bar's path: the sweep below the stop finds it
    below = got["low stop (stop at crank 10deg): clear from -20 to 7deg"]
    assert not below.passed, below.message


def test_folds_reads_the_bundle_in_the_plane():
    got = _checks(build(Stopped()))
    fold = got["folds(crank)"]
    assert fold.passed, fold.message
    assert "thick x" in fold.message and "as built" in fold.message


class Thin(Stopped):
    def checks(self):
        yield mech.folds_ok(self, self.lk, at=40 * deg, thickness=20 * mm)


def test_folds_fails_a_bundle_thicker_than_asked():
    fold = _checks(build(Thin()))["folds(crank)"]
    assert not fold.passed and "thickness" in fold.message, fold.message


def test_outline_size_of_a_turned_rectangle():
    from aicad.kits.mech.kernel.linkage_checks import outline_size

    t = math.radians(30)
    pts = [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t))
           for x in (0, 100) for y in (0, 20)]
    import numpy as np

    thick, length, angle = outline_size(np.array(pts))
    assert thick == pytest.approx(20) and length == pytest.approx(100)
    assert angle % 180 == pytest.approx(30)


def test_transmission_reads_the_least_angle_over_the_range():
    from tests.mech.test_linkage import four_bar

    lk, _ = four_bar()
    check = mech.transmission_ok(lk, "d", between=("c", "b"), least=10 * deg)
    worst = 180.0
    for k in range(91):
        a = -20 + 60 * k / 90
        o, x, y = lk.pin_point("d", a), lk.pin_point("c", a), lk.pin_point("b", a)
        u, w = (x[0] - o[0], x[1] - o[1]), (y[0] - o[0], y[1] - o[1])
        mu = math.degrees(math.acos((u[0] * w[0] + u[1] * w[1]) / (math.hypot(*u) * math.hypot(*w))))
        worst = min(worst, mu, 180 - mu)
    assert check.ok and check.measured.value == pytest.approx(worst, abs=1e-3)
    assert not mech.transmission_ok(lk, "d", between=("c", "b"), least=89 * deg).ok


def test_the_refusals():
    from tests.mech.test_linkage import four_bar

    lk, (g, crank, coupler, rocker) = four_bar()
    with pytest.raises(LinkageError, match="pin a is on neither"):
        mech.transmission_ok(lk, "d", between=("a", "b"))
    with pytest.raises(LinkageError, match="needs parts"):
        mech.Catch("x", g, (0, 0), crank, at=0 * deg)
    with pytest.raises(LinkageError, match="on itself"):
        mech.Catch("x", g, (0, 0), g, at=0 * deg, parts=[(g, g)])
    other = Block()
    with pytest.raises(LinkageError, match="does not move with"):
        pins = [mech.LinkPin("a", g, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
                mech.LinkPin("d", coupler, D, rocker, D), mech.LinkPin("b", rocker, B, g, B)]
        mech.Linkage(g, pins, drive="a", range=(-20 * deg, 40 * deg),
                     catches=[mech.Catch("x", g, (0, 0), crank, at=0 * deg, parts=[(other, crank)])])
    with pytest.raises(LinkageError, match="outside the range"):
        pins = [mech.LinkPin("a", g, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
                mech.LinkPin("d", coupler, D, rocker, D), mech.LinkPin("b", rocker, B, g, B)]
        mech.Linkage(g, pins, drive="a", range=(-20 * deg, 40 * deg),
                     catches=[mech.Catch("x", g, (0, 0), crank, at=50 * deg, parts=[(g, crank)])])
