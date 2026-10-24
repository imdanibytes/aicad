"""W3 Task 8 fuzz (spec §10.2; fix batch 9 adds the bolt property below): `trips` itself, on the `Bed` of
`tests/w3_trips_bed.py` built with its head-on switch offset `δ` along its stroke (away from the carriage), on a 0.05mm
grid from -3 to 3mm: the trip position moves by `δ` to 0.01mm, and the offsets that pass form one interval (any offset
between two passing ones passes)."""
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


# fix batch 9 (the Task 8 review's I1): a 3x2x2mm bolt head 3mm proud of the carriage's face, its middle at (y, z) on
# a grid across the lever's envelope (y -9.25 to 9.25, z 9.35 to 14.65) and past it, the travel ending at 98mm (the
# face then 1.5mm short of the tip): wherever the bolt enters the envelope, `trips` fails, on its line ("no false
# trip") or off it ("struck off its line"), so `turns`, which leaves the pair to it, hides nothing; clear of the
# envelope, nothing is "struck off its line".
bolt_ys = st.integers(-12, 12)  # mm, 1 apart
bolt_zs = st.sampled_from((7.0, 9.5, 12.0, 14.5, 17.0))


@functools.cache
def _bolted(y: int, z: float) -> tuple[str, str]:
    [check] = [c for c in build(bed(bolt=True, bolt_y=y * mm, bolt_z=z * mm, end_at=98 * mm, **SEEK)).checks
               if c.name.startswith("trips(")]
    return check.status, check.message


@given(bolt_ys, bolt_zs)
def test_a_bolt_in_the_actuators_envelope_never_passes_trips(y, z):
    status, message = _bolted(y, z)
    inside = abs(y) - 1 < 9.25 and z - 1 < 14.65 and z + 1 > 9.35
    if inside:
        assert status == "fail" and ("struck off its line" in message or "no false trip" in message), (y, z, message)
    else:
        assert "struck off its line" not in message, (y, z, message)
