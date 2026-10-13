"""W1 review fixes in the cable path (pure, no OpenCascade).

- Off a plane, a span whose end faces away from the other was "no span" (all five seeds fell back to the chord, Task 1
  review I1): the fixed fan of fallback seeds (Decision 1's determinism kept) finds it.
- A straight span drew micro-arcs from acos noise (Task 4 review I1): a turn under `STRAIGHT_TOL` is none.
"""
import math

import pytest

from aicad.parts import cable_path
from aicad.parts.cable_path import Arc, Line, Motion, Way, moved_span, room, sample, span


def _closes(s, a: Way, b: Way) -> None:
    assert s.pieces[0].start == pytest.approx(a.point, abs=1e-6)
    assert s.pieces[0].tangent == pytest.approx(a.direction, abs=1e-6)
    assert s.pieces[-1].end == pytest.approx(b.point, abs=1e-6)
    assert s.pieces[-1].end_tangent == pytest.approx(b.direction, abs=1e-6)
    assert all(p.angle <= math.pi for p in s.pieces if isinstance(p, Arc))
    assert sum(p.length for p in s.pieces) == pytest.approx(s.length, abs=1e-6)


@pytest.mark.parametrize("a, b, length", [
    # Task 1 review I1's example: an end leaving -z, the other 174mm off running +y, R35: a 174deg arc, 119mm, 91deg
    (Way((0, 0, 0), (0, 0, -1)), Way((-85, 23, 150), (0, 1, 0)), 280.77),
    # its verifier's: u +x, the other 295mm back and below running -y
    (Way((0, 0, 0), (1, 0, 0)), Way((-288, 10, -63), (0, -1, 0)), None),
])
def test_an_end_facing_away_off_a_plane_still_has_its_span(a, b, length):
    s = span(a, b, 35)
    assert s is not None
    _closes(s, a, b)
    if length is not None:
        assert s.length == pytest.approx(length, abs=0.01)
    assert room(a, b, 35) <= math.ceil(math.dist(a.point, b.point) * 2) / 2  # it turns where it is: no move asked


def test_a_slide_past_an_end_facing_away_is_broken_nowhere():
    """Task 1 review I1's slide: ±15mm along x, which read 18 of 31 poses as can't-turn."""
    s = sample(Way((0, 0, 0), (0, 0, -1)), Way((-85, 23, 150), (0, 1, 0)), 35, {}, {0: ("shift", (1, 0, 0))},
               [Motion(-15, 15, 0)])
    assert s.broken is None and s.worst > 280


def test_a_straight_span_off_the_axes_is_one_line():
    """Task 4 review I1: two ports facing each other along a diagonal, as `turns` and the body solve it
    (`moved_span`, its directions rounded): acos read 1.49e-8rad turns, drawn as two 1.02e-6mm arcs at R68.25."""
    u = (0.6639146003258037, 0.7470264646718457, 0.034188661192157396)
    a, b = Way((0, 0, 0), u), Way((167.81317404193064, 188.82079422321195, 8.641635156215319), u)
    s = moved_span(a, b, 68.25)
    assert [type(p) for p in s.pieces] == [Line] and s.turns == (0.0, 0.0)
    assert s.length == pytest.approx(252.76319267493142, abs=1e-9) and s.pieces[0].end == pytest.approx(b.point)


def test_a_turn_under_the_tolerance_is_straight_and_keeps_the_length():
    """A 1e-5mm offset over 200mm (an S of 4.9e-8rad turns at R27.5): one line, the span's length kept."""
    s = span(Way((0, 0, 0), (1, 0, 0)), Way((200, 1e-5, 0), (1, 0, 0)), 27.5)
    assert [type(p) for p in s.pieces] == [Line] and max(s.turns) < getattr(cable_path, "STRAIGHT_TOL", 1e-7)
    assert s.length == pytest.approx(200, abs=1e-9) and s.pieces[0].end == pytest.approx((200, 1e-5, 0), abs=1e-9)


def test_a_capped_grid_widens_every_step_by_one_factor():
    """Soundness review minor 7: spec §4's three slides (301 x 301 x 81 poses, 7.3 million) halved every count at
    once to 15,884 poses (8.1mm steps, a 12.1mm bound); one factor for all keeps it under `MAX_POSES` at about 4.3mm."""
    e = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((400, 0, 50), (1, 0, 0)), 35.0, {}, {k: ("shift", e[k]) for k in range(3)},
               [Motion(-150, 150, 0), Motion(-150, 150, 0), Motion(0, 80, 0)])
    assert 90_000 <= s.poses <= cable_path.MAX_POSES and max(s.steps) < 4.5 and s.bound < 6.5


def test_a_grid_mostly_too_tight_to_turn_stops_the_fan_at_its_first_broken_pose(monkeypatch):
    """W1 fix batch 3 (fix batch 2's concern 1): a span broken at a sampled pose fails length and reaches whatever its
    other poses read, so the sampler stops at its first confirmed broken pose, keeping it (and the others it confirmed
    with it) for turn's message and its room. Three slides over a grid it can't turn on most of (99,400 poses, the
    fallback fan at nearly every one: 19s) now fan one batch."""
    fanned = []
    real = cable_path._fanned

    def counted(w, u, v, R):
        fanned.append(len(w))
        return real(w, u, v, R)

    monkeypatch.setattr(cable_path, "_fanned", counted)
    e = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((20, 5, 10), (0, 0, 1)), 48.75, {},
               {k: ("shift", e[k]) for k in range(3)},
               [Motion(-150, 150, 0), Motion(-150, 150, 0), Motion(0, 80, 0)])
    assert s.broken is not None and math.isnan(s.worst) and s.poses < 99_400, (s.broken, s.worst, s.poses)
    assert sum(fanned) <= cable_path.FAN_BATCH, fanned
    assert len(s.broken_at) and any(tuple(p) == s.broken for p in s.broken_at)


def test_a_grid_it_turns_on_everywhere_is_solved_whole():
    """... and never short where it turns: every pose solved, its worst the grid's."""
    e = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((400, 0, 50), (1, 0, 0)), 48.75, {},
               {k: ("shift", e[k]) for k in range(3)},
               [Motion(-150, 150, 0), Motion(-150, 150, 0), Motion(0, 80, 0)])
    assert s.broken is None and s.poses == 99_400 and not math.isnan(s.worst)
