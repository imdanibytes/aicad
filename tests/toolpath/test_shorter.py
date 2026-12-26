"""`toolpath.shorter`: G-code in fewer lines goes where the long one went."""
import math

import numpy as np
import pytest
import shapely

from aicad.kits.toolpath.gcode_reader import CONTROLS, read_gcode
from aicad.kits.toolpath.shorter import shortened

HEAD, END = "G17 G21 G90 G94 G64 P0.01\nM6 T1\nG43 H1\nM3 S5000\n", "M5\nM2\n"


def read(text):
    got = read_gcode(HEAD + text + END, CONTROLS["linuxcnc"])
    assert not got.faults, got.faults
    return got.moves


def steps(points, feed="500.000"):
    return "".join(f"G1 X{x:.3f} Y{y:.3f} F{feed}\n" for x, y in points)


def cuts(moves):
    """The cutting between two rapids, each `(its points, its feeds)`."""
    out = [[]]
    for m in moves:
        if m.rapid:
            out.append([])
        else:
            out[-1].append(m)
    return [(np.concatenate([m.path for m in some]), {m.feed for m in some}) for some in out if some]


def test_an_arc_in_small_steps_is_one_line():
    t = np.linspace(0, 2, 300)
    text = "G0 X0.000 Y0.000\nG0 Z5.000\n" + steps(np.column_stack([10 * np.sin(t), 10 - 10 * np.cos(t)]))
    assert shortened(text, 0.01).splitlines()[2:] == ["G3 X9.093 Y14.161 I0.000 J10.000 F500.000"]
    back = shortened(text + steps([(9.0, 14.2)]) + "G0 Z9.000\n" + "G0 X0.000 Y0.000 Z9.000\n", 0.01).splitlines()
    assert back[3:] == ["G1 X9.000 Y14.200", "G0 Z9.000", "G0 X0.000 Y0.000"]


def test_a_way_there_and_back_is_kept():
    text = "G0 X0.000 Y0.000 Z5.000\n" + steps([(5, 0), (10, 0), (5, 0), (2, 0)])
    assert shortened(text, 0.01).splitlines()[1:] == ["G1 X10.000 F500.000", "G1 X2.000"]


def test_a_feed_said_on_a_step_that_goes_nowhere_still_holds():
    text = "G0 X0.000 Y0.000 Z5.000\nG1 X5.000 F500.000\nG1 X5.000 F80.000\nG0 X6.000\nG1 X9.000\n"
    assert [m.feed for m in read(shortened(text, 0.01)) if not m.rapid] == [500, 80]


def test_what_it_does_not_know_is_left_alone():
    odd = "G0 X0.000 Y0.000 Z5.000\nG98 G83 X10 Y20 Z1 R6 Q3 F200\nG80\n(a note)\nM8\n"
    assert shortened(odd, 0.01) == odd
    assert "G1 X1.000 F500.000" in shortened(odd + "G1 X1.000 F500.000\n", 0.01)  # its place isn't known after a cycle


@pytest.mark.parametrize("seed", range(12))
def test_it_goes_where_the_long_one_went(seed):
    """Random wandering paths at several depths and feeds, with corners, turns back, helices and jumps."""
    rng = np.random.default_rng(seed)
    text = "G0 X0.000 Y0.000 Z20.000\n"
    for depth in range(4):
        turn = np.cumsum(rng.normal(0, rng.choice([0.0, 0.02, 0.3]), 400) + rng.normal(0, 0.1))
        turn += np.where(rng.random(400) < 0.03, rng.uniform(-math.pi, math.pi, 400), 0).cumsum()
        path = np.cumsum(rng.uniform(0.01, 0.2, 400)[:, None] * np.column_stack([np.cos(turn), np.sin(turn)]), axis=0)
        x, y = path[0]
        z = 9 - depth
        text += (f"G0 X{x:.3f} Y{y:.3f}\nG1 Z{z}.000 F100.000\nG3 X{x:.3f} Y{y + 1:.3f} Z{z - 0.5:.3f} F100.000 I0.000 J0.500\n"
                 + steps(path[:200]) + steps(path[200:], "700.000") + "G0 Z20.000\n")
    short = shortened(text, 0.01)
    assert len(short) < 0.75 * len(text)
    old, new = cuts(read(text)), cuts(read(short))
    assert len(old) == len(new) == 4
    for (a, feeds), (b, same) in zip(old, new):
        assert feeds == same and np.allclose(a[[0, -1]], b[[0, -1]])
        for p, q in ((a, b), (b, a)):
            far = shapely.distance(shapely.points(p[:, :2]), shapely.linestrings(q[:, :2]))
            assert far.max() <= 0.01 + 0.003 and set(p[-50:, 2]) == set(q[-50:, 2])  # the reader's own chords, and a rounded centre
        long, short_ = (np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in (a, b))
        assert short_ == pytest.approx(long, rel=0.03)
