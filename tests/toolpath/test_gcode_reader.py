"""A G-code file read as its control reads it (`toolpath.gcode_reader`), on files written by hand."""
import math

import numpy as np
import pytest

from aicad.kits.toolpath.gcode_reader import CONTROLS, arc_points, read_gcode

HEAD = "G17 G21 G90 G94\nM6 T1\nG43 H1\nM3 S5000\nG0 X0 Y0 Z10\n"
TAIL = "G0 Z10\nM5\nM2\n"


def read(body, *, head=HEAD, tail=TAIL, control="linuxcnc", **kw):
    return read_gcode(head + body + tail, CONTROLS[control], **kw)


def faults(body, **kw):
    return " | ".join(words for _, words in read(body, **kw).faults)


def test_a_clean_file_and_its_time():
    got = read("G1 Z-1 F100\nG1 X50 F500\n")
    assert not got.faults
    cuts = [m for m in got.moves if not m.rapid]
    assert [m.length for m in cuts] == pytest.approx([11, 50])
    assert all(m.tool == 1 and m.rpm == 5000 for m in cuts)
    assert sum(m.length / m.feed for m in cuts) == pytest.approx(11 / 100 + 50 / 500)


def test_a_feed_stays_until_another():
    assert [m.feed for m in read("G1 Z-1 F100\nX5\nX9 F200\nY3\n").moves if not m.rapid] == [100, 100, 200, 200]


def test_an_arc_goes_the_way_it_says():
    up, down = (arc_points((10, 0, 0), (0, 10, -1), (0, 0), clockwise=c) for c in (False, True))
    assert np.allclose(np.hypot(up[:, 0], up[:, 1]), 10)
    assert np.linalg.norm(np.diff(up[:, :2], axis=0), axis=1).sum() == pytest.approx(5 * math.pi, rel=1e-3)
    assert np.linalg.norm(np.diff(down[:, :2], axis=0), axis=1).sum() == pytest.approx(15 * math.pi, rel=1e-3)
    assert up[-1, 2] == down[-1, 2] == -1


def test_a_whole_turn():
    path = [m for m in read("G0 X10\nG1 Z0 F100\nG3 X10 Y0 I-10 J0\n").moves if not m.rapid][-1].path
    assert np.ptp(path[:, 0]) == pytest.approx(20, abs=1e-2)


@pytest.mark.parametrize("body, words", [
    ("G1 X5 F0\n", "at no feed"),
    ("G1 X5\n", "at no feed"),
    ("M5\nG1 X5 F100\n", "spindle stopped"),
    ("G91\nG1 X5 F100\n", "has no G91"),
    ("G20\n", "has no G20"),
    ("G41 D1\n", "has no G41"),
    ("G64\n", "round corners by any amount"),
    ("G64 P0.5\n", "round corners by 0.5mm"),
    ("G43 H2\n", "tool 2's length"),
    ("M5\nM6 T2\nM3\nG0 X0 Y0 Z10\n", "before taking its length"),
    ("M6 T2\n", "changed with the spindle turning"),
    ("G2 X5 Y5 R5 F100\n", "by its radius"),
    ("G2 X5 Y0 I1 J0 F100\n", "from its centre"),
    ("G1 X5 Y=3 F100\n", "can't be read"),
    ("G1 X5 X6 F100\n", "given twice"),
    ("G1 X5 K3 F100\n", "K means nothing"),
    ("G83 X5 Y5 Z-5 R1 F100\n", "needs its peck"),
])
def test_what_a_control_would_refuse_or_take_wrongly(body, words):
    assert words in faults(body)


def test_a_file_that_does_not_end():
    assert "has no end" in faults("", tail="G0 Z10\nM5\n")
    assert "left turning" in faults("", tail="G0 Z10\n%\n")
    assert "goes on after its end" in faults("", tail="M5\nM2\nG0 X5\n")


def test_units_and_absolute_sizes_must_be_said():
    got = faults("", head="M6 T1\nG43 H1\nM3 S100\nG0 X0 Y0 Z10\n")
    assert "its units" in got and "absolute" in got


def test_grbl_changes_no_tools_and_has_no_cycles():
    head = "G17 G21 G90\nM3 S5000\nG0 X0 Y0 Z10\n"
    assert not faults("G1 Z-1 F100\n", head=head, control="grbl", tool=3)
    assert read("G1 Z-1 F100\n", head=head, control="grbl", tool=3).moves[-1].tool == 3
    got = faults("M6 T1\nG43 H1\nG83 X1 Y1 Z-3 R1 Q1 F50\n", head=head, control="grbl", tool=3)
    assert "no M6" in got and "no G43" in got and "no G83" in got


def test_the_way_across_after_a_tool_change_is_unknown():
    moves = read("").moves
    assert moves[0].blind and not any(m.blind for m in moves[1:])


def test_a_drilling_cycle_as_moves():
    moves = read("G98 G83 X5 Y6 Z-8 R2 Q1 F50\nX9\nG80\n").moves[1:-1]
    down = [m for m in moves if not m.rapid]
    assert [tuple(m.path[-1]) for m in down] == [(5, 6, -8), (9, 6, -8)]
    assert all(m.path[0][2] == 2 for m in down)
    assert max(p[2] for m in moves for p in m.path) == 10  # G98: back to where it came from


def test_a_tap_comes_back_at_its_feed():
    taps = [m for m in read("G84 X5 Y6 Z-8 R2 F400\n").moves if m.taps]
    assert len(taps) == 2 and not any(m.rapid for m in taps)
