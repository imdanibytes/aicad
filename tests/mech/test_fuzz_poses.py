"""Property-based fuzz of E2 (engine spec §4's fuzz): the cable sampler's poses read from the mechanism.

The invariants, on the wired rigs of `test_poses.py` (a four-bar, two linkages nested, a slide carrying a swing
both nested and listed):

- the sampler's poses (`Mech.poses`, any steps, any grid of lines) lie within every range;
- at the built coordinates every stop stays where it is built: each pose table is the identity there, and the
  sampler places each waypoint on itself;
- a cable solved at a pose matches the solve with the parts moved by hand: at random coordinates the sampler's
  placed waypoints (`cables.path._place`, the pose tables) are the waypoints moved by `Mech.moves` through the
  kernel's transform, and the span solved there is the span solved between those;
- `reach(at=[...])`'s positions together (`mechanism.together`) move every unit as the mechanism's pose does, in
  any order listed.

`ci` runs a few examples of each; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_E2` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_poses.py --hypothesis-profile=fuzz
"""
import math
import os
from functools import cache

import numpy as np
import pytest
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import build, deg
from aicad.kits.wiring.path import Way, _place, span
from aicad.mechanism import Mech, together

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_E2", "300"))
RIGS = ("WiredFourBar", "WiredArm", "WiredCarried", "Listed", "SlideOnSwing", "SlidArm")


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@cache
def rig(name: str):
    """`(node, mech, solved cable, its free spans' stop moves)`, the rig built once."""
    import tests.mech.test_poses as e2
    from aicad.kits.wiring.kernel.measured import stop_moves
    from aicad.kits.wiring.kernel.solve import cable_plan, solve_cable

    node = build(getattr(e2, name)(), checks=False).built
    part = node.part
    motions = tuple(part.motions())
    solved = solve_cable(node, part.cable, None, cable_plan(node, part.cable))
    moves = [(stop_moves(node, f.stop_a, motions), stop_moves(node, f.stop_b, motions)) for f in solved.free]
    return node, Mech(part, motions), solved, moves


@st.composite
def poses(draw, name):
    m = rig(name)[1]
    return tuple(draw(st.floats(c.lo, c.hi, allow_nan=False)) for c in m.coordinates)


def _by_hand(node, m, stop, way, q) -> Way:
    from OCP.gp import gp_Pnt, gp_Vec

    from aicad.core.part import port_origin
    from aicad.kernel.measure import _motion_trsf

    kind, what = stop
    moved = {id(u): motion for u, motion in m.moves(q).moves}
    motion = moved.get(id(port_origin(what).owner)) if kind == "port" else None
    if motion is None:
        return way
    t = _motion_trsf(node, motion)
    p, d = gp_Pnt(*way.point).Transformed(t), gp_Vec(*way.direction).Transformed(t)
    return Way((p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z()))


@pytest.mark.parametrize("name", RIGS)
@examples(10)
@given(data=st.data())
def test_poses_lie_within_every_range(name, data):
    m = rig(name)[1]
    steps = data.draw(st.integers(1, 12))
    lines = data.draw(st.one_of(st.none(), st.integers(1, 4)))
    for pose in m.poses(steps=steps, lines=lines):
        for v, c in zip(pose.q, m.coordinates):
            assert c.lo - 1e-9 <= v <= c.hi + 1e-9


@pytest.mark.parametrize("name", RIGS)
def test_the_built_pose_places_each_stop_on_itself(name):
    node, m, solved, moves = rig(name)
    keys = tuple(range(len(m.coordinates)))
    grid = np.asarray([m.built])
    for f, (ma, mb) in zip(solved.free, moves):
        for way, mv in ((f.way_a, ma), (f.way_b, mb)):
            for move in mv.values():
                if move[0] == "pose":
                    R, t = move[1](np.asarray([move[1].at]))
                    assert np.allclose(R[0], np.eye(3), atol=1e-12) and np.allclose(t[0], 0.0, atol=1e-9)
            p, d = _place(way, mv, keys, list(m.built), grid)
            assert np.allclose(p[0], way.point, atol=1e-9) and np.allclose(d[0], way.direction, atol=1e-12)


@pytest.mark.parametrize("name", RIGS)
@examples(25)
@given(data=st.data())
def test_a_span_at_a_pose_is_the_span_between_its_stops_moved_by_hand(name, data):
    node, m, solved, moves = rig(name)
    q = data.draw(poses(name))
    keys = tuple(range(len(q)))
    grid = np.asarray([q])
    for f, (ma, mb) in zip(solved.free, moves):
        ways = []
        for stop, way, mv in ((f.stop_a, f.way_a, ma), (f.stop_b, f.way_b, mb)):
            p, d = _place(way, mv, keys, list(m.built), grid)
            hand = _by_hand(node, m, stop, way, q)
            assert np.allclose(p[0], hand.point, atol=1e-6), (stop, q)
            assert np.allclose(d[0], hand.direction, atol=1e-9), (stop, q)
            ways.append((Way(tuple(p[0]), tuple(d[0])), hand))
        got, want = span(ways[0][0], ways[1][0], f.radius), span(ways[0][1], ways[1][1], f.radius)
        assert (got is None) == (want is None)
        if got is not None:
            assert got.length == pytest.approx(want.length, abs=1e-6)


@pytest.mark.parametrize("name", RIGS)
@examples(25)
@given(data=st.data())
def test_no_chord_of_a_pose_table_outruns_its_rate(name, data):
    """A waypoint's chord between any two values of a pose move's coordinate is no faster than the table's rate (the
    review's finding 3: the sampler's step is sound only so)."""
    node, m, solved, moves = rig(name)
    for f, (ma, mb) in zip(solved.free, moves):
        for way, mv in ((f.way_a, ma), (f.way_b, mb)):
            for k, move in mv.items():
                if move[0] != "pose":
                    continue
                table, c = move[1], m.coordinates[k]
                a = data.draw(st.floats(c.lo, c.hi, allow_nan=False))
                b = data.draw(st.floats(c.lo, c.hi, allow_nan=False).filter(lambda v: abs(v - a) > 1e-6))
                point = np.asarray([way.point])
                R, t = table(np.asarray([a, b]))
                moved = np.einsum("kij,nj->kni", R, point) + t[:, None, :]
                assert np.linalg.norm(moved[1, 0] - moved[0, 0]) / abs(b - a) <= table.speed(point, point)[0] + 1e-9


@examples(25)
@given(q=poses("WiredArm"), flip=st.booleans())
def test_positions_together_move_as_the_mechanism_in_any_order(q, flip):
    from tests.mech.test_nested import applied

    arm = rig("WiredArm")[0].part
    want = {id(u): mo for u, mo in Mech(arm, [arm.lower, arm.upper]).moves(q).moves}
    listed = [arm.lower.to(q[0] * deg), arm.upper.to(q[1] * deg)]
    got = together(listed[::-1] if flip else listed)
    assert {id(u) for u, _ in got.moves} == set(want)
    p = (31.0, -17.0, 6.0)
    for u, motion in got.moves:
        assert math.dist(applied(motion, p), applied(want[id(u)], p)) < 1e-9
