"""Fuzz the controller settings' invariants (controller settings spec §5; `ci` and `fuzz` profiles,
`--hypothesis-profile=fuzz` for the long run): steps/mm x the travel a turn is the pulses a turn; the far soft limit
never lands past the far end of the travel wherever in its band the switch trips, and the soft range never loses
any of the stroke; `$23`'s bits are the axes that home toward negative; every line grbl is sent parses."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.cnc import controller_tables as fc
from aicad.kits.cnc import controller as ct

MICRO = st.sampled_from([1, 2, 4, 5, 8, 10, 16, 20, 25, 32, 40, 50, 64, 100, 128, 256])
POS = st.floats(min_value=0.1, max_value=2000, allow_nan=False, allow_infinity=False)
SMALL = st.floats(min_value=0, max_value=20, allow_nan=False, allow_infinity=False)


@given(st.sampled_from([200, 400]), MICRO, POS)
def test_steps_times_travel_is_the_pulses_a_turn(full, micro, per_turn):
    spm = ct.steps_per_mm(full, micro, per_turn)
    assert abs(spm * per_turn - full * micro) <= 1e-9 * full * micro


@given(POS, SMALL, SMALL, st.floats(min_value=0, max_value=1, allow_nan=False))
def test_far_soft_limit_stays_inside_the_travel(stroke, past, t, where):
    travel = ct.max_travel(stroke, past, t)
    assert travel >= stroke  # the whole stroke is reachable
    earliest = max(past - t, 0.0)
    actual = earliest + where * 2 * t  # anywhere in the switch's band past the travel's end
    # the soft range runs `travel` from the trip point back over the stroke: its far limit at or past the far end
    assert actual + stroke - travel >= -1e-9


@given(st.lists(st.booleans(), min_size=1, max_size=3), st.sampled_from(["low", "high"]), st.sampled_from([1, -1]))
def test_homing_mask_is_the_negative_axes(negatives, end, sign):
    letters = "xyz"[:len(negatives)]
    axes = tuple(fc.AxisSettings(k, 400, 6000, 1000, 300, 1.0, 0.2, n, 1.0) for k, n in zip(letters, negatives))
    settings = fc.ControllerSettings("m", "grbl_esp32", axes, 1, 500, 1.0, (tuple(letters),))
    lines = dict(line[1:].split("=") for line in fc.grbl_text(settings).splitlines())
    mask = int(lines["23"])
    assert [bool(mask >> i & 1) for i in range(len(letters))] == negatives
    for k in letters:  # every value grbl reads is a plain number
        float(lines[str(100 + "xyz".index(k))]), float(lines[str(130 + "xyz".index(k))])
    assert ct.homes_negative(end, sign) == ((end == "high") != (sign == 1))
