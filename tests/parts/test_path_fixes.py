"""W1 review fixes in the cable path (pure, no OpenCascade).

- Off a plane, a span whose end faces away from the other was "no span" (all five seeds fell back to the chord, Task 1
  review I1): the fixed fan of fallback seeds (Decision 1's determinism kept) finds it.
- A straight span drew micro-arcs from acos noise (Task 4 review I1): a turn under `STRAIGHT_TOL` is none.
"""
import math

import pytest

from aicad.kits.wiring import path as cable_path
from aicad.kits.wiring.path import PathArc, PathLine, Motion, Way, moved_span, room, sample, span


def _closes(s, a: Way, b: Way) -> None:
    assert s.pieces[0].start == pytest.approx(a.point, abs=1e-6)
    assert s.pieces[0].tangent == pytest.approx(a.direction, abs=1e-6)
    assert s.pieces[-1].end == pytest.approx(b.point, abs=1e-6)
    assert s.pieces[-1].end_tangent == pytest.approx(b.direction, abs=1e-6)
    assert all(p.angle <= math.pi for p in s.pieces if isinstance(p, PathArc))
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
    assert [type(p) for p in s.pieces] == [PathLine] and s.turns == (0.0, 0.0)
    assert s.length == pytest.approx(252.76319267493142, abs=1e-9) and s.pieces[0].end == pytest.approx(b.point)


def test_a_turn_under_the_tolerance_is_straight_and_keeps_the_length():
    """A 1e-5mm offset over 200mm (an S of 4.9e-8rad turns at R27.5): one line, the span's length kept."""
    s = span(Way((0, 0, 0), (1, 0, 0)), Way((200, 1e-5, 0), (1, 0, 0)), 27.5)
    assert [type(p) for p in s.pieces] == [PathLine] and max(s.turns) < getattr(cable_path, "STRAIGHT_TOL", 1e-7)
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


# W1 fix batch 5 (the fix-batch-4 re-review's N1): on one slide off a plane, a window where the span can't turn, 0.1 to
# 0.52mm wide, between two samples whose word reads as outer (its arcs in nearly square planes) but ends where its
# straight reaches 0, which moved about 5x faster than the margin read: `sample` reported a length across it. The
# re-review's two (`repro_3d_miss.py`), then the six its grazing harness (`h7_boundary_graze.py 1 300 3d`) missed:
# (R, u, v, b at the slide's 0, the slide's direction, its range), the window's width at a 0.002mm sweep after each.
STRAIGHT_ENDS = [
    (11.526859191397044, (0.3881269960482114, 0.7315016443511361, -0.5605914548494081),
     (0.2567351895112098, -0.7177732518885624, 0.6472160391553669),
     (-8.633351488128493, -13.117118269445506, -17.353534871834235),
     (0.7637490893696899, -0.6447095643763564, -0.03220102620442543), -3.1348837128022518, 3.2448915851),  # 0.520mm
    (6.904588630661117, (0.12238192281965145, 0.3804892332597969, -0.9166518468537205),
     (-0.567160132024455, -0.04959890870754335, 0.8221127251764344),
     (-3.774101179860488, 13.617272436807628, -0.41269982371034225),
     (-0.9185240681289871, -0.386513587094807, -0.08319124508553037), -3.7156978445908133, 0.6858243),  # 0.226mm
    (8.872913849310375, (0.6860183209336044, 0.717987281506178, -0.11778423892357819),
     (-0.423091832171091, -0.10129324230973241, -0.9004071193701721),
     (-10.015821432075986, 15.243364281797763, 8.815850293865507),
     (-0.5842794884630362, -0.782558288538514, 0.21498838201410936), -2.2857908233806494, 4.886770494069846),  # 0.170
    (27.438162098451205, (0.8688319860319746, 0.18224053205409751, -0.46034700881440954),
     (0.3311028720969511, -0.6799780876981062, -0.6542176154305054),
     (-46.01519559229347, 13.848349018867628, -47.309597359195806),
     (-0.16909509887512636, -0.4204438513044027, 0.8914223552484718), -2.7514259026033336, 1.345291571861341),  # 0.098
    (7.018345359317869, (0.6943997205636905, 0.7033986771941573, -0.15178711738015943),
     (-0.045467238870665665, -0.07009582904613167, -0.9965035398531273),
     (13.926858238636132, -11.511677286126057, -3.282583819414622),
     (-0.007315617923556172, -0.09832525671858888, 0.995127441901599), -4.248794144973147, 2.6763847198572375),  # 0.288
    (22.253872924597697, (0.6445295510033517, 0.7622757415460062, -0.059307265439438143),
     (-0.7428494925087852, 0.5434775754192119, 0.3909050479283878),
     (11.660729221952476, -21.51603442143004, 42.856250469082845),
     (0.4574728277486596, -0.4916310586450014, -0.7409571607368677), -0.3333441925119475, 2.6311732486509487),  # 0.356
    (28.92049230972274, (0.9151337524446634, -0.29713427588212377, 0.27247281925460987),
     (-0.02296878535735082, 0.9994458145580816, -0.024093539830019155),
     (-26.98214100680004, -9.592529688758427, 56.494244359611095),
     (-0.09923545101528974, 0.9428571756460771, 0.31807651845820756), -1.0982188818111973, 5.710352899174854),  # 0.418
    (17.259549478979185, (-0.9151736398306373, -0.39832933645650254, -0.06157068033784786),
     (0.25813181050578543, -0.06896131560379376, -0.9636453213476415),
     (9.351988326331176, -34.145341450618666, 16.722904619210105),
     (0.36482701096838277, -0.5933319192005716, -0.7175364002792067), -6.364495849280715, 1.2948666898261996),  # 0.416
]


@pytest.mark.parametrize("case", STRAIGHT_ENDS)
def test_off_a_plane_a_window_where_the_straight_ends_between_two_samples_breaks_the_span(case):
    """The margin off a plane is also the straight's own reach to 0 (`cable_path._straight_reach`: s/|∇s|, from the
    closing equation's Jacobian), so the sampler refines between the two samples and finds the window."""
    R, u, v, b, e, lo, hi = case
    s = sample(Way((0.0, 0.0, 0.0), u), Way(b, v), R, {}, {0: ("shift", e)}, [Motion(lo, hi, 0.0)])
    assert s.broken is not None, (s.worst, s.refined, s.fine)
