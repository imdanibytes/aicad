"""Moves cut out of a block (`toolpath.kernel.cutting_run`), against what comes out by hand."""
import math

import numpy as np
import pytest

from aicad.kits.making.removal import Cutter
from aicad.kits.toolpath.gcode_reader import CONTROLS, read_gcode
from aicad.kits.toolpath.kernel.cutting_run import StockTops, MillingRun, cut_down_to, lowest, lowest_ball

HEAD = "G17 G21 G90 G94\nM6 T1\nG43 H1\nM3 S5000\nG0 X-20 Y0 Z30\n"
TAIL = "G0 Z30\nM5\nM2\n"
MILL = Cutter("10mm mill", d=10.0, flute=12.0, out=20.0, holder=((40.0, 50.0),))


def block(pitch=0.25, high=10.0):
    """100 x 60, from x 0, y -30, its top at `high`."""
    n = round(100 / pitch), round(60 / pitch)
    return StockTops(pitch / 2, -30 + pitch / 2, pitch, np.full(n[::-1], high))


def run(body, *, clamps=None, stock=None, tool=MILL):
    read = read_gcode(HEAD + body + TAIL, CONTROLS["linuxcnc"])
    assert not read.faults
    swept = MillingRun(stock or block(), clamps)
    swept.run(read.moves, {1: tool})
    return swept


def test_a_slot_takes_its_own_volume():
    got = run("G0 Z5\nG1 X120 F500\n")
    assert got.record.gone == pytest.approx(100 * 10 * 5, rel=0.02)
    assert not got.record.met


def test_a_plunge_takes_a_round_hole():
    got = run("G0 X50\nG0 Z11\nG1 Z2 F100\n")
    assert got.record.gone == pytest.approx(math.pi * 25 * 8, rel=0.02)


def test_the_heaviest_cut_is_the_metal_in_its_way():
    cuts = run("G0 Y32\nG0 Z6\nG1 X120 F500\n").record.heaviest[1].values()  # 3mm of it on the block, 4mm deep
    h = max(cuts, key=lambda h: h.hard)
    assert (h.deep, h.wide) == (pytest.approx(4), pytest.approx(3, rel=0.1))
    assert (h.feed, h.rpm) == (500, 5000)


def test_the_heaviest_cut_is_not_the_one_down_a_ramp():
    """It takes more metal in each mm of its way, a tenth as fast."""
    cuts = run("G0 Y32\nG0 Z6\nG1 X120 F2000\nG0 Y0 Z12\nG1 X20 F2000\nG1 X0 Z4 F20\n").record.heaviest[1].values()
    assert max(cuts, key=lambda h: h.hard).feed == 2000


@pytest.mark.parametrize("body, kind, deep", [
    ("G0 Z5\nG0 X50\n", "rapid", 5),
    ("G0 X50\nG0 Z7\n", "rapid", 3),
    ("G0 Z-4\nG1 X120 F500\n", "flute", 2),
])
def test_what_a_move_runs_into(body, kind, deep):
    assert run(body).record.met[kind].deep == pytest.approx(deep)


def test_a_holder_meets_the_metal_beside_a_deep_cut():
    got = run("G0 X50\nG1 Z-12 F100\n", tool=Cutter("10mm mill", d=10.0, flute=30.0, out=20.0, holder=((40.0, 50.0),))).record.met
    assert got["holder"].deep == pytest.approx(2) and set(got) == {"holder"}


def test_the_tool_meets_a_clamp():
    top = np.full((60, 100), -math.inf)
    top[:, 80:] = 25
    got = run("G0 Z5\nG1 X74 F500\nG1 X78\n", clamps=StockTops(0.5, -29.5, 1.0, top)).record.met
    assert got["clamp"].deep == pytest.approx(20)


def test_coming_down_beside_the_work_after_a_tool_change():
    text = HEAD.replace("X-20 Y0 Z30", "X-20 Y0 Z4") + TAIL
    swept = MillingRun(block(), None)
    swept.run(read_gcode(text, CONTROLS["linuxcnc"]).moves, {1: MILL})
    assert swept.record.met["blind"].deep == pytest.approx(6)


def test_a_slanting_move_over_a_point():
    """A flat end coming down at 1 in 1 is lowest over a point where its trailing edge leaves it."""
    by, a = (10.0, 0.0, -10.0), 10.0
    assert a + lowest(np.array([5.0, 5.0, 9.0]), np.array([0.0, 2.1, 0.0]), by, 2.0) == pytest.approx([3, math.inf, 0])


def test_marks_either_side_of_a_wall():
    cuts = run("G0 Z5\nG1 X120 F500\n").cuts
    got = cut_down_to(cuts, np.array([[50, 4.95], [50, 5.05], [50, -4.95], [130, 0]]), outer=False)
    assert list(got) == [5, math.inf, 5, math.inf]


CONE = Cutter("chamfer mill", d=10.0, flute=4.0, out=20.0, holder=((14.0, 50.0),), point=4.0, tip=2.0)


def test_a_chamfer_mill_leaves_its_own_slope():
    cuts = run("G0 Z9\nG1 X120 F500\n", tool=CONE).cuts
    y = np.array([0, 0.9, 1.5, 3.0, 4.9, 5.1])
    got = cut_down_to(cuts, np.stack([np.full(6, 50.0), y], axis=1), outer=False)
    assert got == pytest.approx([9, 9, 9.5, 11, 12.9, math.inf])


def test_a_chamfer_mill_takes_a_v():
    got = run("G0 Z8\nG1 X120 F500\n", tool=CONE).record
    assert got.gone == pytest.approx(100 * 2 * (2 + 2), rel=0.03) and not got.met  # 2mm wide below, 6mm at the top


BALL = Cutter("6mm ball mill", d=6.0, flute=12.0, out=20.0, holder=((14.0, 50.0),), corner=3.0)


@pytest.mark.parametrize("by", [(4.0, 1.0, 0.0), (4.0, -3.0, -2.5), (0.5, 0.0, 6.0), (0.0, 0.0, -3.0), (0.0, 0.0, 0.0)])
def test_a_ball_going_by_a_point(by):
    """Against the ball stood at 20,000 places on its way."""
    x, y = (v.ravel() for v in np.meshgrid(np.linspace(-4, 8.1, 25), np.linspace(-6, 6.1, 25)))
    k = np.linspace(0, 1, 20_001)[:, None]
    up2 = 9 - (x - k * by[0]) ** 2 - (y - k * by[1]) ** 2
    want = np.where(up2 >= 0, 3 - np.sqrt(np.maximum(up2, 0)) + k * by[2], np.inf).min(axis=0)
    got = lowest_ball(x, y, by, 3.0)
    inside = np.isfinite(want) & np.isfinite(got)
    assert (np.isfinite(want) <= np.isfinite(got)).all() and inside.sum() > 50
    assert np.abs(got - want)[inside].max() < 2e-2 and (got - want)[inside].max() < 1e-9  # never higher than any place it stood


def test_a_ball_mill_takes_a_round_slot():
    got = run("G0 Z7\nG1 X120 F500\n", tool=BALL)
    assert got.record.gone == pytest.approx(100 * math.pi * 9 / 2, rel=0.01)
    low = cut_down_to(got.cuts, np.array([[50, 0], [50, 1.8], [50, 3.1]]), outer=False)
    assert low == pytest.approx([7, 7.6, math.inf])
