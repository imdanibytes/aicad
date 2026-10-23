"""W3 Task 8 fuzz (spec §10.2): `trips` itself, on the `Bed` of `tests/w3_trips_bed.py` built with its head-on switch
offset `δ` along its stroke (away from the carriage), on a 0.05mm grid from -3 to 3mm: the trip position moves by
`δ` to 0.01mm, and the offsets that pass form one interval (any offset between two passing ones passes)."""
import functools

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import build, mm, s
from tests.w3_trips_bed import bed

SEEK = dict(seek_only=True, accel=1000 * mm / s**2)
offsets = st.integers(-60, 60).map(lambda k: k / 20)  # δ in mm, 0.05 apart


@functools.cache
def _trip(delta: float) -> tuple[float, bool]:
    """(the trip position, whether trips passes) with the switch `delta` away from the carriage along its stroke."""
    [check] = [c for c in build(bed(toward=-delta * mm, **SEEK)).checks if c.name.startswith("trips(")]
    trip = next(i for i in check.inputs if i.name == "trip").value.value
    return trip, check.status == "pass"


@given(offsets)
def test_moving_the_switch_along_its_stroke_moves_the_trip_by_as_much(delta):
    assert _trip(delta)[0] == pytest.approx(_trip(0.0)[0] + delta, abs=0.01)


@given(offsets, offsets, offsets)
def test_the_passing_offsets_are_one_interval(a, b, c):
    lo, mid, hi = sorted((a, b, c))
    if _trip(lo)[1] and _trip(hi)[1]:
        assert _trip(mid)[1], (lo, mid, hi)
