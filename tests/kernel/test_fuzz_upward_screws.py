"""Fuzzing the screws the fab pack finds either way up (hardware spec §3) with the `ci` and `fuzz` profiles
(`--hypothesis-profile=fuzz`).

A base plate with a clearance hole and a block resting on it with a blind tap in its underside: the screw comes up
through the base into the block. Whether the base's hole was drilled from its top (against the screw) or from its
underside (with it), and however the pair is turned and placed, the graph finds the one screw, its grip is the base's
thickness and its length is rule C's for that grip."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import M4, M5, Assembly, Box, Holes, Part, build, deg, hole, mm, xyz
from aicad.hole.checks import derived_length, min_engagement
from aicad.kernel.fab_screws import screw_rows

SLOW = max(4, settings.default.max_examples // 4)  # each example builds an assembly
DEPTH = 12.0  # mm: the block's blind tap


def _pair(t: float, from_top: bool, screw, pose, depth=None):
    """An assembly of the base (`t` thick, its clearance hole drilled from its top or its underside) and the block on
    it (its tap up from its underside), the pair placed at `pose` (x, y, z, turn, axis)."""

    class Base(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, t * mm)
            face = self.body.top if from_top else self.body.bottom
            args = () if depth is None else (depth * mm,)  # blind, `depth` deep
            self.holes = Holes(hole.clearance(screw), *args, at=[xyz(x=5 * mm, y=-3 * mm)]).through(face)

    class Block(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm).at(0 * mm, 0 * mm, t * mm)
            self.taps = Holes(hole.tapped(screw), DEPTH * mm, at=[xyz(x=5 * mm, y=-3 * mm)]).through(self.body.bottom)

    class Pair(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()

    x, y, z, turn, axis = pose

    class Top(Assembly):
        def build(self):
            self.pair = Pair().at(x * mm, y * mm, z * mm, turn=turn * deg, axis=axis)

    result = build(Top(), checks=False)
    assert result.ok, [d.message for d in result.diagnostics]
    return screw_rows(result.built, result.profile)


@st.composite
def poses(draw):
    axis = draw(st.one_of(st.sampled_from(["+x", "-x", "+y", "-y", "+z", "-z"]),
                          st.tuples(*(st.floats(-1, 1) for _ in range(3))).filter(
                              lambda v: math.sqrt(sum(c * c for c in v)) > 0.2)))
    return (draw(st.floats(-200, 200)), draw(st.floats(-200, 200)), draw(st.floats(-200, 200)),
            draw(st.floats(0, 360)), axis)


@settings(max_examples=SLOW)
@given(st.floats(3, 16), st.booleans(), st.sampled_from([M4, M5]), poses())
def test_a_screw_up_through_a_base_is_found_either_way_up(t, from_top, screw, pose):
    t = round(t, 2)
    rows, gaps = _pair(t, from_top, screw, pose)
    [r] = rows
    least = min_engagement(hole.tapped(screw))[0].value
    want, _ = derived_length(screw, t, least, least, DEPTH)
    assert r.grip == pytest.approx(t, abs=1e-3), (r, from_top)
    assert r.length == want and r.count == 1, (r, from_top)
    assert r.path_a.endswith("base") and r.path_b.endswith("block")
    assert not gaps


@settings(max_examples=max(2, SLOW // 2))
@given(st.floats(3, 16), st.sampled_from([M4, M5]), poses())
def test_both_drillings_give_the_same_screw(t, screw, pose):
    t = round(t, 2)
    [up], _ = _pair(t, True, screw, pose)
    [down], _ = _pair(t, False, screw, pose)
    assert (up.length, up.screw.name) == (down.length, down.screw.name)
    assert up.grip == pytest.approx(down.grip, abs=1e-6)


@settings(max_examples=max(2, SLOW // 2))
@given(st.floats(4, 16), st.floats(0.1, 0.9), st.sampled_from([M4, M5]), poses())
def test_a_blind_clearance_hole_from_the_far_face_takes_no_screw_from_below(t, part, screw, pose):
    # drilled down from the base's top short of its underside: the screw from below meets material, so no head side,
    # no length and a gap naming the blind hole
    t = round(t, 2)
    depth = round(t * part, 2)
    [r], gaps = _pair(t, True, screw, pose, depth)
    assert r.length is None and r.grip is None, r
    assert len(gaps) == 1 and "is blind" in gaps[0].what
