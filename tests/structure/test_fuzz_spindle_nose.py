"""Fab gaps 2026-11-08, fuzzed: a spindle's nose read from its shaft and bearings is a band whose stiff end is at least
its centre and its centre at least its soft end; a longer overhang or a thinner shaft is never stiffer; with rigid
bearings and a bare shaft it is the overhung beam's closed form. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.cnc.tool_data import BALL_BEARINGS, SpindleShaft
from aicad.kits.cnc.tool_springs import shaft_nose_deflection
from aicad.structure.springs import STEEL_E
from aicad.kits.cnc.tool_springs import nose_from_shaft

span = st.tuples(st.floats(30, 200), st.floats(0, 100)).map(lambda t: (t[0], t[0] + t[1]))
overhang = st.tuples(st.floats(20, 120), st.floats(0, 60)).map(lambda t: (t[0], t[0] + t[1]))


@given(st.sampled_from(sorted(BALL_BEARINGS)), st.floats(5, 30), span, overhang, st.floats(1, 200))
def test_the_band_is_ordered(bearing, d, sp, oh, force):
    b = nose_from_shaft(SpindleShaft(bearing, bearing, d, sp, oh), force)
    assert b.stiff[1] >= b.centre[1] * (1 - 1e-9) and b.centre[1] >= b.soft[1] * (1 - 1e-9), (b.stiff, b.centre, b.soft)
    assert math.isinf(b.stiff[0]) and b.kind == "typical"


@given(st.floats(5, 30), st.floats(30, 200), st.floats(20, 120), st.floats(1, 100), st.floats(1, 200))
def test_longer_or_thinner_is_never_stiffer(d, length, a, more, force):
    row = BALL_BEARINGS["608"]
    base = shaft_nose_deflection(row, row, d, length, a, force)
    assert shaft_nose_deflection(row, row, d, length, a + more, force) >= base
    assert shaft_nose_deflection(row, row, d * 0.9, length, a, force) >= base


@given(st.floats(5, 30), st.floats(30, 200), st.floats(20, 120), st.floats(1, 200))
def test_rigid_bearings_give_the_overhung_beams_closed_form(d, length, a, force):
    rigid = type("Rigid", (), {"balls": 10 ** 18, "ball_d": 10.0})()  # 10^12 left 1e-6 at d 14, L 30
    i = math.pi * d ** 4 / 64
    want = force * a * a * (a + length) / (3 * STEEL_E * i)
    assert shaft_nose_deflection(rigid, rigid, d, length, a, force) == pytest.approx(want, rel=1e-6)


@given(st.floats(5, 30), st.floats(30, 200), st.floats(20, 120), st.floats(0, 60), st.floats(1, 200))
def test_a_tip_past_the_nut_tilts_the_nose(d, length, a, stickout, force):
    """A force `stickout` past the nut on a rigid tool: the overhung beam to the tip less the tool's own bending
    (F·s³/3EI), so the nose's tilt under the force's moment counts (#195)."""
    rigid = type("Rigid", (), {"balls": 10 ** 18, "ball_d": 10.0})()
    ei, tip = STEEL_E * math.pi * d ** 4 / 64, a + stickout
    want = force * (tip * tip * length + tip ** 3 - stickout ** 3) / (3 * ei)
    got = shaft_nose_deflection(rigid, rigid, d, length, a, force, stickout=stickout)
    assert got == pytest.approx(want, rel=1e-6)
    assert got >= shaft_nose_deflection(rigid, rigid, d, length, a, force)
