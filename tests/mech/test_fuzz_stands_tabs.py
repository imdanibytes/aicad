"""Fuzz `mech.stands_ok`' pins on plate tabs and tube walls (the loads-from-the-model spec's section D): EN 1993-1-8
Table 3.4's bearing (`bearing_resistance`) never falls as e1, e2 or the plate's thickness grows, is linear in the
thickness and never passes its caps (alpha_b <= 1, k1 <= 2.5); a tube's shear beside a pin (`tube_shear`) never
falls as its wall thickens (a pin narrower than its bore); and on a built lever the pin's ratio never rises as the
tab's e1 (its top over the hole) grows; Table 3.9's pin plate (`eye_plate`) never asks more of a thicker plate, and
on the lever the pin's ratio never rises as the tab's a or t grows.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import sys
from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import N, build, mm
from aicad.kits.mech.stands import (
    F_UB,
    GAMMA_M2,
    bearing_resistance,
    eye_plate,
    tube_shear,
)
from aicad.profile import Profile

sys.path.insert(0, str(Path(__file__).parent))
from test_stands import Lever

E = st.floats(5, 60)
T = st.floats(1, 20)
F_U = st.sampled_from([360.0, 520.0, 670.0, 900.0])


@given(st.floats(4, 20), E, E, T, E, E, T, F_U)
def test_bearing_is_monotone_in_e1_e2_and_t(d, e1, e2, t, de1, de2, dt, f_u):
    d0 = d + 0.5
    rd, k1, alpha = bearing_resistance(d, d0, t, e1, e2, f_u)
    assert bearing_resistance(d, d0, t, e1 + de1, e2, f_u)[0] >= rd - 1e-9
    assert bearing_resistance(d, d0, t, e1, e2 + de2, f_u)[0] >= rd - 1e-9
    assert bearing_resistance(d, d0, t + dt, e1, e2, f_u)[0] >= rd - 1e-9
    assert abs(bearing_resistance(d, d0, 2 * t, e1, e2, f_u)[0] - 2 * rd) <= 1e-9 * max(1.0, rd)
    assert 0 <= alpha <= min(1.0, F_UB / f_u) + 1e-12 and 0 <= k1 <= 2.5
    assert rd <= 2.5 * f_u * d * t / GAMMA_M2 + 1e-9
    assert bearing_resistance(d, d0, t, e1, None, f_u)[0] >= rd - 1e-9  # no edge across: never less


@given(st.floats(12, 60), st.floats(0.5, 3), st.floats(0, 2), st.floats(4, 10))
def test_a_tubes_shear_never_falls_as_its_wall_thickens(od, wall, more, d):
    # in its range: the pin narrower than the thicker tube's bore (2 t (D - t - d0) rises with t while D - 2t > d0)
    wall2 = min(wall + more, od / 2 - 0.1)
    assume(od - 2 * wall2 > d)
    assert tube_shear(od, wall2, d, 250.0)[0] >= tube_shear(od, wall, d, 250.0)[0] - 1e-9


@settings(deadline=None, max_examples=max(4, settings.default.max_examples // 5))
@given(st.floats(8, 20), st.floats(0.1, 10))
def test_a_tabs_pin_ratio_never_rises_with_its_e1(top, more):
    def ratio(t):
        found = build(Lever(top=t * mm), Profile())
        return float(next(c for c in found.checks if c.name == "lever: pins").measured)

    assert ratio(top + more) <= ratio(top) + 1e-3


@given(st.floats(10, 20000), T, T, st.floats(4, 30), st.floats(150, 700))
def test_table_3_9s_pin_plate_never_asks_more_of_a_thicker_plate(force, t, dt, d0, f_y):
    a, c = eye_plate(force, t, d0, f_y)
    a2, c2 = eye_plate(force, t + dt, d0, f_y)
    assert a2 <= a + 1e-12 and c2 <= c + 1e-12
    assert a - c == pytest.approx(d0 / 3)  # the end asks d0 / 3 more than the side, whatever the force
    assert a >= 2 * d0 / 3 and c >= d0 / 3  # the hole's own share stays at any thickness


@settings(deadline=None, max_examples=max(4, settings.default.max_examples // 5))
@given(st.floats(10.2, 16), st.floats(0.1, 6), st.floats(3, 8), st.floats(0.5, 4))
def test_a_tabs_pin_ratio_never_rises_with_its_a_or_t(top, more, t, dt):
    # 4000N: the pin holds 2000N, so Table 3.9 governs over Table 3.3 near its top's 10.2mm
    def ratio(top_, t_):
        found = build(Lever(top=top_ * mm, left=20 * mm, load=4000 * N, t=t_ * mm), Profile())
        return float(next(c for c in found.checks if c.name == "lever: pins").measured)

    base = ratio(top, t)
    assert ratio(top + more, t) <= base + 5e-3
    assert ratio(top, t + dt) <= base + 5e-3
